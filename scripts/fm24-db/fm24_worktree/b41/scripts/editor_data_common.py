"""Shared helpers for FM24 editor-data XML tools (stdlib only)."""
from __future__ import annotations

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA = ROOT / "reports" / "editor_schema" / "master.json"
DEFAULT_EDITOR_DATA = (
    Path.home()
    / "Documents"
    / "Sports Interactive"
    / "Football Manager 2024"
    / "editor data"
)
GEN_ROOT = ROOT / "reports" / "editor_gen"

# IDs used by the serialized editor-data envelope or by DB-reference records,
# rather than ordinary fields declared in the extracted schema.
META_FIELD_IDS = {
    "DBID", "id", "file_type", "database_table_type", "db_unique_id",
    "db_random_id", "rule_group_version", "property", "version", "beta",
    "branch", "author", "dont_scan", "verf", "new_value", "old_value",
    "db_changes", "files", "value", "orvs", "svvs", "odvl", "olvl", "lsop",
}


def ensure_workspace_path(path: str | Path) -> Path:
    """Resolve an output path and refuse writes outside the research workspace."""
    result = Path(path).expanduser().resolve()
    try:
        result.relative_to(ROOT.resolve())
    except ValueError as exc:
        raise ValueError(f"output must stay inside workspace {ROOT}: {result}") from exc
    return result


def load_schema(path: str | Path = DEFAULT_SCHEMA) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as stream:
        return json.load(stream)


def _schema_sources(schema: dict[str, Any]) -> Iterable[tuple[str, str, dict[str, Any]]]:
    for group, key_prefix in (("entities", "format\\database\\"),
                              ("rule_groups", "format\\rule group\\"),
                              ("database_ui", "format\\database ui\\")):
        for filename, records in schema.get(group, {}).items():
            source = key_prefix + filename
            for record in records:
                yield group, source, record


def schema_index(schema: dict[str, Any]) -> dict[str, Any]:
    """Build field-code and enum lookup tables, retaining source provenance."""
    by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
    entity_records: dict[str, list[dict[str, Any]]] = {}

    def collect(fields: list[dict[str, Any]], source: str, group: str) -> None:
        for original in fields:
            field = dict(original)
            field["_source"] = source
            field["_source_group"] = group
            code = field.get("field")
            if code:
                by_id[str(code)].append(field)
            nested = field.get("list_item_fields")
            if isinstance(nested, list):
                collect(nested, source, group)

    for group, source, record in _schema_sources(schema):
        collect(record.get("fields", []), source, group)
        if group == "entities":
            # Entity filename (nation.xml, comp.xml, ...) is the serialized
            # file_type for the database object when the names match.
            name = Path(source.replace("\\", "/")).name
            entity_records[Path(name).stem.lower()] = record.get("fields", [])

    enums = schema.get("enums", {})
    known_ids = set(schema.get("field_codes", {})) | set(by_id) | set(enums)
    return {
        "by_id": dict(by_id),
        "entity_records": entity_records,
        "enums": enums,
        "known_ids": known_ids,
        "field_codes": schema.get("field_codes", {}),
    }


def schema_enum_values(code: str, definitions: list[dict[str, Any]],
                       index: dict[str, Any]) -> tuple[set[str], bool]:
    """Return enum spellings supported by definitions and whether any table exists.

    enum_ref is authoritative. Otherwise an enum table named after the field is
    only used when its source file matches the schema definition's source; this
    avoids applying (for example) the database ``type`` enum to rule-group types.
    """
    tables: list[dict[str, Any]] = []
    enum_definitions = [definition for definition in definitions
                        if definition.get("type") in {"enum", "multiple_enum"}]
    fallback_definitions = [definition for definition in enum_definitions
                            if not definition.get("enum_ref")]
    fallback_sources = {str(definition.get("_source", "")).replace("/", "\\").lower()
                        for definition in fallback_definitions}
    # Field codes such as ``type`` are reused by unrelated editor panels. A
    # same-named enum table is safe only when the local schema source is unique.
    allow_fallback = len(fallback_sources) == 1
    for definition in enum_definitions:
        ref = definition.get("enum_ref")
        if ref:
            table = index["enums"].get(str(ref))
            if table:
                tables.append(table)
            continue
        if not allow_fallback:
            continue
        table = index["enums"].get(code)
        if not table:
            continue
        source = str(definition.get("_source", "")).replace("/", "\\").lower()
        enum_source = str(table.get("file", "")).replace("/", "\\").lower()
        if source and enum_source and source == enum_source:
            tables.append(table)

    values: set[str] = set()
    for table in tables:
        for item in table.get("values", []):
            for key in ("enum", "enum_id"):
                value = item.get(key)
                if value is not None:
                    values.add(str(value))
    return values, bool(tables)


