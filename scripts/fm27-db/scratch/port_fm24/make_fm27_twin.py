#!/usr/bin/env python3
"""Rewrite the FM24 GNCL candidate into an FM27 envelope, so the existing FM27
headless verifier (w4_06/w4_15) can be used as an oracle for the rule structure.

Only envelope fields change; the competition definition is byte-identical.
"""
from __future__ import annotations

import sys
from pathlib import Path

from lxml import etree as ET

SRC = Path(__file__).resolve().parent / 'out' / 'GNCL_FM24_v1.xml'
DST = Path(__file__).resolve().parent / 'out' / 'GNCL_FM27_oracle.xml'

SWAP = {
    'XSvC': '9',
    'EdBr': 'fm27-rel-03-launch',
    'version': '3754',
    'rule_group_version': '1684',
    'svvs': '2700',
    'orvs': '2700',
    'description': 'GNCL FM24 candidate, FM27 envelope, verifier oracle only',
}


def main() -> int:
    if not SRC.is_file():
        print(f'error: {SRC} missing', file=sys.stderr)
        return 2
    tree = ET.parse(str(SRC))
    root = tree.getroot()
    for child in root:
        i = child.get('id')
        if i in SWAP and child.tag != 'list':
            child.set('value', SWAP[i])
    for row in root.findall('./list[@id="db_changes"]/record'):
        v = row.find('integer[@id="version"]')
        if v is not None:
            v.set('value', '3754')
    DST.parent.mkdir(parents=True, exist_ok=True)
    tree.write(str(DST), encoding='utf-8', xml_declaration=False)
    print(f'wrote {DST} ({DST.stat().st_size:,} bytes)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
