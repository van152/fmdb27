"""db_changes envelope audit for FM24 editor-data XML (validator v3 core).

The audit mirrors, at the XML layer, the change-application rules that the
editor itself enforces:

* ``property`` is decoded as a big-endian 4-character field code
  (1400071283 -> b'Ssds'); the mapping table built by
  ``editor_property_map.py`` (reports/editor_gen/property_map.json) is used
  when present, with a pure-schema fallback otherwise.
* A change that inserts a new item into a list field whose schema declares
  ``allow_add="false"`` is rejected by the editor UI (no add button is
  rendered; QA premise "编辑器必然拒绝") -> ERROR.
* A change targeting a ``debug_only="true"`` field is only editable in a
  debug editor session -> strong WARNING (the editor demonstrably writes and
  re-reads such changes: the user's own files contain 384 Ssds changes, see
  VALIDATION_V3.md).

Severity rationale (分级依据):
* ERROR add-to-no-add-list: schema explicitly declares the list non-addable;
  inserting an item cannot be produced by the editor UI, so such a record can
  only come from hand-edited XML and is rejected on load (QA-confirmed premise).
* WARNING debug-only target: legitimate debug-mode workflows produce these
  records; they are not necessarily rejected, only mode-dependent.
* WARNING unknown list-op shape / remove-flavoured ops: semantics are observed
  but not pinned by executable evidence; no user file trips them.
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
PROPERTY_MAP_PATH = ROOT / "reports" / "editor_gen" / "property_map.json"

# Editor record-level operations (not schema fields).
OPERATION_CODES = {"ADDR": "add-record", "COPY": "copy-record", "DELE": "delete-record"}
# Envelope marker codes that must not be mistaken for item fields.
ENVELOPE_CODES = {"nwvl", "valu", "odvl", "olvl", "prty", "dtty", "duni", "id", "lsop"}
# dbts display name -> serialized entity file stem.
DBTS_NAME_ALIASES = {"competition": "comp", "derby name": "derby"}

LIST_TYPES = {"list", "database_record_list"}


def decode_4cc(value: int) -> str:
    if not (0 <= value < 2 ** 32):
        return ""
    return value.to_bytes(4, "big").decode("ascii", "replace")


def _entity_of_source(source: str) -> str:
    return Path(source.replace("\\", "/")).name.split(".")[0].lower()


class ChangeResolver:
    """Resolve property codes to schema field definitions."""

    def __init__(self, schema_index: dict[str, Any]):
        self.index = schema_index
        self.table_map: dict[str, str] = {}
        self.map_file: str | None = None
        self._load_property_map()

    def _load_property_map(self) -> None:
        if not PROPERTY_MAP_PATH.exists():
            return
        try:
            data = json.loads(PROPERTY_MAP_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return
        table_map = data.get("database_table_type_map") or {}
        self.table_map = {
            str(number): str(item.get("entity"))
            for number, item in table_map.items()
            if isinstance(item, dict) and item.get("entity")
        }
        self.map_file = str(PROPERTY_MAP_PATH)

    def table_entity(self, table: str | None) -> str | None:
        if table is None:
            return None
        return self.table_map.get(str(table))

    def resolve(self, code: str, table: str | None) -> list[dict[str, Any]]:
        """Schema definitions for a property code, narrowed to database fields.

        Narrowing prefers definitions of the entity implied by the numeric
        table type; codes unique in the whole schema resolve without a table.
        """
        definitions = self.index["by_id"].get(code, [])
        database_defs = [d for d in definitions
                         if str(d.get("_source", "")).startswith("format\\database\\")]
        if database_defs:
            definitions = database_defs
        entity = self.table_entity(table)
        if entity:
            scoped = [d for d in definitions
                      if _entity_of_source(str(d.get("_source", ""))) == entity]
            if scoped:
                return scoped
        return definitions


def _child_map(parent: ET.Element) -> dict[str, ET.Element]:
    return {child.get("id"): child for child in parent if child.get("id")}


def _item_fields(definitions: list[dict[str, Any]]) -> set[str]:
    fields: set[str] = set()
    for definition in definitions:
        for field in definition.get("list_item_fields") or []:
            code = field.get("field")
            if code:
                fields.add(str(code))
    return fields


def _flag_values(definitions: list[dict[str, Any]], flag: str) -> set[str]:
    return {str(d[flag]) for d in definitions if d.get(flag) is not None}


def _value_shape(element: ET.Element | None) -> str:
    if element is None:
        return "-"
    if element.tag == "record":
        keys = sorted({child.get("id") for child in element if child.get("id")})
        return "record{" + ",".join(keys) + "}"
    return element.tag


def classify_list_change(definitions: list[dict[str, Any]],
                         lsop: str | None,
                         id_marker: str,
                         value_element: ET.Element | None,
                         old_element: ET.Element | None) -> tuple[str, str]:
    """Classify a list-field change from its wire shape.

    Returns (op_class, note). op_class is one of:
    exchange_item / set_item_content / update_item_field / insert_new_item /
    insert_or_replace_without_old / remove_or_clear / list_reset /
    unknown_item_update / unknown_lsop / scalar_on_list.
    """
    item_fields = _item_fields(definitions)
    value_is_record = value_element is not None and value_element.tag == "record"
    value_keys = ({child.get("id") for child in value_element if child.get("id")}
                  if value_is_record else set())
    has_old_snapshot = old_element is not None
    has_old_in_value = value_is_record and "odvl" in value_keys
    has_new_in_value = value_is_record and "new_value" in value_keys

    if lsop == "0":
        if has_new_in_value and has_old_in_value:
            return "exchange_item", "value carries both new_value and odvl"
        if has_new_in_value and not has_old_in_value:
            return ("insert_or_replace_without_old",
                    "value carries a new item without the matching old value")
        if value_is_record:
            return ("set_item_content",
                    "value holds item fields directly (editor shape A; "
                    "matches modification of an existing item)")
        if value_element is None:
            return "list_reset", "no payload; list-level reset/clear"
        return "unknown_item_update", "unexpected lsop=0 payload shape"
    if lsop == "1":
        if id_marker and item_fields and id_marker in item_fields and has_old_snapshot:
            return "update_item_field", f"item field {id_marker!r} set; olvl snapshot present"
        if has_new_in_value and not has_old_snapshot:
            return ("insert_new_item",
                    "payload carries a full new item (value/new_value) without "
                    "an old item snapshot")
        return "unknown_item_update", "lsop=1 payload does not match any editor-written shape"
    if lsop == "3":
        return "remove_or_clear", "no-payload list operation (remove/clear flavour)"
    if lsop is None:
        if value_element is not None and not value_is_record:
            return "scalar_on_list", "scalar payload on a list field"
        return "unknown_lsop", "no lsop on a list-field change"
    return "unknown_lsop", f"lsop={lsop} not observed in editor-written data"


def run_db_change_checks(root: ET.Element, schema_index: dict[str, Any],
                         issue: Callable[..., None]) -> dict[str, Any]:
    """Audit /record/list[db_changes] and emit issues through ``issue``."""
    resolver = ChangeResolver(schema_index)
    # db_changes may sit on the document root or inside file records; one full
    # walk covers both without double counting.
    records: list[ET.Element] = [root]

    counters = {
        "records_seen": 0,
        "records_with_property": 0,
        "operation_records": 0,
        "errors": 0,
        "warnings": 0,
    }
    by_property: dict[str, dict[str, Any]] = {}
    debug_only_aggregate: dict[tuple[str, str], dict[str, Any]] = {}
    shape_warning_aggregate: dict[tuple[str, str, str], dict[str, Any]] = {}
    unresolved_codes: dict[str, dict[str, Any]] = {}
    op_class_counter: Counter = Counter()

    def property_entry(code: str, value: int | None) -> dict[str, Any]:
        return by_property.setdefault(code, {
            "property_value": value,
            "records": 0,
            "op_classes": Counter(),
            "tables": Counter(),
            "errors": 0,
            "warnings": 0,
        })

    def walk(element: ET.Element) -> None:
        for child in element:
            if child.tag == "list" and child.get("id") == "db_changes":
                for record in child:
                    if record.tag == "record":
                        audit_record(record)
            elif child.tag in {"record", "list"}:
                walk(child)

    def audit_record(record: ET.Element) -> None:
        counters["records_seen"] += 1
        children = _child_map(record)
        property_node = children.get("property")
        if property_node is None:
            return
        counters["records_with_property"] += 1
        raw_value = (property_node.get("value")
                     if property_node.get("value") is not None
                     else (property_node.text or "").strip())
        table_node = children.get("database_table_type")
        table_value = (table_node.get("value") if table_node is not None else None)
        uid_node = children.get("db_unique_id")
        uid = uid_node.get("value") if uid_node is not None else None
        index = counters["records_seen"]
        path = f"/list[db_changes]/record#{index}"

        try:
            numeric = int(raw_value, 10)
        except (TypeError, ValueError):
            issue("ERROR", "db_change_property_not_numeric", path,
                  f"property value {raw_value!r} is not an unsigned integer",
                  value=raw_value)
            counters["errors"] += 1
            return
        code = decode_4cc(numeric)
        if not re.fullmatch(r"[ -~]{4}", code):
            issue("WARNING", "db_change_property_not_decodable_4cc", path,
                  f"property value {numeric} does not decode to 4 printable ASCII characters",
                  value=numeric)
            counters["warnings"] += 1
            return

        if code in OPERATION_CODES:
            counters["operation_records"] += 1
            entry = property_entry(code, numeric)
            entry["records"] += 1
            entry["tables"][str(table_value)] += 1
            entry["op_classes"]["record_operation"] += 1
            return

        definitions = resolver.resolve(code, table_value)
        entry = property_entry(code, numeric)
        entry["records"] += 1
        entry["tables"][str(table_value)] += 1
        if not definitions:
            counters["warnings"] += 1
            entry["warnings"] += 1
            unresolved_codes.setdefault(code, {
                "property_value": numeric,
                "records": 0,
                "tables": Counter(),
            })["records"] += 1
            unresolved_codes[code]["tables"][str(table_value)] += 1
            issue("WARNING", "db_change_property_unresolved", path,
                  f"property {code!r} ({numeric}) is not present in the extracted schema; "
                  "the change target cannot be checked",
                  fourcc=code, value=numeric, table=table_value)
            return

        new_value = children.get("new_value")
        nv_children = (_child_map(new_value)
                       if new_value is not None and new_value.tag == "record" else {})
        # The old-value snapshot may be nested inside new_value (olvl/odvl as a
        # sibling of lsop) or sit on the change record itself (odvl, seen in
        # the _debug_Ssds_exchange_test fixture and scalar-field changes).
        old_element = (nv_children.get("olvl") or nv_children.get("odvl")
                       or children.get("olvl") or children.get("odvl"))
        lsop = nv_children.get("lsop")
        lsop_value = lsop.get("value") if lsop is not None else None
        id_node = nv_children.get("id")
        id_marker = ""
        if id_node is not None and id_node.tag == "unsigned":
            marker_value = id_node.get("value")
            if marker_value is not None and marker_value.lstrip("-").isdigit():
                id_marker = decode_4cc(int(marker_value))

        types = {str(d.get("type")) for d in definitions}
        is_list = bool(types & LIST_TYPES)
        if not is_list:
            if lsop_value is not None:
                counters["warnings"] += 1
                entry["warnings"] += 1
                entry["op_classes"]["lsop_on_non_list"] += 1
                issue("WARNING", "db_change_lsop_on_non_list_field", path,
                      f"change carries lsop={lsop_value} but {code!r} is not a list field "
                      f"(types={sorted(types)})",
                      fourcc=code, lsop=lsop_value, types=sorted(types))
            else:
                entry["op_classes"]["scalar_set"] += 1
            op_class_counter["scalar_or_non_list"] += 1
        else:
            op_class, note = classify_list_change(
                definitions, lsop_value, id_marker,
                nv_children.get("value"), old_element)
            entry["op_classes"][op_class] += 1
            op_class_counter[op_class] += 1

            add_classified = op_class in {"insert_new_item",
                                          "insert_or_replace_without_old"}
            allow_add_flags = _flag_values(definitions, "allow_add")
            # No allow_add attribute means the editor default (add allowed);
            # only an explicit false blocks, and only truly conflicting
            # definitions (multiple defs disagree) count as ambiguous.
            add_blocked = allow_add_flags == {"false"}
            add_ambiguous = (allow_add_flags != {"false"}
                             and allow_add_flags != {"true"}
                             and len(allow_add_flags) > 1)
            if add_classified:
                if add_blocked:
                    counters["errors"] += 1
                    entry["errors"] += 1
                    issue("ERROR", "db_change_add_to_no_add_list", path,
                          f"change inserts a new item into list {code!r} "
                          f"({definitions[0].get('name')}) whose schema declares "
                          "allow_add=false; the editor UI offers no add action for "
                          "this list and rejects the applied change",
                          fourcc=code, table=table_value, db_unique_id=uid,
                          operation_class=op_class, note=note,
                          schema_source=definitions[0].get("_source"))
                elif add_ambiguous:
                    counters["warnings"] += 1
                    entry["warnings"] += 1
                    issue("WARNING", "db_change_add_flag_ambiguous", path,
                          f"change inserts a new item into list {code!r} whose schema "
                          f"allow_add flags disagree across definitions: "
                          f"{sorted(allow_add_flags)}",
                          fourcc=code, allow_add=sorted(allow_add_flags))

            if op_class == "remove_or_clear":
                allow_remove_flags = _flag_values(definitions, "allow_remove")
                if allow_remove_flags == {"false"}:
                    counters["warnings"] += 1
                    entry["warnings"] += 1
                    issue("WARNING", "db_change_remove_on_no_remove_list", path,
                          f"no-payload list operation on {code!r} whose schema declares "
                          "allow_remove=false; lsop=3 semantics are remove-flavoured but "
                          "not pinned by executable evidence, so this is reported as a "
                          "strong warning only",
                          fourcc=code, table=table_value, db_unique_id=uid)

            unknown_shape = op_class in {"unknown_item_update", "unknown_lsop",
                                         "scalar_on_list"}
            if unknown_shape:
                key = (str(table_value), code, op_class)
                aggregate = shape_warning_aggregate.setdefault(key, {
                    "count": 0, "samples": []})
                aggregate["count"] += 1
                if len(aggregate["samples"]) < 3:
                    aggregate["samples"].append({
                        "path": path, "note": note,
                        "value_shape": _value_shape(nv_children.get("value")),
                        "old_shape": _value_shape(old_element),
                        "id_marker": id_marker,
                    })

        debug_flags = _flag_values(definitions, "debug_only")
        if debug_flags == {"true"}:
            key = (str(table_value), code)
            aggregate = debug_only_aggregate.setdefault(key, {
                "records": 0, "db_unique_ids": set()})
            aggregate["records"] += 1
            if uid:
                aggregate["db_unique_ids"].add(uid)

    for container in records:
        walk(container)

    for (table, code), aggregate in sorted(debug_only_aggregate.items()):
        counters["warnings"] += 1
        entry = by_property.get(code)
        if entry is not None:
            entry["warnings"] += 1
        issue("WARNING", "db_change_targets_debug_only_field", "/list[db_changes]",
              f"{aggregate['records']} change record(s) target {code!r}, which the "
              "schema marks debug_only=true; editing it requires a debug editor "
              "session. The editor demonstrably writes and re-reads such changes "
              "(384 Ssds records across the user's own files), so this is a strong "
              "warning rather than an error",
              fourcc=code, table=table,
              record_count=aggregate["records"],
              distinct_records=len(aggregate["db_unique_ids"]))

    for (table, code, op_class), aggregate in sorted(shape_warning_aggregate.items()):
        counters["warnings"] += 1
        entry = by_property.get(code)
        if entry is not None:
            entry["warnings"] += 1
        issue("WARNING", "db_change_unknown_list_op_shape", "/list[db_changes]",
              f"{aggregate['count']} change record(s) on list {code!r} use an "
              f"operation shape ({op_class}) never observed in editor-written data; "
              "the editor may reject or misapply them",
              fourcc=code, table=table, operation_class=op_class,
              samples=aggregate["samples"])

    for code, aggregate in sorted(unresolved_codes.items()):
        issue("WARNING", "db_change_property_unresolved", "/list[db_changes]",
              f"property {code!r} ({aggregate['property_value']}) appeared on "
              f"{aggregate['records']} record(s) (tables {sorted(aggregate['tables'])}) "
              "but is absent from the extracted schema",
              fourcc=code, value=aggregate["property_value"],
              tables=sorted(aggregate["tables"]))

    status = ("FAIL" if counters["errors"]
              else ("PASS_WITH_WARNINGS" if counters["warnings"]
                    else ("PASS" if counters["records_with_property"] else "NOT_APPLICABLE")))
    return {
        "id": "DBS-DBCHANGES-PROPERTY-AUDIT",
        "level": "static_checkable",
        "status": status,
        "records_seen": counters["records_seen"],
        "records_with_property": counters["records_with_property"],
        "operation_records": counters["operation_records"],
        "errors": counters["errors"],
        "warnings": counters["warnings"],
        "op_class_histogram": dict(op_class_counter),
        "by_property": {
            code: {
                "property_value": item["property_value"],
                "records": item["records"],
                "op_classes": dict(item["op_classes"]),
                "tables": dict(item["tables"]),
                "errors": item["errors"],
                "warnings": item["warnings"],
            }
            for code, item in sorted(by_property.items())
        },
        "unresolved_property_codes": sorted(unresolved_codes),
        "property_map_file": resolver.map_file,
        "severity_rationale": {
            "ERROR db_change_add_to_no_add_list": (
                "schema allow_add=false means the editor UI provides no add action "
                "for the list; an inserted item cannot be editor-produced and the "
                "editor rejects it when applying changes (QA-confirmed premise)"),
            "WARNING db_change_targets_debug_only_field": (
                "debug_only=true fields are edited in debug sessions; the editor "
                "writes and re-reads them (384 user Ssds records), so mode-dependent "
                "legitimacy -> strong warning"),
            "WARNING db_change_unknown_list_op_shape": (
                "shape not present in 120k+ observed editor-written change records"),
            "WARNING db_change_remove_on_no_remove_list": (
                "lsop=3 remove semantics are inferred, not pinned; user data never "
                "combines it with allow_remove=false"),
        },
    }
