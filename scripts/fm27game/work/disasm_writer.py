#!/usr/bin/env python3
"""Disassemble the function containing a given write site to current_date, show context."""
import sys, json
sys.path.insert(0, "<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit
from capstone import *
from capstone.x86 import X86_REG_RIP

SITES = [0x39db03, 0xaa7beb, 0xab560a, 0xc271ba, 0xc30522, 0x1897a78]
TARGET = 0x58268E0

tk = PluginToolkit()
md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True

for site in SITES:
    fn = tk.find_func(site)
    if not fn:
        print(f"=== site 0x{site:08X}: NO FUNC ===")
        continue
    beg, end = fn
    print(f"\n{'='*70}")
    print(f"WRITE site 0x{site:08X} inside FUNC 0x{beg:08X} .. 0x{end:08X} (size 0x{end-beg:X})")
    print(f"{'='*70}")
    code = tk.read_rva(beg, end - beg)
    for ins in md.disasm(code, tk.image_base + beg):
        irva = ins.address - tk.image_base
        ref = ""
        if any(op.type == CS_OP_MEM and op.mem.base == X86_REG_RIP and (ins.address + ins.size + op.mem.disp) == TARGET for op in ins.operands):
            ref = "  <== REFERS current_date"
        print(f"0x{irva:08X}: {ins.mnemonic:<12} {ins.op_str}{ref}")
tk.close()
