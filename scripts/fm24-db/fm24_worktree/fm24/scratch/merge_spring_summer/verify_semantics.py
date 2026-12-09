# -*- coding: utf-8 -*-
import io
import json
import xml.etree.ElementTree as ET

PATH = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v1.xml"
OUT = r"<work-root>/fm24/scratch/merge_spring_summer/verify_summary.txt"

root = ET.parse(PATH).getroot()
files = root.find("list[@id='files']")

def v(el, tag, fid):
    x = el.find("%s[@id='%s']" % (tag, fid))
    return x.get("value") if x is not None else None

lines_out = []

# parent comp
parent = None
for rec in files.findall("record"):
    if v(rec, "string", "file_type") == "parent_comp":
        comp = rec.find("record[@id='competition']")
        if comp is not None and v(comp, "integer", "DBID") == "130932":
            parent = rec
            break
lines_out.append("parent comp 130932 found: %s" % (parent is not None))

for stage in parent.find("list[@id='stages']").findall("record"):
    sid = v(stage, "string", "id")
    reqs = stage.find("list[@id='requirements']")
    req_stages = [v(r, "string", "stage") for r in reqs.findall("record")]
    lines_out.append("parent stage %s reqs=%r" % (sid, req_stages))

# region competitions
regions = {"1002872": "LEC", "1002873": "LPL", "2000341001": "LCK", "2000341002": "OCT"}
for rec in files.findall("record"):
    comp = rec.find("record[@id='competition']")
    if comp is None:
        continue
    dbid = v(comp, "integer", "DBID")
    if dbid not in regions:
        continue
    label = regions[dbid]
    stages = rec.find("list[@id='stages']")
    ids = [v(s, "string", "id") for s in stages.findall("record")]
    lines_out.append("")
    lines_out.append("%s DBID %s stages=%r" % (label, dbid, ids))
    for st in stages.findall("record"):
        sid = v(st, "string", "id")
        lines_out.append("  stage %s: rounds=%s desc=%r" % (
            sid, v(st, "integer", "number_rounds"), v(st, "string", "description")))
        sched = st.find("list[@id='schedule']")
        for i, sr in enumerate(sched.findall("record")):
            sd = sr.find("record[@id='start_date']")
            ed = sr.find("record[@id='end_date']")
            md = sr.find("list[@id='match_days']")
            dow = [(v(m, "string", "day_of_week"), v(m, "integer", "time")) for m in md.findall("record")]
            lines_out.append("    sched %d: dates=%s %s-%s->%s-%s time=%s dow=%r" % (
                i, v(sr, "integer", "number_dates"),
                v(sd, "integer", "day_of_month"), v(sd, "string", "month"),
                v(ed, "integer", "day_of_month"), v(ed, "string", "month"),
                v(sd, "integer", "time"), dow))

# raw checks
with io.open(PATH, encoding="utf-8-sig", newline="") as f:
    raw = f.read()
lines_out.append("")
lines_out.append("raw value=summ occurrences: %d" % raw.count('value="summ"'))
lines_out.append("raw summer subcomp ids in file records: %r" % [
    x for x in ("2000341011", "2000341013", "2000341015", "2000341017") if x in raw
])
lines_out.append("BOM: %r" % raw[:1])
lines_out.append("CRLF lines: %d / LF total: %d" % (raw.count("\r\n"), raw.count("\n")))

with io.open(OUT, "w", encoding="utf-8", newline="") as f:
    f.write("\n".join(lines_out) + "\n")
print("wrote", OUT)
