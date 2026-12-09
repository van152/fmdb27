#!/usr/bin/env python3
"""T29: continuous disassembly of game_plugin.dll 0xA159B0..0xA16300 to locate
the kind dispatch (movzx word ptr [reg+6]) and per-kind switch jump tables."""
from capstone import Cs, CS_ARCH_X86, CS_MODE_64, CsError
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
from x64_static_probe import PEImage

DLL = r"<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll"
pe = PEImage(DLL)

START, END = 0xA159B0, 0xA16300
data = pe.read_rva(START, END - START)
md = Cs(CS_ARCH_X86, CS_MODE_64); md.detail = True

insns = []
pos = 0
addr = START
while pos < len(data):
    try:
        # disam one instruction at a time for robustness
        gen = md.disasm(data[pos:], addr)
        ins = next(gen)
        insns.append(("INS", ins))
        pos += ins.size
        addr += ins.size
    except (CsError, StopIteration):
        # emit a raw byte marker and advance 1
        insns.append(("BYTE", addr, data[pos]))
        pos += 1
        addr += 1

for item in insns:
    if item[0] == "BYTE":
        print(f"{item[1]:08X}  --  {item[2]:02x}  (raw)")
        continue
    ins = item[1]
    s = f"{ins.address:08X}  {ins.size:2d}  {ins.bytes.hex():24}  {ins.mnemonic:10} {ins.op_str}"
    mark = ""
    op = ins.op_str.lower()
    if ("movzx" in ins.mnemonic or "movsx" in ins.mnemonic) and "word ptr" in op:
        mark = "  <-- 16-bit read (kind?)"
    if ins.mnemonic == "jmp" and "qword ptr" in op:
        mark = "  <-- indirect jmp (switch dispatch)"
    if ins.mnemonic == "jmp" and op.startswith("qword ptr ["):
        mark = "  <-- indirect jmp"
    print(s + mark)
