# -*- coding: utf-8 -*-
"""Structural verification for the cleaned merged-season file (v2)."""
from __future__ import annotations

import io
import sys
import xml.etree.ElementTree as ET

PATH = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v2.xml"
OUT = r"<work-root>/fm24/scratch/merge_spring_summer/verify_v2_summary.txt"

REGIONS = {
    "1002872": ("LEC", "2000341010"),
    "1002873": ("LPL", "2000341012"),
    "2000341001": ("LCK", "2000341014"),
    "2000341002": ("OCT", "2000341016"),
}
ORPHANS = {
    "8591399225092917267", "8591399233682851861", "8591399242272786455",
    "8591399250862721049", "8591399225092916305", "8591399233682850899",
    "8591399242272785494", "8591399250862720089",
}


def dval(rec, key):
    for c in rec:
        if c.get("id") == key:
            return c.get("value")
    return None


def child(rec, key):
    for c in rec:
        if c.get("id") == key:
            return c
    return None


def lines_of(rec):
    out = []
    for c in rec:
        if c.tag == "record" and c.get("id") in ("start_date", "end_date"):
            out.append((c.get("id"), dval(c, "day_of_month"), dval(c, "month")))
    return out


root = ET.parse(PATH).getroot()
files = [e for e in root if e.tag == "list" and e.get("id") == "files"][0]

report = []
ok = True

# Regions
for frec in files:
    if dval(frec, "file_type") != "comp":
        continue
    cref = child(frec, "competition")
    if cref is None:
        continue
    dbid = dval(cref, "DBID")
    if dbid not in REGIONS:
        continue
    label, storage = REGIONS[dbid]
    stages = child(frec, "stages")
    stage_ids = [dval(s, "id") for s in stages]
    report.append(f"{label} wrapper {dbid}: stages={stage_ids}")
    if stage_ids != ["leag"]:
        report.append("  FAIL: expected exactly one stage 'leag'")
        ok = False
        continue
    s = stages[0]
    rounds = dval(s, "number_rounds")
    teams = dval(s, "number_teams")
    desc = dval(s, "description")
    sched = child(s, "schedule")
    refs = [c for c in s if c.tag == "record" and c.get("id") == "competition"]
    ref_dbid = dval(refs[0], "DBID") if refs else None
    report.append(f"  rounds={rounds} teams={teams} description={desc!r} storage DBID={ref_dbid}")
    if (rounds, teams, desc, ref_dbid) != ("2", "8", f"{label} 联赛", storage):
        report.append("  FAIL: stage fields mismatch")
        ok = False
    if sched is None or len(sched) != 2:
        report.append(f"  FAIL: schedules={0 if sched is None else len(sched)}")
        ok = False
        continue
    for i, rec in enumerate(sched, 1):
        n = dval(rec, "number_dates")
        window = lines_of(rec)
        report.append(f"  schedule {i}: number_dates={n} window={window}")
        if n != "7":
            report.append("  FAIL: number_dates != 7")
            ok = False
    expect = [[("start_date", "1", "apr"), ("end_date", "31", "may")],
              [("start_date", "1", "jul"), ("end_date", "31", "aug")]]
    actual = [lines_of(rec) for rec in sched]
    if actual != expect:
        report.append(f"  FAIL: windows {actual} != {expect}")
        ok = False

# Parent competition
parent = None
for frec in files:
    if dval(frec, "file_type") != "parent_comp":
        continue
    cref = child(frec, "competition")
    if cref is not None and dval(cref, "DBID") == "130932":
        parent = frec
        break
if parent is None:
    report.append("FAIL: parent comp 130932 not found")
    ok = False
else:
    stages = {dval(s, "id"): s for s in child(parent, "stages")}
    report.append(f"Parent 130932 stages={list(stages)}")
    mids = stages.get("mids")
    knoc = stages.get("knoc")
    if mids is None or knoc is None:
        report.append("FAIL: mids/knoc missing")
        ok = False
    else:
        mreq = child(mids, "requirements")
        mcount = 0 if mreq is None else len(mreq)
        report.append(f"  mids: requirements={mcount} teams={dval(mids, 'number_teams')}")
        if mcount != 0:
            report.append("  FAIL: mids still has requirements")
            ok = False
        msched = child(mids, "schedule")
        if msched:
            report.append(f"  mids schedule: {[lines_of(r) for r in msched]}")
        kreq = child(knoc, "requirements")
        kstages = [dval(r, "stage") for r in (kreq if kreq is not None else [])]
        report.append(f"  knoc: requirements={len(kstages)} stages={kstages}")
        if not kstages or set(kstages) != {"leag"}:
            report.append("  FAIL: knoc requirements not all leag")
            ok = False

txt = io.open(PATH, encoding="utf-8-sig").read()
checks = {
    'stage="summ"': 'value="summ"' in txt,
    "夏季赛 text": "夏季赛" in txt,
    "Summer text": "Summer" in txt,
    "orphan IDs": any(x in txt for x in ORPHANS),
}
for k, v in checks.items():
    report.append(f"residual {k}: {v}")
    if v:
        ok = False

root_db = [e for e in root if e.tag == "list" and e.get("id") == "db_changes"][0]
report.append(f"db_changes records={len(root_db)} (expected 10957)")
if len(root_db) != 10957:
    ok = False

report.append("RESULT: " + ("PASS" if ok else "FAIL"))
io.open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(report) + "\n")
print("\n".join(report))
sys.exit(0 if ok else 1)
