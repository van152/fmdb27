#!/usr/bin/env python3
"""Collect unique data references, strings, floats, and call targets from annotate.txt."""
import re, struct

path = "<fm27game>/tracks/t27_match_ratings_xg_momentum_decomp/annotate.txt"
text = open(path, encoding="utf-8").read()

data_refs = {}  # rva -> list of interpretations
calls = set()
strings = []
floats = []
ptrs = []

for line in text.splitlines():
    # data@ lines
    m = re.search(r'data@(0x[0-9a-fA-F]+)\[[^\]]+\] len=(\d+): ([0-9a-fA-F]+)', line)
    if m:
        rva = int(m.group(1), 16)
        ln = int(m.group(2))
        hx = m.group(3)
        data_refs.setdefault(rva, []).append((ln, hx, line))
        # ascii
        sm = re.search(r'ascii="([^"]+)"', line)
        if sm:
            strings.append((rva, sm.group(1)))
        # f64
        fm = re.search(r'f64=([^\s|]+)', line)
        if fm:
            try:
                fv = float(fm.group(1))
                floats.append((rva, fv))
            except ValueError:
                pass
        # u64 ptr
        pm = re.search(r'u64=(0x[0-9a-fA-F]+)', line)
        if pm:
            u = int(pm.group(1), 16)
            if 0x180000000 <= u < 0x180000000 + 0x1849A000:
                ptrs.append((rva, u, u - 0x180000000))
        # f32
        f32m = re.search(r'f32=([^\s|]+)', line)
        if f32m:
            try:
                fv = float(f32m.group(1))
                if abs(fv) > 1e-6 and abs(fv) < 1e6:
                    floats.append((rva, fv))
            except ValueError:
                pass
    # call targets
    cm = re.search(r'CALL->(0x[0-9a-fA-F]+)', line)
    if cm:
        calls.add(int(cm.group(1), 16))

print("=== UNIQUE DATA REFS (%d) ===" % len(data_refs))
for rva in sorted(data_refs):
    print(f"{rva:#x}")
print("\n=== STRINGS (%d) ===" % len(strings))
for rva, s in strings:
    print(f"{rva:#x}: {s!r}")
print("\n=== CALL TARGETS (%d) ===" % len(calls))
for c in sorted(calls):
    print(f"{c:#x}")
print("\n=== FLOATS (f64/f32 candidate, %d) ===" % len(floats))
for rva, fv in sorted(floats):
    print(f"{rva:#x}: {fv!r}")
print("\n=== IN-IMAGE POINTERS (%d) ===" % len(ptrs))
for rva, u, rv in sorted(ptrs):
    print(f"ref@{rva:#x} ptr={u:#x} -> RVA={rv:#x}")
