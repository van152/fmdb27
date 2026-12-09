#!/usr/bin/env python3
"""Dump full disassembly of 0x1605D50 (transfer value main) to a file for analysis."""
import struct, sys
from pathlib import Path
sys.path.insert(0, "<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit
import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
IMG_BASE = 0x7FF9BBE50000  # will be overridden by toolkit image_base

tk = PluginToolkit(DLL)
base = tk.image_base
fn = tk.find_func(0x1605D50)
print("func:", hex(fn[0]), hex(fn[1]), "size", hex(fn[1]-fn[0]))
code = tk.read_rva(0x1605D50, fn[1]-0x1605D50)
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True
out = open("<fm27game>/tracks/t27_transfer_value_0x1605d50_decomp/out/full_disasm_1605D50.txt", "w")
n = 0
rip_refs = []
calls = []
for ins in md.disasm(code, base + 0x1605D50):
    irva = ins.address - base
    line = f"0x{irva:08X}: {ins.mnemonic:<12} {ins.op_str}"
    note = ""
    if ins.mnemonic == "call":
        calls.append(irva)
        note = f" ; CALL -> {ins.op_str}"
    if "rip" in ins.op_str:
        import re
        m = re.search(r"\[rip\s*([+-])\s*0x([0-9a-fA-F]+)\]", ins.op_str)
        if m:
            sign = 1 if m.group(1) == "+" else -1
            disp = int(m.group(2), 16) * sign
            trva = (ins.address + ins.size + disp) - base
            rip_refs.append((irva, trva, ins.mnemonic, ins.op_str))
            note += f" ; [RIP->0x{trva:08X}]"
    out.write(line + note + "\n")
    n += 1
out.close()
print("total insns:", n)
print("RIP refs:", len(rip_refs))
print("calls:", len(calls))
tk.close()
