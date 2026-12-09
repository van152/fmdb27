#!/usr/bin/env python3
"""Disassemble the three T27 target regions in game_plugin.dll using capstone."""
from __future__ import annotations

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

DLL = r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"

REGIONS = {
    "rating": (0x1C5CA0, 0x1C60D7),
    "xg": (0x348B00, 0x349815),
    "momentum": (0x34B0E0, 0x34D3F8),
}


def main():
    pe = pefile.PE(DLL)
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True

    parts = []
    for name, (start, end) in REGIONS.items():
        size = end - start
        data = pe.get_data(start, size)
        parts.append(f"===== {name.upper()} region RVA {start:#x}–{end:#x} size={size:#x} =====")
        for insn in md.disasm(data, start):
            parts.append(f"{insn.address:#09x}: {insn.mnemonic:8} {insn.op_str}")
        parts.append("")
    print("\n".join(parts))


if __name__ == "__main__":
    main()
