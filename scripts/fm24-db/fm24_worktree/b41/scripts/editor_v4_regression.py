#!/usr/bin/env python3
"""Validator v4 regression runner.

Runs, read-only, and writes JSON/MD summaries under
reports/editor_gen/validation_v4/:

1. v4 (default) and v3-equivalent (--no-v4) passes over the user's editor-data
   XMLs -> per-file issue-code diff (v4 must add no errors; only additive
   WARNING/INFO codes).
2. The 12 user DBC archives + the official "Stadium improvements" archive are
   converted to validator XML (write_audit_xml from batch_corner_stands) and
   validated -> hard acceptance: 0 errors on every archive.
3. The known-rejected fixture ssds_corner_add.xml must still FAIL with the v3
   ERROR db_change_add_to_no_add_list.
4. The batch corner-stands projection is validated and the v4 layers are used
   for the "editor may be picky about" prediction list (separate report).

Usage: python -I scripts/editor_v4_regression.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(ROOT / "tools" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools" / "python"))

from editor_data_common import (  # noqa: E402
    DEFAULT_EDITOR_DATA,
    DEFAULT_SCHEMA,
    GEN_ROOT,
    load_schema,
)
from editor_validate import validate_file  # noqa: E402
from batch_corner_stands import (  # noqa: E402
    field_xml_id,
    scalar_xml_text,
    xml_tag_for_value,
)


def _clean_ident(field: dict) -> str:
    """field code as printable ASCII (decoder candidates can carry 0xff fill).

    The canonical mapping (field_xml_id) is authoritative when it fires; only
    unmapped junk codes are clipped to 4 printable characters.
    """
    ident = field_xml_id(field)
    if ident in {"database_table_type", "db_unique_id", "property", "new_value",
                 "version", "db_random_id", "value", "lsop", "olvl"}:
        return ident
    cleaned = "".join(c for c in ident if 0x20 <= ord(c) <= 0x7E)
    return cleaned[:4] if cleaned else ident


def append_xml_field_lenient(parent: ET.Element, field: dict) -> None:
    """Lenient variant of batch_corner_stands.append_xml_field.

    Archives from older editor eras carry opaque wire types (0x04/0x20/0x0d)
    that the strict projector refuses; for regression purposes they are
    projected as unsigned scalars (decoded value or little-endian dword of the
    raw bytes), which keeps the envelope shape intact for the audit layers.
    """
    ident = _clean_ident(field)
    node = field["value"]
    try:
        tag = xml_tag_for_value(node)
    except Exception:
        tag = None
    if tag is None:
        tag = "unsigned"
        element = ET.SubElement(parent, tag, {"id": ident} if ident else {})
        value = node.get("value")
        raw = bytes.fromhex(node.get("raw_hex") or "")
        if value is None and raw:
            value = int.from_bytes(raw, "little")
        element.set("value", str(value) if value is not None else "0")
        element.set("comment", f"opaque {node.get('wire_type')}")
        return
    attrs = {"id": ident} if ident else {}
    element = ET.SubElement(parent, tag, attrs)
    if tag == "record":
        for child in node.get("fields", []):
            append_xml_field_lenient(element, child)
    elif tag == "list":
        for item in node.get("items", []):
            item_tag = xml_tag_for_value(item)
            item_element = ET.SubElement(element, item_tag)
            if item_tag == "record":
                for child in item.get("fields", []):
                    append_xml_field_lenient(item_element, child)
            elif item_tag not in {"null", "record", "list"}:
                item_element.set("value", scalar_xml_text(item))
    elif tag != "null":
        element.set("value", scalar_xml_text(node))


def write_audit_xml_lenient(decoded: dict, path: Path) -> None:
    root = ET.Element("record")
    ET.SubElement(root, "list", {"id": "files"})
    change_list = ET.SubElement(root, "list", {"id": "db_changes"})
    for row in decoded["db_changes_table"]["records"]:
        record = ET.SubElement(change_list, "record")
        for field in row["fields"]:
            append_xml_field_lenient(record, field)
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)

OUT = GEN_ROOT / "validation_v4"
V4_DIR = OUT / "xml_runs"
DBC_DIR = ROOT / "reports" / "editor_fmf" / "dbc_decoded"
FIXTURE = ROOT / "reports" / "qa" / "fixtures" / "ssds_corner_add.xml"
BATCH_PROJECTION = GEN_ROOT / "batch_corner_stands" / "批量-世界0.3.2-边角看台-validator_projection.xml"


def run_validator(path: Path, out_path: Path, *, tests: str = "none",
                  enable_v4: bool = True) -> dict:
    schema = load_schema(DEFAULT_SCHEMA)
    result = validate_file(path, schema, DEFAULT_SCHEMA, tests=tests,
                           enable_v4=enable_v4)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    return result


def code_counts(result: dict) -> Counter:
    return Counter(issue["code"] for issue in result["issues"])


def diff_counts(base: Counter, other: Counter) -> dict:
    return {
        "added": {k: other[k] - base.get(k, 0) for k in other
                  if other[k] > base.get(k, 0)},
        "removed": {k: base[k] - other.get(k, 0) for k in base
                    if base[k] > other.get(k, 0)},
    }


def main() -> int:
    schema = load_schema(DEFAULT_SCHEMA)
    report: dict[str, Any] = {"tool": "editor_v4_regression.py",
                              "schema": str(DEFAULT_SCHEMA)}

    # ---- 1. user XMLs: v4 vs v3-equivalent -------------------------------
    xml_rows = []
    targets = sorted(p for p in DEFAULT_EDITOR_DATA.glob("*.xml"))
    for source in targets:
        stem = source.stem
        v4 = run_validator(source, V4_DIR / f"{stem}.v4.json", enable_v4=True)
        v3 = run_validator(source, V4_DIR / f"{stem}.v3base.json", enable_v4=False)
        diff = diff_counts(code_counts(v3), code_counts(v4))
        row = {
            "file": source.name,
            "v4_status": v4["status"], "v3base_status": v3["status"],
            "v4_errors": v4["summary"]["errors"],
            "v3base_errors": v3["summary"]["errors"],
            "v4_warnings": v4["summary"]["warnings"],
            "v3base_warnings": v3["summary"]["warnings"],
            "diff": diff,
            "v4_layer_summary": v4.get("v4_checks"),
        }
        xml_rows.append(row)
        print(f"[xml] {source.name}: v4 {v4['status']} "
              f"({v4['summary']['errors']}E/{v4['summary']['warnings']}W) vs "
              f"v3base {v3['status']} "
              f"({v3['summary']['errors']}E/{v3['summary']['warnings']}W) "
              f"added={diff['added']}", flush=True)
    report["user_xml"] = xml_rows

    # ---- 2. DBC archives -> audit XML -> validate ------------------------
    dbc_rows = []
    for path in sorted(DBC_DIR.glob("*.json")):
        if path.name == "index.json":
            continue
        decoded = json.loads(path.read_text(encoding="utf-8"))
        if "db_changes_table" not in decoded:
            print(f"[dbc] {path.name}: no db_changes_table, skipped", flush=True)
            continue
        audit_xml = OUT / "dbc_xml" / f"{path.stem}.audit.xml"
        write_audit_xml_lenient(decoded, audit_xml)
        result = run_validator(audit_xml, V4_DIR / f"dbc_{path.stem}.json")
        row = {
            "archive": path.name,
            "db_change_records": decoded["db_changes_table"]["record_count"],
            "status": result["status"],
            "errors": result["summary"]["errors"],
            "warnings": result["summary"]["warnings"],
            "infos": result["summary"]["issue_counts_by_severity"].get("INFO", 0),
            "issue_codes": dict(Counter(i["code"] for i in result["issues"])),
            "v4_layer_summary": result.get("v4_checks"),
        }
        dbc_rows.append(row)
        print(f"[dbc] {path.name}: {row['status']} {row['errors']}E "
              f"{row['warnings']}W {row['infos']}I", flush=True)
    report["dbc_archives"] = dbc_rows
    dbc_errors = sum(row["errors"] for row in dbc_rows)
    report["dbc_total_errors"] = dbc_errors
    report["dbc_archives_validated"] = len(dbc_rows)
    official = [row for row in dbc_rows if row["archive"] == "Stadium improvements.json"]
    report["official_stadium_improvements"] = official[0] if official else None

    # ---- 3. known-rejected fixture must keep failing ----------------------
    fixture_result = run_validator(FIXTURE, OUT / "ssds_fixture_v4.json")
    codes = code_counts(fixture_result)
    fixture_ok = (fixture_result["status"] == "FAIL"
                  and codes.get("db_change_add_to_no_add_list", 0) >= 1)
    report["ssds_fixture"] = {
        "file": str(FIXTURE), "status": fixture_result["status"],
        "errors": fixture_result["summary"]["errors"],
        "codes": dict(codes),
        "v3_interception_preserved": fixture_ok,
    }
    print(f"[fixture] {FIXTURE.name}: {fixture_result['status']} "
          f"{fixture_result['summary']['errors']}E "
          f"(add_to_no_add_list={codes.get('db_change_add_to_no_add_list', 0)})",
          flush=True)

    # ---- 4. batch projection under v4 ------------------------------------
    if BATCH_PROJECTION.exists():
        batch_result = run_validator(BATCH_PROJECTION, OUT / "batch_projection_v4.json")
        report["batch_projection"] = {
            "file": str(BATCH_PROJECTION),
            "status": batch_result["status"],
            "errors": batch_result["summary"]["errors"],
            "warnings": batch_result["summary"]["warnings"],
            "issue_codes": dict(Counter(i["code"] for i in batch_result["issues"])),
            "v4_layer_summary": batch_result.get("v4_checks"),
        }
        print(f"[batch] projection: {batch_result['status']} "
              f"{batch_result['summary']['errors']}E "
              f"{batch_result['summary']['warnings']}W", flush=True)

    out_json = OUT / "regression_summary.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")
    print("wrote", out_json, flush=True)
    ok = (dbc_errors == 0 and fixture_ok
          and all(row["v4_errors"] == row["v3base_errors"] for row in xml_rows))
    return 0 if ok else 1


from typing import Any  # noqa: E402  (used in report typing)

if __name__ == "__main__":
    raise SystemExit(main())
