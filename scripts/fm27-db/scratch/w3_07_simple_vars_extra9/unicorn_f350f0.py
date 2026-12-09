#!/usr/bin/env python3
"""模拟 sub_140F350F0 独立运行，记录其对流的精确读取序列。
a1 使用统一假虚表（每8字节 = FAKE_VT，FAKE_VT+0x28 = ret stub），避免空虚表崩溃。
qword_142029900 置为大值，避免计数校验误判。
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
VA_A1_SIZE = 0x40000
VA_FAKE_VT = VA_A1 + 0x1000
VA_STREAM = 0x10001000000
VA_STREAM_SIZE = 0x1000
VA_VTABLE = 0x10001001000
VA_DATA = 0x10002000000
VA_STATE = 0x10003000000
VA_LOG = 0x10004000000
VA_LOG_CAP = 4096
VA_STUB = 0x10005000000
VA_RET = 0x10006000000  # ret stub for a1 virtual calls
VA_GLOBAL_CAP = 0x142029900  # qword_142029900

S_DATA = VA_STATE + 0x00
S_OFF = VA_STATE + 0x08
S_TOT = VA_STATE + 0x10
S_CNT = VA_STATE + 0x20
S_LOG = VA_STATE + 0x28


def _pg(n):
    return (n + 0xFFF) & ~0xFFF


def asm(code):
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
    print("payload len", len(payload))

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

    for va, size in (
        (VA_STACK, VA_STACK_SIZE), (VA_A1, VA_A1_SIZE), (VA_STREAM, VA_STREAM_SIZE),
        (VA_VTABLE, 0x1000), (VA_DATA, len(payload) + 16), (VA_STATE, 0x1000),
        (VA_LOG, VA_LOG_CAP * 16), (VA_STUB, 0x1000), (VA_RET, 0x1000),
    ):
        mu.mem_map(va & ~0xFFF, _pg(size))

    mu.mem_write(VA_DATA, payload)
    # a1 填充假虚表指针，所有对象字段读取均落在 mapped 范围
    a1fill = b"".join((VA_FAKE_VT).to_bytes(8, "little") for _ in range(VA_A1_SIZE // 8))
    mu.mem_write(VA_A1, a1fill)
    # FAKE_VT + 0x28 = ret stub，使 a1 上的虚调用立即返回
    mu.mem_write(VA_RET, b"\xc3")
    mu.mem_write(VA_FAKE_VT + 0x28, (VA_RET).to_bytes(8, "little"))
    # qword_142029900 = 计数上限，置大值避免误判
    mu.mem_write(VA_GLOBAL_CAP, (0xFFFFFFFF).to_bytes(8, "little"))

    mu.mem_write(VA_STREAM, (VA_VTABLE).to_bytes(8, "little"))
    mu.mem_write(VA_STREAM + 8, (1).to_bytes(8, "little"))
    mu.mem_write(VA_STREAM + 16, (0).to_bytes(4, "little"))
    mu.mem_write(VA_VTABLE + 0x28, (VA_STUB).to_bytes(8, "little"))

    mu.mem_write(VA_STATE + 0x00, (VA_DATA).to_bytes(8, "little"))
    mu.mem_write(VA_STATE + 0x08, (0).to_bytes(8, "little"))
    mu.mem_write(VA_STATE + 0x10, len(payload).to_bytes(8, "little"))
    mu.mem_write(VA_STATE + 0x20, (0).to_bytes(8, "little"))

    stub = asm(READ_STUB_ASM)
    mu.mem_write(VA_STUB, stub)

    mu.reg_write(UC_X86_REG_RSP, VA_STACK + VA_STACK_SIZE - 16)
    mu.reg_write(UC_X86_REG_RCX, VA_A1)
    mu.reg_write(UC_X86_REG_RDX, VA_STREAM)

    reads = []
    fault_addr = []

    def hook_invalid(uc, access, address, size, value, user_data):
        fault_addr.append((access, address, size, value))
        return True

    mu.hook_add(UC_HOOK_MEM_UNMAPPED, hook_invalid)

    try:
        mu.emu_start(0x140F350F0, 0x140F35100, count=500000)
        print("emulation completed normally")
    except Exception as e:
        print("emulation stopped:", type(e).__name__, e)
        print("faults:", fault_addr[:10])

    try:
        n = int.from_bytes(mu.mem_read(VA_STATE + 0x20, 8), "little")
        print("total reads logged:", n)
        raw = mu.mem_read(VA_LOG, min(n, VA_LOG_CAP) * 16)
        pos = 0
        ok = True
        for i in range(min(n, 300)):
            off = int.from_bytes(raw[i * 16:i * 16 + 8], "little")
            ln = int.from_bytes(raw[i * 16 + 8:i * 16 + 16], "little")
            reads.append((off, ln))
            if off != pos:
                print(f"  GAP @[{i}] expected={pos} got={off} len={ln}")
                ok = False
            pos = off + ln
            print(f"  [{i:3d}] off={off:6d} len={ln:5d}")
        print("contiguous:", ok, "final consumed:", pos)
    except Exception as e2:
        print("cannot read log:", e2)


if __name__ == "__main__":
    main()
