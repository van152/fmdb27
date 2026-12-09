#!/usr/bin/env python3
"""Locate the function enclosing a given RVA: scan back for prologue, forward for ret+padding."""
import sys
sys.path.insert(0, r"<fm27game>/scripts")
import capstone
from t25_live_broker import FileLock, LOCK_PATH, connect_fm

PID = 2436
BASE = 0x7FF9BBE50000

PROLOGUE_STARTS = (b"\x55", b"\x48\x89", b"\x48\x83\xec", b"\x48\x81\xec", b"\x41\x57", b"\x41\x56", b"\x41\x55", b"\x41\x54", b"\x41\x5f", b"\x57", b"\x56")

def read_range(mem, rva, length):
    return mem.read_bytes(BASE + rva, length) or b""

def disasm(mem, rva, length):
    code = read_range(mem, rva, length)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    return list(md.disasm(code, BASE + rva)), code

def find_bounds(mem, addr):
    # scan backward for a ret+padding then prologue; simplest: find start of current function
    # by locating last 'ret' before addr followed by int3s then prologue.
    scan_start = max(0x1000, addr - 0x2000)
    code, _ = disasm(mem, scan_start, addr - scan_start)
    func_start = scan_start
    last_ret_end = None
    for ins in code:
        if ins.mnemonic == "ret":
            last_ret_end = ins.address - BASE
    if last_ret_end is not None and last_ret_end < addr:
        # after last ret, there should be padding then prologue = func start
        func_start = last_ret_end
    # scan forward for end: first ret after addr followed by int3 or next prologue
    code2, _ = disasm(mem, addr, 0x3000)
    func_end = addr + 0x3000
    for ins in code2:
        if ins.mnemonic == "ret":
            ret_end = ins.address - BASE + ins.size
            # check following bytes for padding (0xcc) or new prologue
            tail = read_range(mem, ret_end, 8)
            n_cc = sum(1 for b in tail[:8] if b == 0xCC)
            if n_cc >= 2:
                func_end = ret_end
                break
    return func_start, func_end

if __name__ == "__main__":
    centers = [0x58947F, 0x173EC81, 0x1AC3101, 0x2EC9FFC, 0x2ED052B, 0x2EE4662]
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(PID)
        for c in centers:
            s, e = find_bounds(mem, c)
            print(f"===== FUNC enclosing 0x{c:06X}: approx 0x{s:06X} .. 0x{e:06X} (size 0x{e-s:X}) =====")
            ins, code = disasm(mem, s, e - s)
            for x in ins:
                print(f"0x{x.address-BASE:06X}: {x.mnemonic:<10} {x.op_str}")
            print()
        mem.close()
