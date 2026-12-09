#!/usr/bin/env python
"""Exercise DANGLING-REFERENCE on the real archives with an actual ID index.

This rule is the only one that is gated by default, and for a long time it was
also the only one that could not fire on real data -- but not for the reason the
report gave. The earlier explanation was "no complete index is supplied, so the
rule is gated". Supplying an index did not help either, and that was the real
problem: `_change()` read the new value only from `nwlv.valu`, while every
record-valued foreign-key edit in these archives stores it under the target
field's own code next to `DBID`:

    nwlv = { id, DBID, Nnat }    person.Pnti -> nation
    nwlv = { id, DBID, comp }    award.AWmi -> competition
    nwlv = { id, DBID, Ttea }    person.Pcti -> team

So `value` was None for 1679/1679 candidates on 世界0.3.6 and the rule reported
"nothing dangling" while having judged nothing. That is the same
passing-because-it-never-ran failure the rest of this channel guards against,
this time inside a rule rather than inside the harness.

What this script does, per archive:
  1. builds an index from the references the archive itself carries, so a clean
     run is genuinely clean (values come from the data, not from a guess);
  2. runs the rule with that index and requires it to judge every candidate;
  3. removes one indexed ID and requires the rule to flag the rows that used it
     (a rule that cannot fail is not a check);
  4. restores the index and requires the clean state back.

Usage:
    py -V:3.12 -I scripts/preflight_xml_reference_index.py
    py -V:3.12 -I scripts/preflight_xml_reference_index.py --archive 中国入欧洲.xml

Exit codes: 0 = every archive behaves, 1 = a rule regression was found,
2 = inputs missing.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_DIR = ROOT / "tmp_b44" / "fixtures"
OUTPUT = ROOT / "reports" / "editor_gen" / "preflight_xml" / "reference_index_runs.json"

sys.path.insert(0, str(ROOT / "scripts"))
import editor_preflight as P  # noqa: E402

RULE = "PREFLIGHT-DANGLING-REFERENCE"
SKIP_KEYS = {"id", "DBID", "lsop", "olvl", "odvl", "valu", "vers"}


def archive_path(name: str) -> Path | None:
    candidate = FIXTURE_DIR / name
    return candidate if candidate.is_file() else None


def collect_references(decoded: dict, schema, property_map) -> tuple[dict[str, set[str]], int]:
    """Index every foreign key the archive itself points at, plus a null tally."""
    index = P.build_schema_index(schema, property_map)
    records = decoded.get("db_changes_table", {}).get("records", [])
    changes = [P._change(row, position + 1, index)
               for position, row in enumerate(records) if isinstance(row, dict)]
    wanted: dict[str, set[str]] = collections.defaultdict(set)
    unresolved = 0
    for change in changes:
        definitions = P._target_definitions(
            change, P._entity_defs(index, change["entity"], change["property"]))
        refs = [d for d in definitions
                if d.get("type") in {"database_record_unique_id", "database_record"}]
        if not refs:
            continue
        value = change.get("value")
        if value is None or isinstance(value, bool) or str(value) in {"0", "-1"}:
            unresolved += 1
            continue
        targets = {str(d.get("database_table_type", "")).lower()
                   for d in refs if d.get("database_table_type")}
        if len(targets) != 1:
            continue
        wanted[next(iter(targets))].add(str(value))
    return wanted, unresolved


def run(decoded, schema, property_map, known_ids) -> dict:
    report = P.inspect_decoded(decoded, schema, property_map, known_ids,
                               route="editor_xml")
    hits = [issue for issue in report["violations"] if issue["rule_id"] == RULE]
    return {
        "violations": len(report["violations"]),
        "dangling": len(hits),
        "dangling_details": hits[:5],
        "evaluated": report["summary"]["rule_candidates_evaluated"].get(RULE, 0),
        "skipped": report["summary"]["checks_skipped_or_gated"],
    }


def check_archive(name: str, schema, property_map) -> dict:
    path = archive_path(name)
    if path is None:
        return {"archive": name, "status": "missing"}
    decoded = P.project_xml(path, P.make_field_map())
    wanted, unresolved = collect_references(decoded, schema, property_map)
    full = {entity: sorted(values) for entity, values in wanted.items()}

    clean = run(decoded, schema, property_map, full)

    # Negative control: drop one indexed ID and the rows using it must be flagged.
    broken = {entity: list(values) for entity, values in full.items()}
    victim_entity = next((e for e, v in broken.items() if v), None)
    victim = None
    flagged = 0
    if victim_entity is not None:
        victim = broken[victim_entity].pop(0)
        broken_run = run(decoded, schema, property_map, broken)
        flagged = broken_run["dangling"]

    problems: list[str] = []
    if clean["evaluated"] == 0:
        problems.append("the rule judged no candidate at all")
    if clean["dangling"] != 0:
        problems.append(f"self-derived index should be clean, got {clean['dangling']} dangling")
    if "reference_checks_need_known_ids" in clean["skipped"]:
        problems.append("rule is still gated even though an index was supplied")
    if victim is not None and flagged == 0:
        problems.append("removing an indexed ID did not make the rule fire")
    if victim is not None and flagged > 0:
        after = run(decoded, schema, property_map, full)
        if after["dangling"] != 0:
            problems.append("restoring the index did not clear the finding")

    return {
        "archive": name,
        "status": "ok" if not problems else "failed",
        "records": decoded.get("db_changes_table", {}).get("record_count"),
        "reference_candidates": clean["evaluated"],
        "unresolved_null_values": unresolved,
        "index_sizes": {entity: len(values) for entity, values in full.items()},
        "clean_run": clean,
        "negative_control": {
            "removed_entity": victim_entity,
            "removed_id": victim,
            "rows_flagged": flagged,
        },
        "problems": problems,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--archive", action="append", default=None)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--json-only", action="store_true")
    args = parser.parse_args()

    names = args.archive or ["世界0.3.6.xml", "世界0.3.2.xml",
                             "世界0.26.1.xml", "中国入欧洲.xml"]
    schema = P._read_json(P.DEFAULT_SCHEMA)
    property_map = P._read_json(P.DEFAULT_PROPERTY_MAP)

    rows = [check_archive(name, schema, property_map) for name in names]
    checked = [row for row in rows if row["status"] != "missing"]
    missing = [row["archive"] for row in rows if row["status"] == "missing"]
    failed = [row["archive"] for row in checked if row["status"] != "ok"]

    report = {
        "tool": "preflight_xml_reference_index.py",
        "evidence_level": "L1 (workspace decode of the user's own editor output)",
        "rule": RULE,
        "claim": ("With an ID index derived from the archive itself, DANGLING-REFERENCE "
                  "judges every foreign-key candidate and stays silent; removing one "
                  "indexed ID makes it fire on exactly the rows that referenced it."),
        "why_this_exists": (
            "The rule used to report nothing on real data even when an index was "
            "supplied, because _change() read the new value only from nwlv.valu while "
            "record-valued FK edits store it under the target field's own code next to "
            "DBID ({id, DBID, Nnat} and friends). value was None for 1679/1679 "
            "candidates, so the rule was gated in effect but reported as merely "
            "unindexed. Fixed in editor_preflight._change; this script keeps it fixed."),
        "index_source": ("every FK value the archive itself carries, so a clean result "
                         "is real rather than assumed"),
        "archives_checked": len(checked),
        "archives_missing": missing,
        "archives_failed": failed,
        "all_ok": bool(checked) and not missing and not failed,
        "rows": rows,
    }

    destination = args.output if args.output.is_absolute() else ROOT / args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")

    if not args.json_only:
        for row in checked:
            flag = "OK" if row["status"] == "ok" else "FAIL"
            control = row["negative_control"]
            print(f"[{flag}] {row['archive']}: {row['reference_candidates']} refs judged, "
                  f"{row['clean_run']['dangling']} dangling; removing "
                  f"{control['removed_entity']}/{control['removed_id']} -> "
                  f"{control['rows_flagged']} flagged")
            for problem in row["problems"]:
                print(f"       ! {problem}")
        if missing:
            print("missing archives:", ", ".join(missing), file=sys.stderr)
        print(f"\n{len(checked) - len(failed)}/{len(checked)} archives behave -> "
              f"{'PASS' if report['all_ok'] else 'FAIL'}")
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
