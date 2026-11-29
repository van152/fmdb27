#!/usr/bin/env python3
"""Build a small synthetic Example League XML template without proprietary assets.

This is an educational starting point derived from the generic world-build
workflow: a versioned FM27-style envelope, placeholder club/team/competition
records and a minimal rule-group file list. It does not claim that the result
is accepted by the editor. Replace every placeholder with your own BYOG IDs
before attempting an import.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from lxml import etree as ET

import fm27_config as cfg


def _text(parent, tag, identifier, value):
    return ET.SubElement(parent, tag, id=identifier, value=str(value))


def build_league(name: str = "Example League", clubs: int = 4,
                 rounds: int = 2, base_id: int = 2003000000) -> ET._Element:
    if not 2 <= clubs <= 64:
        raise ValueError("clubs must be between 2 and 64")
    if not 1 <= rounds <= 52:
        raise ValueError("rounds must be between 1 and 52")
    if base_id < 2_000_000_000:
        raise ValueError("base_id must be in a caller-selected synthetic range")
    root = ET.Element("record")
    ET.SubElement(root, "list", id="verf")
    _text(root, "integer", "XSvC", 1)
    _text(root, "string", "EdBr", "example-league-template")
    ET.SubElement(root, "date", id="EdDt", day="1", month="1", year="2026", time="0")
    _text(root, "integer", "version", 3754)
    _text(root, "integer", "rule_group_version", 1684)
    _text(root, "boolean", "beta", "false")
    _text(root, "string", "orvs", "2700")
    _text(root, "string", "svvs", "2700")
    ET.SubElement(root, "list", id="files")
    _text(root, "string", "description", name)
    _text(root, "string", "author", "")
    _text(root, "integer", "EDvb", 1)
    _text(root, "string", "EDfb", "")
    changes = ET.SubElement(root, "list", id="db_changes")
    comp_id = base_id
    for index in range(clubs):
        uid = base_id + index + 1
        for table_type, prop, value in (
            (3, "Pfna", f"Example Club {index + 1}"),
            (3, "Pshn", f"EXM{index + 1}"),
            (24, "Tema", uid),
        ):
            record = ET.SubElement(changes, "record")
            _text(record, "integer", "database_table_type", table_type)
            _text(record, "large", "db_unique_id", uid)
            _text(record, "unsigned", "property",
                  int.from_bytes(prop.encode("ascii"), "big"))
            _text(record, "string", "new_value", value)
            _text(record, "integer", "version", 3754)
            _text(record, "integer", "db_random_id", index + 1)
            _text(record, "integer", "DBCI", index + 1)
    rules = ET.SubElement(root, "record", id="rule_group")
    _text(rules, "integer", "comp", comp_id)
    _text(rules, "integer", "ntms", clubs)
    _text(rules, "integer", "mtol", rounds)
    return root


def write_league(output: Path, **kwargs) -> Path:
    root = build_league(**kwargs)
    output = output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True,
                                   pretty_print=True))
    return output


def selftest() -> None:
    root = build_league()
    records = root.findall('./list[@id="db_changes"]/record')
    assert len(records) == 12
    assert root.find('./record[@id="rule_group"]/integer[@id="ntms"]').get("value") == "4"
    assert root.find('./record[@id="rule_group"]/integer[@id="mtol"]').get("value") == "2"
    assert ET.fromstring(ET.tostring(root)) is not None
    print("PASS synthetic Example League template")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="Example League")
    parser.add_argument("--clubs", type=int, default=4)
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--base-id", type=int, default=2_003_000_000,
                        help="caller-selected synthetic ID base")
    parser.add_argument("--output", type=Path,
                        default=cfg.SCRATCH_DIR / "w4_05_example_league" / "example_league.xml")
    parser.add_argument("--selftest", action="store_true", help="run the offline synthetic check")
    args = parser.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    try:
        path = write_league(args.output, name=args.name, clubs=args.clubs,
                            rounds=args.rounds, base_id=args.base_id)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Cannot build example league: {exc}\n")
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
