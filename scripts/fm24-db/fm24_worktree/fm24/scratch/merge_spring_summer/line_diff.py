# -*- coding: utf-8 -*-
import difflib
import io

A = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
B = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v1.xml"
OUT = r"<work-root>/fm24/scratch/merge_spring_summer/line_diff_summary.txt"

def read(p):
    with io.open(p, encoding="utf-8-sig", newline="") as f:
        return f.read().splitlines()

a = read(A)
b = read(B)
sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
ops = [op for op in sm.get_opcodes() if op[0] != "equal"]

out = []
out.append("line counts: %d -> %d" % (len(a), len(b)))
out.append("non-equal opcodes: %d" % len(ops))
for tag, i1, i2, j1, j2 in ops:
    out.append("")
    out.append("%s a[%d:%d] b[%d:%d]  (-%d +%d)" % (tag, i1 + 1, i2 + 1, j1 + 1, j2 + 1, i2 - i1, j2 - j1))
    maxshow = 12
    for k in range(min(maxshow, i2 - i1)):
        out.append("  - %d: %s" % (i1 + k + 1, a[i1 + k]))
    if i2 - i1 > maxshow:
        out.append("  - ... (%d more)" % (i2 - i1 - maxshow))
    for k in range(min(maxshow, j2 - j1)):
        out.append("  + %d: %s" % (j1 + k + 1, b[j1 + k]))
    if j2 - j1 > maxshow:
        out.append("  + ... (%d more)" % (j2 - j1 - maxshow))

with io.open(OUT, "w", encoding="utf-8", newline="") as f:
    f.write("\n".join(out) + "\n")
print("wrote", OUT, "opcodes", len(ops))
