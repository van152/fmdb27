#!/usr/bin/env python3
"""Static editor.exe preflight for decoded DBC db_changes archives.

Input is the ordered JSON emitted by scripts/modding_decode_dbc.py (the batch
corner-stands generator JSON has the same shape). This is deliberately an
opt-in, read-only predictor: it never opens the game/editor, decrypts files,
or modifies generator code. It writes only when --output is supplied.

Some checks need information not carried by a DBC alone. Foreign-key checks
are therefore inactive unless --known-ids supplies a complete target-table
index. Opaque date wire values and ambiguous schema bindings are skipped, not
guessed. The duplicate-change and foreign-key diagnostics are explicitly
marked unverified/conditional in their evidence records.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA = ROOT / "reports" / "editor_schema" / "master.json"
DEFAULT_PROPERTY_MAP = ROOT / "reports" / "editor_gen" / "property_map.json"

# VA provenance for checks exposed by this module. String-only items are kept
# distinct from code-reference-backed evidence; an address is not promoted to
# a verified rule unless the report says so.
RULES: dict[str, dict[str, Any]] = {
    "PREFLIGHT-DUPLICATE-CHANGE": {
        "category": "唯一性（精确重复变更身份）",
        "evidence_va": ["0x141919356"],
        "evidence": "editor.exe string: 'unique id should not already be stored'; IDA/RIP code xref not recovered. This check flags only exact repeated change payloads for the same table/DBID/property/subfield/item snapshot; it does not ban repeated DBIDs or same-field updates whose values differ.",
        "confidence": "未验证（string-only; exact identity policy inferred）",
    },
    "PREFLIGHT-DANGLING-REFERENCE": {
        "category": "引用完整性",
        "evidence_va": ["0x141927101"],
        "evidence": "editor.exe string: 'non custom comp ... failing due to missing competition'; no direct code xref recovered in the available IDA database. The check is only enabled against a caller-supplied complete known-ID index.",
        "confidence": "条件启用（schema reference type + complete external index required）",
    },
    "PREFLIGHT-DATE-START-AFTER-END": {
        "category": "日期窗口",
        "evidence_va": ["0x14190b13b", "0x140b46e00"],
        "evidence": "FIXTURE_MANAGER::get_fixture(): 'invalid dates: start date is > end date'; start/end fields must be schema-declared date fields. Opaque date wire types are not interpreted.",
        "confidence": "有条件验证（只有成对且可排序的解码日期值才检查）",
    },
    "PREFLIGHT-ENUM-OUT-OF-RANGE": {
        "category": "枚举范围",
        "evidence_va": ["0x14190ded4", "0x1414eacde"],
        "evidence": "'Invalid alternative stadium type' is referenced from change-apply function 0x1414e90b0; schema enumerations (e.g. club.Calt/cate and stadium.Ssds/indx) provide the concrete allowed values.",
        "confidence": "有代码引用 + schema enum values",
    },
    "PREFLIGHT-SSDS-ADD-FORBIDDEN": {
        "category": "容量/列表操作护栏",
        "evidence_va": ["0x1414eb6c3", "0x141186f72"],
        "evidence": "change-apply snapshot guard and Ssds panel dispatch; schema stadium.Ssds explicitly has allow_add=false. Mirrors the existing v3 allow_add rejection, operating directly on decoded DBC JSON.",
        "confidence": "静态 VA + schema + existing rejected-fixture evidence",
    },
    "PREFLIGHT-DB-CHANGE-SHAPE": {
        "category": "DB change 外层键形状",
        "evidence_va": ["0x1443318b4"],
        "evidence": "The table/property dispatch calls the generic list-change handler with a parsed field value. Required DBC envelope keys are corpus-validated across all 105,488 task DBC rows; optional ISCF/ISLF/odvl fields remain allowed.",
        "confidence": "IDA call-site + full-corpus structural census",
    },
    "PREFLIGHT-DB-CHANGE-LSOP-SHAPE": {
        "category": "lsop 操作形状",
        "evidence_va": ["0x141430d30", "0x141430fbf", "0x141430fd6", "0x141430fd8", "0x141430fec", "0x14143101c", "0x141431048", "0x1414310d0", "0x1414310f8"],
        "evidence": "sub_141430CE0 reads the lsop field and switches over six values (0..5); case 1 resolves the olvl item snapshot, id selector and valu, case 2 removes the matched snapshot item, case 3 clears the current list, case 4 merges full item fields, and case 5 delegates to the matching-item prune helper. Unsupported values return false.",
        "confidence": "IDA Hex-Rays branch switch + full-corpus shape calibration",
    },
    "PREFLIGHT-DB-CHANGE-OPCODE-SHAPE": {
        "category": "ADDR/COPY/DELE 操作码形状",
        "evidence_va": ["0x140e47052", "0x140e47514", "0x140fe27a2", "0x140fe403a", "0x140fe48ec"],
        "evidence": "ADDR/COPY/DELE are prty dispatch opcodes, not property codes. ADDR reaches a dedicated relation-add helper; COPY has its own copy branch; DELE has a dedicated delete-state branch. Required key tuples and payload markers are calibrated to all observed DBC/CMT rows.",
        "confidence": "IDA opcode branch references + full-corpus payload census",
    },
    "PREFLIGHT-SCHEMA-VALUE-RANGE": {
        "category": "枚举/值域",
        "evidence_va": ["reports/editor_gen/VALIDATION_V4.md §2 #4-#9"],
        "evidence": "Mirrors v4 unique-schema min/max checks on numeric new values; ambiguous definitions, opaque values, and old-value snapshots are skipped.",
        "confidence": "schema-bound; v4 calibrated against successful archive corpus",
    },
}

META_FIELDS = {"dtty", "duni", "prty", "nwvl", "vers", "rdui", "valu", "lsop", "olvl", "odvl", "id"}
SENTINEL_VALUES = {0, -1, 255}


def _field_code(field: dict[str, Any]) -> str | None:
    code = field.get("field_code_reversed_candidate")
    if isinstance(code, str) and code:
        return code.strip()
    raw = field.get("field_code_raw")
    if isinstance(raw, str) and len(raw) == 4:
        try:
            return raw[::-1].strip()
        except Exception:
            return None
    return None


def _fields(node: Any) -> dict[str, Any]:
    if not isinstance(node, dict):
        return {}
    result: dict[str, Any] = {}
    for field in node.get("fields", []):
        if not isinstance(field, dict):
            continue
        code = _field_code(field)
        if code is not None:
            result[code] = field.get("value")
    return result


def _scalar(node: Any) -> Any:
    if isinstance(node, dict):
        return node.get("value")
    return node


def _code_from_int(value: Any) -> str | None:
    try:
        number = int(value) & 0xFFFFFFFF
    except (TypeError, ValueError, OverflowError):
        return None
    raw = number.to_bytes(4, "big")
    if all(0x20 <= byte <= 0x7E for byte in raw):
        return raw.decode("ascii")
    return None


def _code_to_int(code: str) -> int:
    return int.from_bytes(code.encode("ascii"), "big")


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def build_schema_index(schema: dict[str, Any], property_map: dict[str, Any]) -> dict[str, Any]:
    """Index entity fields and list-item fields without resolving ambiguity."""
    entities: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_code: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for source, records in schema.get("entities", {}).items():
        entity = Path(source.replace("\\", "/")).stem.lower()
        for record in records if isinstance(records, list) else []:
            for field in record.get("fields", []):
                item = dict(field)
                item.update({"_entity": entity, "_source": source, "_list_parent": None})
                code = str(field.get("field", ""))
                if code:
                    entities[entity].append(item)
                    by_code[code].append(item)
                if field.get("type") in {"list", "database_record_list"}:
                    parent_code = code
                    for subfield in field.get("list_item_fields", []):
                        sub = dict(subfield)
                        sub.update({"_entity": entity, "_source": source,
                                    "_list_parent": parent_code})
                        sub_code = str(subfield.get("field", ""))
                        if sub_code:
                            entities[entity].append(sub)
                            by_code[sub_code].append(sub)
    table_map = {
        str(number): str(row.get("entity"))
        for number, row in property_map.get("database_table_type_map", {}).items()
        if isinstance(row, dict) and row.get("entity")
    }
    return {"entities": entities, "by_code": by_code, "table_map": table_map,
            "enums": schema.get("enums", {})}


def _entity_defs(index: dict[str, Any], entity: str | None, code: str | None) -> list[dict[str, Any]]:
    if not code:
        return []
    defs = [f for f in index["entities"].get(entity or "", []) if f.get("field") == code]
    if defs:
        return defs
    global_defs = index["by_code"].get(code, [])
    return global_defs if len({(d.get("_entity"), d.get("type"), d.get("_list_parent")) for d in global_defs}) == 1 else []


def _change(row: dict[str, Any], index: int, schema_index: dict[str, Any]) -> dict[str, Any]:
    top = _fields(row)
    table = _scalar(top.get("dtty"))
    dbid = _scalar(top.get("duni"))
    prop_raw = _scalar(top.get("prty"))
    prop = _code_from_int(prop_raw)
    entity = schema_index["table_map"].get(str(table)) if table is not None else None
    payload = top.get("nwvl")
    payload_fields = _fields(payload)
    marker = _code_from_int(_scalar(payload_fields.get("id")))
    value_node = payload_fields.get("valu")
    if value_node is None and payload is not None and not payload_fields:
        # Scalar DBC edits store nwvl itself as the new scalar value.
        value_node = payload
    old_node = (payload_fields.get("olvl") or payload_fields.get("odvl")
                or top.get("olvl") or top.get("odvl"))
    try:
        lsop = int(_scalar(payload_fields.get("lsop"))) if payload_fields.get("lsop") is not None else None
    except (TypeError, ValueError):
        lsop = None
    return {
        "index": index, "path": f"/db_changes/record[{index}]", "row": row,
        "top": top, "table": table, "dbid": dbid, "property": prop,
        "entity": entity, "payload": payload, "payload_fields": payload_fields,
        "subfield": marker, "value_node": value_node, "value": _scalar(value_node),
        "old_node": old_node, "old_fields": _fields(old_node), "lsop": lsop,
    }


def _definition_for_change(change: dict[str, Any], index: dict[str, Any]) -> list[dict[str, Any]]:
    definitions = _entity_defs(index, change["entity"], change["property"])
    if definitions:
        return definitions
    return _entity_defs(index, change["entity"], change["subfield"])


def _target_definitions(change: dict[str, Any], definitions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    prop_defs = [d for d in definitions if d.get("field") == change["property"]]
    if prop_defs and any(d.get("type") in {"list", "database_record_list"} for d in prop_defs):
        children = [f for d in prop_defs for f in d.get("list_item_fields", [])
                    if f.get("field") == change.get("subfield")]
        if children:
            return children
    if change.get("subfield"):
        direct = [d for d in definitions if d.get("field") == change["subfield"]]
        if direct:
            return direct
    return prop_defs


def _unique_signature(node: Any) -> str | None:
    if not isinstance(node, dict):
        return None
    fs = _fields(node)
    if not fs:
        return None
    def normal(value: Any) -> Any:
        if isinstance(value, dict):
            if "fields" in value:
                return [( _field_code(f), normal(f.get("value"))) for f in value.get("fields", [])
                         if isinstance(f, dict)]
            if "value" in value:
                return normal(value.get("value"))
            return value.get("raw_hex")
        if isinstance(value, list):
            return [normal(v) for v in value]
        return value
    try:
        return json.dumps(normal(node), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError):
        return None


def _enum_values(field: dict[str, Any], enum_tables: dict[str, Any]) -> set[int] | None:
    key = field.get("enum_ref") or field.get("field")
    table = enum_tables.get(str(key)) if key else None
    if not isinstance(table, dict) or not isinstance(table.get("values"), list):
        return None
    values: set[int] = set()
    for item in table["values"]:
        candidate = item.get("enum_id") if item.get("enum_id") is not None else item.get("enum")
        try:
            values.add(int(candidate, 0) if isinstance(candidate, str) else int(candidate))
        except (TypeError, ValueError):
            return None
    return values or None


def _field_range(definitions: list[dict[str, Any]]) -> tuple[int, int] | None:
    ranges: set[tuple[int, int]] = set()
    for definition in definitions:
        if definition.get("min_value") is None or definition.get("max_value") is None:
            continue
        try:
            ranges.add((int(definition["min_value"]), int(definition["max_value"])))
        except (TypeError, ValueError):
            continue
    return next(iter(ranges)) if len(ranges) == 1 else None


def _issue(rule_id: str, severity: str, change: dict[str, Any], message: str,
           **details: Any) -> dict[str, Any]:
    meta = RULES[rule_id]
    return {
        "rule_id": rule_id, "category": meta["category"], "severity": severity,
        "record": change.get("path"), "record_index": change.get("index"),
        "table": change.get("table"), "entity": change.get("entity"),
        "db_unique_id": change.get("dbid"), "property": change.get("property"),
        "subfield": change.get("subfield"), "message": message,
        "va_evidence": meta["evidence_va"], "evidence": meta["evidence"],
        "confidence": meta["confidence"], "details": details,
    }


def _date_order(value: Any) -> int | str | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return text
        if re.fullmatch(r"-?\d+", text):
            try:
                return int(text)
            except ValueError:
                return None
    return None


def _date_pairs(fields: list[dict[str, Any]]) -> list[tuple[str, str]]:
    starts = [str(f.get("field")) for f in fields
              if f.get("type") == "date" and str(f.get("name", "")).strip().lower() == "start date"]
    ends = [str(f.get("field")) for f in fields
            if f.get("type") == "date" and str(f.get("name", "")).strip().lower() == "end date"]
    if len(starts) == 1 and len(ends) == 1:
        return [(starts[0], ends[0])]
    # Explicitly support common compact code variants only when their roles are
    # unique in the same schema container (no guessing based on arbitrary names).
    if len(starts) == 1 and len(ends) == 1:
        return list(zip(starts, ends))
    return []


def _schema_date_pairs(schema: dict[str, Any]) -> dict[tuple[str, str | None], list[tuple[str, str]]]:
    result: dict[tuple[str, str | None], list[tuple[str, str]]] = defaultdict(list)
    for source, records in schema.get("entities", {}).items():
        entity = Path(source.replace("\\", "/")).stem.lower()
        for record in records if isinstance(records, list) else []:
            fields = record.get("fields", [])
            direct = _date_pairs(fields)
            for start, end in direct:
                result[(entity, None)].append((start, end))
            for parent in fields:
                if parent.get("type") in {"list", "database_record_list"}:
                    item_fields = parent.get("list_item_fields", [])
                    for start, end in _date_pairs(item_fields):
                        result[(entity, str(parent.get("field")))].append((start, end))
    # Only retain unambiguous pairs within a schema container.
    return {key: list(dict.fromkeys(pairs)) for key, pairs in result.items()}


def inspect_decoded(decoded: dict[str, Any], schema: dict[str, Any],
                    property_map: dict[str, Any], known_ids: dict[str, Any] | None = None,
                    source: str = "<memory>") -> dict[str, Any]:
    index = build_schema_index(schema, property_map)
    records = decoded.get("db_changes_table", {}).get("records", [])
    if not isinstance(records, list):
        records = []
    changes = [_change(row, i + 1, index) for i, row in enumerate(records)
               if isinstance(row, dict)]
    issues: list[dict[str, Any]] = []
    rule_hits: Counter[str] = Counter()
    skipped = Counter()

    def emit(rule_id: str, severity: str, change: dict[str, Any], message: str, **details: Any) -> None:
        issues.append(_issue(rule_id, severity, change, message, **details))
        rule_hits[rule_id] += 1

    # 0) Validate the DBC row envelope and dispatch-specific opcode/lsop shape.
    # Scalar property writes have scalar nwvl and intentionally do not carry lsop;
    # lsop validation applies only when a nested nwvl record actually declares it.
    required_outer = {"dtty", "duni", "prty", "nwvl", "vers", "rdui"}
    for c in changes:
        missing_outer = sorted(required_outer - set(c["top"]))
        if missing_outer:
            emit("PREFLIGHT-DB-CHANGE-SHAPE", "ERROR", c,
                 "DBC db_change is missing required outer envelope/key fields.",
                 missing_fields=missing_outer)
        opcode = c.get("property")
        payload_fields = c.get("payload_fields", {})
        if opcode in {"ADDR", "COPY", "DELE"}:
            if c.get("lsop") is not None or "lsop" in payload_fields:
                emit("PREFLIGHT-DB-CHANGE-OPCODE-SHAPE", "ERROR", c,
                     "Record-level opcode and nested lsop are distinct dispatch forms and cannot be combined.",
                     opcode=opcode, lsop=c.get("lsop"))
            if c.get("table") is None or c.get("dbid") is None:
                emit("PREFLIGHT-DB-CHANGE-OPCODE-SHAPE", "ERROR", c,
                     f"{opcode} requires the outer (dtty,duni) key.",
                     missing_key=[key for key, val in (("dtty", c.get("table")), ("duni", c.get("dbid"))) if val is None])
            if opcode in {"ADDR", "COPY"}:
                operation_key = {"dtty", "dcty", "duni"}
                missing_payload_key = sorted(operation_key - set(payload_fields))
                if not isinstance(c.get("payload"), dict) or "fields" not in c["payload"] or missing_payload_key:
                    emit("PREFLIGHT-DB-CHANGE-OPCODE-SHAPE", "ERROR", c,
                         f"{opcode} requires a record nwvl containing its target (dtty,dcty,duni) key.",
                         missing_payload_fields=missing_payload_key or ["record nwvl"])
                if opcode == "ADDR" and payload_fields.get("id") is not None:
                    marker = _code_from_int(_scalar(payload_fields.get("id")))
                    if marker != "nwvl":
                        emit("PREFLIGHT-DB-CHANGE-OPCODE-SHAPE", "ERROR", c,
                             "ADDR payload id marker is not the observed nwvl marker.",
                             expected_id_marker="nwvl", actual_id_marker=marker)
                # The one-record 工农杯 corpus variant omits this marker; its
                # target tuple (dtty,dcty,duni) remains a sufficient key.
            elif opcode == "DELE":
                if _scalar(c.get("value_node")) is not True:
                    emit("PREFLIGHT-DB-CHANGE-OPCODE-SHAPE", "ERROR", c,
                         "Observed DELE records carry nwvl=true; missing/false delete marker is invalid.",
                         nwvl_value=_scalar(c.get("value_node")))
            continue

        if "lsop" not in payload_fields:
            # Ordinary scalar and whole-record replacements intentionally use
            # direct nwvl values; they are not list-operation records.
            continue
        lsop_node = payload_fields.get("lsop")
        lsop_value = _scalar(lsop_node)
        valid_integer = isinstance(lsop_value, int) and not isinstance(lsop_value, bool)
        if not valid_integer or lsop_value not in {0, 1, 2, 3, 4, 5}:
            emit("PREFLIGHT-DB-CHANGE-LSOP-SHAPE", "ERROR", c,
                 "lsop is not one of the six statically dispatched operation values 0..5.",
                 lsop_value=lsop_value, supported_values=[0, 1, 2, 3, 4, 5])
            continue
        required_payload: set[str] = set()
        if lsop_value == 1:
            required_payload = {"id", "olvl", "valu"}
        elif lsop_value in {2, 4}:
            required_payload = {"olvl"}
        missing_payload = sorted(required_payload - set(payload_fields))
        if missing_payload:
            emit("PREFLIGHT-DB-CHANGE-LSOP-SHAPE", "ERROR", c,
                 f"lsop={lsop_value} is missing executor-required payload fields.",
                 lsop=lsop_value, missing_fields=missing_payload)
        if lsop_value in {1, 2, 4} and "olvl" in payload_fields:
            snapshot = payload_fields.get("olvl")
            if not isinstance(snapshot, dict) or snapshot.get("wire_type") != "0x0a" or not _fields(snapshot):
                emit("PREFLIGHT-DB-CHANGE-LSOP-SHAPE", "ERROR", c,
                     f"lsop={lsop_value} requires olvl to be a non-empty record snapshot.",
                     lsop=lsop_value, olvl_wire_type=snapshot.get("wire_type") if isinstance(snapshot, dict) else None,
                     olvl_fields=sorted(_fields(snapshot)))
        if lsop_value == 1 and "id" in payload_fields:
            marker = _code_from_int(_scalar(payload_fields.get("id")))
            if marker is None:
                emit("PREFLIGHT-DB-CHANGE-LSOP-SHAPE", "ERROR", c,
                     "lsop=1 id must decode to a printable FourCC field selector.",
                     lsop=lsop_value, id_value=_scalar(payload_fields.get("id")))

    # 1) Exact duplicate change identity. Repeated DBIDs across different
    # fields/items are expected and intentionally do not count as duplicates.
    seen: dict[tuple[Any, ...], dict[str, Any]] = {}
    for c in changes:
        if (c["dbid"] is None or c["property"] is None
                or c["property"] in {"ADDR", "COPY", "DELE"}):
            # Record-level operations use sentinel DBIDs and are not field edits.
            continue
        item_sig = _unique_signature(c.get("old_node"))
        if item_sig is None:
            item_sig = _unique_signature(c.get("value_node"))
        value_sig = (_unique_signature(c.get("value_node"))
                     or json.dumps(c.get("value"), ensure_ascii=False, sort_keys=True, default=str))
        key = (str(c.get("table")), str(c.get("dbid")), c["property"],
               c.get("subfield") or "", c.get("lsop"), item_sig or "", value_sig)
        if key in seen:
            first = seen[key]
            emit("PREFLIGHT-DUPLICATE-CHANGE", "WARNING", c,
                 "Exact repeated change payload (same table/DBID/property/subfield/operation/item snapshot/new value). Repeated DBIDs and same-field updates whose values differ are allowed.",
                 duplicate_of=first["index"], identity={"table": key[0], "db_unique_id": key[1],
                                                        "property": key[2], "subfield": key[3],
                                                        "lsop": key[4], "item_signature": key[5],
                                                        "new_value_signature": key[6]})
        else:
            seen[key] = c

    # 2) Schema-bounded numeric values and exact enum membership.
    for c in changes:
        prop_defs = _entity_defs(index, c["entity"], c["property"])
        target_defs = _target_definitions(c, prop_defs)
        value = c.get("value")
        if not target_defs or value is None or isinstance(value, bool):
            continue
        numeric = value if isinstance(value, (int, float)) else None
        if numeric is None and isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
            try:
                numeric = int(value.strip())
            except ValueError:
                numeric = None

        enum_domains = [_enum_values(d, index["enums"]) for d in target_defs
                        if d.get("type") == "enum"]
        enum_domains = [domain for domain in enum_domains if domain is not None]
        unique_domains = {tuple(sorted(domain)) for domain in enum_domains}
        if len(unique_domains) == 1 and numeric is not None:
            allowed = set(next(iter(unique_domains)))
            if int(numeric) not in allowed:
                emit("PREFLIGHT-ENUM-OUT-OF-RANGE", "ERROR", c,
                     f"Enum value {numeric} is not in the schema's declared values.",
                     value=numeric, allowed=sorted(allowed), schema_fields=[d.get("field") for d in target_defs])
        elif any(d.get("type") == "enum" for d in target_defs):
            skipped["enum_ambiguous_or_opaque"] += 1

        bounds = _field_range(target_defs)
        if bounds is not None:
            if numeric is None:
                skipped["bounds_opaque"] += 1
            elif int(numeric) not in SENTINEL_VALUES and not (bounds[0] <= numeric <= bounds[1]):
                emit("PREFLIGHT-SCHEMA-VALUE-RANGE", "WARNING", c,
                     f"Numeric value {numeric} is outside the unique schema range {bounds}.",
                     value=numeric, min_value=bounds[0], max_value=bounds[1])

    # 3) Foreign references: only authoritative when a complete table index is
    # supplied. Without it, a DBC cannot tell whether an unedited base-game ID
    # exists; do not emit speculative dangling-reference issues.
    checked_ref_count = 0
    if known_ids is not None:
        normalized_ids = {str(entity).lower(): {str(x) for x in values}
                          for entity, values in known_ids.items() if isinstance(values, list)}
        for c in changes:
            defs = _target_definitions(c, _entity_defs(index, c["entity"], c["property"]))
            refs = [d for d in defs if d.get("type") in {"database_record_unique_id", "database_record"}]
            if not refs:
                continue
            value = c.get("value")
            if value is None or isinstance(value, bool) or str(value) in {"0", "-1"}:
                continue
            target_entities = {str(d.get("database_table_type", "")).lower() for d in refs
                               if d.get("database_table_type")}
            if len(target_entities) != 1:
                skipped["reference_target_ambiguous"] += 1
                continue
            target_entity = next(iter(target_entities))
            if target_entity not in normalized_ids:
                skipped["reference_index_missing_table"] += 1
                continue
            checked_ref_count += 1
            if str(value) not in normalized_ids[target_entity]:
                emit("PREFLIGHT-DANGLING-REFERENCE", "ERROR", c,
                     f"Reference value {value!r} is absent from the supplied {target_entity!r} ID index.",
                     referenced_id=str(value), target_entity=target_entity,
                     index_size=len(normalized_ids[target_entity]))
    else:
        skipped["reference_checks_need_known_ids"] += sum(1 for c in changes
            if any(d.get("type") in {"database_record_unique_id", "database_record"}
                   for d in _target_definitions(c, _entity_defs(index, c["entity"], c["property"]))))

    # 4) Date interval order. Only compare schema-declared date pairs when both
    # new values are directly sortable. Opaque 4-byte date encodings are skipped.
    date_pairs = _schema_date_pairs(schema)
    date_values: dict[tuple[Any, ...], dict[str, tuple[Any, dict[str, Any], str]]] = defaultdict(dict)
    for c in changes:
        prop_defs = _entity_defs(index, c["entity"], c["property"])
        if not prop_defs:
            continue
        prop_def = next((d for d in prop_defs if d.get("field") == c["property"]), None)
        is_list_parent = bool(prop_def and prop_def.get("type") in {"list", "database_record_list"})
        container = c["property"] if is_list_parent else None
        code = c.get("subfield") if is_list_parent else c["property"]
        pairs = date_pairs.get((c.get("entity") or "", container), [])
        if not pairs or code is None:
            continue
        for start_code, end_code in pairs:
            if code not in {start_code, end_code}:
                continue
            target_defs = _target_definitions(c, prop_defs)
            definition = next((d for d in target_defs if d.get("field") == code), None)
            if definition is None or definition.get("type") != "date":
                continue
            ordered = _date_order(c.get("value"))
            if ordered is None:
                skipped["date_opaque"] += 1
                continue
            item_sig = _unique_signature(c.get("old_node")) if is_list_parent else ""
            if is_list_parent and item_sig is None:
                skipped["date_list_item_without_snapshot"] += 1
                continue
            group = (str(c.get("table")), str(c.get("dbid")), container or "", item_sig or "")
            date_values[group][code] = (ordered, c, start_code + "/" + end_code)
    for group, values in date_values.items():
        for start_code, end_code in {tuple(item[2].split("/", 1)) for item in values.values()}:
            if start_code not in values or end_code not in values:
                continue
            start_value, start_change, _ = values[start_code]
            end_value, end_change, _ = values[end_code]
            if type(start_value) is not type(end_value):
                skipped["date_representation_mismatch"] += 1
                continue
            if start_value > end_value:
                emit("PREFLIGHT-DATE-START-AFTER-END", "ERROR", end_change,
                     f"Date interval is reversed: {start_code}={start_value} > {end_code}={end_value}.",
                     start_field=start_code, start_value=start_value,
                     end_field=end_code, end_value=end_value,
                     start_record=start_change["index"], interval_group=list(group))

    # 5) allow_add=false for a positively identified new nested list item.
    for c in changes:
        prop_defs = _entity_defs(index, c["entity"], c["property"])
        list_defs = [d for d in prop_defs if d.get("type") in {"list", "database_record_list"}]
        if not list_defs or {str(d.get("allow_add", "")) for d in list_defs} != {"false"}:
            continue
        nested_value = c.get("value_node")
        nested_fields = _fields(nested_value)
        has_full_new_item = "new_value" in nested_fields or "nwvl" in nested_fields
        old_in_payload = any(code in c["payload_fields"] for code in ("olvl", "odvl"))
        old_snapshot = c.get("old_node") is not None
        shape_is_new = (c.get("subfield") in {"nwvl", "new_value"}
                        and c.get("lsop") == 1 and has_full_new_item
                        and not old_in_payload and not old_snapshot)
        if shape_is_new:
            emit("PREFLIGHT-SSDS-ADD-FORBIDDEN", "ERROR", c,
                 f"Change supplies a full new item to {c['property']!r}, whose schema declares allow_add=false.",
                 allow_add="false", lsop=c.get("lsop"), payload_fields=sorted(nested_fields),
                 schema_sources=sorted({str(d.get("_source")) for d in list_defs}))

    issues.sort(key=lambda row: (row["record_index"] or 0, row["rule_id"]))
    severity_counts = Counter(issue["severity"] for issue in issues)
    return {
        "tool": "editor_preflight.py", "tool_version": 2,
        "source": source,
        "decoded_record_count": len(records),
        "violations": issues,
        "summary": {
            "violations": len(issues), "by_severity": dict(severity_counts),
            "by_rule": dict(Counter(issue["rule_id"] for issue in issues)),
            "checked_references": checked_ref_count,
            "checks_skipped_or_gated": dict(skipped),
            "reference_index_supplied": known_ids is not None,
        },
    }


def _wire(code: str, value: Any, wire_type: str = "0x02") -> dict[str, Any]:
    # Decoder JSON stores record/list nodes directly (fields alongside
    # wire_type), while scalar nodes carry a `value` member.
    node = value if isinstance(value, dict) and "fields" in value else {
        "wire_type": wire_type, "value": value}
    return {"field_code_reversed_candidate": code, "value": node}


def _record(fields: list[dict[str, Any]]) -> dict[str, Any]:
    return {"wire_type": "0x0a", "fields": fields}


def _db_change(table: int, dbid: int, prop: str, subfield: str, value: Any,
               *, lsop: int = 1, old_fields: list[dict[str, Any]] | None = None,
               value_wire: str = "0x02") -> dict[str, Any]:
    envelope_fields = [
        _wire("id", _code_to_int(subfield)),
        _wire("valu", value, value_wire),
        _wire("lsop", lsop, "0x11"),
    ]
    if old_fields is not None:
        envelope_fields.append(_wire("olvl", _record(old_fields), "0x0a"))
    return {"field_count": 6, "fields": [
        _wire("dtty", table, "0x11"), _wire("duni", dbid, "0x0f"),
        _wire("prty", _code_to_int(prop)), _wire("nwvl", _record(envelope_fields), "0x0a"),
        _wire("vers", 3569, "0x12"), _wire("rdui", 1, "0x01"),
    ]}


def _make_self_test_cases(base: dict[str, Any]) -> list[tuple[str, dict[str, Any], dict[str, Any] | None, str]]:
    rows = base.get("db_changes_table", {}).get("records", [])
    if not rows:
        raise ValueError("self-test base has no db_changes records")

    # Exact duplicate DBID+field+item identity: not a raw repeated DBID test,
    # since real editor archives intentionally repeat one DBID across fields.
    duplicate = copy.deepcopy(rows[0])
    duplicate_archive = {"db_changes_table": {"records": [copy.deepcopy(rows[0]), duplicate]}}

    ref_old = [_wire("cmid", 123, "0x0f"), _wire("stid", 456, "0x0f"),
               _wire("year", 2024), _wire("cate", 0)]
    dangling_row = _db_change(3, 777, "Calt", "cmid", 999, old_fields=ref_old, value_wire="0x0f")
    dangling_archive = {"db_changes_table": {"records": [dangling_row]}}

    old_calt = [_wire("cmid", 123, "0x0f"), _wire("stid", 456, "0x0f"),
                _wire("year", 2024), _wire("cate", 0),
                _wire("stdt", 20230101), _wire("endt", 20241231)]
    date_archive = {"db_changes_table": {"records": [
        _db_change(3, 888, "Calt", "stdt", 20251231, old_fields=old_calt),
        _db_change(3, 888, "Calt", "endt", 20240101, old_fields=old_calt),
    ]}}
    enum_archive = {"db_changes_table": {"records": [
        _db_change(3, 999, "Calt", "cate", 999, old_fields=ref_old),
    ]}}

    new_item = _record([_wire("new_value", _record([
        _wire("indx", 9, "0x11"), _wire("exis", True, "0x03"),
        _wire("capc", 1200, "0x02"),
    ]), "0x0a")])
    insert_row = {"field_count": 6, "fields": [
        _wire("dtty", 21, "0x11"), _wire("duni", 1001, "0x0f"),
        _wire("prty", _code_to_int("Ssds")),
        _wire("nwvl", _record([
            _wire("id", _code_to_int("nwvl")), _wire("valu", new_item, "0x0a"),
            _wire("lsop", 1, "0x11"),
        ]), "0x0a"), _wire("vers", 3569, "0x12"), _wire("rdui", 2, "0x01"),
    ]}
    insert_archive = {"db_changes_table": {"records": [insert_row]}}

    missing_snapshot = {"db_changes_table": {"records": [
        _db_change(21, 1002, "Ssds", "capc", 1500, lsop=1),
    ]}}
    dele_missing_key = {"db_changes_table": {"records": [{"field_count": 5, "fields": [
        _wire("dtty", 1, "0x11"), _wire("prty", _code_to_int("DELE")),
        _wire("nwvl", True, "0x03"), _wire("vers", 3569, "0x12"), _wire("rdui", 1, "0x01"),
    ]}]}}
    return [
        ("duplicate_dbid", duplicate_archive, None, "PREFLIGHT-DUPLICATE-CHANGE"),
        ("dangling_reference", dangling_archive, {"competition": [123, 456]}, "PREFLIGHT-DANGLING-REFERENCE"),
        ("date_window_reversed", date_archive, None, "PREFLIGHT-DATE-START-AFTER-END"),
        ("enum_out_of_range", enum_archive, None, "PREFLIGHT-ENUM-OUT-OF-RANGE"),
        ("Ssds_fixture_shaped_insert", insert_archive, None, "PREFLIGHT-SSDS-ADD-FORBIDDEN"),
        ("lsop1_missing_olvl", missing_snapshot, None, "PREFLIGHT-DB-CHANGE-LSOP-SHAPE"),
        ("DELE_missing_duni_key", dele_missing_key, None, "PREFLIGHT-DB-CHANGE-OPCODE-SHAPE"),
    ]


def run_self_test(schema: dict[str, Any], property_map: dict[str, Any], baseline_path: Path) -> dict[str, Any]:
    baseline = _read_json(baseline_path)
    cases = []
    for name, data, known_ids, expected in _make_self_test_cases(baseline):
        result = inspect_decoded(data, schema, property_map, known_ids, source=f"self-test:{name}")
        caught = sorted({issue["rule_id"] for issue in result["violations"]})
        cases.append({"case": name, "expected_rule": expected,
                      "caught_rules": caught, "pass": expected in caught,
                      "issue_count": len(result["violations"])})
    return {"tool": "editor_preflight.py", "self_test": True,
            "baseline": str(baseline_path.relative_to(ROOT)),
            "cases": cases, "passed": sum(bool(c["pass"]) for c in cases),
            "total": len(cases), "status": "PASS" if all(c["pass"] for c in cases) else "FAIL"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Preflight decoded FM24 editor DBC change archives")
    parser.add_argument("inputs", nargs="*", help="dbc_decoded JSON files")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--property-map", type=Path, default=DEFAULT_PROPERTY_MAP)
    parser.add_argument("--known-ids", type=Path,
                        help="optional complete ID index JSON: {entity: [db_unique_id, ...]}")
    parser.add_argument("--output", type=Path, help="write JSON report under the workspace")
    parser.add_argument("--self-test", action="store_true", help="run seven injected regression cases")
    parser.add_argument("--baseline", type=Path,
                        default=ROOT / "reports" / "editor_gen" / "batch_corner_stands" / "批量-世界0.3.2-边角看台.json",
                        help="decoded valid archive used by --self-test")
    args = parser.parse_args()
    schema = _read_json(args.schema)
    property_map = _read_json(args.property_map) if args.property_map.exists() else {}
    known_ids = _read_json(args.known_ids) if args.known_ids else None

    if args.self_test:
        report = run_self_test(schema, property_map, args.baseline)
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            destination = args.output if args.output.is_absolute() else ROOT / args.output
            if not destination.resolve().is_relative_to(ROOT.resolve()):
                raise SystemExit("--output must stay inside the workspace")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(text, encoding="utf-8")
        print(text, end="")
        return 0 if report["status"] == "PASS" else 1

    if not args.inputs:
        parser.error("provide one or more dbc_decoded JSON files, or use --self-test")
    reports = []
    for name in args.inputs:
        path = Path(name)
        if not path.is_absolute():
            path = ROOT / path
        decoded = _read_json(path)
        result = inspect_decoded(decoded, schema, property_map, known_ids,
                                 source=str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path))
        reports.append(result)
        print(f"[{result['source']}] {result['decoded_record_count']} records: "
              f"{result['summary']['violations']} violations "
              f"{result['summary']['by_rule']}", flush=True)
    report: dict[str, Any] = {"tool": "editor_preflight.py", "tool_version": 2,
                              "inputs": reports,
                              "total_violations": sum(x["summary"]["violations"] for x in reports)}
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        destination = args.output if args.output.is_absolute() else ROOT / args.output
        if not destination.resolve().is_relative_to(ROOT.resolve()):
            raise SystemExit("--output must stay inside the workspace")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8")
        print("wrote", destination, flush=True)
    else:
        print(text, end="")
    return 0 if report["total_violations"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
