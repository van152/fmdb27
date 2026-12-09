#!/usr/bin/env python3
"""Disassemble one or more address ranges (RVAs) in game_plugin.dll."""
from __future__ import annotations

import sys
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

DLL = r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"


def main():
    pe = pefile.PE(DLL)
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    ranges = []
    for arg in sys.argv[1:]:
        if "-" in arg:
            a, b = arg.split("-", 1)
            ranges.append((int(a, 16), int(b, 16)))
        else:
            a = int(arg, 16)
            ranges.append((a, a + 0x400))
    out = []
    for start, end in ranges:
        size = end - start
        data = pe.get_data(start, size)
        out.append(f"===== RANGE {start:#x}–{end:#x} size={size:#x} =====")
        for insn in md.disasm(data, start):
            out.append(f"{insn.address:#09x}: {insn.mnemonic:8} {insn.op_str}")
        out.append("")
    print("\n".join(out))


if __name__ == "__main__":
    main()
