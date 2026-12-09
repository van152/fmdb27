"""EXT-5: Unicorn ground-truth read tracer for editor.exe DB readers.

Emulates a reader (0x1406E40F0 / 0x140A6C150 / 0x1408CCDC0 ...) against a real
member payload with a fake stream object whose vtable slot 5 (offset 40) is a
read stub recording every (offset, size) pair. Allocations are hooked to a bump
arena; frees/destructors are patched to no-ops. Version globals are set to DB
4000 semantics before the run.

CLI:
  py -V:3.12 -B scripts/ext5_unicorn_trace.py --payload <file> --reader 0x140A6C150 \
      --offset 12 --a1-flag 1 --a3 1 [--trace-out trace.json] [--max-reads 64]
Exit code 0 = clean return, 3 = emulation error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pefile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402

IMAGE_BASE = 0x140000000

VA_STACK = 0x7FF000000000
VA_STACK_SIZE = 0x400000
VA_ARENA = 0x20000000000
VA_ARENA_SIZE = 0x8000000           # 128 MB bump arena (zero-filled on hook)
VA_STREAM = 0x20010000000           # fake stream object (+0 vptr, +8 refcnt, +16 err)
VA_VTABLE = 0x20010001000           # fake stream vtable
VA_WRAPPER = 0x20010002000          # a2 wrapper: [ptr to stream]
VA_A1 = 0x20010010000               # reader holder object
VA_A1_SIZE = 0x4000
VA_LOG = 0x20011000000              # read log: (u64 off, u64 size) pairs
VA_LOG_CAP = 1 << 21  # 2M entries x 24B = 48MB
VA_STUB = 0x20014000000             # read stub code
VA_RET = 0x20014001000              # ret trap; +0x100/+0x200 malloc stubs
VA_TLS = 0x20014002000
S_DATA = 0x21000000000              # payload image (43MB ok)
S_TOT = 0x22000000000
MLOG = 0x20019000000            # malloc log: (u64 ptr, u64 size)
S_OFF = S_TOT + 8
S_CNT = S_TOT + 16

RET_NOPS = [
    0x140002210, 0x140004A60, 0x1400046D0, 0x140016B40, 0x140004360,
    0x1407A1690, 0x1407A1130, 0x1407A45A0, 0x1407A48D0, 0x1407A1830,
    0x1407A1060, 0x1407A1760, 0x140012A80, 0x14003FF40, 0x140040050,
]

MALLOC_HOOKS = [
    0x1400011F0,   # fm allocator(desc, size=rdx)
    0x140817EA0,   # pool alloc(desc, size=rdx)
    0x141855D20,   # raw malloc(size=rcx)
]

READ_STUB_ASM = r"""
push rbx
push rbp
push rdi
push rsi
push r12
push r13
push r14
push r15
mov r12, rcx
mov r13, rdx
mov r14, r8
mov rax, {S_OFF}
mov rax, [rax]
mov rbx, rax
mov r10, {S_TOT}
mov r10, [r10]
cmp r14, r10
ja eof
lea r11, [rax + r14]
cmp r11, r10
ja eof
mov r15, {S_DATA}
add r15, rbx
xor rcx, rcx
copy:
cmp rcx, r14
jae copied
mov al, [r15 + rcx]
mov [r13 + rcx], al
inc rcx
jmp copy
copied:
mov rax, {S_OFF}
add qword ptr [rax], r14
mov rax, {S_CNT}
mov rcx, [rax]
mov rdi, {S_LOG}
mov rdx, rcx
shl rdx, 3
add rdi, rdx
shl rcx, 4
add rdi, rcx
mov [rdi], rbx
mov [rdi + 8], r14
mov [rdi + 16], r13
inc qword ptr [rax]
mov dword ptr [r12 + 16], 0
xor eax, eax
pop r15
pop r14
pop r13
pop r12
pop rsi
pop rdi
pop rbp
pop rbx
ret
eof:
mov dword ptr [r12 + 16], 1
mov eax, 1
pop r15
pop r14
pop r13
pop r12
pop rbx
ret
"""

MALLOC_STUB_ASM = r"""
push rbx
push r11
mov rbx, rdx
mov rax, {ARENA}
mov r10, [rax]
lea r11, [r10 + rbx]
mov qword ptr [rax], r11
mov rax, r10
push rcx
push rdi
mov rcx, {MLOG}
mov rcx, [rcx]
mov rdi, {MLOG2}
shl rcx, 4
lea rdi, [rdi + rcx]
shr rcx, 4
mov [rdi], rax
mov [rdi + 8], rbx
add rcx, 1
mov rdi, {MLOG}
mov [rdi], rcx
pop rdi
pop rcx
zero:
test rbx, rbx
jz done
mov byte ptr [rax], 0
inc rax
dec rbx
jnz zero
done:
mov rax, r10
pop r11
pop rbx
ret
"""

RCX_MALLOC_STUB_ASM = r"""
push rbx
mov rbx, rcx
mov rax, {ARENA}
mov r10, [rax]
lea r11, [r10 + rbx]
mov qword ptr [rax], r11
mov rax, r10
push r10
zero:
test rbx, rbx
jz done
mov byte ptr [rax], 0
inc rax
dec rbx
jnz zero
done:
pop rax
pop rbx
ret
"""


def _pg(n: int) -> int:
    return (n + 0xFFF) & ~0xFFF


def _asm(code: str) -> bytes:
    from keystone import Ks, KS_ARCH_X86, KS_MODE_64
    ks = Ks(KS_ARCH_X86, KS_MODE_64)
    enc, _ = ks.asm(code)
    return bytes(enc)


def _jmp(va: int, target: int) -> bytes:
    # absolute jump: mov r10, imm64; jmp r10 (rel32 cannot span ~35 TB here)
    return b'\x49\xBA' + target.to_bytes(8, 'little') + b'\x41\xFF\xE2'


class Tracer:
    def __init__(self, payload: bytes):
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
        self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        self.payload = payload
        self._map_image()
        self._map_scratch()
        self._patch()

    def _map_image(self):
        pe = pefile.PE(str(cfg.EDITOR_EXE))
        mu = self.mu
        mu.mem_map(IMAGE_BASE, _pg(pe.OPTIONAL_HEADER.SizeOfImage + 0x1000))
        for s in pe.sections:
            if s.SizeOfRawData:
                mu.mem_write(IMAGE_BASE + s.VirtualAddress,
                             s.get_data()[:s.SizeOfRawData])

    def _map_scratch(self):
        mu = self.mu
        mu.mem_map(VA_STACK & ~0xFFF, _pg(VA_STACK_SIZE))
        mu.mem_map(VA_ARENA, _pg(VA_ARENA_SIZE))
        mu.mem_write(VA_ARENA, (VA_ARENA + 8).to_bytes(8, 'little'))
        mu.mem_map(VA_STREAM & ~0xFFF, 0x10000)
        mu.mem_map(VA_A1, _pg(VA_A1_SIZE))
        mu.mem_map(VA_LOG, _pg(VA_LOG_CAP * 24))
        mu.mem_map(MLOG, 0x100000)
        mu.mem_map(VA_STUB, 0x2000)
        mu.mem_map(VA_TLS, 0x10000)
        mu.mem_map(S_DATA & ~0xFFF, _pg(len(self.payload) + 0x1000))
        mu.mem_map(S_TOT & ~0xFFF, 0x1000)
        mu.mem_write(S_DATA, self.payload)
        mu.mem_write(S_TOT, len(self.payload).to_bytes(8, 'little'))
        mu.mem_write(S_OFF, b'\x00' * 8)
        mu.mem_write(S_CNT, b'\x00' * 8)

    def _patch(self):
        mu = self.mu
        mu.mem_write(VA_STUB, _asm(READ_STUB_ASM.format(
            S_OFF=hex(S_OFF), S_TOT=hex(S_TOT), S_DATA=hex(S_DATA),
            S_CNT=hex(S_CNT), S_LOG=hex(VA_LOG))))
        mu.mem_write(VA_RET + 0x100, _asm(MALLOC_STUB_ASM.format(ARENA=hex(VA_ARENA), MLOG=hex(MLOG), MLOG2=hex(MLOG + 8))))
        mu.mem_write(VA_RET + 0x200, _asm(RCX_MALLOC_STUB_ASM.format(ARENA=hex(VA_ARENA), MLOG=hex(MLOG), MLOG2=hex(MLOG + 8))))
        mu.mem_write(VA_RET, b'\xC3')
        mu.mem_write(0x1400011F0, _jmp(0x1400011F0, VA_RET + 0x100))
        mu.mem_write(0x140817EA0, _jmp(0x140817EA0, VA_RET + 0x100))
        mu.mem_write(0x141855D20, _jmp(0x141855D20, VA_RET + 0x200))
        # string allocators used by sub_140001A00 (rcx hdr size, rdx data size)
        mu.mem_write(0x140007730, _jmp(0x140007730, VA_RET + 0x300))
        # game checked allocator (sub_14169F540, CRT malloc + OOM abort path)
        # -> straight arena malloc; production never hits its abort path
        mu.mem_write(0x14169F540, _jmp(0x14169F540, VA_RET + 0x200))
        # secondary allocator + pool-grab (rdx=size): all funnel to the arena so
        # no code path depends on the uninitialized pool-descriptor tables
        mu.mem_write(VA_RET + 0x600, _asm(
            "push rbx\npush r10\nmov rbx, rdx\n"
            f"mov rax, {hex(VA_ARENA)}\nmov r10, [rax]\n"
            "lea r11, [r10 + rbx]\nmov qword ptr [rax], r11\n"
            "mov rax, r10\nz6:\ntest rbx, rbx\njz d6\n"
            "mov byte ptr [rax], 0\ninc rax\ndec rbx\njnz z6\nd6:\n"
            "mov rax, r10\npop r10\npop rbx\nret"))
        mu.mem_write(0x141199690, _jmp(0x141199690, VA_RET + 0x200))
        mu.mem_write(0x1400045F0, _jmp(0x1400045F0, VA_RET + 0x600))
        mu.mem_write(0x141858CC0, _jmp(0x141858CC0, VA_RET + 0x200))
        mu.mem_write(VA_RET + 0x300,
                     _asm("push rbx\nmov rbx, rdx\nadd rbx, rcx\nadd rbx, 64\n"
                          f"mov rax, {hex(VA_ARENA)}\n"
                          "mov r10, [rax]\nlea r11, [r10 + rbx]\n"
                          "mov qword ptr [rax], r11\nmov rax, r10\n"
                          "z3:\ntest rbx, rbx\njz d3\nmov byte ptr [rax], 0\n"
                          "inc rax\ndec rbx\njnz z3\nd3:\npop rbx\nret"))
        for va in RET_NOPS:
            mu.mem_write(va, b'\xC3')
        # 0x1406E42FD: `cmp ebp,0x7EA / ja 0x1406E433D` guard of the pure-diagnostic
        # build-year logging block (word_142020648 + sub_140DA7AE0; no stream reads,
        # no object fields). Force the skip so emulation does not depend on the
        # runtime-initialized logger function-pointer table (0x141DD2E69).
        mu.mem_write(0x1406E42FD,
                     b'\xE9' + ((0x1406E433D - 0x1406E4302) & 0xFFFFFFFF).to_bytes(4, 'little')
                     + b'\x90' * 7)
        # 0x1406E505A / 0x1406E506E: `call sub_140EDFCE0` -- first-load registry
        # grab, purely in-memory (no stream reads, no reader fields); its
        # named-object pool (qword_142036B78) is process-global state outside
        # the member payload.
        mu.mem_write(0x1406E505A, b'\x90' * 5)
        mu.mem_write(0x1406E506E, b'\x90' * 5)
        mu.mem_write(0x1420CDBD0 + 8, (4000).to_bytes(2, 'little'))
        mu.mem_write(0x1420CDC08 + 3, b'\x00')
        mu.mem_write(0x142029900, (0x7FFFFFFF).to_bytes(8, 'little'))
        mu.mem_write(0x142021838, (0x07EA0000 | 200).to_bytes(4, 'little'))
        # allocator size-class rb-tree root (static-init in production):
        # fake root so the search in 0x14000FBA0 terminates returning root+0x28
        sc_root = VA_TLS + 0x8000
        sc_leaf = sc_root + 0x100
        mu.mem_write(sc_root + 8, (sc_leaf).to_bytes(8, 'little'))
        mu.mem_write(sc_leaf + 0x19, b'\x01')
        mu.mem_write(sc_root + 0x19, b'\x00')
        mu.mem_write(sc_root + 0x20, b'\x00')
        mu.mem_write(0x1420D5F1F, (sc_root).to_bytes(8, 'little'))
        # FM allocator singleton: default descriptor inside the image (.text1
        # zero-filled virtual tail, 0x1420CB220) -- readers self-init to it in
        # production when null; preset it so every deref is defined.
        mu.mem_write(0x1420352C0, (0x1420CB220).to_bytes(8, 'little'))
        # fake stream: vtable with stub at slot 5, ret everywhere else
        for slot in range(64):
            mu.mem_write(VA_VTABLE + 8 * slot, (VA_RET).to_bytes(8, 'little'))
        mu.mem_write(VA_VTABLE + 40, (VA_STUB).to_bytes(8, 'little'))
        mu.mem_write(VA_STREAM, (VA_VTABLE).to_bytes(8, 'little'))
        mu.mem_write(VA_STREAM + 8, (1).to_bytes(8, 'little'))
        mu.mem_write(VA_WRAPPER, (VA_STREAM).to_bytes(8, 'little'))
        self._patch_iat()

    def _run_allocator_init(self):
        """Run the real FM allocator-descriptor initializer (sub_1405E6BA0) on the
        default descriptor 0x1420CB220 -- production runs it on first allocation
        through the TLS-guard block that our preset singleton pointer skips."""
        from unicorn.x86_const import (UC_X86_REG_GS_BASE, UC_X86_REG_RCX,
                                       UC_X86_REG_RSP)
        mu = self.mu
        tls_array = VA_TLS + 0x2000
        tls_block = VA_TLS + 0x3000
        mu.mem_write(VA_TLS + 0x30, (VA_TLS).to_bytes(8, 'little'))
        mu.mem_write(VA_TLS + 0x58, (tls_array).to_bytes(8, 'little'))
        for slot in range(128):
            mu.mem_write(tls_array + 8 * slot, (tls_block).to_bytes(8, 'little'))
        mu.reg_write(UC_X86_REG_GS_BASE, VA_TLS)
        rsp = VA_STACK + VA_STACK_SIZE - 0x20000
        trap = VA_RET + 0xF00
        mu.mem_write(rsp, trap.to_bytes(8, 'little'))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        mu.reg_write(UC_X86_REG_RCX, 0x1420CB220)
        try:
            mu.emu_start(0x1405E6BA0, trap, timeout=30 * 1000000, count=50_000_000)
        except Exception as ex:  # noqa: BLE001
            print('allocator-init warning:', ex)

    def _patch_iat(self):
        """Resolve every IAT slot to a stub: GetCurrentThreadId->1, else ret 0."""
        mu = self.mu
        mu.mem_write(VA_RET + 0x800, b'\x33\xC0\xC3')            # ret 0
        mu.mem_write(VA_RET + 0x810, b'\xB8\x01\x00\x00\x00\xC3')  # mov eax,1; ret
        # calloc(count=rcx, size=rdx): arena alloc count*size, zeroed
        mu.mem_write(VA_RET + 0x400, _asm(
            "push rbx\npush r10\nmov rbx, rcx\nimul rbx, rdx\n"
            f"mov rax, {hex(VA_ARENA)}\nmov r10, [rax]\n"
            "lea r11, [r10 + rbx]\nmov qword ptr [rax], r11\n"
            "mov rax, r10\nz4:\ntest rbx, rbx\njz d4\n"
            "mov byte ptr [rax], 0\ninc rax\ndec rbx\njnz z4\nd4:\n"
            "mov rax, r10\npop r10\npop rbx\nret"))
        # HeapAlloc(heap=rcx, flags=rdx, size=r8): arena alloc r8, zeroed
        mu.mem_write(VA_RET + 0x500, _asm(
            "push rbx\npush r10\nmov rbx, r8\n"
            f"mov rax, {hex(VA_ARENA)}\nmov r10, [rax]\n"
            "lea r11, [r10 + rbx]\nmov qword ptr [rax], r11\n"
            "mov rax, r10\nz5:\ntest rbx, rbx\njz d5\n"
            "mov byte ptr [rax], 0\ninc rax\ndec rbx\njnz z5\nd5:\n"
            "mov rax, r10\npop r10\npop rbx\nret"))
        pe = pefile.PE(str(cfg.EDITOR_EXE), fast_load=True)
        pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_IMPORT']])
        n = 0
        for imp in getattr(pe, 'DIRECTORY_ENTRY_IMPORT', []):
            for i, func in enumerate(imp.imports):
                slot = imp.struct.FirstThunk + IMAGE_BASE + i * 8
                name = (func.name or b'').decode('latin-1', 'replace')
                if name == 'GetCurrentThreadId':
                    stub = VA_RET + 0x810
                elif name == 'malloc':
                    stub = VA_RET + 0x200       # rcx-malloc
                elif name == 'calloc':
                    stub = VA_RET + 0x400
                elif name in ('HeapAlloc', 'HeapReAlloc'):
                    stub = VA_RET + 0x500       # r8-malloc
                else:
                    stub = VA_RET + 0x800
                mu.mem_write(slot, (stub).to_bytes(8, 'little'))
                n += 1
        self.iat_count = n

    def run(self, reader: int, offset: int, a1_flag: int = 0, a3: int = 0,
            a5: int = 0, a6: int = 0, timeout_s: int = 600, diag: bool = False,
            a1_vptr: int = 0, compact_refs: bool = False):
        from unicorn import UC_HOOK_MEM_UNMAPPED, UC_HOOK_CODE
        from unicorn.x86_const import (UC_X86_REG_RCX, UC_X86_REG_RDX,
                                       UC_X86_REG_R8, UC_X86_REG_R9,
                                       UC_X86_REG_RSP, UC_X86_REG_RIP)
        mu = self.mu
        errors = []
        pcs = []

        def bad(uc, access, address, size, value, user):
            errors.append((access, hex(address), size))
            return False

        def ch(uc, address, size, ud):
            pcs.append(address)
            if len(pcs) > 400:
                del pcs[0]

        mu.hook_add(UC_HOOK_MEM_UNMAPPED, bad)
        if diag:
            mu.hook_add(UC_HOOK_CODE, ch)
        mu.mem_write(S_OFF, offset.to_bytes(8, 'little'))
        mu.mem_write(S_CNT, b'\x00' * 8)
        mu.mem_write(VA_A1, b'\x00' * VA_A1_SIZE)
        # DB-version fields preset by the archive loader in production (v4000)
        mu.mem_write(VA_A1 + 1824, (4000).to_bytes(2, 'little'))
        mu.mem_write(VA_A1 + 1826, (4000).to_bytes(2, 'little'))
        # fake TEB for NtCurrentTeb()/TLS probes (gs:[0x30] self, gs:[0x58] TLS array)
        from unicorn.x86_const import UC_X86_REG_GS_BASE
        tls_array = VA_TLS + 0x2000
        tls_block = VA_TLS + 0x3000
        mu.mem_write(VA_TLS + 0x30, (VA_TLS).to_bytes(8, 'little'))
        mu.mem_write(VA_TLS + 0x58, (tls_array).to_bytes(8, 'little'))
        for slot in range(128):
            mu.mem_write(tls_array + 8 * slot, (tls_block).to_bytes(8, 'little'))
        mu.reg_write(UC_X86_REG_GS_BASE, VA_TLS)
        if a1_vptr:
            mu.mem_write(VA_A1 + 0, (a1_vptr).to_bytes(8, 'little'))
        if a1_flag:
            mu.mem_write(VA_A1 + 186, bytes([1]))
        # sub-object pointer fields dereferenced directly by the readers
        # (empty containers allocated by the SIMPLE_VARS ctor in production)
        for i, field_off in enumerate((2192, 2200, 2208, 2336, 2344, 2352)):
            mu.mem_write(VA_A1 + field_off,
                         (VA_TLS + 0x9000 + i * 0x100).to_bytes(8, 'little'))
        # tree-headed containers (0x140F33440 @+2336, 0x140F350F0 @+2352) need the
        # self-referential sentinel header (empty std::map/_Tree state)
        for idx in (3, 4, 5):
            obj = VA_TLS + 0x9000 + idx * 0x100
            head = obj + 0x20
            mu.mem_write(obj + 0, (head).to_bytes(8, 'little'))
            mu.mem_write(head + 0, (head).to_bytes(8, 'little'))
            mu.mem_write(head + 8, (head).to_bytes(8, 'little'))
            mu.mem_write(head + 16, (head).to_bytes(8, 'little'))
            mu.mem_write(head + 24, (1).to_bytes(1, 'little'))   # _Color
            mu.mem_write(head + 25, (1).to_bytes(1, 'little'))   # _Isnil
        # 0x140ED0C70 @+2208: 16-slot inline array behind *(obj) (ctor-set in production)
        obj = VA_TLS + 0x9000 + 2 * 0x100
        mu.mem_write(obj + 0, (obj + 0x18).to_bytes(8, 'little'))
        mu.mem_write(obj + 8, (obj + 0x98).to_bytes(8, 'little'))
        mu.mem_write(obj + 16, (obj + 0x98).to_bytes(8, 'little'))
        # every inline slot holds a default-constructed object: the reader
        # clears fields through the existing object before overwriting it
        # (0x140ED0D31 movups [r12+0x28], xmm6; v5==10/LABEL_27 paths likewise)
        # string-intern table singleton (xmmword_1420CD4B8): +80 = tree header;
        # an empty self-referential head makes lookups miss (insert path runs)
        intern_head = VA_TLS + 0xB000
        mu.mem_write(intern_head + 0, (intern_head).to_bytes(8, 'little'))
        mu.mem_write(intern_head + 8, (intern_head).to_bytes(8, 'little'))
        mu.mem_write(intern_head + 16, (intern_head).to_bytes(8, 'little'))
        mu.mem_write(intern_head + 25, (1).to_bytes(1, 'little'))
        mu.mem_write(0x1420CD4B8 + 80, (intern_head).to_bytes(8, 'little'))
        # 0x14078EBA0: stream flag 2, compact context +1874, and 32-bit
        # index width. Context +1875 aliases the width selector at CDC08+3.
        mu.mem_write(VA_STREAM + 12, bytes([2 if compact_refs else 0]))
        if compact_refs:
            mu.mem_write(0x1420CD4B8 + 1874, b'\x01\x00')
        fake_obj = VA_TLS + 0xA000   # outside the slot array (no overlap)
        for slot in range(16):
            mu.mem_write(obj + 0x18 + slot * 8,
                         (fake_obj).to_bytes(8, 'little'))
        rsp = VA_STACK + VA_STACK_SIZE - 0x20000
        trap = VA_RET + 0xF00   # must differ from the ret-0 IAT stub at VA_RET+0x800
        mu.mem_write(rsp, trap.to_bytes(8, 'little'))
        mu.mem_write(rsp + 8, a5.to_bytes(8, 'little'))
        mu.mem_write(rsp + 16, a6.to_bytes(8, 'little'))
        # compiled frame reads a6 from entry_rsp+0x30 (0x1406E4FF3 uses
        # [rsp_after_prologue + 0x118]); mirror it on the adjacent slots too
        mu.mem_write(rsp + 0x28, a6.to_bytes(8, 'little'))
        mu.mem_write(rsp + 0x30, a6.to_bytes(8, 'little'))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        mu.reg_write(UC_X86_REG_RCX, VA_A1)
        mu.reg_write(UC_X86_REG_RDX, VA_WRAPPER)
        mu.reg_write(UC_X86_REG_R8, a3)
        mu.reg_write(UC_X86_REG_R9, 0)
        reason = 'returned'
        try:
            mu.emu_start(reader, trap, timeout=timeout_s * 1000000,
                         count=500_000_000)
        except Exception as ex:  # noqa: BLE001
            reason = f'error: {type(ex).__name__}: {ex}'
        cnt = int.from_bytes(mu.mem_read(S_CNT, 8), 'little')
        cnt = min(cnt, VA_LOG_CAP)
        raw = mu.mem_read(VA_LOG, cnt * 24)
        log = [(int.from_bytes(raw[24 * i:24 * i + 8], 'little'),
                int.from_bytes(raw[24 * i + 8:24 * i + 16], 'little'),
                int.from_bytes(raw[24 * i + 16:24 * i + 24], 'little'))
               for i in range(cnt)]
        final = int.from_bytes(mu.mem_read(S_OFF, 8), 'little')
        err = int.from_bytes(mu.mem_read(VA_STREAM + 16, 4), 'little')
        out = dict(reason=reason, reads=log, final_offset=final,
                   stream_error=err, mem_errors=errors[:20])
        if diag:
            out['rip'] = hex(mu.reg_read(UC_X86_REG_RIP))
            out['last_pcs'] = [hex(x) for x in pcs[-24:]]
        return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--payload', required=True)
    p.add_argument('--reader', required=True)
    p.add_argument('--offset', type=lambda x: int(x, 0), default=8)
    p.add_argument('--a1-flag', type=int, default=0)
    p.add_argument('--a3', type=int, default=0)
    p.add_argument('--a5', type=int, default=0)
    p.add_argument('--a6', type=int, default=0)
    p.add_argument('--trace-out')
    p.add_argument('--max-reads', type=int, default=64)
    p.add_argument('--diag', action='store_true')
    p.add_argument('--a1-vptr', default='')
    p.add_argument('--compact-refs', action='store_true')
    args = p.parse_args()
    payload = Path(args.payload).read_bytes()
    t = Tracer(payload)
    res = t.run(int(args.reader, 0), args.offset, args.a1_flag, args.a3,
                args.a5, args.a6, diag=args.diag,
                a1_vptr=int(args.a1_vptr, 0) if args.a1_vptr else 0,
                compact_refs=args.compact_refs)
    if args.diag and 'rip' in res:
        print('rip:', res['rip'], 'last_pcs:', res['last_pcs'])
    print('reason:', res['reason'])
    print('final_offset:', res['final_offset'], 'stream_error:', res['stream_error'])
    print('mem_errors:', res['mem_errors'])
    for off, size, _dest in res['reads'][:args.max_reads]:
        print(f'  read off={off} size={size}')
    print(f'  ... total reads={len(res["reads"])}')
    if args.trace_out:
        Path(args.trace_out).write_text(json.dumps(res, indent=1), encoding='utf8')
    return 0 if res['reason'] == 'returned' else 3


if __name__ == '__main__':
    sys.exit(main())
