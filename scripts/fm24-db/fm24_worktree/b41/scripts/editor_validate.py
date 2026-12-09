#!/usr/bin/env python3
"""Validate FM24 editor-data XML against the extracted editor schema.

Only the XML and schema are read. JSON reports are written inside this workspace.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from editor_db_tests import run_database_test_mirror  # noqa: E402
from editor_change_checks import run_db_change_checks  # noqa: E402
from editor_dep_checks import run_v4_checks  # noqa: E402
from editor_data_common import (  # noqa: E402
    DEFAULT_EDITOR_DATA,
    DEFAULT_SCHEMA,
    GEN_ROOT,
    META_FIELD_IDS,
    direct_children_by_id,
    ensure_workspace_path,
    load_schema,
    schema_enum_values,
    schema_index,
    xml_value,
)

SCALAR_TAGS = {
    "integer", "unsigned", "large", "unsigned_large", "string", "boolean",
    "real", "float", "date", "time", "translation", "flags", "null",
}
TYPE_TAGS: dict[str, set[str]] = {
    "integer": {"integer", "unsigned", "unsigned_large"},
    "boolean": {"boolean"},
    "string": {"string", "translation"},
    "large": {"large", "unsigned_large"},
    "unsigned": {"unsigned", "unsigned_large"},
    "real": {"real", "float", "integer"},
    "enum": {"string", "integer", "unsigned", "large", "boolean"},
    "multiple_enum": {"string"},
    "cash": {"integer", "unsigned", "large", "record"},
    "database_record_unique_id": {"integer", "unsigned", "large", "record", "string"},
    "database_record_list": {"list"},
    "unique_id": {"integer", "unsigned", "large", "string"},
    "id": {"integer", "unsigned", "large", "string"},
    "record": {"record"},
    "list": {"list"},
    "date": {"date", "string", "record", "integer"},
    "time": {"time", "string", "integer"},
    "date_fields": {"date", "record", "list"},
    "day_of_week": {"string", "integer"},
    "month": {"string", "integer"},
    "short_distance": {"integer", "unsigned", "real", "float"},
    "player_attribute": {"integer", "real", "float"},
}
MAX_ISSUES = 12000


class Validator:
    def __init__(self, schema: dict[str, Any], source: Path, tests: str = "none",
                 enable_v4: bool = True):
        self.schema = schema
        self.index = schema_index(schema)
        self.source = source
        self.issues: list[dict[str, Any]] = []
        self.issue_counts: Counter[str] = Counter()
        self.unknown_fields: dict[str, dict[str, Any]] = {}
        self.enum_tables_missing: dict[str, int] = Counter()
        self.field_count = 0
        self.known_field_count = 0
        self.record_count = 0
        self.list_count = 0
        self.file_types: Counter[str] = Counter()
        self.truncated = 0
        self.check_schema = True
        self.tests = tests
        self.enable_v4 = enable_v4
        self.database_test_mirror: dict[str, Any] | None = None
        self.db_changes_audit: dict[str, Any] | None = None
        self.v4_checks: dict[str, Any] | None = None

    def issue(self, severity: str, code: str, path: str, message: str,
              **details: Any) -> None:
        self.issue_counts[severity] += 1
        if len(self.issues) >= MAX_ISSUES:
            self.truncated += 1
            return
        row: dict[str, Any] = {
            "severity": severity,
            "code": code,
            "path": path,
            "message": message,
        }
        if details:
            row["details"] = details
        self.issues.append(row)

    @staticmethod
    def _segment(element: ET.Element, occurrence: int) -> str:
        result = element.tag
        if element.get("id") is not None:
            result += f"[{element.get('id')}]"
        if occurrence > 1:
            result += f"#{occurrence}"
        return result

    def _child_paths(self, parent: ET.Element, path: str):
        counts: Counter[tuple[str, str | None]] = Counter()
        for child in parent:
            key = (child.tag, child.get("id"))
            counts[key] += 1
            segment = self._segment(child, counts[key])
            yield child, f"{path}/{segment}"

    def _definitions(self, code: str | None,
                     item_contexts: list[list[dict[str, Any]]] | None) -> list[dict[str, Any]]:
        if not code:
            return []
        if item_contexts is not None:
            local = [field for fields in item_contexts for field in fields
                     if field.get("field") == code]
            if local:
                return local
        return self.index["by_id"].get(code, [])

    def _expected_tags(self, definitions: list[dict[str, Any]]) -> set[str]:
        tags: set[str] = set()
        for definition in definitions:
            tags.update(TYPE_TAGS.get(str(definition.get("type")), set()))
        return tags

    def _check_scalar_value(self, element: ET.Element, path: str) -> None:
        tag = element.tag
        value = xml_value(element)
        if tag == "null":
            return
        if value is None:
            if tag in {"date", "time"}:
                return  # Empty date/time markers are used for unset optional dates.
            self.issue("ERROR", "missing_scalar_value", path,
                       f"<{tag}> has no value attribute or text")
            return
        try:
            if tag in {"integer", "unsigned", "large", "unsigned_large"}:
                number = int(value, 10)
                if tag in {"unsigned", "unsigned_large"} and number < 0:
                    raise ValueError("unsigned value is negative")
            elif tag == "boolean":
                if value.strip().lower() not in {"true", "false"}:
                    raise ValueError("boolean must be true or false")
            elif tag in {"real", "float"}:
                number = float(value)
                if not math.isfinite(number):
                    raise ValueError("real value must be finite")
        except (ValueError, OverflowError) as exc:
            self.issue("ERROR", "invalid_scalar_value", path,
                       f"invalid {tag} value {value!r}: {exc}", value=value, tag=tag)

    def _enum_values(self, code: str, definitions: list[dict[str, Any]]) -> tuple[set[str], bool]:
        if code == "file_type":
            table = self.index["enums"].get("file_type")
            values: set[str] = set()
            if table:
                for item in table.get("values", []):
                    for key in ("enum", "enum_id"):
                        if item.get(key) is not None:
                            values.add(str(item[key]))
            return values, bool(table)
        return schema_enum_values(code, definitions, self.index)

    def _check_enum(self, element: ET.Element, path: str,
                    definitions: list[dict[str, Any]], precise_context: bool) -> None:
        code = element.get("id")
        if not code:
            return
        if element.tag in {"integer", "large", "unsigned", "unsigned_large"} and any(
            definition.get("type") == "database_record_unique_id"
            for definition in definitions
        ):
            return
        enum_defs = [definition for definition in definitions
                     if definition.get("type") in {"enum", "multiple_enum"}]
        # The envelope discriminator has a global enum table but no ordinary
        # field definition in master.json.
        if code == "file_type":
            enum_defs = enum_defs or [{"field": code, "type": "enum"}]
        if not enum_defs:
            return
        global_definitions = self.index["by_id"].get(code, definitions)
        if code != "file_type":
            global_sources = {definition.get("_source") for definition in global_definitions
                              if definition.get("type") in {"enum", "multiple_enum"}}
            global_types = {definition.get("type") for definition in global_definitions}
            if len(global_sources) > 1 or global_types - {"enum", "multiple_enum"}:
                self.enum_tables_missing[code] += 1
                return
        if code != "file_type" and not precise_context and len(enum_defs) > 1:
            bindings = set()
            for definition in enum_defs:
                ref = definition.get("enum_ref")
                if ref:
                    bindings.add("ref:" + str(ref))
                else:
                    bindings.add("source:" + str(definition.get("_source", "")))
            if len(bindings) > 1:
                self.enum_tables_missing[code] += 1
                return
        allowed, table_found = self._enum_values(code, enum_defs)
        value = xml_value(element)
        if value is None or element.tag == "null":
            return
        if not table_found:
            self.enum_tables_missing[code] += 1
            return
        is_multiple = any(definition.get("type") == "multiple_enum"
                          for definition in enum_defs)
        tokens = [token.strip() for token in value.split(",")] if is_multiple else [value.strip()]
        for token in tokens:
            if token and token not in allowed:
                self.issue("ERROR", "enum_value_unknown", path,
                           f"{token!r} is not present in the schema enum for {code}",
                           field=code, value=token, allowed_count=len(allowed))

    @staticmethod
    def _condition_result(condition: dict[str, Any], parent: ET.Element) -> bool | None:
        target = str(condition.get("field", ""))
        matches = [child for child in parent if child.get("id") == target]
        if "exists" in condition:
            expected = str(condition["exists"]).lower() == "true"
            return bool(matches) == expected
        values = [xml_value(child) for child in matches]
        if not matches:
            return None
        if "equals" in condition:
            expected = str(condition["equals"])
            return any(value is not None and value == expected for value in values)
        if "not_equals" in condition:
            expected = str(condition["not_equals"])
            return all(value is None or value != expected for value in values)
        return None

    def _check_dependencies(self, element: ET.Element, path: str,
                            parent: ET.Element | None,
                            definitions: list[dict[str, Any]],
                            precise_context: bool) -> None:
        if parent is None or (len(definitions) > 1 and not precise_context):
            return
        has_value = element.tag in {"record", "list"} and bool(list(element))
        has_value = has_value or (element.tag not in {"record", "list", "null"}
                                  and xml_value(element) not in {None, ""})
        if not has_value:
            return
        for key, label in (("dependencies", "dependency"),
                           ("hidden_dependencies", "hidden_dependency")):
            candidates = [definition.get(key) for definition in definitions
                          if isinstance(definition.get(key), list) and definition.get(key)]
            signatures = {json.dumps(candidate, sort_keys=True, ensure_ascii=False)
                          for candidate in candidates}
            if len(signatures) > 1:
                continue
            if not candidates:
                continue
            outcomes: list[bool | None] = []
            for conditions in candidates:
                results = [self._condition_result(condition, parent)
                           for condition in conditions]
                if any(result is False for result in results):
                    outcomes.append(False)
                elif all(result is True for result in results):
                    outcomes.append(True)
                else:
                    outcomes.append(None)
            if any(result is True for result in outcomes):
                continue
            if outcomes and all(result is False for result in outcomes):
                self.issue("WARNING", f"{label}_not_satisfied", path,
                           f"serialized field is present although schema {label}s are not satisfied",
                           conditions=candidates)

    def _record_file_type(self, element: ET.Element) -> None:
        if element.tag == "record":
            value = next((xml_value(child) for child in element
                          if child.get("id") == "file_type"), None)
            if value:
                self.file_types[value] += 1

    def _visit(self, element: ET.Element, path: str,
               parent: ET.Element | None = None,
               item_contexts: list[list[dict[str, Any]]] | None = None,
               in_db_reference: bool = False) -> None:
        tag = element.tag
        code = element.get("id")
        if tag == "record":
            self.record_count += 1
        elif tag == "list":
            self.list_count += 1
        elif tag not in {"record", "list"}:
            self.field_count += 1

        if code:
            self.known_field_count += 1 if code in self.index["known_ids"] else 0
            if code not in self.index["known_ids"] and code not in META_FIELD_IDS:
                entry = self.unknown_fields.setdefault(code, {"count": 0, "sample_paths": []})
                entry["count"] += 1
                if len(entry["sample_paths"]) < 5:
                    entry["sample_paths"].append(path)

        in_change_payload = "/list[db_changes]" in path
        definitions = (self._definitions(code, item_contexts)
                       if self.check_schema and not in_change_payload else [])
        if code and item_contexts is not None and not in_change_payload:
            in_item_defs = [field for fields in item_contexts for field in fields
                            if field.get("field") == code]
            if not in_item_defs and code not in META_FIELD_IDS:
                severity = "ERROR" if code in self.index["known_ids"] else "WARNING"
                self.issue(severity, "list_item_field_not_defined", path,
                           f"field {code!r} is not declared by the enclosing list_item_fields",
                           field=code)

        # Rule/reference records (record id="competition", etc.) serialize a
        # database identity tuple, not an ordinary nested schema record.
        is_db_reference = (tag == "record" and any(
            definition.get("type") == "database_record_unique_id"
            for definition in definitions
        ))
        has_children = len(element) > 0
        is_compound_date = tag in {"date", "time"} and has_children
        if tag not in {"record", "list"} and not is_compound_date:
            self._check_scalar_value(element, path)
            if code and definitions:
                expected = self._expected_tags(definitions)
                if expected and tag != "null" and tag not in expected:
                    schema_types = {str(definition.get("type")) for definition in definitions}
                    severity = "ERROR" if (tag in SCALAR_TAGS and len(schema_types) == 1
                                             and schema_types <= {"integer", "boolean", "string", "large", "unsigned"}) else "WARNING"
                    self.issue(severity, "field_type_mismatch", path,
                               f"<{tag}> does not match schema type(s) {sorted(schema_types)}",
                               field=code, actual_tag=tag,
                               schema_types=sorted(schema_types))
            if code and not in_db_reference:
                self._check_enum(element, path, definitions,
                                 precise_context=item_contexts is not None)
            self._check_dependencies(element, path, parent, definitions,
                                     precise_context=item_contexts is not None)
            return

        if code and definitions and tag in {"record", "list", "date", "time"}:
            expected = self._expected_tags(definitions)
            if expected and tag not in expected:
                schema_types = {str(definition.get("type")) for definition in definitions}
                self.issue("WARNING", "field_type_mismatch", path,
                           f"<{tag}> does not match schema type(s) {sorted(schema_types)}",
                           field=code, actual_tag=tag,
                           schema_types=sorted(schema_types))
            self._check_dependencies(element, path, parent, definitions,
                                     precise_context=item_contexts is not None)

        if tag == "record":
            self._record_file_type(element)

        next_contexts: list[list[dict[str, Any]]] | None = None
        if tag == "list" and not in_db_reference:
            list_defs = [definition for definition in definitions
                         if definition.get("type") == "list"
                         and isinstance(definition.get("list_item_fields"), list)
                         and definition.get("list_item_fields")]
            children = list(element)
            if list_defs and children and all(child.tag == "record" for child in children):
                all_item_codes = {child.get("id") for item in children for child in item
                                  if child.get("id") and child.get("id") not in META_FIELD_IDS}
                scored: list[tuple[float, dict[str, Any]]] = []
                for definition in list_defs:
                    declared = {field.get("field") for field in definition["list_item_fields"]}
                    score = (len(all_item_codes & declared) / len(all_item_codes)
                             if all_item_codes else 1.0)
                    scored.append((score, definition))
                best_score = max(score for score, _ in scored)
                selected_defs = [definition for score, definition in scored
                                 if score == best_score]
                if best_score >= 0.5:
                    next_contexts = [definition["list_item_fields"] for definition in selected_defs]
                    for child, child_path in self._child_paths(element, path):
                        self._visit(child, child_path, element, next_contexts)
                    return

        for child, child_path in self._child_paths(element, path):
            self._visit(child, child_path, element, None,
                        in_db_reference=is_db_reference or in_db_reference)

    def validate(self) -> dict[str, Any]:
        try:
            root = ET.parse(self.source).getroot()
        except (ET.ParseError, OSError) as exc:
            self.issue("ERROR", "xml_parse_error", "/",
                       f"could not parse XML: {exc}")
            return self._result(root_tag=None, has_files_list=False)

        if root.tag != "record":
            self.issue("ERROR", "root_not_record", "/",
                       f"editor-data XML root should be <record>, got <{root.tag}>")
        files_list = next((child for child in root
                           if child.tag == "list" and child.get("id") == "files"), None)
        if files_list is None:
            self.check_schema = False
            self.issue("WARNING", "files_list_missing", "/record",
                       "no top-level <list id=\"files\">; schema field checks were limited to primitive value syntax")
        else:
            for child in files_list:
                if child.tag != "record":
                    self.issue("ERROR", "file_entry_not_record", "/record/list[files]",
                               "each item in the top-level files list should be a record",
                               actual_tag=child.tag)

        self._visit(root, f"/{root.tag}")
        # v3: audit the db_changes envelope in every mode (cheap; schema-only).
        if root is not None:
            self.db_changes_audit = run_db_change_checks(root, self.index, self.issue)
        # v4: schema dependencies (stats + conditional diagnostics), schema
        # value bounds and exe-mirrored hidden test rules (see
        # editor_dep_checks.py / VALIDATION_V4.md). Additive layers; the v3
        # audit and codes above are untouched. Disable with --no-v4.
        if root is not None and self.enable_v4:
            self.v4_checks = run_v4_checks(root, self.index, self.issue)
        for code, entry in sorted(self.unknown_fields.items()):
            self.issue("WARNING", "field_code_not_in_schema", entry["sample_paths"][0],
                       f"field code {code!r} is absent from the extracted schema "
                       f"({entry['count']} occurrence(s)); schema coverage may be incomplete",
                       field=code, count=entry["count"], sample_paths=entry["sample_paths"])
        for code, count in sorted(self.enum_tables_missing.items()):
            self.issue("WARNING", "enum_table_unavailable", "/",
                       f"enum field {code!r} was not value-checked because no matching extracted enum table was found",
                       field=code, occurrence_count=count)
        if self.tests == "db":
            self.database_test_mirror = run_database_test_mirror(
                root, self.schema, self.index, self.issue,
                db_changes_audit=self.db_changes_audit,
            )
        return self._result(root_tag=root.tag, has_files_list=files_list is not None)

    def _result(self, root_tag: str | None, has_files_list: bool) -> dict[str, Any]:
        errors = self.issue_counts["ERROR"]
        warnings = self.issue_counts["WARNING"]
        result = {
            "tool": "editor_validate.py",
            "schema": str(DEFAULT_SCHEMA),
            "source": str(self.source),
            "status": "FAIL" if errors else ("PASS" if not warnings else "PASS_WITH_WARNINGS"),
            "summary": {
                "errors": errors,
                "warnings": warnings,
                "field_elements": self.field_count,
                "schema_known_field_elements": self.known_field_count,
                "unknown_field_codes": len(self.unknown_fields),
                "records": self.record_count,
                "lists": self.list_count,
                "top_level_files_list": has_files_list,
                "file_types": dict(sorted(self.file_types.items())),
                "issue_counts_by_severity": dict(self.issue_counts),
                "issue_counts_by_code": dict(Counter(issue["code"] for issue in self.issues)),
                "issues_truncated": self.truncated,
            },
            "unknown_fields": self.unknown_fields,
            "issues": self.issues,
        }
        if self.db_changes_audit is not None:
            result.setdefault("validator_version", 3)
            result["db_changes_audit"] = self.db_changes_audit
        if self.v4_checks is not None:
            result["validator_version"] = 4
            result["v4_checks"] = self.v4_checks
        if self.tests == "db":
            result.setdefault("validator_version", 3)
            result["database_test_mirror"] = self.database_test_mirror or {
                "mode": "db", "status": "not_run", "reason": "XML could not be parsed",
                "static_check_summary": {
                    "checks_with_applicable_rows": 0,
                    "checks_not_applicable": 0,
                    "errors": 0,
                },
            }
        return result


def validate_file(path: str | Path, schema: dict[str, Any],
                  schema_path: str | Path = DEFAULT_SCHEMA,
                  tests: str = "none", enable_v4: bool = True) -> dict[str, Any]:
    validator = Validator(schema, Path(path), tests=tests, enable_v4=enable_v4)
    result = validator.validate()
    result["schema"] = str(Path(schema_path).resolve())
    return result


def write_report(result: dict[str, Any], output: str | Path) -> Path:
    target = ensure_workspace_path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate editor-data XML fields, types, enums, list structure and schema dependencies."
    )
    parser.add_argument("inputs", nargs="*", help="XML paths; default scans the user's editor data folder")
    parser.add_argument("--schema", default=str(DEFAULT_SCHEMA), help="schema master.json path")
    parser.add_argument("--out-dir", help="workspace directory for JSON results; defaults to validation_v2 with --tests db")
    parser.add_argument("--output", help="single JSON output path (requires exactly one input)")
    parser.add_argument("--tests", choices=("none", "db"), default="none",
                        help="run the static database-test schema mirror (db); default keeps v1 behavior")
    parser.add_argument("--no-v4", action="store_true",
                        help="disable the v4 layers (dependencies stats, value bounds, exe rules)")
    args = parser.parse_args()

    targets = [Path(path) for path in args.inputs] if args.inputs else sorted(DEFAULT_EDITOR_DATA.glob("*.xml"))
    if not targets:
        parser.error(f"no XML inputs found; default folder is {DEFAULT_EDITOR_DATA}")
    if args.output and len(targets) != 1:
        parser.error("--output can only be used with exactly one input")

    schema_path = Path(args.schema).expanduser().resolve()
    try:
        schema = load_schema(schema_path)
        default_out = GEN_ROOT / ("validation_v2" if args.tests == "db" else "validation")
        output_dir = ensure_workspace_path(args.out_dir or default_out)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))

    used_outputs: set[Path] = set()
    failed = False
    for source in targets:
        result = validate_file(source, schema, schema_path, tests=args.tests,
                               enable_v4=not args.no_v4)
        if args.output:
            destination = Path(args.output)
        else:
            destination = output_dir / f"{source.stem}.json"
            if destination in used_outputs:
                from editor_data_common import path_fingerprint
                destination = output_dir / f"{source.stem}_{path_fingerprint(source)}.json"
        used_outputs.add(destination)
        try:
            write_report(result, destination)
        except ValueError as exc:
            parser.error(str(exc))
        summary = result["summary"]
        suffix = ""
        if args.tests == "db":
            db_summary = result["database_test_mirror"].get("static_check_summary", {})
            suffix = (f", db-static checks {db_summary.get('checks_with_applicable_rows', 0)} applicable/"
                      f"{db_summary.get('checks_not_applicable', 0)} N/A")
        print(f"[{result['status']}] {source.name}: {summary['errors']} error(s), "
              f"{summary['warnings']} warning(s){suffix} -> {destination}")
        failed = failed or summary["errors"] > 0
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
