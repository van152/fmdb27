#!/usr/bin/env python
"""Re-derive every number in reports/editor_gen/PREFLIGHT_XML.md from the JSON.

The report quotes concrete figures (per-rule candidate counts, violations per
archive, matrix hit counts). Those tables are typed by hand, so they can drift
away from the machine-readable JSON without anything failing -- a report that
says the right thing about the wrong numbers is the same failure mode the
channel already hit twice (a positive case that was never executed, an equality
predicate that two empty lists satisfy).

So: parse the tables out of the markdown and recompute their cells from
`reports/editor_gen/preflight_xml/*.json` plus a fresh `--self-test` run. Any
mismatch is reported as an error and the exit code is 1.

Usage:
    py -V:3.12 -I scripts/check_preflight_doc_numbers.py
    py -V:3.12 -I scripts/check_preflight_doc_numbers.py --verbose

Exit codes: 0 = every checked number matches, 1 = mismatch found,
2 = the report or the JSON could not be read.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "reports" / "editor_gen" / "PREFLIGHT_XML.md"
JSON_DIR = ROOT / "reports" / "editor_gen" / "preflight_xml"

RULES = [
    "PREFLIGHT-DB-CHANGE-SHAPE",
    "PREFLIGHT-DB-CHANGE-OPCODE-SHAPE",
    "PREFLIGHT-DB-CHANGE-LSOP-SHAPE",
    "PREFLIGHT-DUPLICATE-CHANGE",
    "PREFLIGHT-ENUM-OUT-OF-RANGE",
    "PREFLIGHT-SCHEMA-VALUE-RANGE",
    "PREFLIGHT-DANGLING-REFERENCE",
    "PREFLIGHT-DATE-START-AFTER-END",
    "PREFLIGHT-SSDS-ADD-FORBIDDEN",
]

# Report table columns -> JSON key on each `inputs[]` entry of user_xml_runs.json
CANDIDATE_COLUMNS = {
    "世界0.3.6": "世界0.3.6.xml",
    "世界0.3.2": "世界0.3.2.xml",
    "世界0.26.1": "世界0.26.1.xml",
    "中国入欧洲": "中国入欧洲.xml",
}


def load_json(name: str) -> dict:
    path = JSON_DIR / name
    if not path.is_file():
        raise SystemExit(f"missing machine-readable input: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def short(rule: str) -> str:
    return rule.replace("PREFLIGHT-", "")


def find_table(doc: str, *required_header_cells: str) -> list[list[str]]:
    """Return the rows of the first markdown table whose *header row* has all cells.

    Matching on a data row is not enough: several tables quote the same archive
    names, so a header-only search otherwise silently grabs the wrong table and
    the intended cells go unchecked (this happened during development -- the
    §4.3 candidate table was never compared).
    """
    lines = doc.splitlines()
    for index, line in enumerate(lines):
        if not line.startswith("|"):
            continue
        cells = [strip_md(c) for c in line.strip().strip("|").split("|")]
        if not all(any(needle in cell for cell in cells) for needle in required_header_cells):
            continue
        # A header row is followed by a separator row of dashes.
        if index + 1 >= len(lines) or not set(lines[index + 1].strip()) <= set("|-: "):
            continue
        rows: list[list[str]] = []
        for row_line in lines[index:]:
            if not row_line.startswith("|"):
                break
            rows.append([c.strip() for c in row_line.strip().strip("|").split("|")])
        return rows
    return []


def strip_md(cell: str) -> str:
    """Remove bold markers and backticks so a cell can be compared as data."""
    return cell.replace("**", "").replace("`", "").strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verbose", action="store_true", help="print every compared cell")
    args = parser.parse_args()

    if not DOC.is_file():
        print(f"report missing: {DOC}", file=sys.stderr)
        return 2

    doc = DOC.read_text(encoding="utf-8")
    runs = load_json("user_xml_runs.json")
    equivalence = load_json("route_equivalence.json")
    matrix = load_json("rule_matrix.json")
    matrix_032 = load_json("rule_matrix_世界0.3.2.json")

    problems: list[str] = []
    checked = 0

    def compare(label: str, claimed: object, actual: object) -> None:
        nonlocal checked
        checked += 1
        if args.verbose:
            print(f"  {label}: report={claimed!r} data={actual!r}")
        if str(claimed) != str(actual):
            problems.append(f"{label}: report says {claimed!r}, data says {actual!r}")

    # ---- §4.3 per-rule candidate counts on the four real archives ----------
    by_name = {Path(row["source"]).name: row for row in runs["inputs"]}
    table = find_table(doc, "规则", "世界0.3.6", "世界0.3.2", "世界0.26.1", "中国入欧洲")
    if not table:
        problems.append("could not locate the §4.3 candidate-count table")
    else:
        # A markdown table ends at the first non-pipe line, so inserting a blank
        # line (or a paragraph) in the middle silently truncates it -- the rows
        # below the break then go unchecked while this script still prints PASS.
        # That happened once during editing. Require every rule to be present.
        seen_rules = {strip_md(row[0]).replace("**", "") for row in table}
        missing_rules = [short(rule) for rule in RULES if short(rule) not in seen_rules]
        if missing_rules:
            problems.append(
                f"§4.3 table is truncated: rows for {missing_rules} are missing "
                f"(a blank line or paragraph likely broke the table)")
        for cells in table:
            rule_cell = strip_md(cells[0])
            if rule_cell not in [short(r) for r in RULES]:
                continue
            rule = next(r for r in RULES if short(r) == rule_cell)
            for column_index, (column, filename) in enumerate(CANDIDATE_COLUMNS.items(), start=1):
                entry = by_name.get(filename)
                if entry is None:
                    problems.append(f"§4.3: no run JSON for {filename}")
                    continue
                actual = entry["summary"]["rule_candidates_evaluated"].get(rule)
                claimed = strip_md(cells[column_index])
                compare(f"§4.3 {rule_cell} / {column}", claimed, actual)

    # ---- the "real archives at a glance" table (§6) -----------------------
    # Its cells quote violations, record counts, the by-rule distribution and
    # every skip counter, so it is checked cell by cell.
    summary_table = find_table(doc, "档案", "变更行", "违规", "skip 统计")
    if not summary_table:
        problems.append("could not locate the real-archive summary table")
    else:
        for cells in summary_table:
            name = strip_md(cells[0])
            filename = CANDIDATE_COLUMNS.get(name)
            if filename is None:
                continue
            entry = by_name.get(filename)
            if entry is None:
                problems.append(f"summary table: no run JSON for {filename}")
                continue
            summary = entry["summary"]
            compare(f"§6 {name} records", strip_md(cells[1]), entry["decoded_record_count"])
            compare(f"§6 {name} violations", strip_md(cells[2]), summary["violations"])
            claimed_skips = strip_md(cells[4])
            skips = summary["checks_skipped_or_gated"]
            # Rebuild the report's phrasing from the JSON and require equality,
            # so an added/removed counter cannot slip through unnoticed.
            labels = {"enum_ambiguous_or_opaque": "enum 歧义",
                      "reference_checks_need_known_ids": "引用 gated",
                      "date_opaque": "日期不透明"}
            rebuilt = " / ".join(f"{labels.get(k, k)} {v}" for k, v in skips.items())
            compare(f"§6 {name} skips", claimed_skips, rebuilt or "—")
            compare(f"§6 {name} cross-check", strip_md(cells[5]), "等值 ✅")

    # ---- §3.1 equivalence table -----------------------------------------
    pairs = {row["pair"]: row for row in equivalence["pairs"]}
    eq_table = find_table(doc, "档案", "XML 行数", "DBC 行数", "verdict 全等")
    if not eq_table:
        problems.append("could not locate the §3.1 equivalence table")
    else:
        for cells in eq_table:
            name = strip_md(cells[0])
            if name not in pairs:
                continue
            row = pairs[name]
            compare(f"§3.1 {name} xml rows", strip_md(cells[1]), row["xml_records"])
            compare(f"§3.1 {name} dbc rows", strip_md(cells[2]), row["reference_records"])
            compare(f"§3.1 {name} xml viol", strip_md(cells[3]), row["xml_violations"])
            compare(f"§3.1 {name} dbc viol", strip_md(cells[4]), row["reference_violations"])
            compare(f"§3.1 {name} verdicts_equal", strip_md(cells[5]) == "✅",
                    row["verdicts_equal"])
            compare(f"§3.1 {name} evaluated_equal", strip_md(cells[6]) == "✅",
                    row["evaluated_equal"])

    compare("§3.1 pairs passing", f'{equivalence["pairs_passing"]}/{equivalence["pairs_compared"]}',
            "4/4")
    compare("§3.1 non-vacuous count", equivalence["pairs_non_vacuous_passing"], 2)

    # ---- §4.2 injection matrix -------------------------------------------
    matrix_table = find_table(doc, "规则", "中国入欧洲基线")
    if not matrix_table:
        problems.append("could not locate the §4.2 injection matrix table")
    else:
        base = {row["rule_id"]: row for row in matrix["matrix"]}
        base_032 = {row["rule_id"]: row for row in matrix_032["matrix"]}
        for cells in matrix_table:
            rule_cell = strip_md(cells[0])
            rule = next((r for r in RULES if short(r) == rule_cell), None)
            if rule is None:
                continue
            for column, table_rows in ((1, base), (2, base_032)):
                row = table_rows.get(rule)
                if row is None:
                    problems.append(f"§4.2: no matrix entry for {rule_cell} in column {column}")
                    continue
                claimed = strip_md(cells[column]).replace(" ", "")
                compare(f"§4.2 {rule_cell} col{column}", claimed,
                        f'{row["baseline_violations"]}→{row["after_violations"]}')
                # The report also claims the two routes still agree after each
                # injection; that is a per-row assertion, not decoration.
                cross = row.get("dbc_route") or {}
                if not cross.get("verdicts_equal_to_xml_route"):
                    problems.append(
                        f"§4.2 {rule_cell} col{column}: routes do not agree after injection")

    compare("§4.2 matrix total", f'{matrix["rules_passed"]}/{matrix["rules_total"]}', "9/9")

    # ---- self-test case count quoted in the report ------------------------
    proc = subprocess.run(
        [sys.executable, "-I", str(ROOT / "scripts" / "editor_preflight.py"), "--self-test"],
        capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT))
    try:
        selftest = json.loads(proc.stdout)
    except json.JSONDecodeError:
        print("could not parse --self-test output", file=sys.stderr)
        return 2
    compare("self-test total", selftest["total"], 20)
    compare("self-test passed", selftest["passed"], selftest["total"])
    guard_cases = [c for c in selftest["cases"] if str(c["case"]).startswith("guard:")]
    compare("guard negative controls", len(guard_cases), 3)
    clean = next((c for c in selftest["cases"] if c["case"] == "xml:clean_archive.xml"), None)
    if clean is None:
        problems.append("clean fixture case missing from --self-test")
    else:
        compare("clean fixture violations", clean["issue_count"], 0)
        compare("clean fixture unevaluated rules", len(clean.get("unevaluated_rules") or []), 0)
        compare("clean fixture skipped", len(clean.get("skipped") or {}), 0)

    # ---- §4.4 claimed post-fix candidate counts ---------------------------
    fix_table = re.search(r"```\n(DANGLING-REFERENCE.*?)```", doc, re.S)
    if fix_table and clean is not None:
        claimed = dict(re.findall(r"([A-Z0-9-]+)\s+(\d+)", fix_table.group(1)))
        for rule_short, value in claimed.items():
            rule = next((r for r in RULES if short(r) == rule_short), None)
            if rule is None:
                continue
            compare(f"§4.4 clean candidates {rule_short}",
                    value, (clean.get("evaluated") or {}).get(rule))
    elif clean is not None:
        problems.append("could not locate the §4.4 post-fix candidate block")

    print(f"checked {checked} numbers against {JSON_DIR.relative_to(ROOT)} and --self-test")
    if problems:
        print(f"\n{len(problems)} mismatch(es):", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    print("every quoted number matches the machine-readable evidence -> PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
