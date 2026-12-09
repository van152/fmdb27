#!/usr/bin/env python3
"""Find enclosing function for a given RVA by scanning backward for prologue,
forward for ret followed by padding/next prologue. Print disassembly window."""
import sys, struct
sys.path.insert(0, r"<fm27game>/scripts")
import capstone
from t25_live_broker import FileLock, LOCK_PATH, connect_fm

PID = 2436
BASE = 0x7FF9BBE50000

def read_range(mem, rva, length):
    return mem.read_bytes(BASE + rva, length) or b""

def disasm_window(mem, rva_start, rva_end, out_lines):
    code = read_range(mem, rva_start, rva_end - rva_start)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    for ins in md.disasm(code, BASE + rva_start):
        out_lines.append(f"0x{ins.address-BASE:06X}: {ins.mnemonic:<10} {ins.op_str}")

def find_func_bounds(mem, addr_rva):
    """Scan backward up to 0x2000 for a likely function start (prologue push rbp/r15 etc. or sub rsp)."""
    # crude: look back for common prologue bytes within 0x1000
    start = max(0x1000, addr_rva - 0x1000)
    code = read_range(mem, start, addr_rva - start)
    # scan for prologue: 48 81 EC (sub rsp), 55 (push rbp), 41 57 (push r15), 48 83 EC
    best = start
    i = len(code) - 1
    # find last occurrence of prologue-like byte sequence before addr
    import re
    # We'll just return start of window; caller disassembles window.
    return start, addr_rva + 0x1000

if __name__ == "__main__":
    addrs = [0x2EC9FFC, 0x2EC9FFC, 0x58947F, 0x173EC81, 0x1AC3101, 0x2ED052B, 0x2EE4662]
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(PID)
        for a in addrs:
            s, e = find_func_bounds(mem, a)
            print(f"===== window around RVA 0x{a:06X} -> disasm 0x{s:06X}-0x{e:06X} =====")
            lines = []
            disasm_window(mem, s, e, lines)
            # print only the part near 'a' plus prologue region
            for ln in lines:
                print(ln)
            print()
        mem.close()
