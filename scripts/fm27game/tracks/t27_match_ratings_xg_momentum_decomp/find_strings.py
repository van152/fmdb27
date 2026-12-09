#!/usr/bin/env python3
"""Search game_plugin.dll for key ASCII strings and report their RVAs."""
from __future__ import annotations

import pefile

DLL = r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"
pe = pefile.PE(DLL)

# Read .xtext + .text + .rdata-ish regions fully; simplest: iterate sections that are readable code/data
targets = [
    b"Calculated performance rating",
    b"performance rating",
    b"xg_map",
    b"xg_table",
    b"momentum",
    b"?momentum_weightings_data",
    b"MOMENTUM",
    b"maximise_tactical_understanding",
    b"o(m_position)",
    b"o(m_colour)",
    b"[reason",
    b"[string",
]

# Build a flat map of file offset -> rva for all sections with data
sections = []
for s in pe.sections:
    vsize = max(s.Misc_VirtualSize, s.SizeOfRawData)
    if vsize == 0:
        continue
    data = pe.get_data(s.VirtualAddress, vsize)
    sections.append((s.Name.rstrip(b"\x00").decode(), s.VirtualAddress, vsize, data))

import re
for name, va, vsize, data in sections:
    for t in targets:
        for m in re.finditer(re.escape(t), data):
            rva = va + m.start()
            print(f"{t!r} found @ RVA {rva:#x} (section {name}, file off {s.PointerToRawData + m.start() if False else 'n/a'})")
