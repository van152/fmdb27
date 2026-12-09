"""Static mirror of the FM24 editor database-test schemas.

The resource XML primarily describes editor test controls and report/result
views; it does not contain the executable assertions. This module only promotes
checks whose constraints are explicit in the serialized schema/data model.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from typing import Any, Callable

from editor_data_common import (
    direct_children_by_id,
    editor_records,
    first_direct_value,
    record_identity,
    xml_value,
)
from editor_change_checks import run_db_change_checks

DB_TEST_CATALOG: list[dict[str, str]] = [
    {
        "id": "DBT-HARNESS",
        "source": "advanced/database test/test.xml",
        "root_record": "cmpt",
        "subject": "Test-run controls: selected standard tests, competition/year range, ORDB option and stop-on-warning control. ETtf fixture-scheduling semantics are listed separately.",
        "level": "exe_only",
        "failure_level": "No per-test severity table in the XML; ETer is a run-control switch, not a test severity definition.",
    },
    {
        "id": "DBT-FIXTURE-SCHEDULING",
        "source": "advanced/database test/test.xml",
        "root_record": "cmpt.ETtf",
        "subject": "Fixture-scheduling test mode: 0=None, 1=Basic (examples include three home games in a row / teams playing twice consecutively), 2=Full (small/large gaps).",
        "level": "runtime_only",
        "failure_level": "The labels expose test breadth, not the match scheduling assertions or severity thresholds.",
    },
    {
        "id": "DBT-COMP-RULES",
        "source": "advanced/database test/comp rules.xml",
        "root_record": "ctru",
        "subject": "Stage index/type/name plus group and round snapshots used by competition rule checks.",
        "level": "exe_only",
        "failure_level": "Not encoded; comparison direction and failure policy belong to the editor implementation.",
    },
    {
        "id": "DBT-STAGE-RULES",
        "source": "advanced/database test/stage rules.xml",
        "root_record": "stgr",
        "subject": "Rule rows with CRtx text, CRSt status, expected/correct rule text and debug metadata.",
        "level": "exe_only",
        "failure_level": "CRSt enum says 1=Correct and 0=Wrong; it is a result status, not a severity threshold.",
    },
    {
        "id": "DBT-BROKEN-STAGE-RULES",
        "source": "advanced/database test/broken stage rules.xml",
        "root_record": "bStR",
        "subject": "Generated broken-rule rows keyed by competition/year/main-stage/sub-stage, with the same Correct/Wrong result status.",
        "level": "exe_only",
        "failure_level": "CRSt enum says 1=Correct and 0=Wrong; the rule that produces a row is not in this schema.",
    },
    {
        "id": "DBT-IMPORTED-TEAM-RULES",
        "source": "advanced/database test/imported team rules.xml",
        "root_record": "imTR",
        "subject": "Imported-team rule inputs: date, rule type 1-12, rule index, starting position, team count, ignore flag and selected teams.",
        "level": "exe_only",
        "failure_level": "No pass/fail severity is encoded; selection depends on database state and executable rule semantics.",
    },
    {
        "id": "DBT-COMP-SEASON-SIMULATION",
        "source": "advanced/database test/comp test.xml",
        "root_record": "cpts",
        "subject": "Competition test dashboard/result model: years, stages, fixtures, rankings, teams, promotions/relegations, errors and rule assertions.",
        "level": "runtime_only",
        "failure_level": "EDer is an error-text list and ETtc is an assertion count; no severity mapping is provided.",
    },
    {
        "id": "DBT-CLUB-SIMULATION",
        "source": "advanced/database test/club test.xml",
        "root_record": "cbts",
        "subject": "Club test state/results: season dates, loans, international duty, TV/prize money, kits, competitions and fixtures.",
        "level": "runtime_only",
        "failure_level": "No per-test severity mapping; outputs depend on simulated club/competition state.",
    },
    {
        "id": "DBT-CONTINENT-FIXTURES",
        "source": "advanced/database test/continent test.xml",
        "root_record": "ctts",
        "subject": "Continent/year fixture snapshots, with date, fixture count, stage and home/away team rows.",
        "level": "runtime_only",
        "failure_level": "No pass/fail severity is encoded; fixture generation must run in the editor/game engine.",
    },
    {
        "id": "DBT-NATION-SIMULATION",
        "source": "advanced/database test/nation test.xml",
        "root_record": "ntts",
        "subject": "Nation test state/results: rankings, clubs/divisions, competitions, kits, fixtures and postponements.",
        "level": "runtime_only",
        "failure_level": "No per-test severity mapping; requires database-wide nation/team/fixture processing.",
    },
    {
        "id": "DBT-STADIUM-SIMULATION",
        "source": "advanced/database test/stadium test.xml",
        "root_record": "stts",
        "subject": "Stadium weather forecast and scheduled fixture snapshots.",
        "level": "runtime_only",
        "failure_level": "No pass/fail severity is encoded; weather/fixture results require engine context.",
    },
]

DB_STATIC_CHECKS: list[dict[str, Any]] = [
    {
        "id": "DBS-DBCHANGES-PROPERTY-AUDIT",
        "title": "db_changes property -> schema field audit (add/remove/debug-only/shape)",
        "level": "static_checkable",
        "severity": "ERROR (add into allow_add=false list) / WARNING (debug_only target, "
                    "unknown op shape, remove-flavoured op on allow_remove=false list)",
        "source": "db_changes envelope; property_map.json (reports/editor_gen) + "
                  "reports/editor_schema/master.json allow_add/allow_remove/debug_only flags",
    },
    {
        "id": "DBS-OVERLAY-IDENTITY-UNIQUE",
        "title": "Duplicate explicit top-level DBID",
        "level": "static_checkable",
        "severity": "ERROR",
        "source": "editor-data record envelope + database test record identity fields",
    },
    {
        "id": "DBS-STAGE-INDEX-RANGE",
        "title": "Stage index falls within the declared schema range",
        "level": "static_checkable",
        "severity": "ERROR",
        "source": "advanced/stage.xml#stag.index (0..30); conditional duplicate indices are deliberately not rejected",
    },
    {
        "id": "DBS-EXPLICIT-COUNT-PAIRS",
        "title": "Explicit result count agrees with its sibling result list",
        "level": "static_checkable",
        "severity": "ERROR",
        "source": "comp test / continent test / imported team rules paired count and list fields",
    },
    {
        "id": "DBS-NATION-CLUB-BOUNDS",
        "title": "Nation test club count is within its explicit minimum/maximum",
        "level": "static_checkable",
        "severity": "ERROR",
        "source": "advanced/database test/nation test.xml#ntts.EDdu (info/mntm/mxtm)",
    },
    {
        "id": "DBS-OVERLAY-REFERENCE-AUDIT",
        "title": "Resolve references that point to records also present in this overlay",
        "level": "static_checkable",
        "severity": "INFO",
        "source": "database_record_unique_id/database_table_type declarations",
    },
]

COUNT_PAIRS = [
    {
        "id": "imported_teams",
        "count_field": "tems",
        "list_field": "tems",
        "anchors": {"type", "rule"},
        "item_any": {"index", "team"},
        "source": "advanced/database test/imported team rules.xml#imTR.tems",
    },
    {
        "id": "fixture_count",
        "count_field": "fixs",
        "list_field": "fixs",
        "anchors": {"date"},
        "item_any": {"hmtm", "awtm", "time"},
        "source": "advanced/database test/comp test.xml#cpts.ETfx.fixs; advanced/database test/continent test.xml#ctts.ETfx.fixs",
    },
    {
        "id": "stage_team_count",
        "count_field": "number_teams",
        "list_field": "ETtm",
        "anchors": {"index"},
        "item_any": {"team"},
        "source": "advanced/database test/comp test.xml#cpts.ETsg.number_teams/ETtm",
    },
    {
        "id": "champions_count",
        "count_field": "ETch",
        "list_field": "ETch",
        "anchors": {"year"},
        "item_any": set(),
        "source": "advanced/database test/comp test.xml#cpts.ETar.ETch",
    },
    {
        "id": "promoted_count",
        "count_field": "ETpr",
        "list_field": "ETpr",
        "anchors": {"year"},
        "item_any": set(),
        "source": "advanced/database test/comp test.xml#cpts.ETar.ETpr",
    },
    {
        "id": "relegated_count",
        "count_field": "ETrl",
        "list_field": "ETrl",
        "anchors": {"year"},
        "item_any": set(),
        "source": "advanced/database test/comp test.xml#cpts.ETar.ETrl",
    },
]

FILE_TYPE_TABLE = {
    "comp": "competition",
    "parent_comp": "competition",
    "nation": "nation",
    "club": "club",
    "continent": "continent",
    "stadium": "stadium",
    "team": "team",
    "player": "person",
    "person": "person",
    "city": "city",
    "region": "region",
    "stage_name": "stage_name",
}


def _iter_paths(root: ET.Element):
    def walk(element: ET.Element, path: str):
        yield element, path
        counts: Counter[tuple[str, str | None]] = Counter()
        for child in element:
            key = (child.tag, child.get("id"))
            counts[key] += 1
            segment = child.tag
            if child.get("id") is not None:
                segment += f"[{child.get('id')}]"
            if counts[key] > 1:
                segment += f"#{counts[key]}"
            yield from walk(child, f"{path}/{segment}")
    yield from walk(root, f"/{root.tag}")


def _top_dbid(record: ET.Element) -> str | None:
    for child in record:
        if child.get("id") == "DBID":
            return xml_value(child)
        if child.tag == "record" and child.get("id") in {
            "competition", "nation", "club", "team", "person", "stadium",
            "continent", "city", "region", "stage_name",
        }:
            value = next((xml_value(grandchild) for grandchild in child
                          if grandchild.get("id") == "DBID"), None)
            if value is not None:
                return value
    return None


def _branch(record: ET.Element) -> str:
    return first_direct_value(record, "branch") or "0"


def _derive_stage_bounds(schema: dict[str, Any]) -> tuple[int, int] | None:
    for filename, records in schema.get("rule_groups", {}).items():
        if filename.replace("/", "\\").lower() != "advanced\\stage.xml":
            continue
        for record in records:
            if record.get("id") != "stag":
                continue
            for field in record.get("fields", []):
                if field.get("field") == "index" and field.get("name") == "Index":
                    try:
                        return int(field["min_value"]), int(field["max_value"])
                    except (KeyError, TypeError, ValueError):
                        return None
    return None


def _list_items_match(items: list[ET.Element], item_any: set[str]) -> bool:
    if not item_any:
        return True
    if not items:
        return True
    return all(item.tag == "record" and
               any(child.get("id") in item_any for child in item)
               for item in items)


def _run_count_pairs(root: ET.Element, issue: Callable[..., None]) -> list[dict[str, Any]]:
    results = []
    paths = list(_iter_paths(root))
    for rule in COUNT_PAIRS:
        applicable = 0
        mismatches = 0
        samples = []
        for record, path in paths:
            if record.tag != "record":
                continue
            child_map = direct_children_by_id(record)
            if not rule["anchors"].issubset(child_map):
                continue
            counts = [child for child in child_map.get(rule["count_field"], [])
                      if child.tag in {"integer", "unsigned", "large"}]
            lists = [child for child in child_map.get(rule["list_field"], [])
                     if child.tag == "list"]
            if len(counts) != 1 or len(lists) != 1:
                continue
            items = list(lists[0])
            if not _list_items_match(items, rule["item_any"]):
                continue
            expected_value = xml_value(counts[0])
            try:
                expected = int(expected_value) if expected_value is not None else None
            except ValueError:
                expected = None
            if expected is None:
                continue  # Primitive lexical validation already reports this.
            applicable += 1
            actual = len(items)
            if expected != actual:
                mismatches += 1
                issue(
                    "ERROR", "db_test_count_mismatch", path,
                    f"test-result count {rule['count_field']}={expected} disagrees with "
                    f"{len(items)} item(s) in list {rule['list_field']}",
                    check=rule["id"], source=rule["source"],
                    count_field=rule["count_field"], list_field=rule["list_field"],
                    expected=expected, actual=actual,
                )
                if len(samples) < 5:
                    samples.append({"path": path, "expected": expected, "actual": actual})
        results.append({
            "id": f"DBS-COUNT-{rule['id'].upper()}",
            "level": "static_checkable",
            "status": "PASS" if applicable and not mismatches else
                      ("FAIL" if mismatches else "NOT_APPLICABLE"),
            "checked_records": applicable,
            "failures": mismatches,
            "source": rule["source"],
            "samples": samples,
        })
    return results


def _run_nation_club_bounds(root: ET.Element,
                            issue: Callable[..., None]) -> dict[str, Any]:
    checked = failures = 0
    samples = []
    for list_node, path in _iter_paths(root):
        if list_node.tag != "list" or list_node.get("id") != "EDdu":
            continue
        for index, item in enumerate(list_node):
            if item.tag != "record":
                continue
            item_path = f"{path}/record" + (f"#{index + 1}" if index else "")
            values = {child.get("id"): xml_value(child) for child in item
                      if child.get("id") in {"info", "mntm", "mxtm"}}
            if not all(values.get(field) is not None for field in ("info", "mntm", "mxtm")):
                continue
            try:
                actual, minimum, maximum = (int(values[field])
                                            for field in ("info", "mntm", "mxtm"))
            except ValueError:
                continue  # Scalar format validation reports malformed numbers.
            checked += 1
            if minimum > maximum or not minimum <= actual <= maximum:
                failures += 1
                issue("ERROR", "db_test_club_count_out_of_bounds", item_path,
                      "nation-test club count is outside its explicit min/max bounds",
                      actual=actual, minimum=minimum, maximum=maximum,
                      item=index, source="advanced/database test/nation test.xml#ntts.EDdu")
                if len(samples) < 5:
                    samples.append({"path": item_path, "actual": actual,
                                    "minimum": minimum, "maximum": maximum})
    return {
        "id": "DBS-NATION-CLUB-BOUNDS",
        "level": "static_checkable",
        "status": "FAIL" if failures else ("PASS" if checked else "NOT_APPLICABLE"),
        "checked_rows": checked,
        "failures": failures,
        "samples": samples,
    }


def _overlay_reference_audit(records: list[ET.Element], root: ET.Element,
                             schema_index: dict[str, Any]) -> dict[str, Any]:
    targets: dict[str, set[str]] = defaultdict(set)
    for record in records:
        table = FILE_TYPE_TABLE.get(first_direct_value(record, "file_type") or "")
        if not table:
            continue
        targets[table].update(_identity_values(record, table))

    counts: Counter[str] = Counter()
    resolved: Counter[str] = Counter()
    external: Counter[str] = Counter()
    samples: dict[str, list[dict[str, str]]] = defaultdict(list)
    for element, path in _iter_paths(root):
        if "/list[db_changes]" in path:
            continue  # History payload is not an active reference in the current rules.
        code = element.get("id")
        if not code:
            continue
        all_definitions = schema_index["by_id"].get(code, [])
        definitions = [definition for definition in all_definitions
                       if definition.get("type") == "database_record_unique_id"
                       and definition.get("database_table_type")]
        tables = {str(definition["database_table_type"]) for definition in definitions}
        if len(tables) != 1:
            continue
        if element.tag in {"string", "boolean", "null"}:
            continue
        if element.tag in {"integer", "unsigned", "unsigned_large"} and any(
            definition.get("type") not in {"database_record_unique_id", "unique_id"}
            for definition in all_definitions
        ):
            continue
        table = next(iter(tables))
        ids = _reference_values(element, code)
        if not ids:
            continue
        counts[table] += 1
        if any(value in targets.get(table, set()) for value in ids):
            resolved[table] += 1
        else:
            external[table] += 1
            if len(samples[table]) < 5:
                samples[table].append({"path": path, "values": ids})
    return {
        "id": "DBS-OVERLAY-REFERENCE-AUDIT",
        "level": "static_checkable_partial",
        "status": "PARTIAL" if counts else "NOT_APPLICABLE",
        "meaning": "References resolving to an object modified in this overlay are confirmed. Other values may point to the base game database and are not treated as broken.",
        "by_table": {
            table: {
                "references_seen": counts[table],
                "resolved_to_overlay_record": resolved[table],
                "not_found_in_overlay_external_or_unavailable": external[table],
                "unresolved_samples": samples[table],
            }
            for table in sorted(counts)
        },
    }


def _identity_values(record: ET.Element, table: str) -> set[str]:
    values: set[str] = set()
    for child in record:
        if child.get("id") in {"DBID", "db_unique_id", "duni", "uid", "unique_id", table}:
            value = xml_value(child)
            if value is not None:
                values.add(value)
        if child.tag == "record":
            for grandchild in child:
                if grandchild.get("id") in {"DBID", "id", child.get("id"), "db_unique_id", table}:
                    value = xml_value(grandchild)
                    if value is not None:
                        values.add(value)
    return values


def _reference_values(element: ET.Element, code: str) -> list[str]:
    if element.tag != "record":
        value = xml_value(element)
        return [value] if value is not None else []
    values = []
    for child in element:
        if (child.get("id") in {"DBID", "id", code, "db_unique_id"}
                or child.tag in {"integer", "unsigned", "unsigned_large", "large"}):
            value = xml_value(child)
            if value is not None:
                values.append(value)
    return values


def run_database_test_mirror(root: ET.Element, schema: dict[str, Any],
                              schema_index: dict[str, Any],
                              issue: Callable[..., None],
                              db_changes_audit: dict[str, Any] | None = None) -> dict[str, Any]:
    if db_changes_audit is None:
        db_changes_audit = run_db_change_checks(root, schema_index, issue)
    files_list = next((child for child in root
                       if child.tag == "list" and child.get("id") == "files"), None)
    records = [child for child in files_list if child.tag == "record"] if files_list is not None else []

    duplicate_keys: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    fallback_keys: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    records_without_dbid = 0
    for index, record in enumerate(records):
        file_type = first_direct_value(record, "file_type") or "<no-file-type>"
        path = f"/record/list[files]/record#{index + 1}"
        dbid = _top_dbid(record)
        if dbid is None:
            records_without_dbid += 1
            fallback = record_identity(record)
            if "anonymous#" not in fallback:
                fallback_keys[(file_type, fallback, _branch(record))].append({
                    "path": path,
                    "year": first_direct_value(record, "start_year") or first_direct_value(record, "year") or "",
                    "file": first_direct_value(record, "file") or "",
                })
            continue
        duplicate_keys[(file_type, dbid, _branch(record))].append(path)
    duplicate_failures = 0
    for key, paths in duplicate_keys.items():
        if len(paths) > 1:
            duplicate_failures += 1
            issue("ERROR", "db_duplicate_top_level_dbid", paths[1],
                  "the same explicit DBID/branch appears in multiple top-level records",
                  file_type=key[0], DBID=key[1], branch=key[2], paths=paths)
    fallback_collisions = [
        {"file_type": key[0], "fallback_identity": key[1], "branch": key[2],
         "records": rows}
        for key, rows in fallback_keys.items() if len(rows) > 1
    ]
    identity_check = {
        "id": "DBS-OVERLAY-IDENTITY-UNIQUE",
        "level": "static_checkable",
        "status": "NOT_APPLICABLE" if files_list is None else
                  ("FAIL" if duplicate_failures else
                   ("PASS_WITH_REVIEW" if records_without_dbid else "PASS")),
        "checked_records": len(records),
        "records_with_explicit_dbid": sum(len(paths) for paths in duplicate_keys.values()),
        "records_without_explicit_dbid": records_without_dbid,
        "fallback_identity_collisions_not_failed": fallback_collisions,
        "failures": duplicate_failures,
    }

    bounds = _derive_stage_bounds(schema)
    stage_values = 0
    stage_failures = 0
    stage_collision_lists = 0
    stage_samples = []
    if files_list is not None and bounds:
        minimum, maximum = bounds
        for record in records:
            file_type = first_direct_value(record, "file_type")
            if file_type not in {"comp", "parent_comp", "international"}:
                continue
            for element, path in _iter_paths(record):
                if element.tag != "list" or element.get("id") != "stages":
                    continue
                seen: Counter[int] = Counter()
                for item_index, item in enumerate(element):
                    if item.tag != "record":
                        continue
                    index_node = next((child for child in item if child.get("id") == "index"), None)
                    value = xml_value(index_node) if index_node is not None else None
                    if value is None:
                        continue
                    try:
                        stage_index = int(value)
                    except ValueError:
                        continue
                    stage_values += 1
                    seen[stage_index] += 1
                    if stage_index < minimum or stage_index > maximum:
                        stage_failures += 1
                        item_path = f"{path}/record" + (f"#{item_index + 1}" if item_index else "")
                        issue("ERROR", "db_stage_index_out_of_range", item_path,
                              f"stage index {stage_index} is outside schema range {minimum}..{maximum}",
                              stage_index=stage_index, minimum=minimum, maximum=maximum,
                              source="advanced/stage.xml#stag.index")
                        if len(stage_samples) < 5:
                            stage_samples.append({"path": path, "index": stage_index})
                # Duplicate indices can be mutually exclusive conditional stages;
                # count them for visibility, but do not fail or require continuity.
                if any(count > 1 for count in seen.values()):
                    stage_collision_lists += 1
    stage_check = {
        "id": "DBS-STAGE-INDEX-RANGE",
        "level": "static_checkable",
        "status": "NOT_APPLICABLE" if files_list is None or bounds is None else
                  ("FAIL" if stage_failures else ("PASS" if stage_values else "NOT_APPLICABLE")),
        "checked_stage_indices": stage_values,
        "range": list(bounds) if bounds else None,
        "failures": stage_failures,
        "conditional_index_collision_lists_not_failed": stage_collision_lists,
        "samples": stage_samples,
    }

    count_checks = _run_count_pairs(root, issue)
    count_failures = sum(check["failures"] for check in count_checks)
    nation_bounds_check = _run_nation_club_bounds(root, issue)
    reference_audit = _overlay_reference_audit(records, root, schema_index)

    catalog_levels = Counter(item["level"] for item in DB_TEST_CATALOG)
    not_simulated = [
        {"id": item["id"], "source": item["source"], "level": item["level"],
         "subject": item["subject"], "failure_level": item["failure_level"],
         "status": "NOT_SIMULATED",
         "reason": "Resource XML describes input/report fields; actual test predicates are not serialized here."}
        for item in DB_TEST_CATALOG
    ]
    static_checks = [db_changes_audit, identity_check, stage_check,
                     *count_checks, nation_bounds_check]
    reference_status = reference_audit["status"]
    return {
        "mode": "db",
        "catalogue_source_count": len({item["source"] for item in DB_TEST_CATALOG}),
        "catalogue_entry_count": len(DB_TEST_CATALOG),
        "catalogue_entries": DB_TEST_CATALOG,
        "catalogue_level_counts": dict(catalog_levels),
        "static_check_definition_count": len(DB_STATIC_CHECKS),
        "static_check_definitions": DB_STATIC_CHECKS,
        "static_checks": static_checks,
        "db_changes_audit": db_changes_audit,
        "static_check_summary": {
            "checks_with_applicable_rows": (sum(check["status"] != "NOT_APPLICABLE"
                                                 for check in static_checks)
                                            + int(reference_status == "PARTIAL")),
            "checks_not_applicable": (sum(check["status"] == "NOT_APPLICABLE"
                                          for check in static_checks)
                                      + int(reference_status == "NOT_APPLICABLE")),
            "errors": (db_changes_audit["errors"] + duplicate_failures
                       + stage_failures + count_failures
                       + nation_bounds_check["failures"]),
            "conditional_stage_index_collisions_reported_not_failed": stage_collision_lists,
        },
        "reference_audit": reference_audit,
        "not_simulated": not_simulated,
        "scope_note": (
            "The database-test properties XML exposes controls, result fields, UI dependencies and some status values, "
            "not the executable assertions. EXE/runtime checks listed in the catalogue are not guessed or executed."
        ),
    }
