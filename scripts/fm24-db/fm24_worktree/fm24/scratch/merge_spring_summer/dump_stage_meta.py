import io
import re

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
with io.open(PATH, encoding="utf-8-sig", newline="") as f:
    lines = f.read().splitlines(keepends=True)

pat_start = re.compile(r"^\t{4}<record>\r?$")
pat_end = re.compile(r"^\t{4}</record>\r?$")

def find_block(start):
    depth = 0
    for j in range(start, len(lines)):
        if pat_start.match(lines[j]):
            depth += 1
        if pat_end.match(lines[j]):
            depth -= 1
            if depth == 0:
                return start, j
    raise RuntimeError

stages = []
for i, ln in enumerate(lines):
    if pat_start.match(ln):
        s, e = find_block(i)
        sid = None
        for j in range(s, min(s + 6, e + 1)):
            m = re.search(r'<string id="id" value="([^"]+)"/>', lines[j])
            if m:
                sid = m.group(1)
                break
        if sid:
            stages.append((s, e, sid))

print("stage blocks:", len(stages))
for s, e, sid in stages:
    if sid in ("leag", "summ"):
        desc = next((ln.strip() for ln in lines[s:e+1] if 'id="description"' in ln), None)
        comp = None
        for j in range(s, e + 1):
            if '<record id="competition">' in lines[j]:
                comp = (lines[j+1].strip(), lines[j+2].strip(), lines[j+3].strip())
        print(s + 1, e + 1, sid, desc, comp)