def xml_value(element: ET.Element) -> str | None:
    value = element.get("value")
    if value is not None:
        return value
    text = (element.text or "").strip()
    return text if text else None


def direct_children_by_id(parent: ET.Element) -> dict[str, list[ET.Element]]:
    result: dict[str, list[ET.Element]] = defaultdict(list)
    for child in parent:
        code = child.get("id")
        if code is not None:
            result[code].append(child)
    return dict(result)


def first_direct_value(parent: ET.Element, field_id: str) -> str | None:
    for child in parent:
        if child.get("id") == field_id:
            return xml_value(child)
    return None


def _identity_reference(record: ET.Element) -> tuple[str | None, str | None, str | None]:
    """Find a likely database identity triple (DBID, uid, large ID)."""
    dbid = uid = large_id = None
    candidates: list[ET.Element] = []
    for child in record:
        if child.tag == "record" and child.get("id") in {
            "competition", "nation", "club", "team", "person", "stadium",
            "continent", "city", "region", "stage_name", "id",
        }:
            candidates.append(child)
    # Prefer a named competition reference, common in editor rule files.
    candidates.sort(key=lambda e: 0 if e.get("id") == "competition" else 1)
    for container in candidates:
        local_dbid = local_uid = local_large = None
        for child in container:
            value = xml_value(child)
            if child.get("id") == "DBID":
                local_dbid = value
            elif child.get("id") == "id" and child.tag in {"unsigned", "large", "integer"}:
                local_uid = value
            elif child.get("id") in {container.get("id"), "db_unique_id"} and child.tag in {
                "large", "unsigned", "integer"
            }:
                local_large = value
        if local_dbid or local_uid or local_large:
            return local_dbid, local_uid, local_large

    # Some files keep the identity directly on the file record.
    for child in record:
        value = xml_value(child)
        if child.get("id") == "DBID":
            dbid = value
        elif child.get("id") in {"uid", "unique_id", "duni", "db_unique_id"}:
            uid = value
        # Direct competition/nation keys are kept by record_identity() with
        # their field name instead of being mislabeled as a large ID.
    return dbid, uid, large_id


def record_identity(record: ET.Element, occurrence: int = 1) -> str:
    file_type = first_direct_value(record, "file_type") or "<no-file-type>"
    dbid, uid, large_id = _identity_reference(record)
    parts = []
    if dbid is not None:
        parts.append(f"DBID={dbid}")
    if uid is not None:
        parts.append(f"uid={uid}")
    if large_id is not None:
        parts.append(f"large={large_id}")

    # Keep direct record keys such as a nation database id when not represented
    # by a nested DB-reference record.
    for code in ("nation", "competition", "uid", "unique_id", "duni"):
        value = first_direct_value(record, code)
        if value is not None and not any(part.endswith("=" + value) for part in parts):
            parts.append(f"{code}={value}")

    if not parts:
        # Stable within a file; duplicate/anonymous rows are explicitly visible
        # in the diff rather than being falsely merged.
        parts.append(f"anonymous#{occurrence}")
    return f"{file_type}|" + "|".join(parts)


def editor_records(root: ET.Element) -> list[ET.Element]:
    files_list = next((child for child in root
                       if child.tag == "list" and child.get("id") == "files"), None)
    if files_list is not None:
        return [child for child in files_list if child.tag == "record"]
    # Some valid editor fragments (and config/debug files) have no files list.
    return [root] if root.tag == "record" else []


def stable_item_key(record: ET.Element, index: int) -> str:
    dbid, uid, large_id = _identity_reference(record)
    if dbid is not None:
        return f"DBID={dbid}"
    if uid is not None:
        return f"uid={uid}"
    if large_id is not None:
        return f"large={large_id}"
    for code in ("id", "uid", "unique_id", "duni", "DBID", "nation", "competition"):
        value = first_direct_value(record, code)
        if value is not None:
            return f"{code}={value}"
    return str(index)


def compact_element(element: ET.Element) -> dict[str, Any]:
    """Convert an XML element to the documented generator tree-spec shape."""
    result: dict[str, Any] = {"tag": element.tag}
    if element.get("id") is not None:
        result["id"] = element.get("id")
    if element.get("value") is not None:
        result["value"] = element.get("value")
    extra_attrs = {key: value for key, value in element.attrib.items()
                   if key not in {"id", "value"}}
    if extra_attrs:
        result["attrs"] = extra_attrs
    text = (element.text or "").strip()
    if text:
        result["text"] = text
    if list(element):
        result["children"] = [compact_element(child) for child in element]
    return result


def safe_stem(value: str) -> str:
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .")
    return value or "editor-data"


def path_fingerprint(path: str | Path) -> str:
    return hashlib.sha1(str(Path(path).resolve()).encode("utf-8")).hexdigest()[:8]
