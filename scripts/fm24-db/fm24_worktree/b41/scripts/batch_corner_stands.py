#!/usr/bin/env python3
"""Generate verified FM24 Ssds corner-stand DBC updates from stadium DBIDs.

All writes are contained in reports/editor_gen/ and reports/editor_fmf/generated/.
The game database and user Documents are accessed read-only. This is a research
prototype: the generated FMF is structurally round-tripped and statically
validated, but is not loaded by FM24 or the Pre-Game Editor.
"""
from __future__ import annotations

import argparse
import collections
import copy
import hashlib
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
REPORT_ROOT = ROOT / "reports" / "editor_gen" / "batch_corner_stands"
FMF_GENERATED = ROOT / "reports" / "editor_fmf" / "generated" / "batch_corner_stands"
TEMPLATE_PATH = ROOT / "reports" / "editor_fmf" / "dbc_decoded" / "Stadium improvements.json"
FIXTURE_PATH = ROOT / "reports" / "qa" / "fixtures" / "ssds_corner_add.xml"
SSDS_PROPERTY = 1400071283

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(ROOT / "tools" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools" / "python"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from modding_read_dbdat import TABLE_ROW_LAYOUTS, lookup  # noqa: E402
from modding_decode_dbc import obtain_payload, parse_payload  # noqa: E402
from modding_editor_fmf_crypto import decrypt_body, parse_archive  # noqa: E402
from modding_encode_dbc import record_tree_equal  # noqa: E402

DEFAULT_SETTINGS: dict[str, Any] = {
    "slots": [4, 5, 6, 7],
    "capc": 3000,
    "exis": True,
    "iuse": True,
    "seat": True,
    "roof": False,
}
UPDATE_FIELDS = ("capc", "exis", "iuse", "seat", "roof", "rofs", "tunn", "tclo", "reno")
SNAPSHOT_FIELDS = ("indx", "capc", "cond", "sage", "exis", "iuse", "tclo",
                   "seat", "roof", "rofs", "tunn", "reno")
EXPECTED_OUTER_CODES = ("yttd", "inud", "ytrp", "lvwn", "srev", "iudr")
EXPECTED_NEW_VALUE_CODES = ("  di", "ulav", "posl", "lvlo")
EXPECTED_OLVL_CODES = ("xdni", "cpac", "dnoc", "egas", "sixe", "esui",
                       "olct", "taes", "foor", "sfor", "nnut", "oner")


class PipelineError(RuntimeError):
    pass


def resolved_workspace_path(path: str | Path) -> Path:
    result = Path(path).expanduser().resolve()
    try:
        result.relative_to(ROOT.resolve())
    except ValueError as exc:
        raise ValueError(f"output must remain in workspace {ROOT}: {result}") from exc
    return result


def run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        errors="replace", check=False,
    )


def parse_dbid(raw: str) -> int:
    try:
        value = int(raw.strip(), 0)
    except ValueError as exc:
        raise ValueError(f"invalid DBID {raw!r}; use decimal or 0x-prefixed hex") from exc
    if not 0 <= value <= 0xFFFFFFFF:
        raise ValueError(f"stadium DBID must be uint32, got {value}")
    return value


def load_config(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"defaults": dict(DEFAULT_SETTINGS), "stadiums": []}
    config = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("config JSON must be an object")
    defaults = {**DEFAULT_SETTINGS, **config.get("defaults", {})}
    config["defaults"] = defaults
    config["stadiums"] = config.get("stadiums", [])
    if not isinstance(config["stadiums"], list):
        raise ValueError("config.stadiums must be an array")
    return config


def collect_requests(args: argparse.Namespace, config: dict[str, Any]) -> list[dict[str, Any]]:
    requested: list[int] = []
    if args.dbids:
        for part in args.dbids:
            requested.extend(parse_dbid(token) for token in part.split(",") if token.strip())
    if args.dbids_file:
        for line in args.dbids_file.read_text(encoding="utf-8").splitlines():
            value = line.split("#", 1)[0].strip()
            if value:
                requested.append(parse_dbid(value))
    configured = config.get("stadiums", [])
    if not requested:
        for item in configured:
            requested.append(parse_dbid(str(item["dbid"])))
    if not requested:
        raise ValueError("provide --dbids/--dbids-file or config.stadiums")
    if len(requested) != len(set(requested)):
        raise ValueError("duplicate DBIDs are not allowed in one batch")

    by_id = {parse_dbid(str(item["dbid"])): item for item in configured if "dbid" in item}
    rows = []
    for dbid in requested:
        item = by_id.get(dbid, {})
        settings = {**config["defaults"], **{k: v for k, v in item.items()
                                                if k not in {"dbid", "name", "output_stem"}}}
        settings["slots"] = validate_slots(settings.get("slots"))
        updates = {key: settings[key] for key in UPDATE_FIELDS if key in settings}
        if not updates:
            raise ValueError(f"DBID {dbid}: no update fields configured")
        validate_updates(updates)
        name = args.name if args.name and len(requested) == 1 else item.get("name", f"DBID-{dbid}")
        output_stem = item.get("output_stem")
        if not output_stem:
            output_stem = f"{name}-corner-stands-{dbid}"
        if args.output_stem and len(requested) == 1:
            output_stem = args.output_stem
        rows.append({"dbid": dbid, "name": str(name), "output_stem": safe_component(str(output_stem)),
                     "settings": settings, "updates": updates})
    return rows


