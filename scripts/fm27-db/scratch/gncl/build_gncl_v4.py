#!/usr/bin/env python3
"""Generate GNCL v4 from the verified v1 XML.

Evidence-driven changes only:
  * v1 (file_type=comp + full group stage) is the ONLY variant that passed
    official editor Prepare Rules + 3-season Test Rules (final_year=2029).
  * v3 (basic-rules international_rule_group.cup_comps) fails Prepare Rules:
    the editor does not mount competitions from that node.
  * Therefore keep v1's files placement and stage tree unchanged, and fix only
    the database fields and the date collision:
      - dbty: remove the duplicate "0"/4 writes, keep one dbty=6
        (international finals, per cmty enum table)
      - season_update_day: 1 jul -> 15 jul (final stays 1 jul, no collision)

Read-only input: scratch/gncl/out/GNCL_v1.xml
Output: scratch/gncl/out/GNCL_v4.xml only.
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from lxml import etree as ET

SRC = Path(r"<fm27-db>/scratch/gncl/out/GNCL_v1.xml")
OUT = Path(r"<fm27-db>/scratch/gncl/out/GNCL_v4.xml")

DBTY_PROP = 1684173945  # prop_u32("dbty")


def main() -> None:
    root = ET.parse(str(SRC)).getroot()

    # 1. season_update_day under files/comp file: 1 jul -> 15 jul
    for node in root.xpath("./list[@id='files']/record/record[@id='season_update_day']"):
        day = node.find("integer[@id='day_of_month']")
        month = node.find("string[@id='month']")
        if day is not None and month is not None and month.get('value') == 'jul':
            day.set('value', '15')

    # 2. db_changes: replace every dbty record with exactly one dbty=6
    changes = root.find("list[@id='db_changes']")
    assert changes is not None
    dbty_nodes = [
        rec for rec in changes.findall('record')
        if (p := rec.find("unsigned[@id='property']")) is not None
        and p.get('value') == str(DBTY_PROP)
    ]
    assert dbty_nodes, 'no dbty record found'
    template = deepcopy(dbty_nodes[-1])
    for node in dbty_nodes:
        changes.remove(node)
    nv = template.find("integer[@id='new_value']")
    if nv is None:
        nv = template.find("string[@id='new_value']")
    assert nv is not None
    nv.tag = 'integer'
    nv.set('value', '6')
    # append at the end so the final value is unambiguous
    changes.append(template)

    ET.indent(root, space="\t")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=False))
    print(f'wrote {OUT} ({OUT.stat().st_size:,} bytes, dbty_records={len(dbty_nodes)} -> 1)')


if __name__ == '__main__':
    main()
