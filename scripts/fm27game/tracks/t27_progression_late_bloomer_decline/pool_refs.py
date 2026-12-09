#!/usr/bin/env python3
"""Disassemble forward (aligned) from each known lea [pool] insn; verify REX prefix."""
import sys
sys.path.insert(0, r"<fm27game>/scripts")
import capstone
from t25_live_broker import FileLock, LOCK_PATH, connect_fm

PID = 2436
BASE = 0x7FF9BBE50000
REFS = [0x58947F, 0x5894D0, 0x589511, 0x173EC81, 0x173EF6F, 0x1AC3101, 0x1AC3B82,
        0x2EC9FFC, 0x2ECA10C, 0x2ECA679, 0x2ECF2D3, 0x2ECF503, 0x2ECFB72, 0x2ED052B,
        0x2ED0791, 0x2ED0887, 0x2ED097C, 0x2ED4021, 0x2EE4662, 0x2EE476C, 0x2EEFD61]

def read_range(mem, rva, length):
    return mem.read_bytes(BASE + rva, length) or b""

with FileLock(LOCK_PATH):
    pid, mod, prof, mem = connect_fm(PID)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    for r in REFS:
        raw = read_range(mem, r - 2, 12)  # raw[0]=r-2, raw[1]=r-1, raw[2]=r (start of 8d)
        start = r
        if len(raw) >= 2 and raw[1] == 0x48:
            start = r - 1
        code = read_range(mem, start, 200)
        insns = list(md.disasm(code, BASE + start))
        print(f"\n===== from RVA 0x{start:06X} (raw={raw.hex()}) ({len(insns)} insns) =====")
        for x in insns[:44]:
            print(f"0x{x.address-BASE:06X}: {x.mnemonic:<10} {x.op_str}")
    mem.close()
