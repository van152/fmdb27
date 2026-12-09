#!/usr/bin/env python3
"""Inspect the structure of the user's FM24 editor XML (read-only).

Prints the top-level file records, where competition-level money rule lists
live, and which records carry a file_type.
"""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

XML = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.7.xml"
)

root = ET.parse(XML).getroot()
parent = {c: p for p in root.iter() for c in p}


def attrs(e: ET.Element) -> str:
    return " ".join(f'{k}="{v}"' for k, v in e.attrib.items())


def chain(e: ET.Element) -> str:
    parts = []
    while e is not None:
        parts.append(f"<{e.tag} {attrs(e)}>")
        e = parent.get(e)
    return " / ".join(reversed(parts))


print(f"root: <{root.tag}>")
files = root.find("./list[@id='files']")
print(f"files list: {files is not None}")
if files is not None:
    for i, rec in enumerate(files):
        ft = rec.find("./string[@id='file_type']")
        nation = rec.find("./integer[@id='nation']")
        cid = rec.find("./large[@id='competition']")
        print(f"  file[{i}] file_type={ft.get('value') if ft is not None else None} "
              f"nation={nation.get('value') if nation is not None else None} "
              f"competition={cid.get('value') if cid is not None else None} "
              f"lists={[c.get('id') for c in rec if c.tag == 'list']}")

targets = {"gate_receipts", "initial_tv_money", "prize_money", "stages", "competitions",
           "fixture_rules", "match_fixture_rules", "squad_fixture_rules", "cup_comps",
           "other_cup_comps", "league_fixtures", "schedule"}
seen: set[str] = set()
for e in root.iter():
    if e.tag == "list" and e.get("id") in targets:
        key = e.get("id")
        summary = chain(e)
        if summary in seen:
            continue
        seen.add(summary)
        print(f"\n== {key} ==\n{summary[:1200]}")