def safe_component(value: str) -> str:
    cleaned = "".join("_" if c in '<>:"/\\|?*' or ord(c) < 32 else c for c in value).strip(" .")
    if not cleaned or cleaned in {".", ".."}:
        raise ValueError(f"unsafe empty output component from {value!r}")
    return cleaned


def validate_slots(value: Any) -> list[int]:
    if not isinstance(value, list) or not value:
        raise ValueError("slots must be a non-empty array of indexes 0..7")
    if any(type(index) is not int for index in value):
        raise ValueError("slots must contain JSON integers, not strings/floats/booleans")
    slots = list(value)
    if len(slots) != len(set(slots)) or any(index not in range(8) for index in slots):
        raise ValueError(f"slots must be unique integers in 0..7: {slots}")
    return slots


def validate_updates(updates: dict[str, Any]) -> None:
    unknown = set(updates) - set(UPDATE_FIELDS)
    if unknown:
        raise ValueError(f"unsupported Ssds update fields: {sorted(unknown)}")
    if "capc" in updates and (type(updates["capc"]) is not int or not 0 <= updates["capc"] <= 65535):
        raise ValueError("capc must be uint16 (0..65535) in the observed DBC wire shape")
    for key in set(updates) & (set(UPDATE_FIELDS) - {"capc"}):
        if not isinstance(updates[key], bool):
            raise ValueError(f"{key} must be a JSON boolean")


def select_stadium_hit(result: dict[str, Any], dbid: int) -> dict[str, Any]:
    if not result or not result.get("found"):
        raise PipelineError(f"lookup found no match for DBID {dbid}")
    candidates = [row for row in result.get("results", [])
                  if row.get("archive") == "server_db.dat" and row.get("table_id") == 21
                  and row.get("match_kind") == "verified duni field at fixed row offset"
                  and isinstance(row.get("ssds"), list)]
    if len(candidates) != 1:
        raise PipelineError(f"DBID {dbid}: expected one verified server table_21 row, got {len(candidates)}")
    hit = candidates[0]
    if hit.get("candidate_db_unique_id") != (dbid | (dbid << 32)):
        raise PipelineError(f"DBID {dbid}: lookup repeated-u32 duni expansion mismatch")
    slots = hit["ssds"]
    if len(slots) != 8 or [item.get("indx") for item in slots] != list(range(8)):
        raise PipelineError(f"DBID {dbid}: lookup did not return exactly the eight ordered Ssds slots")
    layout = TABLE_ROW_LAYOUTS["server_db.dat"][21]
    hit["server_table_row_offset"] = layout["header_size"] + int(hit["record_index"]) * layout["stride"]
    hit["ssds_payload_offset_in_row"] = 64
    return hit


def field_by_code(row: dict[str, Any], code: str) -> dict[str, Any]:
    for field in row.get("fields", []):
        if field.get("field_code_reversed_candidate") == code:
            return field
    raise PipelineError(f"official reference row missing field code {code!r}")


def node_by_code(node: dict[str, Any], code: str) -> dict[str, Any]:
    for field in node.get("fields", []):
        if field.get("field_code_reversed_candidate") == code:
            return field["value"]
    raise PipelineError(f"official reference record missing nested code {code!r}")


def row_target_code(row: dict[str, Any]) -> str | None:
    props = {field.get("field_code_reversed_candidate"): field["value"] for field in row.get("fields", [])}
    if props.get("prty", {}).get("value") != SSDS_PROPERTY:
        return None
    new_value = props.get("nwvl", {})
    if new_value.get("type_name") != "record":
        return None
    try:
        return node_by_code(new_value, "id").get("reversed_ascii_candidate")
    except PipelineError:
        return None


