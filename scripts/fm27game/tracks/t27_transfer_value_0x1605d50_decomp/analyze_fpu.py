#!/usr/bin/env python3
"""Analyze floating-point ops and memory sources in 0x1605D50 to reverse the formula."""
import re
from collections import Counter, defaultdict
from pathlib import Path

text = Path("out/full_disasm_1605D50.txt").read_text().splitlines()

# Categorize instructions
fmul = []   # mulsd/mulss
fadd = []
fdiv = []
cvts = []   # cvtsi2ss/cvtsi2sd
mem_rip_float = defaultdict(list)  # RIP target -> lines (for xmm memory ops)
mem_off_player = Counter()         # [rsi/rcx + off] offsets
imul_imm = Counter()

for line in text:
    # parse "0xADDR: mnemonic op_str"
    m = re.match(r"0x([0-9a-fA-F]{8}):\s+(\S+)\s+(.*)", line)
    if not m:
        continue
    addr = int(m.group(1), 16)
    op = m.group(2)
    ops = m.group(3)
    note = ""
    if ";" in ops:
        ops, note = ops.split(";", 1)
    ops = ops.strip()
    if op in ("mulsd", "mulss"):
        fmul.append((addr, ops, note.strip()))
    elif op in ("addsd", "addss"):
        fadd.append((addr, ops, note.strip()))
    elif op in ("divsd", "divss"):
        fdiv.append((addr, ops, note.strip()))
    elif op in ("cvtsi2ss", "cvtsi2sd", "cvttsd2si", "cvttss2si"):
        cvts.append((addr, op, ops, note.strip()))
    # xmm memory source with RIP
    if "xmm" in ops and "rip" in ops:
        rm = re.search(r"\[RIP->0x([0-9a-fA-F]{8})\]", line)
        if rm:
            mem_rip_float[int(rm.group(1), 16)].append((addr, op, ops))
    # player object memory reads [rsi/rcx/rbp + off]
    pm = re.search(r"\[(?:rsi|rcx|r12|rdi|rbx) \+ 0x([0-9a-fA-F]+)\]", ops)
    if pm:
        mem_off_player[int(pm.group(1), 16)] += 1
    # imul immediate
    im = re.match(r"imul\s+(?:eax|rax|edx|ecx|r8d|r9d|r10d|r11d|r12d|r13d|r14d|r15d),\s*.*,\s*(0x[0-9a-fA-F]+|\d+)", ops)
    if im:
        imul_imm[im.group(1)] += 1

print("=== FMUL (float multiply) ===")
print("(count)", len(fmul))
for a, o, n in fmul[:80]:
    print(f"  0x{a:08X}: {o}  {n}")

print("\n=== FDIV ===")
for a, o, n in fdiv[:40]:
    print(f"  0x{a:08X}: {o}  {n}")
print("(count)", len(fdiv))

print("\n=== CVTS (int<->float) ===")
for a, o, ops, n in cvts[:60]:
    print(f"  0x{a:08X}: {o} {ops}  {n}")
print("(count)", len(cvts))

print("\n=== RIP-referenced xmm memory (float const tables) top 40 ===")
for tgt, lines in sorted(mem_rip_float.items(), key=lambda kv: -len(kv[1]))[:40]:
    print(f"  0x{tgt:08X}  x{len(lines)}")
    for a, o, ops in lines[:3]:
        print(f"      0x{a:08X}: {o} {ops}")

print("\n=== Player/object memory read offsets [reg+off] top 40 ===")
for off, c in mem_off_player.most_common(40):
    print(f"  +0x{off:03X} ({off:5d})  x{c}")

print("\n=== imul immediate constants ===")
for k, c in imul_imm.most_common(30):
    print(f"  {k}  x{c}")
