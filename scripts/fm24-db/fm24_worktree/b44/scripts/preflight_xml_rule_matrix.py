#!/usr/bin/env python3
"""Rule x archive matrix: inject each rule's XML fixture row into a real user archive.

The point of this script is coverage honesty. A clean run over the user's own
archives proves the XML route works but exercises only a few rules; this script
takes the committed one-violation-per-rule fixtures, grafts each violating row
into a real archive (中国入欧洲, 217 changes), and then checks two things:

1. the target rule actually fires on real data (not just on a toy document), and
2. the XML route and the DBC route (XML -> encode -> decode) still agree.

The mutated archives are scratch files under tmp_b44/roundtrip/matrix/ (ignored
by git); only the machine-readable verdicts are written to
reports/editor_gen/preflight_xml/rule_matrix.json.

Usage:
    python -I scripts/preflight_xml_rule_matrix.py
    python -I scripts/preflight_xml_rule_matrix.py --base 世界0.3.2.xml
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import editor_preflight as P  # noqa: E402

FIXTURE_DIR = ROOT / "reports" / "qa" / "fixtures" / "preflight_xml"
BASE_DIR = ROOT / "tmp_b44" / "fixtures"
SCRATCH_DIR = ROOT / "tmp_b44" / "roundtrip" / "matrix"
DEFAULT_OUTPUT = ROOT / "reports" / "editor_gen" / "preflight_xml" / "rule_matrix.json"

# Rules that cannot be provoked by *adding* a row: they need a whole-archive
# property (a row missing a required key, or two byte-identical rows). Their
# fixtures are handled by replacing the archive body instead of appending.
REPLACES_ARCHIVE = {"db_change_shape.xml"}


def indent(elem: ET.Element, level: int = 2) -> None:
    pad = "\n" + "\t" * level
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = pad + "\t"
        for child in elem:
            indent(child, level + 1)
        if not child.tail or not child.tail.strip():
            child.tail = pad
    if level and (not elem.tail or not elem.tail.strip()):
        elem.tail = pad


def fixture_rows(fixture_path: Path) -> list[ET.Element]:
    """Return the db_changes rows of one committed fixture."""
    root = ET.parse(fixture_path).getroot()
    db = [c for c in root if c.tag == "list" and c.get("id") == "db_changes"]
    if not db:
        raise SystemExit(f"fixture has no db_changes list: {fixture_path.name}")
    return [copy.deepcopy(row) for row in db[0]]


def graft(base_root: ET.Element, rows: list[ET.Element], replace: bool) -> ET.Element:
    """Return a copy of the real archive with the fixture rows grafted in."""
    root = copy.deepcopy(base_root)
    db = [c for c in root if c.tag == "list" and c.get("id") == "db_changes"][0]
    if replace:
        for row in list(db):
            db.remove(row)
    for row in rows:
        db.append(copy.deepcopy(row))
    return root


def verdict(report: dict) -> dict:
    return {
        "violations": report["summary"]["violations"],
        "by_rule": report["summary"]["by_rule"],
        "skipped": report["summary"]["checks_skipped_or_gated"],
        "evaluated": report["summary"]["rule_candidates_evaluated"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="中国入欧洲.xml",
                        help="real user archive copy under tmp_b44/fixtures to graft into")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--quiet", action="store_true", help="suppress the progress table")
    args = parser.parse_args()

    base_path = BASE_DIR / args.base
    if not base_path.is_file():
        print(f"base archive missing: {base_path}", file=sys.stderr)
        print("copy it from the user's editor data folder into tmp_b44/fixtures/ first",
              file=sys.stderr)
        return 2
    if not (FIXTURE_DIR / "EXPECTED_MATRIX.json").is_file():
        print("fixture matrix missing; run scripts/make_preflight_xml_fixtures.py", file=sys.stderr)
        return 2

    schema = P._read_json(P.DEFAULT_SCHEMA)
    property_map = P._read_json(P.DEFAULT_PROPERTY_MAP)
    matrix = P._read_json(FIXTURE_DIR / "EXPECTED_MATRIX.json")
    known_ids = matrix.get("known_ids")
    base_root = ET.parse(base_path).getroot()

    field_map = P.make_field_map()
    baseline_decoded = P.project_xml_root(copy.deepcopy(base_root), base_path.name, field_map)
    baseline_report = P.inspect_decoded(baseline_decoded, schema, property_map, known_ids,
                                        source=f"baseline:{args.base}", route="editor_xml")
    baseline_rules = dict(baseline_report["summary"]["by_rule"])

    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    rows_out = []
    failures = []
    for entry in matrix.get("fixtures", []):
        name = entry["file"]
        target = entry.get("expected_rule")
        if target is None:
            continue  # the clean archive is the shared baseline, not a rule case
        replace = name in REPLACES_ARCHIVE
        rows = fixture_rows(FIXTURE_DIR / name)
        mutated = graft(base_root, rows, replace)
        out_path = SCRATCH_DIR / f"{args.base.replace('.xml', '')}+{name}"
        ET.ElementTree(mutated).write(out_path, encoding="utf-8", xml_declaration=False)

        field_map = P.make_field_map()
        decoded = P.project_xml(out_path, field_map)
        xml_report = P.inspect_decoded(decoded, schema, property_map, known_ids,
                                      source=f"xml:{name}", route="editor_xml")
        cross = P.cross_check_roundtrip(decoded, schema, property_map, known_ids)
        by_rule = dict(xml_report["summary"]["by_rule"])
        fired = by_rule.get(target, 0) > baseline_rules.get(target, 0)
        ok = fired and cross["passes"]
        if not ok:
            failures.append({"fixture": name, "target": target, "fired": fired,
                             "routes_equal": cross["passes"]})
        rows_out.append({
            "rule_id": target,
            "fixture": name,
            "grafted_into": args.base,
            "injection": "replace-all-changes" if replace else "append-row",
            "baseline_violations": baseline_rules.get(target, 0),
            "after_violations": by_rule.get(target, 0),
            "rule_fired": fired,
            "xml_route": verdict(xml_report),
            "dbc_route": {
                "verdicts_equal_to_xml_route": cross["verdicts_equal"],
                "evaluated_equal": cross["evaluated_equal"],
                "record_count_equal": cross["record_count_equal"],
                "skipped_equal": cross["skipped_equal"],
                "by_rule": cross["dbc_route_by_rule"],
            },
            "pass": ok,
        })
        if not args.quiet:
            print(f"[{'PASS' if ok else 'FAIL'}] {target:34} via {name:26} "
                  f"{baseline_rules.get(target, 0)} -> {by_rule.get(target, 0)} viol", flush=True)

    report = {
        "tool": "preflight_xml_rule_matrix.py",
        "evidence_level": "L1 (workspace-only: real user XML + the workspace's own encoder/decoder)",
        "base_archive": str(base_path.relative_to(ROOT)),
        "base_changes": len(baseline_decoded["db_changes_table"]["records"]),
        "baseline_by_rule": baseline_rules,
        "baseline_skipped": baseline_report["summary"]["checks_skipped_or_gated"],
        "baseline_evaluated": baseline_report["summary"]["rule_candidates_evaluated"],
        "rules_total": len(rows_out),
        "rules_passed": sum(1 for row in rows_out if row["pass"]),
        "failures": failures,
        "matrix": rows_out,
    }
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    destination = args.output if args.output.is_absolute() else ROOT / args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")
    if not args.quiet:
        print(f"\n{report['rules_passed']}/{report['rules_total']} rule cases fired on real data "
              f"and stayed route-equal -> {'PASS' if not failures else 'FAIL'}")
        print(f"baseline {report['base_archive']}: {report['baseline_by_rule']} "
              f"({report['base_changes']} changes)")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
