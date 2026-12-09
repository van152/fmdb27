#!/usr/bin/env python3
"""T29 exploration: targeted capstone disassembly of game_plugin.dll at
clause_serialize 0xA159B0 and per-kind switch sites 0xA15D83 / 0xA15F29.

Read-only: reads the DLL file from disk only. No process access in this script.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))

from x64_static_probe import PEImage, decode_x64, references_and_calls

DLL = Path(r"<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll")

pe = PEImage(DLL)
print("image_base", hex(pe.image_base), "size_of_image", hex(pe.size_of_image))
for s in pe.sections:
    print(f"section {s['name']:12} va={hex(s['virtual_address'])} vsize={hex(s['virtual_size'])} "
          f"raw={hex(s['raw_size'])} off={hex(s['raw_offset'])} char={hex(s['characteristics'])}")

for rva in (0xA159B0, 0xA15D83, 0xA15F29, 0x4DEEDA1, 0x4DEEE1C):
    sec = pe.section_for_rva(rva)
    off = pe.rva_to_offset(rva)
    print(f"\nRVA {rva:#x}: section={sec['name'] if sec else None} file_off={hex(off) if off is not None else None}")

def disasm_window(center, radius=0x200):
    start = center - radius
    end = center + radius
    data = pe.read_rva(start, end - start)
    rows = decode_x64(data, start, use_capstone=True)
    calls, refs = references_and_calls(rows, pe)
    print(f"\n===== window {start:#x}..{end:#x} (center {center:#x}) =====")
    for ins in rows:
        mark = " <<<" if ins["address"] in (0xA159B0, 0xA15D83, 0xA15F29) else ""
        print(f"{ins['address']:08X}  {ins['size']:2d}  {ins['bytes']:24}  {ins['mnemonic']:10} {ins['op_str']}{mark}")
    print("--- calls/jumps ---")
    for c in calls:
        print(c)
    print("--- rip refs ---")
    for r in refs:
        print(r)

disasm_window(0xA159B0, 0x300)
