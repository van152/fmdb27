#!/usr/bin/env python3
"""Set cup competitions' gate receipts to 100% home team in an FM24 editor XML.

Read-only by default (--dry-run). With --apply, writes a timestamped backup
next to the input and inserts <list id="gate_receipts"> into every comp file
whose type is a cup type (main_cup, league_cup, u23_cup, cup, ...).

Only non-league competition files accept this rule (schema dependency:
file_type != nation, is_league_fixtures != true).
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

TAG_RE = re.compile(r"<[^<>]+>")
CUP_TYPES = {"main_cup", "league_cup", "cup", "u23_cup", "international_cup", "friendly_cup"}
BLOCK_LINES = [
    '<list id="gate_receipts">',
    '\t<record>',
    '\t\t<integer id="index" value="0"/>',
    '\t\t<integer id="home_team" value="100"/>',
    '\t\t<integer id="away_team" value="0"/>',
    '\t\t<integer id="winner" value="0"/>',
    '\t\t<integer id="loser" value="0"/>',
    '\t</record>',
    '</list>',
]


def gate_block(indent: str, stage_count: int) -> str:
    """One gate-receipts item per stage index, all 100% to the home team."""
    items = []
    for idx in range(max(1, stage_count)):
        items.extend([
            indent + "\t<record>",
            indent + f'\t\t<integer id="index" value="{idx}"/>',
            indent + '\t\t<integer id="home_team" value="100"/>',
            indent + '\t\t<integer id="away_team" value="0"/>',
            indent + '\t\t<integer id="winner" value="0"/>',
            indent + '\t\t<integer id="loser" value="0"/>',
            indent + "\t</record>",
        ])
    return "\r\n" + indent + '<list id="gate_receipts">\r\n' + "\r\n".join(items) + "\r\n" + indent + "</list>"


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("xml", type=Path)
    ap.add_argument("--apply", action="store_true", help="write backup + modified XML")
    return ap.parse_args()


def read_text(path: Path) -> str:
    with path.open("r", encoding="utf-8", newline="") as f:
        return f.read()


def write_text(path: Path, text: str) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(text)


def file_record_spans(text: str) -> list[tuple[int, int]]:
    """Character offsets of each direct <record> child of <list id='files'>."""
    spans: list[tuple[int, int]] = []
    stack: list[tuple[str, str | None]] = []
    start: int | None = None
    for m in TAG_RE.finditer(text):
        tag = m.group(0)
        name_m = re.match(r"</?([A-Za-z_][\w.-]*)", tag)
        if name_m is None:
            continue
        name = name_m.group(1)
        if tag.startswith("</"):
            if len(stack) == 3 and name == "record" and start is not None:
                spans.append((start, m.end()))
                start = None
            if stack:
                stack.pop()
            continue
        if tag.endswith("/>"):
            continue
        id_m = re.search(r'\sid="([^"]+)"', tag)
        parent = stack[-1] if stack else (None, None)
        if name == "record" and parent == ("list", "files"):
            start = m.start()
        stack.append((name, id_m.group(1) if id_m else None))
    return spans


def stage_close_offset(segment: str) -> int | None:
    """Offset (relative to segment) just after the stages list's </list>."""
    m = re.search(r'<list id="stages"(?:\s[^>]*)?>', segment)
    if m is None:
        return None
    depth = 1
    for token in TAG_RE.finditer(segment, m.end()):
        tag = token.group(0)
        if tag.startswith("</list"):
            depth -= 1
            if depth == 0:
                return token.end()
        elif tag.startswith("<list") and not tag.endswith("/>"):
            depth += 1
    return None


def describe(record: ET.Element) -> tuple[str, str, str]:
    typ = record.find("./string[@id='type']")
    ft = record.find("./string[@id='file_type']")
    comp = record.find("./large[@id='competition']")
    if comp is None:
        comp = record.find("./integer[@id='competition']")
    cref = record.find("./record[@id='competition']")
    if cref is not None:
        c = cref.find("./large[@id='competition']")
        if c is None:
            c = cref.find("./integer[@id='DBID']")
        if c is not None:
            comp = c
    return (ft.get("value") if ft is not None else "?",
            typ.get("value") if typ is not None else "?",
            comp.get("value") if comp is not None else "?")


def main() -> int:
    args = parse_args()
    xml_path = args.xml
    raw = read_text(xml_path)
    root = ET.fromstring(raw)
    files = root.find("./list[@id='files']")
    if files is None:
        print("no files list", file=sys.stderr)
        return 2

    spans = file_record_spans(raw)
    if len(spans) != len(files):
        print(f"span mismatch: {len(spans)} vs {len(files)}", file=sys.stderr)
        return 2

    inserts: list[tuple[int, str, str, str, int]] = []
    for rec, (a, b) in zip(files, spans):
        ft, typ, comp = describe(rec)
        if ft != "comp" or typ not in CUP_TYPES:
            continue
        seg = raw[a:b]
        if '<list id="gate_receipts"' in seg:
            print(f"SKIP  comp={comp} type={typ}: already has gate_receipts")
            continue
        rel = stage_close_offset(seg)
        if rel is None:
            print(f"FAIL  comp={comp} type={typ}: no stages list", file=sys.stderr)
            return 2
        stages = rec.find("./list[@id='stages']")
        stage_count = len(stages) if stages is not None else 1
        pos = a + rel
        line_start = raw.rfind("\n", 0, pos) + 1
        indent = re.match(r"[\t ]*", raw[line_start:pos]).group(0)
        inserts.append((pos, comp, typ, indent, stage_count))
        print(f"PLAN  comp={comp} type={typ}: {stage_count} stage(s) x 100/0/0/0")

    if not inserts:
        print("nothing to change")
        return 0
    if not args.apply:
        print(f"DRY RUN: {len(inserts)} insertion(s); use --apply to write")
        return 0

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = xml_path.with_name(xml_path.name + f".bak_gate100_{stamp}")
    shutil.copy2(xml_path, backup)
    print(f"backup: {backup}")

    for pos, _, _, indent, stage_count in sorted(inserts, reverse=True):
        raw = raw[:pos] + gate_block(indent, stage_count) + raw[pos:]
    ET.fromstring(raw)
    write_text(xml_path, raw)
    print(f"wrote: {xml_path} ({len(raw)} chars)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