def analyze_official_reference(template: dict[str, Any], template_path: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    outer_hist: collections.Counter[tuple[str, ...]] = collections.Counter()
    new_value_hist: collections.Counter[tuple[str, ...]] = collections.Counter()
    olvl_hist: collections.Counter[tuple[str, ...]] = collections.Counter()
    olvl_count_hist: collections.Counter[int] = collections.Counter()
    versions: dict[str, collections.Counter[int]] = collections.defaultdict(collections.Counter)
    template_rows: dict[str, dict[str, Any]] = {}
    ssds_count = 0
    rows = template["db_changes_table"]["records"]
    for row in rows:
        target = row_target_code(row)
        if target is None:
            continue
        ssds_count += 1
        outer_hist[tuple(field["field_code_raw"] for field in row["fields"])] += 1
        new_value = field_by_code(row, "nwvl")["value"]
        new_value_hist[tuple(field["field_code_raw"] for field in new_value["fields"])] += 1
        olvl = node_by_code(new_value, "olvl")
        olvl_hist[tuple(field["field_code_raw"] for field in olvl["fields"])] += 1
        olvl_count_hist[len(olvl["fields"])] += 1
        version = field_by_code(row, "vers")["value"]["value"]
        versions[target][int(version)] += 1
        if target not in template_rows:
            template_rows[target] = row
    expected_count = 15319
    if ssds_count != expected_count:
        raise PipelineError(f"official Stadium improvements SSDS row count changed: {ssds_count} != {expected_count}")
    if len(outer_hist) != 1 or len(new_value_hist) != 1 or len(olvl_hist) != 1 or olvl_count_hist != {12: ssds_count}:
        raise PipelineError("official Ssds reference no longer has the expected uniform lsop=1 shape")
    # Use the modal editor-version value for the specific target field.
    for target, counter in versions.items():
        version = counter.most_common(1)[0][0]
        for row in rows:
            if row_target_code(row) == target and int(field_by_code(row, "vers")["value"]["value"]) == version:
                template_rows[target] = row
                break
    reference = {
        "file": str(template_path),
        "db_change_count": len(rows),
        "ssds_record_count": ssds_count,
        "outer_field_sequence_histogram": {"/".join(key): count for key, count in outer_hist.items()},
        "new_value_field_sequence_histogram": {"/".join(key): count for key, count in new_value_hist.items()},
        "olvl_field_sequence_histogram": {"/".join(key): count for key, count in olvl_hist.items()},
        "olvl_field_count_histogram": {str(key): count for key, count in olvl_count_hist.items()},
        "modal_version_by_target_field": {key: counter.most_common(1)[0][0] for key, counter in versions.items()},
    }
    return reference, template_rows


def safe_old_value(field: str, slot: dict[str, Any]) -> int | bool:
    value = slot[field]
    if field in {"exis", "iuse", "tclo", "seat", "roof", "rofs", "tunn", "reno"}:
        return bool(value)
    number = int(value)
    if field == "capc" and not 0 <= number <= 65535:
        raise PipelineError(f"lookup capc={number} cannot be represented by official uint16 DBC shape")
    if field in {"indx", "sage", "cond"}:
        if not -128 <= number <= 255:
            raise PipelineError(f"lookup {field}={number} is outside the observed byte encoding range")
        return number & 0xFF
    return number


def set_scalar(node: dict[str, Any], value: int | bool) -> None:
    node["value"] = value
    node.pop("raw_hex", None)


def clear_stale_offsets(node: Any) -> None:
    if isinstance(node, dict):
        node.pop("offset", None)
        for value in node.values():
            clear_stale_offsets(value)
    elif isinstance(node, list):
        for value in node:
            clear_stale_offsets(value)


def deterministic_random_id(dbuni: int, index: int, field: str, used: set[int]) -> int:
    seed = f"FM24-corner-stands-v1:{dbuni}:{index}:{field}".encode("ascii")
    value = int.from_bytes(hashlib.sha256(seed).digest()[:4], "little")
    value = value or 1
    while value in used:
        value = (value + 1) & 0xFFFFFFFF
        value = value or 1
    used.add(value)
    return value if value < 0x80000000 else value - 0x100000000


def build_update_row(template_row: dict[str, Any], dbuni: int, slot_index: int,
                     target_field: str, new_value: int | bool,
                     snapshot: dict[str, Any], used_ids: set[int]) -> dict[str, Any]:
    row = copy.deepcopy(template_row)
    set_scalar(field_by_code(row, "duni")["value"], dbuni)
    set_scalar(field_by_code(row, "rdui")["value"],
               deterministic_random_id(dbuni, slot_index, target_field, used_ids))
    value_record = field_by_code(row, "nwvl")["value"]
    target_id = node_by_code(value_record, "id")
    expected_id = int.from_bytes(target_field.encode("ascii"), "big")
    set_scalar(target_id, expected_id)
    set_scalar(node_by_code(value_record, "valu"), new_value)
    set_scalar(node_by_code(value_record, "lsop"), 1)
    old_record = node_by_code(value_record, "olvl")
    for field in old_record["fields"]:
        code = field["field_code_reversed_candidate"]
        if code not in snapshot:
            raise PipelineError(f"official olvl has unsupported field {code!r}")
        set_scalar(field["value"], safe_old_value(code, snapshot))
    return row


def build_records_json(template: dict[str, Any], template_rows: dict[str, dict[str, Any]],
                       hit: dict[str, Any], request: dict[str, Any],
                       lookup_result: dict[str, Any], records_path: Path,
                       template_path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    dbuni = int(hit["candidate_db_unique_id"])
    slots_by_index = {int(slot["indx"]): slot for slot in hit["ssds"]}
    generated_rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    used_ids: set[int] = set()
    updates = request["updates"]
    for index in request["settings"]["slots"]:
        slot = slots_by_index[index]
        snapshot = {key: slot[key] for key in SNAPSHOT_FIELDS}
        for target_field in UPDATE_FIELDS:
            if target_field not in updates:
                continue
            new_value = updates[target_field]
            old_value = slot[target_field]
            if old_value == new_value:
                continue
            if target_field not in template_rows:
                raise PipelineError(f"official sample has no Ssds update template for {target_field!r}")
            row = build_update_row(template_rows[target_field], dbuni, index,
                                   target_field, new_value, snapshot, used_ids)
            row["index"] = len(generated_rows)
            clear_stale_offsets(row)
            generated_rows.append(row)
            audit_rows.append({
                "dbid": request["dbid"], "db_unique_id": dbuni,
                "database_table_type": 21, "property": SSDS_PROPERTY,
                "indx": index, "field": target_field,
                "old_value": old_value, "new_value": new_value,
                "lsop": 1,
                "olvl": {key: safe_old_value(key, snapshot) for key in SNAPSHOT_FIELDS},
                "db_random_id": field_by_code(row, "rdui")["value"]["value"],
            })

    if not generated_rows:
        raise PipelineError(f"DBID {request['dbid']}: configured updates would all be no-ops")
    result = {
        "source_file": records_path.name,
        "payload_size": None,
        "payload_sha256": None,
        "header": copy.deepcopy(template["header"]),
        "root_prefix_indices": copy.deepcopy(template["root_prefix_indices"]),
        "root_properties_before_files": copy.deepcopy(template["root_properties_before_files"]),
        "file_records": copy.deepcopy(template["file_records"]),
        "root_properties_after_files": copy.deepcopy(template["root_properties_after_files"]),
        "db_changes_table": {
            "count_word_offset": template["db_changes_table"].get("count_word_offset"),
            "record_count": len(generated_rows),
            "record_field_count_histogram": {"6": len(generated_rows)},
            "records": generated_rows,
        },
        "parse_validation": {
            "fully_consumed": None,
            "consumed_bytes": None,
            "trailing_bytes": None,
            "file_record_count": len(template["file_records"]),
            "db_record_count_header_equals_table": True,
            "generated_before_encode": True,
        },
        "source": {
            "input_kind": "generated_record_tree_from_official_Ssds_reference",
            "template": str(template_path),
            "original_container": None,
        },
        "provenance": {
            "generator": "scripts/batch_corner_stands.py",
            "dbdat_lookup": lookup_result,
            "template_sha256": hashlib.sha256(template_path.read_bytes()).hexdigest(),
            "settings": request["settings"],
            "updates": request["updates"],
            "encoding_note": "Per-field lsop=1 updates; every olvl is copied from the table_21 lookup snapshot before any generated update is applied.",
        },
    }
    result["header"]["announced_db_change_count"] = len(generated_rows)
    result["db_changes_table"]["record_count"] = len(generated_rows)
    return result, audit_rows


def field_xml_id(field: dict[str, Any]) -> str:
    code = field.get("field_code_reversed_candidate", "")
    mapping = {
        "dtty": "database_table_type", "duni": "db_unique_id", "prty": "property",
        "nwvl": "new_value", "vers": "version", "rdui": "db_random_id",
        "valu": "value", "lsop": "lsop", "olvl": "olvl",
    }
    return mapping.get(code, code)


def xml_tag_for_value(node: dict[str, Any]) -> str:
    kind = node.get("type_name")
    if kind == "record":
        return "record"
    if kind == "list":
        return "list"
    if kind == "null":
        return "null"
    if kind == "boolean":
        return "boolean"
    if kind == "int32":
        return "integer"
    if kind == "uint64_large_candidate":
        return "unsigned_large"
    if kind in {"uint32", "uint16", "byte_enum_or_integer", "uint32_large_candidate", "uint64_type18_unresolved"}:
        return "unsigned"
    if kind == "utf8_string":
        return "string"
    if kind == "float32":
        return "real"
    raise PipelineError(f"cannot project DBC type {node.get('wire_type')} ({kind}) into validator XML")


def scalar_xml_text(node: dict[str, Any]) -> str:
    value = node.get("value")
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return ""
    return str(value)


def append_xml_field(parent: ET.Element, field: dict[str, Any], omit_db_unique_id: bool = False) -> None:
    ident = field_xml_id(field)
    if omit_db_unique_id and ident == "db_unique_id":
        return
    node = field["value"]
    tag = xml_tag_for_value(node)
    attrs = {"id": ident} if ident else {}
    element = ET.SubElement(parent, tag, attrs)
    if tag == "record":
        for child in node.get("fields", []):
            append_xml_field(element, child, omit_db_unique_id)
    elif tag == "list":
        for item in node.get("items", []):
            item_tag = xml_tag_for_value(item)
            item_element = ET.SubElement(element, item_tag)
            if item_tag == "record":
                for child in item.get("fields", []):
                    append_xml_field(item_element, child, omit_db_unique_id)
            elif item_tag not in {"null", "record", "list"}:
                item_element.set("value", scalar_xml_text(item))
    elif tag != "null":
        element.set("value", scalar_xml_text(node))


def write_audit_xml(decoded: dict[str, Any], path: Path) -> None:
    root = ET.Element("record")
    ET.SubElement(root, "list", {"id": "files"})
    change_list = ET.SubElement(root, "list", {"id": "db_changes"})
    for row in decoded["db_changes_table"]["records"]:
        record = ET.SubElement(change_list, "record")
        for field in row["fields"]:
            append_xml_field(record, field)
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def write_stadium_state_xml(hit: dict[str, Any], request: dict[str, Any], path: Path,
                            apply_updates: bool) -> None:
    root = ET.Element("record")
    files = ET.SubElement(root, "list", {"id": "files"})
    stadium = ET.SubElement(files, "record")
    ET.SubElement(stadium, "string", {"id": "file_type", "value": "stadium"})
    ET.SubElement(stadium, "unsigned", {"id": "DBID", "value": str(request["dbid"])})
    sides = ET.SubElement(stadium, "list", {"id": "Ssds"})
    updates = request["updates"] if apply_updates else {}
    for slot in hit["ssds"]:
        values = dict(slot)
        if int(slot["indx"]) in request["settings"]["slots"]:
            values.update(updates)
        item = ET.SubElement(sides, "record")
        for field in SNAPSHOT_FIELDS:
            value = values[field]
            tag = "boolean" if isinstance(value, bool) else ("unsigned" if field == "indx" else "integer")
            text = ("true" if value else "false") if isinstance(value, bool) else str(value)
            ET.SubElement(item, tag, {"id": field, "value": text})
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def shape_histograms(decoded: dict[str, Any]) -> dict[str, Any]:
    outer: collections.Counter[tuple[str, ...]] = collections.Counter()
    nested: collections.Counter[tuple[str, ...]] = collections.Counter()
    olvl: collections.Counter[tuple[str, ...]] = collections.Counter()
    olvl_counts: collections.Counter[int] = collections.Counter()
    op_hist: collections.Counter[tuple[str, str, str]] = collections.Counter()
    for row in decoded["db_changes_table"]["records"]:
        outer[tuple(field["field_code_raw"] for field in row["fields"])] += 1
        new_value = field_by_code(row, "nwvl")["value"]
        nested[tuple(field["field_code_raw"] for field in new_value["fields"])] += 1
        old = node_by_code(new_value, "olvl")
        olvl[tuple(field["field_code_raw"] for field in old["fields"])] += 1
        olvl_counts[len(old["fields"])] += 1
        target = node_by_code(new_value, "id").get("reversed_ascii_candidate", "?")
        indx = node_by_code(old, "indx").get("value")
        op_hist[(str(indx), str(target), str(node_by_code(new_value, "lsop").get("value")))] += 1
    return {
        "db_change_count": len(decoded["db_changes_table"]["records"]),
        "outer_field_sequence_histogram": {"/".join(k): v for k, v in outer.items()},
        "new_value_field_sequence_histogram": {"/".join(k): v for k, v in nested.items()},
        "olvl_field_sequence_histogram": {"/".join(k): v for k, v in olvl.items()},
        "olvl_field_count_histogram": {str(k): v for k, v in olvl_counts.items()},
        "slot_field_lsop_histogram": {"indx={}|{}|lsop={}".format(*k): v for k, v in sorted(op_hist.items())},
    }


def run_regression(out_path: Path) -> dict[str, Any]:
    if not FIXTURE_PATH.exists():
        raise PipelineError(f"required regression fixture is missing: {FIXTURE_PATH}")
    command = [sys.executable, "-I", str(SCRIPTS / "editor_validate.py"),
               str(FIXTURE_PATH), "--output", str(out_path)]
    proc = run_cli(command)
    if not out_path.exists():
        raise PipelineError(f"validator did not write regression report: {proc.stderr}\n{proc.stdout}")
    result = json.loads(out_path.read_text(encoding="utf-8"))
    codes = [issue.get("code") for issue in result.get("issues", [])]
    passed = (proc.returncode == 1 and result.get("validator_version") == 3
              and result.get("status") == "FAIL"
              and result.get("summary", {}).get("errors", 0) >= 1
              and "db_change_add_to_no_add_list" in codes)
    if not passed:
        raise PipelineError("v3 regression failed: ssds_corner_add.xml did not produce the expected insertion ERROR")
    return {"command": command, "exit_code": proc.returncode,
            "status": result["status"], "validator_version": result["validator_version"],
            "errors": result["summary"]["errors"], "issue_codes": codes,
            "report": str(out_path)}


def process_request(request: dict[str, Any], config: dict[str, Any], db_path: Path | None,
                    template: dict[str, Any], official_shape: dict[str, Any],
                    template_rows: dict[str, dict[str, Any]], template_path: Path) -> dict[str, Any]:
    dbid = request["dbid"]
    report_dir = resolved_workspace_path(REPORT_ROOT / safe_component(f"{request['name']}-{dbid}"))
    output_stem = request["output_stem"]
    generated_dir = resolved_workspace_path(FMF_GENERATED / safe_component(output_stem))
    stage_dir = generated_dir / "stage"
    encoded_dir = generated_dir / "encoded"
    report_dir.mkdir(parents=True, exist_ok=True)
    stage_dir.mkdir(parents=True, exist_ok=True)
    encoded_dir.mkdir(parents=True, exist_ok=True)

    lookup_result = lookup(dbid, db_path)
    hit = select_stadium_hit(lookup_result, dbid)
    records_path = report_dir / f"{output_stem}.json"
    records_json, audit_rows = build_records_json(template, template_rows, hit,
                                                  request, lookup_result, records_path, template_path)
    records_path.write_text(json.dumps(records_json, ensure_ascii=False, separators=(",", ":")),
                            encoding="utf-8")

    encoder_command = [sys.executable, "-I", str(SCRIPTS / "modding_encode_dbc.py"),
                       str(records_path), "--output-dir", str(encoded_dir)]
    encoder_proc = run_cli(encoder_command)
    dbc_path = encoded_dir / f"{records_path.stem}.dbc"
    if encoder_proc.returncode != 0 or not dbc_path.exists():
        raise PipelineError(f"DBC encoder failed for {dbid}:\n{encoder_proc.stdout}\n{encoder_proc.stderr}")

    payload, source_meta = obtain_payload(dbc_path)
    decoded, reader = parse_payload(payload, dbc_path.name)
    if reader.pos != len(payload) or not record_tree_equal(records_json, decoded):
        raise PipelineError(f"generated DBC did not decode to its input record tree for DBID {dbid}")
    decoded["source"] = {"input_kind": "generated_cbd_mode0", "input_path": str(dbc_path),
                          "input_sha256": hashlib.sha256(dbc_path.read_bytes()).hexdigest(),
                          **source_meta}
    generated_records_path = report_dir / "decoded_generated_records.json"
    generated_records_path.write_text(json.dumps(decoded, ensure_ascii=False, separators=(",", ":")),
                                      encoding="utf-8")

    staged_dbc = stage_dir / f"{output_stem}.dbc"
    staged_dbc.write_bytes(dbc_path.read_bytes())
    output_fmf = resolved_workspace_path(ROOT / "reports" / "editor_fmf" / "generated" / f"{output_stem}.fmf")
    writer_command = [sys.executable, "-I", str(SCRIPTS / "modding_editor_fmf_write.py"),
                      "--input-dir", str(stage_dir), "--output", str(output_fmf),
                      "--root-name", output_stem]
    writer_proc = run_cli(writer_command)
    writer_manifest = Path(str(output_fmf) + ".verification.json")
    if writer_proc.returncode != 0 or not output_fmf.exists() or not writer_manifest.exists():
        raise PipelineError(f"AFE writer failed for {dbid}:\n{writer_proc.stdout}\n{writer_proc.stderr}")

    archive = parse_archive(output_fmf)
    if archive["entry_count"] != 1:
        raise PipelineError(f"expected one packed DBC member, got {archive['entry_count']}")
    member, envelope, body = archive["entries"][0]
    decrypted_dbc = decrypt_body(envelope, body)
    if decrypted_dbc != dbc_path.read_bytes():
        raise PipelineError("pack→decrypt DBC byte mismatch")
    decrypted_path = report_dir / "decrypted_from_fmf.dbc"
    decrypted_path.write_bytes(decrypted_dbc)
    verify_payload, _ = obtain_payload(decrypted_path)
    final_decoded, final_reader = parse_payload(verify_payload, decrypted_path.name)
    record_equal = record_tree_equal(records_json, final_decoded)
    if final_reader.pos != len(verify_payload) or not record_equal:
        raise PipelineError("decrypt→decode verification failed for packed DBC")

    shape = shape_histograms(final_decoded)
    expected_outer = {"/".join(EXPECTED_OUTER_CODES): shape["db_change_count"]}
    expected_new = {"/".join(EXPECTED_NEW_VALUE_CODES): shape["db_change_count"]}
    expected_olvl = {"/".join(EXPECTED_OLVL_CODES): shape["db_change_count"]}
    shape_matches = (shape["outer_field_sequence_histogram"] == expected_outer
                     and shape["new_value_field_sequence_histogram"] == expected_new
                     and shape["olvl_field_sequence_histogram"] == expected_olvl
                     and shape["olvl_field_count_histogram"] == {"12": shape["db_change_count"]})
    if not shape_matches:
        raise PipelineError(f"generated Ssds shape diverged from official reference: {shape}")

    validation_xml = report_dir / "validator_projection.xml"
    write_audit_xml(final_decoded, validation_xml)
    validation_path = report_dir / "validation_v3.json"
    validator_command = [sys.executable, "-I", str(SCRIPTS / "editor_validate.py"),
                         str(validation_xml), "--output", str(validation_path)]
    validator_proc = run_cli(validator_command)
    if not validation_path.exists():
        raise PipelineError(f"v3 validator wrote no report: {validator_proc.stdout}\n{validator_proc.stderr}")
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    if validation.get("validator_version") != 3 or validation.get("summary", {}).get("errors") != 0:
        raise PipelineError(f"generated editor validator projection has ERROR(s): {validation.get('summary')}")
    op_hist = validation.get("db_changes_audit", {}).get("op_class_histogram", {})
    if op_hist.get("update_item_field") != shape["db_change_count"]:
        raise PipelineError(f"v3 did not classify every generated change as lsop=1 update: {op_hist}")

    baseline_xml = report_dir / "database_state_before.xml"
    diff_candidate_xml = report_dir / "database_state_after_requested_updates.xml"
    write_stadium_state_xml(hit, request, baseline_xml, apply_updates=False)
    write_stadium_state_xml(hit, request, diff_candidate_xml, apply_updates=True)
    diff_json = report_dir / "semantic_diff.json"
    diff_md = report_dir / "semantic_diff.md"
    diff_command = [sys.executable, "-I", str(SCRIPTS / "editor_diff.py"),
                    str(baseline_xml), str(diff_candidate_xml),
                    "--json-out", str(diff_json), "--markdown-out", str(diff_md)]
    diff_proc = run_cli(diff_command)
    if diff_proc.returncode != 0 or not diff_json.exists() or not diff_md.exists():
        raise PipelineError(f"editor_diff failed: {diff_proc.stdout}\n{diff_proc.stderr}")
    semantic_diff = json.loads(diff_json.read_text(encoding="utf-8"))
    diff_summary = semantic_diff["summary"]
    if diff_summary.get("changed_fields") != len(audit_rows) or diff_summary.get("changed_records") != 1:
        raise PipelineError(f"semantic state diff does not cover all generated changes: {diff_summary}")

    shape_report = {
        "official_reference": official_shape,
        "generated_roundtrip": shape,
        "expected_field_sequences": {
            "outer": list(EXPECTED_OUTER_CODES),
            "new_value": list(EXPECTED_NEW_VALUE_CODES),
            "olvl_12_fields_raw_order": list(EXPECTED_OLVL_CODES),
        },
        "matches_official_shape": shape_matches,
        "all_updates_are_single_field_lsop1": all(row["lsop"] == 1 for row in audit_rows),
        "update_row_count": len(audit_rows),
    }
    shape_path = report_dir / "shape_audit.json"
    shape_path.write_text(json.dumps(shape_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    audit_path = report_dir / "change_audit.json"
    audit_path.write_text(json.dumps({
        "dbid": dbid, "stadium_name": request["name"],
        "lookup": {key: hit.get(key) for key in ("archive", "table_id", "record_index", "rdui",
                                                    "candidate_db_unique_id", "candidate_schema_fields",
                                                    "server_table_row_offset", "ssds_payload_offset_in_row")},
        "requested_slots": request["settings"]["slots"],
        "configured_updates": request["updates"],
        "generated_changes": audit_rows,
        "warning": "db_random_id is deterministically generated; the ID's uniqueness/local-randomness semantics remain an inference.",
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    result = {
        "dbid": dbid, "stadium_name": request["name"], "output_stem": output_stem,
        "lookup": {key: hit.get(key) for key in ("archive", "table_id", "record_index", "rdui",
                                                    "candidate_db_unique_id", "candidate_schema_fields",
                                                    "server_table_row_offset", "ssds_payload_offset_in_row")}, 
        "settings": request["settings"], "updates": request["updates"],
        "generated_update_count": len(audit_rows),
        "encoder": {"command": encoder_command, "exit_code": encoder_proc.returncode,
                    "stdout": encoder_proc.stdout.strip(), "dbc": str(dbc_path),
                    "dbc_sha256": hashlib.sha256(dbc_path.read_bytes()).hexdigest()},
        "archive": {"path": str(output_fmf), "sha256": hashlib.sha256(output_fmf.read_bytes()).hexdigest(),
                    "size": output_fmf.stat().st_size, "member_count": archive["entry_count"],
                    "member_path": member["path"], "decrypt_matches_encoded_dbc": True,
                    "dbc_payload_sha256": hashlib.sha256(verify_payload).hexdigest(),
                    "decode_fully_consumed": final_reader.pos == len(verify_payload),
                    "record_tree_equal_to_generated_json": record_equal},
        "shape_audit": str(shape_path),
        "validation": {"report": str(validation_path), "status": validation["status"],
                       "errors": validation["summary"]["errors"],
                       "warnings": validation["summary"]["warnings"],
                       "validator_version": validation["validator_version"],
                       "op_class_histogram": op_hist,
                       "synthetic_projection": str(validation_xml)},
        "semantic_diff": {"json": str(diff_json), "markdown": str(diff_md),
                          "summary": semantic_diff["summary"],
                          "baseline_projection": str(baseline_xml),
                          "target_projection": str(diff_candidate_xml),
                          "projection_note": "Synthetic stadium XML projections of lookup() server_db.dat slots before and after requested values; editor_diff is reporting proposed data edits, not proving post-load game state."},
        "change_audit": str(audit_path),
        "writer_verification": str(writer_manifest),
        "editor_or_game_load_tested": False,
    }
    report_path = report_dir / "pipeline_report.json"
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Batch-generate Ssds corner-stand DBC/AFE FMF prototypes from stadium DBIDs")
    parser.add_argument("--dbids", nargs="*", help="stadium DBIDs (decimal/0x hex; comma-separated tokens also accepted)")
    parser.add_argument("--dbids-file", type=Path, help="UTF-8 text file with one DBID per line; # comments accepted")
    parser.add_argument("--config", type=Path, help="JSON defaults and per-stadium settings")
    parser.add_argument("--db-dir", type=Path, help="read-only database directory containing client_db.dat/server_db.dat")
    parser.add_argument("--name", help="stadium label for a single command-line DBID")
    parser.add_argument("--output-stem", help="override the output FMF/DBC root stem for a single DBID")
    parser.add_argument("--template", type=Path, default=TEMPLATE_PATH,
                        help="official decoded DBC JSON providing the observed lsop=1 template")
    args = parser.parse_args()

    try:
        config = load_config(args.config)
        requests = collect_requests(args, config)
        template_path = args.template.expanduser().resolve(strict=True)
        template = json.loads(template_path.read_text(encoding="utf-8"))
        official_shape, template_rows = analyze_official_reference(template, template_path)
        needed = {field for request in requests for field in request["updates"]}
        missing = sorted(needed - set(template_rows))
        if missing:
            raise PipelineError(f"official reference lacks template rows for requested fields: {missing}")

        regression_path = REPORT_ROOT / "regression_ssds_corner_add_v3.json"
        regression_path = resolved_workspace_path(regression_path)
        regression_path.parent.mkdir(parents=True, exist_ok=True)
        regression = run_regression(regression_path)
        summary = {"tool": "batch_corner_stands.py", "status": "PASS",
                   "official_reference": official_shape, "regression": regression,
                   "cases": [], "editor_or_game_load_tested": False}
        db_dir = args.db_dir.expanduser().resolve() if args.db_dir else None
        for request in requests:
            row = process_request(request, config, db_dir, template, official_shape, template_rows, template_path)
            summary["cases"].append(row)
            print(f"[ok] DBID {row['dbid']} {row['stadium_name']}: {row['generated_update_count']} lsop=1 updates; "
                  f"v3={row['validation']['status']} ({row['validation']['errors']} errors); "
                  f"FMF={row['archive']['path']}")
        batch_report = resolved_workspace_path(REPORT_ROOT / "batch_report.json")
        batch_report.parent.mkdir(parents=True, exist_ok=True)
        batch_report.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[ok] regression fixture remains FAIL as expected: {regression_path}")
        print(f"WROTE {batch_report}")
        return 0
    except (OSError, ValueError, KeyError, PipelineError, json.JSONDecodeError) as exc:
        print(f"[fail] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
