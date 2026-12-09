#!/usr/bin/env python3
"""T29: compute the kind jump table at 0xA16A0E (lea rcx,[rip+disp]; movsxd rax,[rcx+rax*4];
add rax,rcx; jmp rax) and print target RVAs; also read the other RIP string ref @0xA16A0E area."""
import sys, struct
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
import t25_live_broker as broker

PID = 2436
BASE = 0x7FF9BBE50000
MOD_SIZE = 0x1849A000


def read(rva, size):
    with broker.FileLock(broker.LOCK_PATH):
        pid, mod, prof, mem = broker.connect_fm(PID)
        try:
            return mem.read_bytes(mod.base + rva, size)
        finally:
            mem.close()


def s32(u):
    return u - (1 << 32) if u & (1 << 31) else u


def main():
    # 0xA16A0E lea rcx,[rip+0x043c552b], insn at VA base+0xA16A0E len 7 -> next rip base+0xA16A15
    lea_va = BASE + 0xA16A0E
    next_rip = BASE + 0xA16A15
    disp = 0x043C552B
    table_base_va = next_rip + disp
    table_base_rva = table_base_va - BASE
    print(f"[jt@0xA16A0E] lea@{lea_va:#x} next_rip={next_rip:#x} disp={disp:#x}")
    print(f"[jt] table_base_va={table_base_va:#x} RVA={table_base_rva:#x} in_module={0<=table_base_rva<MOD_SIZE}")

    # read a generous number of entries (64 u32)
    n = 64
    buf = read(table_base_rva, n * 4)
    if not buf:
        print("table read failed"); return
    entries = struct.unpack(f"<{n}I", buf)
    print(f"[jt] first {n} entries (target RVA = table_base_rva + sign32(entry)):")
    for i, e in enumerate(entries):
        tgt = table_base_rva + s32(e)
        inmod = 0 <= tgt < MOD_SIZE
        flag = "in-module" if inmod else "OUTSIDE"
        print(f"  idx {i:2d}: entry={e:#010x} ({s32(e):+12d}) -> RVA {tgt:#x} {flag}")

    # Read ASCII string referenced near 0xA16A0E? The lea is the table; find nearby string refs separately.
    # Dump rodata-ish bytes around table base for context (first 256 bytes as hex + ascii)
    ctx = read(table_base_rva, 256)
    if ctx:
        print(f"\n[jt] bytes @ table base ({table_base_rva:#x}):")
        print(ctx.hex())
        print("".join(chr(b) if 32 <= b < 127 else "." for b in ctx))


if __name__ == "__main__":
    main()
