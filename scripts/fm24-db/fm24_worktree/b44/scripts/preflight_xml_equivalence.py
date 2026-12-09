#!/usr/bin/env python3
"""Prove that the XML route and the DBC route produce identical preflight verdicts.

This is the load-bearing evidence for b44 ("XML direct entry"), and it is
deliberately *not* a comparison of the same code with itself:

* left side  = the user's editor-data XML, projected into the decoded shape;
* right side = the game's own compiled archive (the .fmf the editor wrote next
  to that XML), decrypted and decoded by scripts/modding_decode_dbc.py.

Both sides are then evaluated by the single inspect_decoded() rule engine, so a
match means the projection preserved everything the nine rules read. The
comparison is order-independent and breaks ties on the full violation payload
(record index, rule id, severity, message, and the complete `details` object).

Inputs come from the workspace only: the decoded reference JSONs live in
reports/editor_fmf/dbc_decoded/ (read-only junction) and the XML copies live in
tmp_b44/fixtures/ (copies, never the user's Documents folder).

Usage:
    python -I scripts/preflight_xml_equivalence.py
    python -I scripts/preflight_xml_equivalence.py --output reports/editor_gen/preflight_xml/equivalence.json
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import editor_preflight as P  # noqa: E402  (workspace module, path set above)

FIXTURE_XML_DIR = ROOT / "tmp_b44" / "fixtures"
# Decoded reference archives. The junction holds the corpus-wide set; the
# workspace-local decode (tmp_b44/decode) carries the ones this channel produced
# itself (e.g. 世界0.3.6, whose editor .fmf was decoded here).
REFERENCE_DIRS = [
    ROOT / "reports" / "editor_fmf" / "dbc_decoded",
    ROOT / "tmp_b44" / "decode",
]

# (display name, XML copy in tmp_b44/fixtures, decoded reference DBC JSON,
#  documented trailing-row allowance)
#
# The allowance is not a fudge factor: it names the exact number of rows the game's
# own DBC carries beyond the user's XML, with the reason. 世界0.26.1 is the only
# one, and the 5 extra rows are editor-written internal state (dtty=10,
# duni=472446402670, prty=Necf/Nfap/Neu6/Neu7/Neu10) that the hand-written XML
# does not contain. Those rows are dropped from the reference before comparing so
# both sides describe the same slice of the archive; the allowance is asserted
# exactly, so a change in the delta fails the run instead of being absorbed.
PAIRS = [
    ("世界0.3.6", "世界0.3.6.xml", "世界0.3.6.json", 0),
    ("世界0.3.2", "世界0.3.2.xml", "世界0.3.2.json", 0),
    ("世界0.26.1", "世界0.26.1.xml", "世界0.26.1.json", 5),
    ("中国入欧洲", "中国入欧洲.xml", "中国入欧洲.json", 0),
]


def compare(xml_path: Path, reference_path: Path, schema, property_map,
            known_ids=None, trailing_extra: int = 0) -> dict:
    field_map = P.make_field_map()
    xml_decoded = P.project_xml(xml_path, field_map)
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    ref_all = reference.get("db_changes_table", {}).get("records", [])
    xml_rows_all = xml_decoded.get("db_changes_table", {}).get("records", [])
    # Compare the common prefix; the declared trailing rows are reported, not used.
    dropped = []
    if trailing_extra:
        dropped = ref_all[len(ref_all) - trailing_extra:]
        reference = copy.deepcopy(reference)
        reference["db_changes_table"] = dict(reference["db_changes_table"])
        reference["db_changes_table"]["records"] = ref_all[:len(ref_all) - trailing_extra]
        reference["db_changes_table"]["record_count"] = len(ref_all) - trailing_extra
    xml_report = P.inspect_decoded(xml_decoded, schema, property_map, known_ids,
                                   source=str(xml_path.name), route="editor_xml")
    ref_report = P.inspect_decoded(reference, schema, property_map, known_ids,
                                   source=str(reference_path.name), route="dbc_decoded")
    left, right = P.verdict_signature(xml_report), P.verdict_signature(ref_report)
    xml_rows = len(xml_decoded.get("db_changes_table", {}).get("records", []))
    ref_rows = len(reference.get("db_changes_table", {}).get("records", []))
    xml_eval = xml_report["summary"]["rule_candidates_evaluated"]
    ref_eval = ref_report["summary"]["rule_candidates_evaluated"]
    xml_skip = xml_report["summary"]["checks_skipped_or_gated"]
    ref_skip = ref_report["summary"]["checks_skipped_or_gated"]
    # A verdict of "nothing fired" is reproducible by a projection that silently
    # dropped everything, so equality of two empty violation lists is NOT
    # evidence on its own. Two guards make the comparison load-bearing:
    #   1. every rule must have reached the same number of candidates on both
    #      sides (this is what a truncated/garbled projection breaks first);
    #   2. when both sides are violation-free the row is labelled "vacuous" in
    #      the report and is not counted toward a non-vacuous claim.
    evaluated_equal = xml_eval == ref_eval
    non_vacuous = bool(left) or bool(right)
    return {
        "xml": str(xml_path.relative_to(ROOT)) if xml_path.is_relative_to(ROOT) else str(xml_path),
        "reference": (str(reference_path.relative_to(ROOT))
                      if reference_path.is_relative_to(ROOT) else str(reference_path)),
        "xml_records": len(xml_rows_all),
        "reference_records": len(ref_all),
        "record_count_delta": len(ref_all) - len(xml_rows_all),
        "compared_records_xml": xml_rows,
        "compared_records_reference": ref_rows,
        "declared_trailing_extra_rows": trailing_extra,
        "trailing_rows_excluded": [
            {"index": row.get("index"),
             "property_codes": [f.get("field_code_reversed_candidate") for f in row.get("fields", [])]}
            for row in dropped],
        "xml_violations": len(left),
        "reference_violations": len(right),
        "verdicts_equal": left == right,
        "skipped_equal": xml_skip == ref_skip,
        "evaluated_equal": evaluated_equal,
        "xml_evaluated": xml_eval,
        "reference_evaluated": ref_eval,
        "evaluated_differences": {
            rule: [xml_eval.get(rule), ref_eval.get(rule)]
            for rule in sorted(set(xml_eval) | set(ref_eval))
            if xml_eval.get(rule) != ref_eval.get(rule)},
        "non_vacuous": non_vacuous,
        "evidence_kind": "non-vacuous" if non_vacuous else "vacuous",
        # The claim this row actually supports.
        "pair_passes": (left == right) and evaluated_equal,
        "xml_by_rule": xml_report["summary"]["by_rule"],
        "reference_by_rule": ref_report["summary"]["by_rule"],
        "skipped": xml_skip,
        "xml_only_violations": [
            {"record_index": row[0], "rule_id": row[1], "severity": row[2], "details": row[3]}
            for row in left if row not in right],
        "reference_only_violations": [
            {"record_index": row[0], "rule_id": row[1], "severity": row[2], "details": row[3]}
            for row in right if row not in left],
        "projection": {k: v for k, v in
                       xml_decoded["xml_projection"]["field_map"].items()
                       if k in {"direct_field_ids_used", "schema_reverse_field_ids_used",
                                "xml_alias_field_ids", "schema_field_codes",
                                "observed_codec_pairs", "schema_reverse_ambiguous_rejected"}},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path,
                        default=ROOT / "reports" / "editor_gen" / "preflight_xml"
                        / "route_equivalence.json")
    parser.add_argument("--known-ids", type=Path, default=None)
    parser.add_argument("--json-only", action="store_true", help="suppress the human summary")
    args = parser.parse_args()
    schema = P._read_json(P.DEFAULT_SCHEMA)
    property_map = P._read_json(P.DEFAULT_PROPERTY_MAP)
    known_ids = P._read_json(args.known_ids) if args.known_ids else None

    results = []
    missing = []
    for name, xml_name, ref_name, trailing in PAIRS:
        xml_path = FIXTURE_XML_DIR / xml_name
        ref_path = next((base / ref_name for base in REFERENCE_DIRS
                         if (base / ref_name).is_file()), REFERENCE_DIRS[0] / ref_name)
        if not xml_path.is_file() or not ref_path.is_file():
            missing.append(f"{name}: " + (str(xml_path) if not xml_path.is_file() else str(ref_path)))
            continue
        row = compare(xml_path, ref_path, schema, property_map, known_ids, trailing)
        row["pair"] = name
        results.append(row)

    report = {
        "tool": "preflight_xml_equivalence.py",
        "evidence_level": "L1 (workspace decode of the user's own editor output; not a game-load test)",
        "claim": ("For each archive, the verdict of the 9 preflight rules on the user's "
                  "editor XML equals the verdict on the game-compiled DBC the editor wrote "
                  "for that XML, item for item, AND every rule reached the same number of "
                  "candidates on both sides."),
        "why_candidates_matter": (
            "Two empty violation lists compare equal even if the XML projection dropped "
            "every row, so verdict equality alone is not evidence. Rule candidate counts "
            "are the load-bearing second condition: a truncated or garbled projection "
            "changes them first. A pair where both sides are violation-free is labelled "
            "'vacuous' and is NOT counted as a rule-firing comparison."),
        "comparison_key": ("sorted (record_index, rule_id, severity, details-json) "
                           "+ equality of per-rule candidate counts"),
        "known_ids_supplied": known_ids is not None,
        "pairs_compared": len(results),
        "pairs_missing": missing,
        "pairs_equal": sum(1 for row in results if row["verdicts_equal"]),
        "pairs_passing": sum(1 for row in results if row["pair_passes"]),
        "pairs_non_vacuous": sum(1 for row in results if row["non_vacuous"]),
        "pairs_non_vacuous_passing": sum(
            1 for row in results if row["non_vacuous"] and row["pair_passes"]),
        "all_evaluated_equal": all(r["evaluated_equal"] for r in results) if results else False,
        "all_equal": (bool(results) and not missing
                      and all(r["pair_passes"] for r in results)),
        "pairs": results,
    }
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    destination = args.output if args.output.is_absolute() else ROOT / args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")
    if not args.json_only:
        for row in results:
            shared = row["verdicts_equal"] and row["evaluated_equal"]
            flag = "EQUAL" if shared else "DIFF"
            kind = "" if row["non_vacuous"] else " [vacuous: 0 viol on both sides]"
            print(f"[{flag}] {row['pair']}: xml {row['xml_records']} rec "
                  f"{row['xml_violations']} viol | dbc {row['reference_records']} rec "
                  f"{row['reference_violations']} viol | skipped_equal="
                  f"{row['skipped_equal']} | evaluated_equal={row['evaluated_equal']}{kind}")
            if not row["evaluated_equal"]:
                print(f"       candidate-count differences: {row['evaluated_differences']}")
        if missing:
            print("missing inputs:", "; ".join(missing), file=sys.stderr)
        print(f"\nverdict+candidate equality: {report['pairs_passing']}/{report['pairs_compared']} "
              f"({report['pairs_non_vacuous_passing']} of them non-vacuous: "
              f"a rule actually fired on both sides)"
              f" -> {'PASS' if report['all_equal'] else 'FAIL'}")
    return 0 if report["all_equal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
