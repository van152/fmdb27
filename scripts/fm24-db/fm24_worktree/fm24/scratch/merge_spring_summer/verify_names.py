# -*- coding: utf-8 -*-
import io
import json
import re

PATH = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v1.xml"
OUT = r"<work-root>/fm24/scratch/merge_spring_summer/verify_names.txt"

with io.open(PATH, "rb") as f:
    head = f.read(4)
with io.open(PATH, encoding="utf-8-sig", newline="") as f:
    lines = f.read().splitlines(keepends=True)

pat2_start = re.compile(r"^\t{2}<record>\r?$")
pat2_end = re.compile(r"^\t{2}</record>\r?$")


def find_block(start):
    depth = 0
    for j in range(start, len(lines)):
        if pat2_start.match(lines[j]):
            depth += 1
        if pat2_end.match(lines[j]):
            depth -= 1
            if depth == 0:
                return start, j
    raise RuntimeError


want = {
    "8591399220797949970": ("LEC", "1668178285", "1668509293"),
    "8591399229387884564": ("LPL", "1668178285", "1668509293"),
    "8591399237977819158": ("LCK", "1668178285", "1668509293"),
    "8591399246567753752": ("OCT", "1668178285", "1668509293"),
}
found = {}
summer_left = {}
for i, ln in enumerate(lines):
    if pat2_start.match(ln):
        s, e = find_block(i)
        did = None
        prop = None
        nv = None
        for j in range(s, e + 1):
            m = re.search(r'<large id="db_unique_id" value="([^"]+)"/>', lines[j])
            if m:
                did = m.group(1)
            m = re.search(r'<unsigned id="property" value="([^"]+)"/>', lines[j])
            if m:
                prop = m.group(1)
            m = re.search(r'<string id="new_value" value="([^"]*)"', lines[j])
            if m:
                nv = m.group(1)
        if did in want and prop in want[did][1:]:
            found.setdefault(did, {})[prop] = nv
        if did in ("8591399225092917267", "8591399233682851861",
                   "8591399242272786455", "8591399250862721049"):
            summer_left.setdefault(did, []).append((prop, nv))

out = []
out.append("BOM bytes: %r" % head)
for did, (label, pc, ps) in want.items():
    out.append("%s %s cnam=%r csnm=%r" % (label, did, found[did].get(pc), found[did].get(ps)))
out.append("")
out.append("summer name rows still present:")
for did, vals in summer_left.items():
    out.append("  %s %r" % (did, vals))
out.append("")
out.append("stage description strings:")
for i, ln in enumerate(lines):
    if '<string id="description"' in ln and ("LEC" in ln or "LPL" in ln or "LCK" in ln or "OCT" in ln):
        out.append("  %d: %s" % (i + 1, ln.strip()))

with io.open(OUT, "w", encoding="utf-8", newline="") as f:
    f.write("\n".join(out) + "\n")
print("wrote", OUT)
