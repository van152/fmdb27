#!/usr/bin/env python3
"""b59_coverage_rollup.py — three-axis coverage rollup, no single completion percentage.

Reads the outputs of b59_field_coverage.py (and optionally b59_xml_typed_diff.py) and emits
FIELD_SEMANTICS_COVERAGE.json with the axes the task book requires kept separate:

  axis 1  catalogue_coverage  how many observed XML ids exist in master.json / codec_tables
  axis 2  mapping_coverage    how many observed ids have a wire code, and whether typed tags decode
  axis 3  behaviour_coverage  how many fields have *semantic* evidence (defaults, enum meaning,
                              official verification, game behaviour) — deliberately near zero and
                              reported as explicit counts, never as a ratio against 3009 or 420

Also reports the excluded/incomparable universes so no one can divide 3009 by 420.

Usage:
  py -V:3.12 -I scripts/b59_coverage_rollup.py --coverage-dir DIR [--diff-dir DIR] --out DIR
  py -V:3.12 -I scripts/b59_coverage_rollup.py --selftest

Exit codes: 0 = rollup written, 1 = selftest failed, 2 = usage/fatal.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def load_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def build(coverage: dict, diff: dict | None, enum_report: dict | None = None,
          prop_report: dict | None = None) -> dict:
    entries = coverage["entries"]
    tier_counts = Counter()
    for e in entries:
        for t in e["tiers"]:
            tier_counts[t] += 1

    a_hit = [e for e in entries if "A_schema" in e["tiers"]]
    b_hit = [e for e in entries if "B_wire" in e["tiers"]]
    both = [e for e in entries if {"A_schema", "B_wire"} <= set(e["tiers"])]
    a_only = [e for e in entries if "A_schema" in e["tiers"] and "B_wire" not in e["tiers"]]
    b_only = [e for e in entries if "B_wire" in e["tiers"] and "A_schema" not in e["tiers"]]
    unknown = [e for e in entries if e["tiers"] == ["D_unknown"]]
    structural = [e for e in entries if "S_structural" in e["tiers"]]

    typed = coverage.get("typed_tag_entries", [])
    rel = Counter(t["relation"] for t in typed)
    local_abbr = [t for t in typed if t["relation"] == "local_abbreviation"]

    behaviour = {
        "fields_with_official_verify_stamp_observed": 0,
        "fields_with_official_default_value_proven": 0,
        "fields_with_enum_code_meaning_proven": 0,
        "fields_with_game_behaviour_evidence_L4": 0,
        "note": ("This package produced XML-layer L2 comparison only. No field gained new default-value or "
                 "in-game behaviour evidence. Enum tokens resolved against schema tables are catalogue "
                 "hits, not runtime meaning. Counts stay zero rather than being estimated. The b56 L4 "
                 "record (3/3 division levels verified in Editor) is an editor verification event, not "
                 "per-field semantics and not game fixture behaviour."),
    }
    if enum_report:
        obs = enum_report.get("observed", {})
        behaviour["enum_tokens_matched_in_schema_tables"] = obs.get("resolved_occurrences", 0)
        behaviour["enum_meaning_source"] = ("schema enum table token match (catalogue existence only); "
                                            "fields_with_enum_code_meaning_proven stays 0 because no "
                                            "runtime meaning was tested")
    if diff:
        # official verification stamps are visible at the list level only; do not attribute to fields
        vf = diff.get("verf_survey_official", {})
        behaviour["official_verify_stamp_lists_observed"] = vf.get("nonempty_lists", 0)
        behaviour["official_verify_stamp_value_seen"] = list(vf.get("values", {}).keys())

    prop_axis = None
    if prop_report:
        t = prop_report.get("totals", {})
        prop_axis = {
            "universe": "db_changes.property across the same XML set (duplicates counted per record)",
            "db_change_records": t.get("db_change_records"),
            "distinct_properties": t.get("distinct_properties"),
            "by_category": t.get("by_category"),
            "unmatched_codes": [u["fourcc"] for u in
                                (prop_report.get("unknown_queue") or {}).get("unmatched_properties", [])],
            "pseudo_operations": [{"fourcc": p["fourcc"], "occurrences": p["occurrences"],
                                   "note": p.get("operation_note")}
                                  for p in prop_report.get("pseudo_operations", [])],
            "typed_records_missing_type_tag": prop_report.get("typed_record_without_type_tag"),
            "encoding_note": prop_report.get("encoding_fact", {}).get("db_changes_property"),
            "caveat": ("schema_exact means the property code equals a schema field code; runtime effect "
                       "and default handling are not proven."),
        }

    enum_axis = None
    if enum_report:
        o = enum_report.get("observed", {})
        enum_axis = {
            "universe": "enum-typed fields observed in the same XML set",
            "enum_typed_fields_in_schema": enum_report.get("schema", {}).get("enum_typed_fields"),
            "enum_tables_in_schema": enum_report.get("schema", {}).get("enum_tables_in_schema"),
            "fields_with_enum_ref_in_schema": enum_report.get("schema", {}).get("fields_with_enum_ref"),
            "enum_fields_observed": o.get("enum_fields_observed"),
            "observations": o.get("observations"),
            "resolved_occurrences": o.get("resolved_occurrences"),
            "unresolved_occurrences": o.get("unresolved_occurrences"),
            "status_by_field": o.get("status_by_field"),
            "caveat": "token/code existence in the schema table only; no runtime meaning proven",
        }

    out = {
        "tool": "b59_coverage_rollup",
        "evidence_level": "L2 index of observations; not a semantics proof",
        "rule": ("The three axes below use different universes. Do NOT compute a single completion rate. "
                 "3009 = schema field codes, 420 = XML<->CLI wire rows, %d = ids actually observed in these "
                 "official XML files." % coverage.get("observed_distinct_ids", 0)),
        "axis1_catalogue_coverage": {
            "universe": "ids observed in the compared official XML exports",
            "observed_distinct_ids": coverage.get("observed_distinct_ids"),
            "observed_occurrences": coverage.get("observed_occurrences"),
            "in_master_field_codes": len(a_hit),
            "in_codec_wire_table": len(b_hit),
            "in_both": len(both),
            "schema_only": [e["id"] for e in a_only],
            "wire_only_count": len(b_only),
            "wire_only_sample": [e["id"] for e in b_only[:20]],
            "not_in_either": [e["id"] for e in unknown],
            "structural_wire_ids": [e["id"] for e in structural],
            "tier_counts": dict(tier_counts),
        },
        "axis2_mapping_coverage": {
            "universe": "typed <unsigned id='id'> tags observed on record nodes",
            "typed_tag_pairs": len(typed),
            "relations": dict(rel),
            "reverse_of_wire_code": rel.get("reverse_wire_code", 0),
            "polymorphic_wrappers": rel.get("polymorphic_wrapper", 0),
            "names_other_field_code": rel.get("names_other_field_code", 0),
            "unresolved_local_abbreviations": [
                {"record_id": t["record_id"], "fourcc": t["type_fourcc_be"],
                 "occurrences": t["occurrences"], "payload_fields": t.get("payload_fields")}
                for t in local_abbr
            ],
            "wire_code_inversion_note": ("codec_tables stores the CLI code as the byte-reverse of the XML "
                                         "FourCC (e.g. 'cash' <-> 'hsac'). A code that is not a byte "
                                         "reverse (e.g. rlgr, wkpm) is an abbreviation, not a conflict."),
        },
        "axis2_enum": enum_axis,
        "axis2_property": prop_axis,
        "axis3_behaviour_coverage": behaviour,
        "excluded_universes": {
            "master_schema_field_codes": coverage.get("catalogue_sizes", {}).get("master_field_codes"),
            "codec_wire_rows": coverage.get("catalogue_sizes", {}).get("codec_id_to_code"),
            "why_not_divisible": ("Schema codes include every UI field of every entity; wire rows are only "
                                  "those with a resolvable XML id in the sampled stems; observed ids are only "
                                  "those this candidate XML exercises."),
        },
        "sources": coverage.get("catalogues", {}),
        "inputs": coverage.get("inputs", {}),
    }
    return out


def selftest(out_dir: Path | None) -> int:
    failures = []
    fake_cov = {
        "observed_distinct_ids": 3, "observed_occurrences": 5,
        "catalogue_sizes": {"master_field_codes": 3009, "codec_id_to_code": 420},
        "catalogues": {}, "inputs": {},
        "entries": [
            {"id": "a", "tiers": ["A_schema", "B_wire"]},
            {"id": "b", "tiers": ["B_wire"]},
            {"id": "c", "tiers": ["D_unknown"]},
        ],
        "typed_tag_entries": [
            {"relation": "reverse_wire_code", "record_id": "a", "type_fourcc_be": "x", "occurrences": 1},
            {"relation": "local_abbreviation", "record_id": "zz", "type_fourcc_be": "zzzz",
             "occurrences": 2, "payload_fields": {}},
        ],
    }
    r = build(fake_cov, None)
    if r["axis1_catalogue_coverage"]["in_both"] != 1:
        failures.append("both-count wrong")
    if r["axis1_catalogue_coverage"]["not_in_either"] != ["c"]:
        failures.append("unknown id list wrong")
    if r["axis2_mapping_coverage"]["unresolved_local_abbreviations"][0]["fourcc"] != "zzzz":
        failures.append("local abbreviation not surfaced")
    if r["axis3_behaviour_coverage"]["fields_with_game_behaviour_evidence_L4"] != 0:
        failures.append("behaviour coverage must stay explicit zero")
    blob = json.dumps(r)
    for forbidden in ('"completion_rate"', '"coverage_percent"', '"percent_complete"'):
        if forbidden in blob:
            failures.append(f"forbidden single-rate key present: {forbidden}")
    if "3009" not in blob or "420" not in blob:
        failures.append("excluded universes must be stated")
    out = {"selftest": "ok" if not failures else "failed", "failures": failures}
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "selftest_rollup.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                                      encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if not failures else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Roll up b59 coverage axes into FIELD_SEMANTICS_COVERAGE.json (no single completion rate).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--coverage-dir", help="dir containing field_coverage.json from b59_field_coverage.py")
    ap.add_argument("--diff-dir", default=None, help="optional dir containing typed_diff_summary.json")
    ap.add_argument("--enum-dir", default=None, help="optional dir containing enum_coverage.json")
    ap.add_argument("--property-dir", default=None, help="optional dir containing property_space.json")
    ap.add_argument("--out", default=None, help="output directory (temp dir for --selftest)")
    ap.add_argument("--selftest", action="store_true", help="run synthetic fixture checks and exit")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest(Path(args.out) if args.out else None)
    if not args.coverage_dir or not args.out:
        ap.error("--coverage-dir and --out are required unless --selftest")

    cov_p = Path(args.coverage_dir) / "field_coverage.json"
    if not cov_p.is_file():
        print(f"fatal: missing {cov_p}", file=sys.stderr)
        return 2
    try:
        coverage = load_json(cov_p)
        diff = None
        if args.diff_dir:
            dp = Path(args.diff_dir) / "typed_diff_summary.json"
            diff = load_json(dp) if dp.is_file() else None
        enum_report = None
        if args.enum_dir:
            ep = Path(args.enum_dir) / "enum_coverage.json"
            enum_report = load_json(ep) if ep.is_file() else None
        prop_report = None
        if args.property_dir:
            pp = Path(args.property_dir) / "property_space.json"
            prop_report = load_json(pp) if pp.is_file() else None
    except json.JSONDecodeError as exc:
        print(f"fatal: bad JSON: {exc}", file=sys.stderr)
        return 2

    report = build(coverage, diff, enum_report, prop_report)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "FIELD_SEMANTICS_COVERAGE.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                                       encoding="utf-8")
    print(json.dumps({
        "axis1": report["axis1_catalogue_coverage"]["tier_counts"],
        "axis2_relations": report["axis2_mapping_coverage"]["relations"],
        "axis2_enum": (report.get("axis2_enum") or {}).get("status_by_field"),
        "axis2_property": (report.get("axis2_property") or {}).get("by_category"),
        "axis3": "explicit zero counts for behaviour evidence unless enum catalogue hits are counted",
        "out": str((out / "FIELD_SEMANTICS_COVERAGE.json").resolve()),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
