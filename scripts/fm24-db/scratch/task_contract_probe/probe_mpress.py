#!/usr/bin/env python3
"""Check whether the 'MPRESS' byte hits in fm.exe/editor.exe are a real packer
signature or a substring false positive. Read-only."""
import json
import re
from pathlib import Path

INPUT = Path(r"<work-root>/fm24/input")

for name in ("fm.exe", "editor.exe"):
    p = INPUT / name
    raw = p.read_bytes()
    print(f"=== {name} ({len(raw):,} B) ===")
    for m in re.finditer(rb"MPRESS", raw):
        s = max(0, m.start() - 48)
        ctx = raw[s:m.end() + 48]
        printable = "".join(chr(b) if 32 <= b < 127 else "." for b in ctx)
        print(f"  offset 0x{m.start():X}: {printable}")
    print()
