# -*- coding: utf-8 -*-
import io
import re

PATH = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v1.xml"
OUT = r"<work-root>/fm24/scratch/merge_spring_summer/verify_out.txt"

with io.open(PATH, encoding="utf-8-sig", newline="") as f:
    lines = f.read().splitlines(keepends=True)

pat4_start = re.compile(r"^\t{4}<record>\r?$")
pat4_end = re.compile(r"^\t{4}</record>\r?$")


def find_block(start):
    depth = 0
    for j in range(start, len(lines)):
        if pat4_start.match(lines[j]):
            depth += 1
        if pat4_end.match(lines[j]):
            depth -= 1
            if depth == 0:
                return start, j
    raise RuntimeError


def sid(s, e):
    for j in range(s, min(s + 6, e + 1)):
        m = re.search(r'<string id="id" value="([^"]+)"/>', lines[j])
        if m:
            return m.group(1)
    return None


blocks = []
for i, ln in enumerate(lines):
    if pat4_start.match(ln):
        s, e = find_block(i)
        x = sid(s, e)
        if x:
            blocks.append((s, e, x))

out = []
for s, e, x in blocks:
    if x not in ("leag", "summ", "mids", "knoc"):
        continue
    if x in ("leag", "summ") and not any("description" in lines[j] for j in range(s, e + 1)):
        continue
    out.append("===== stage %s lines %d-%d =====" % (x, s + 1, e + 1))
    if x in ("leag",):
        for j in range(s, e + 1):
            if any(k in lines[j] for k in (
                'id="number_rounds"', 'id="description"', 'id="schedule"',
                'id="number_dates"', 'id="start_date"', 'id="end_date"',
                'id="month"', 'id="day_of_month"', 'id="time"', 'id="match_days"',
                'id="day_of_week"', 'id="index"', 'id="id" value="leag"',
            )):
                out.append("%d: %s" % (j + 1, lines[j].rstrip()))
    elif x == "mids":
        # only requirements
        in_req = False
        for j in range(s, e + 1):
            if '<list id="requirements"' in lines[j]:
                out.append("%d: %s" % (j + 1, lines[j].rstrip()))
                if lines[j].rstrip().endswith("/>"):
                    continue
                in_req = True
                continue
            if in_req:
                out.append("%d: %s" % (j + 1, lines[j].rstrip()))
                if "</list>" in lines[j]:
                    in_req = False
    elif x == "knoc":
        in_req = False
        for j in range(s, e + 1):
            if '<list id="requirements"' in lines[j]:
                in_req = True
                out.append("%d: %s" % (j + 1, lines[j].rstrip()))
                continue
            if in_req:
                out.append("%d: %s" % (j + 1, lines[j].rstrip()))
                if "</list>" in lines[j]:
                    in_req = False
    out.append("")

with io.open(OUT, "w", encoding="utf-8", newline="") as f:
    f.write("\n".join(out) + "\n")
print("wrote", OUT)
