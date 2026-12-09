#!/usr/bin/env python3
"""Analyze RIP-relative refs and calls in 0x1605D50 disassembly."""
import re, struct
from collections import Counter, defaultdict
from pathlib import Path

text = Path("out/full_disasm_1605D50.txt").read_text()

rip_targets = Counter()
rip_lines = defaultdict(list)
calls = Counter()
for line in text.splitlines():
    m = re.search(r"0x([0-9a-fA-F]{8}): .*; \[RIP->0x([0-9a-fA-F]{8})\]", line)
    if m:
        site = int(m.group(1), 16)
        tgt = int(m.group(2), 16)
        rip_targets[tgt] += 1
        rip_lines[tgt].append((site, line))
    cm = re.search(r"0x([0-9a-fA-F]{8}): .*; CALL -> (.*)", line)
    if cm:
        calls[cm.group(2)] += 1

print("=== TOP RIP TARGETS (data tables / constants) ===")
for tgt, cnt in rip_targets.most_common(60):
    print(f"  0x{tgt:08X}  x{cnt}")

print("\n=== CALL TARGETS (unique) top 60 ===")
for tgt, cnt in calls.most_common(60):
    print(f"  {tgt}  x{cnt}")
