#!/usr/bin/env python3
"""Identify cup competitions in the user's editor XML (read-only)."""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

XML = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.7.xml"
)
root = ET.parse(XML).getroot()


def one(e: ET.Element, path: str) -> ET.Element | None:
    return e.find(path)


def val(e: ET.Element | None) -> str | None:
    return None if e is None else e.get("value")


print("root children:", [(c.tag, c.get("id")) for c in root])
files = root.find("./list[@id='files']")

for i, rec in enumerate(files):
    print(f"\n=== file[{i}] ===")
    for c in rec:
        if c.tag == "list":
            print(f"  list {c.get('id')}: {len(c)} item(s)")
            continue
        if c.tag == "record":
            print(f"  record {c.get('id')}: {[(x.tag, x.get('id'), x.get('value')) for x in c][:8]}")
            continue
        print(f"  {c.tag} {c.get('id')}={c.get('value')}")

    comp = val(one(rec, "./large[@id='competition']")) or val(one(rec, "./integer[@id='competition']"))
    cref = one(rec, "./record[@id='competition']")
    if cref is not None:
        comp = (val(one(cref, "./large[@id='competition']")) or val(one(cref, "./integer[@id='DBID']")))
    print(f"  -> comp id {comp}")
    stages = one(rec, "./list[@id='stages']")
    if stages is not None:
        for j, st in enumerate(stages):
            name = one(st, "./string[@id='name']")
            stn = one(st, "./string[@id='stage_name']")
            sid = one(st, "./integer[@id='id']") or one(st, "./unsigned[@id='id']")
            print(f"    stage[{j}] id={val(sid)} name={val(name)} stage_name={val(stn)} "
                  f"keys={[x.get('id') or x.tag for x in st][:14]}")

# Root-level rule_group cup lists
print("\n=== root-level cup lists ===")
for path in ("./record[@id='rule_group']/list[@id='cup_comps']",
             "./record[@id='rule_group']/list[@id='other_cup_comps']",
             "./list[@id='cup_comps']",
             "./list[@id='other_cup_comps']"):
    lst = root.find(path)
    if lst is None:
        continue
    print(f"-- {path} ({len(lst)})")
    for item in lst:
        print("   ", [(x.tag, x.get("id"), x.get("value")) for x in item][:8],
              "nested:", [[(y.tag, y.get("id"), y.get("value")) for y in x] for x in item if x.tag == "record"][:2])
