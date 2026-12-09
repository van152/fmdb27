#!/usr/bin/env python3
"""Unicorn 离线模拟：记录 editor.exe 对 simple_vars 流读取的精确偏移+长度序列。
不启动 editor.exe 进程（L3 静态验证），仅在 Unicorn 中模拟代码。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))
import fm27_config as cfg  # noqa: E402

from keystone import Ks, KS_ARCH_X86, KS_MODE_64
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_MEM_UNMAPPED, UC_HOOK_CODE
from unicorn.x86_const import *

import pefile

IMAGE_BASE = 0x140000000

VA_STACK = 0x7FFF00000000
VA_STACK_SIZE = 0x400000
VA_A1 = 0x10000000000
VA_A1_SIZE = 0x20000
VA_STREAM = 0x10001000000
VA_STREAM_SIZE = 0x1000
VA_VTABLE = 0x10001001000
VA_DATA = 0x10002000000
VA_STATE = 0x10003000000
VA_LOG = 0x10004000000
VA_LOG_CAP = 4096
VA_STUB = 0x10005000000

S_DATA = VA_STATE + 0x00
S_OFF = VA_STATE + 0x08
S_TOT = VA_STATE + 0x10
S_ERR = VA_STATE + 0x18
S_CNT = VA_STATE + 0x20
S_LOG = VA_STATE + 0x28


def _pg(n: int) -> int:
    return (n + 0xFFF) & ~0xFFF


def asm(code: str) -> bytes:
    ks = Ks(KS_ARCH_X86, KS_MODE_64)
    enc, _ = ks.asm(code)
    return bytes(enc)


READ_STUB_ASM = r"""
push r12
push r13
push r14
push r15
mov r12, rcx
mov rax, S_OFF_IMM
mov rax, qword ptr [rax]
mov r11, rax
mov r13, S_DATA_IMM
mov r13, qword ptr [r13]
mov r14, S_TOT_IMM
mov r14, qword ptr [r14]
cmp rax, r14
jae skip_copy
lea r10, [rax + r8]
cmp r14, r10
cmovb r10, r14
sub r10, rax
test r10, r10
jz skip_copy
mov rdi, rdx
mov rsi, r13
add rsi, r11
mov rcx, r10
rep movsb
skip_copy:
mov rax, S_OFF_IMM
add qword ptr [rax], r10
mov rax, S_CNT_IMM
mov rax, qword ptr [rax]
mov rdi, S_LOG_IMM
shl rax, 4
add rdi, rax
mov qword ptr [rdi], r11
mov qword ptr [rdi + 8], r10
mov rax, S_CNT_IMM
add qword ptr [rax], 1
mov rax, r12
mov dword ptr [rax + 16], 0
xor eax, eax
pop r15
pop r14
pop r13
pop r12
ret
""".replace("S_OFF_IMM", hex(S_OFF)).replace("S_DATA_IMM", hex(S_DATA)).replace("S_TOT_IMM", hex(S_TOT)).replace("S_CNT_IMM", hex(S_CNT)).replace("S_LOG_IMM", hex(S_LOG))


def main():
    import w2_04_extra_tables as wet
    import hashlib
    arc = wet.FmfArchive("server")
    payload = arc.member_payload("simple_vars")
    print("payload len", len(payload), "sha", hashlib.sha256(payload).hexdigest())

    pe = pefile.PE(cfg.EDITOR_EXE)
    mu = Uc(UC_ARCH_X86, UC_MODE_64)

    size_of_image = pe.OPTIONAL_HEADER.SizeOfImage
    img_va = IMAGE_BASE & ~0xFFF
    mu.mem_map(img_va, size_of_image + 0x1000)
    for s in pe.sections:
        if s.SizeOfRawData == 0:
            continue
        va = IMAGE_BASE + s.VirtualAddress
        mu.mem_write(va, s.get_data()[: s.SizeOfRawData])
    print("mapped image size", hex(size_of_image))

    for va, size in (
        (VA_STACK, VA_STACK_SIZE), (VA_A1, VA_A1_SIZE), (VA_STREAM, VA_STREAM_SIZE),
        (VA_VTABLE, 0x1000), (VA_DATA, len(payload) + 16), (VA_STATE, 0x1000),
        (VA_LOG, VA_LOG_CAP * 16), (VA_STUB, 0x1000),
    ):
        mu.mem_map(va & ~0xFFF, _pg(size))

    mu.mem_write(VA_DATA, payload)
    a1hdr = b"".join((VA_A1 + 0x200).to_bytes(8, "little") for _ in range(32))
    mu.mem_write(VA_A1, a1hdr + b"\x00" * (VA_A1_SIZE - len(a1hdr)))
    mu.mem_write(VA_STATE + 0x00, (VA_DATA).to_bytes(8, "little"))
    mu.mem_write(VA_STATE + 0x08, (0).to_bytes(8, "little"))
    mu.mem_write(VA_STATE + 0x10, len(payload).to_bytes(8, "little"))
    mu.mem_write(VA_STATE + 0x18, (VA_STREAM + 16).to_bytes(8, "little"))
    mu.mem_write(VA_STATE + 0x20, (0).to_bytes(8, "little"))

    mu.mem_write(VA_STREAM, (VA_VTABLE).to_bytes(8, "little"))
    mu.mem_write(VA_STREAM + 8, (1).to_bytes(8, "little"))
    mu.mem_write(VA_STREAM + 16, (0).to_bytes(4, "little"))
    mu.mem_write(VA_VTABLE + 0x28, (VA_STUB).to_bytes(8, "little"))

    stub = asm(READ_STUB_ASM)
    print("stub bytes:", stub.hex())
    mu.mem_write(VA_STUB, stub)

    mu.reg_write(UC_X86_REG_RSP, VA_STACK + VA_STACK_SIZE - 16)
    mu.reg_write(UC_X86_REG_RCX, VA_A1)
    mu.reg_write(UC_X86_REG_RDX, VA_STREAM)

    rip_trace = []

    def hook_code(uc, address, size, user_data):
        rip_trace.append(address)
        if len(rip_trace) > 200:
            del rip_trace[:-200]
        return None

    mu.hook_add(UC_HOOK_CODE, hook_code)

    fault_addr = []

    def hook_invalid(uc, access, address, size, value, user_data):
        fault_addr.append((access, address, size, value))
        return True

    mu.hook_add(UC_HOOK_MEM_UNMAPPED, hook_invalid)

    reads = []

    try:
        mu.emu_start(0x1406E40F0, 0x1406E4100, count=1000000)
        print("emulation completed normally")
    except Exception as e:
        print("emulation stopped:", type(e).__name__, e)
        print("last RIPs:", [hex(x) for x in rip_trace[-10:]])
        print("faults:", fault_addr[:10])

    try:
        n = int.from_bytes(mu.mem_read(VA_STATE + 0x20, 8), "little")
        print("total reads logged:", n)
        raw = mu.mem_read(VA_LOG, min(n, VA_LOG_CAP) * 16)
        for i in range(min(n, 200)):
            off = int.from_bytes(raw[i * 16:i * 16 + 8], "little")
            ln = int.from_bytes(raw[i * 16 + 8:i * 16 + 16], "little")
            reads.append((off, ln))
            print(f"  [{i:3d}] off={off:6d} len={ln:5d}")
    except Exception as e2:
        print("cannot read log:", e2)

    pos = 0
    ok = True
    for off, ln in reads:
        if off != pos:
            print(f"  GAP: expected off={pos}, read off={off} len={ln}")
            ok = False
        pos = off + ln
    print("final consumed:", pos, "of", len(payload), "contiguous:", ok)


if __name__ == "__main__":
    main()
