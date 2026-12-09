#!/usr/bin/env python3
"""Build a new FM24 editor DBC/FM F archive directly from editor-data XML.

This is a from-zero counterpart to the existing edit/replay routes: it does
not open an existing DBC, and does not patch an existing archive.  Field IDs
are resolved against the observed 403-entry codec vocabulary and the editor
schema; unknown IDs are rejected (there is deliberately no raw-ID fallback).
All generated files are restricted to this workspace.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
REPORTS = ROOT / "reports"
TABLES_PATH = REPORTS / "editor_gen" / "replicate" / "codec_tables.json"
PRESET_MAP_PATH = REPORTS / "editor_presets" / "preset_field_map.json"
SCHEMA_PATH = REPORTS / "editor_schema" / "master.json"
DEFAULT_WORK = REPORTS / "editor_gen" / "xml2dbc"
DEFAULT_FMF = REPORTS / "editor_fmf" / "generated" / "xml2dbc"

for candidate in (SCRIPTS, ROOT / "tools" / "python"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

from modding_decode_dbc import obtain_payload, parse_payload  # noqa: E402
from modding_encode_dbc import (  # noqa: E402
    build_dbc,
    encode_payload,
    encode_value,
    record_tree_equal,
)
from modding_editor_fmf_crypto import decrypt_body, parse_archive  # noqa: E402

# XML scalar tag -> exact DBC representation.  0x11/0x12/etc. are game-side
# compact encodings; editor XML does not declare enough context to select them.
SCALAR_TYPES: dict[str, tuple[str, str]] = {
    "null": ("0x00", "null"),
    "integer": ("0x01", "int32"),
    "unsigned": ("0x02", "uint32"),
    "boolean": ("0x03", "boolean"),
    "large": ("0x0f", "uint64_large_candidate"),
    "unsigned_large": ("0x15", "uint32_large_candidate"),
    "float": ("0x19", "float32"),
    "real": ("0x19", "float32"),
    "string": ("0x1a", "utf8_string"),
    "date": ("0x20", "opaque4_type20_unresolved"),
}
FIXED_VALUE_WIDTH = {
    "0x00": 0, "0x01": 4, "0x02": 4, "0x03": 1, "0x0f": 8,
    "0x15": 4, "0x19": 4, "0x20": 4,
}


class Xml2DbcError(ValueError):
    """Invalid XML, unsupported type, unsafe field mapping, or failed roundtrip."""


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _four_byte_code(value: str) -> str | None:
    try:
        raw = value.encode("latin-1")
    except UnicodeEncodeError:
        return None
    if len(raw) != 4 or any(byte < 0x20 or byte > 0x7e for byte in raw):
        return None
    if 0x01 in raw:
        return None
    return raw.decode("latin-1")


class FieldMap:
    """Observed mappings plus conservative schema 4CC reverse aliases.

    The codec vocabulary is authoritative where it has an observation.  The
    schema fallback applies only to a four-byte schema field ID and uses the
    documented reversed-code convention.  Preset-field semantics are loaded
    for cross-reference/reporting, but are a separate field namespace and are
    never mistaken for editor XML IDs.
    """
    def __init__(self, tables: dict[str, Any], preset_map: dict[str, Any],
                 schema: dict[str, Any]):
        direct = tables.get("id_to_code")
        reverse = tables.get("code_to_id")
        if not isinstance(direct, dict) or not isinstance(reverse, dict):
            raise Xml2DbcError("codec_tables.json lacks id_to_code/code_to_id")
        if len(direct) != 403:
            raise Xml2DbcError(f"expected 403 observed codec mappings, found {len(direct)}")
        if len(set(direct.values())) != len(direct):
            raise Xml2DbcError("codec_tables.json is not one-to-one")
        self.observed = {str(k): str(v) for k, v in direct.items()}
        self.code_to_id = {str(k): str(v) for k, v in reverse.items()}
        self.schema_fields = schema.get("field_codes", {})
        if not isinstance(self.schema_fields, dict):
            raise Xml2DbcError("schema master.json lacks field_codes")
        self.preset_codes = preset_map.get("new_field_mappings_by_code", {})
        if not isinstance(self.preset_codes, dict):
            self.preset_codes = {}
        self.schema_reverse: dict[str, str] = {}
        ambiguous_schema_codes = 0
        for xml_id in self.schema_fields:
            if xml_id in self.observed:
                continue
            candidate = _four_byte_code(str(xml_id)[::-1])
            if candidate is None:
                continue
            # If a code is already observed for another XML ID, do not guess
            # that these spellings are aliases; require an explicit mapping.
            if candidate in self.code_to_id:
                ambiguous_schema_codes += 1
                continue
            self.schema_reverse[str(xml_id)] = candidate
            self.code_to_id[candidate] = str(xml_id)
        self.stats = {
            "observed_codec_pairs": len(self.observed),
            "schema_field_codes": len(self.schema_fields),
            "schema_reverse_candidates": len(self.schema_reverse),
            "schema_reverse_ambiguous_rejected": ambiguous_schema_codes,
            "preset_semantic_codes": len(self.preset_codes),
            "preset_codes_intersect_observed_wire_codes": len(
                set(self.preset_codes) & set(self.code_to_id)),
            "preset_codes_intersect_schema_ids": len(
                set(self.preset_codes) & set(self.schema_fields)),
            "direct_field_ids_used": 0,
            "schema_reverse_field_ids_used": 0,
            "unmapped_ids_rejected": [],
        }

    def code_for(self, xml_id: str, context: str) -> str:
        if xml_id in self.observed:
            self.stats["direct_field_ids_used"] += 1
            return self.observed[xml_id]
        candidate = self.schema_reverse.get(xml_id)
        if candidate is not None:
            self.stats["schema_reverse_field_ids_used"] += 1
            return candidate
        if len(self.stats["unmapped_ids_rejected"]) < 100:
            self.stats["unmapped_ids_rejected"].append({"id": xml_id, "context": context})
        raise Xml2DbcError(
            f"unmapped XML field id {xml_id!r} at {context}; refusing raw-ID fallback. "
            "Add a verified mapping to the source vocabulary/schema before encoding."
        )


def _scalar_text(elem: ET.Element) -> str:
    if "value" in elem.attrib:
        return elem.attrib["value"]
    return (elem.text or "").strip()


def _string_text(elem: ET.Element) -> str:
    if "value" in elem.attrib:
        return elem.attrib["value"]
    return elem.text or ""


def _integer(elem: ET.Element, label: str) -> int:
    text = _scalar_text(elem)
    try:
        return int(text, 10)
    except ValueError as exc:
        raise Xml2DbcError(f"invalid {label} value {text!r} at id={elem.get('id')!r}") from exc


def _date_to_u32(elem: ET.Element) -> int:
    try:
        year = int(elem.get("year", "0"), 10)
        month = int(elem.get("month", "0"), 10)
        day = int(elem.get("day", "0"), 10)
        hhmm = int(elem.get("time", "0") or "0", 10)
    except ValueError as exc:
        raise Xml2DbcError(f"invalid date attributes at id={elem.get('id')!r}: {elem.attrib}") from exc
    if not 1 <= year <= 32767:
        raise Xml2DbcError(f"date year outside the packed range: {year}")
    try:
        import datetime
        actual = datetime.date(year, month, day)
    except ValueError as exc:
        raise Xml2DbcError(f"invalid calendar date {year:04d}-{month:02d}-{day:02d}") from exc
    if hhmm == 0:
        time_code = 0
    else:
        hour, minute = divmod(hhmm, 100)
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise Xml2DbcError(f"invalid HHMM time {hhmm}")
        minutes = hour * 60 + minute
        delta = minutes - 345
        if delta < 0 or delta % 15:
            raise Xml2DbcError(f"time {hhmm:04d} is not representable in 15-minute slots from 05:45")
        time_code = delta // 15
        # Code zero is the editor's special 00:00 sentinel, not 05:45.
        if time_code == 0:
            raise Xml2DbcError("05:45 collides with the date wire's 00:00 sentinel")
    doy = actual.timetuple().tm_yday
    packed = ((2 * year) << 16) | (doy << 8) | time_code
    if not 0 <= packed <= 0xFFFFFFFF:
        raise Xml2DbcError(f"packed date exceeds u32: {elem.attrib}")
    return packed


def _date_from_u32(value: int) -> tuple[int, int, int, int]:
    high = value >> 16
    year = high >> 1
    doy = ((high & 1) << 16 | (value & 0xFFFF)) >> 8
    time_code = value & 0xFF
    import datetime
    try:
        actual = datetime.date(year, 1, 1) + datetime.timedelta(days=doy - 1)
    except ValueError as exc:
        raise Xml2DbcError(f"invalid packed date year/day: {year}/{doy}") from exc
    if time_code == 0:
        hhmm = 0
    else:
        minutes = time_code * 15 + 345
        hhmm = (minutes // 60) * 100 + minutes % 60
    return actual.year, actual.month, actual.day, hhmm


def _value_node(elem: ET.Element, field_map: FieldMap, stats: Counter[str],
                context: str) -> dict[str, Any]:
    if elem.tag == "record":
        stats["record"] += 1
        fields = [_field_node(child, field_map, stats, f"{context}/{child.tag}")
                  for child in elem]
        return {"wire_type": "0x0a", "type_name": "record",
                "field_count": len(fields), "fields": fields}
    if elem.tag == "list":
        stats["list"] += 1
        items = [_value_node(child, field_map, stats, f"{context}/{child.tag}")
                 for child in elem]
        return {"wire_type": "0x0b", "type_name": "list",
                "item_count": len(items), "items": items}
    if elem.tag not in SCALAR_TYPES:
        raise Xml2DbcError(
            f"unsupported XML scalar tag <{elem.tag}> at {context}; supported: "
            f"{', '.join(sorted(SCALAR_TYPES))}"
        )
    wire_type, type_name = SCALAR_TYPES[elem.tag]
    node: dict[str, Any] = {"wire_type": wire_type, "type_name": type_name,
                            "xml_tag": elem.tag}
    if elem.tag == "null":
        pass
    elif elem.tag == "boolean":
        text = _scalar_text(elem).lower()
        if text not in ("true", "false", "1", "0"):
            raise Xml2DbcError(f"invalid boolean {text!r} at {context}")
        node["value"] = text in ("true", "1")
    elif elem.tag == "integer":
        value = _integer(elem, "integer")
        if not -(1 << 31) <= value < (1 << 31):
            raise Xml2DbcError(f"int32 overflow {value} at {context}")
        node["value"] = value
    elif elem.tag == "unsigned":
        value = _integer(elem, "unsigned")
        if not 0 <= value <= 0xFFFFFFFF:
            raise Xml2DbcError(f"uint32 overflow {value} at {context}")
        node["value"] = value
    elif elem.tag == "large":
        value = _integer(elem, "large")
        if not 0 <= value <= 0xFFFFFFFFFFFFFFFF:
            raise Xml2DbcError(f"uint64 overflow {value} at {context}")
        node["value"] = value
    elif elem.tag == "unsigned_large":
        value = _integer(elem, "unsigned_large")
        if not 0 <= value <= 0xFFFFFFFF:
            raise Xml2DbcError(f"unsigned_large/u32 overflow {value} at {context}")
        node["value"] = value
    elif elem.tag in ("float", "real"):
        try:
            value = float(_scalar_text(elem))
            raw = struct.pack("<f", value)
            value = struct.unpack("<f", raw)[0]
        except (ValueError, OverflowError, struct.error) as exc:
            raise Xml2DbcError(f"invalid float {elem.attrib} at {context}") from exc
        if not math.isfinite(value):
            raise Xml2DbcError(f"non-finite float is not supported at {context}")
        node["value"] = value
    elif elem.tag == "string":
        value = _string_text(elem)
        encoded = value.encode("utf-8", errors="strict")
        if len(encoded) > 0xFFFFFFFF:
            raise Xml2DbcError(f"UTF-8 string too long at {context}")
        node["value"] = value
        node["byte_length"] = len(encoded)
    elif elem.tag == "date":
        packed = _date_to_u32(elem)
        node["raw_hex"] = struct.pack("<I", packed).hex()
        node["xml_date"] = {key: int(elem.get(key, "0") or "0", 10)
                             for key in ("year", "month", "day", "time")}
    stats[elem.tag] += 1
    return node


def _field_node(elem: ET.Element, field_map: FieldMap, stats: Counter[str],
                context: str) -> dict[str, Any]:
    xml_id = elem.get("id")
    if xml_id is None:
        raise Xml2DbcError(f"record field <{elem.tag}> has no id at {context}")
    code = field_map.code_for(xml_id, context)
    code_bytes = code.encode("latin-1")
    if len(code_bytes) != 4:
        raise Xml2DbcError(f"resolved field code is not four bytes: id={xml_id!r} code={code!r}")
    value = _value_node(elem, field_map, stats, f"{context}[{xml_id}]")
    return {"field_code_raw": code, "field_code_hex": code_bytes.hex(), "value": value}


def xml_to_decoded(root: ET.Element, field_map: FieldMap) -> tuple[dict[str, Any], Counter[str]]:
    if root.tag != "record":
        raise Xml2DbcError("editor-data XML root must be <record>")
    files = [child for child in root if child.tag == "list" and child.get("id") == "files"]
    db_changes = [child for child in root if child.tag == "list" and child.get("id") == "db_changes"]
    if len(files) != 1:
        raise Xml2DbcError(f"expected exactly one root <list id=\"files\">, found {len(files)}")
    if len(db_changes) > 1:
        raise Xml2DbcError(f"expected at most one root db_changes list, found {len(db_changes)}")
    files_elem = files[0]
    db_elem = db_changes[0] if db_changes else None
    if any(item.tag != "record" for item in files_elem):
        raise Xml2DbcError("every <files> list item must be a <record>")

    stats: Counter[str] = Counter()
    file_value = _value_node(files_elem, field_map, stats, "/record/list[files]")
    before: list[dict[str, Any]] = []
    after: list[dict[str, Any]] = []
    files_index = list(root).index(files_elem)
    root_items: list[tuple[int, dict[str, Any]]] = []
    for index, child in enumerate(root):
        if child is files_elem or child is db_elem:
            continue
        field = _field_node(child, field_map, stats, f"/record/{child.tag}[{child.get('id')}]")
        field["offset"] = index
        (before if index < files_index else after).append(field)
    self_field = {
        "field_code_raw": "self", "field_code_hex": b"self".hex(),
        "offset": files_index, "value": file_value,
    }
    before.append(self_field) if files_index >= 0 else None
    before.sort(key=lambda item: int(item.get("offset", 0)))
    for index, field in enumerate(after):
        field["offset"] = index

    rows: list[dict[str, Any]] = []
    if db_elem is not None:
        for row_index, row_elem in enumerate(db_elem):
            if row_elem.tag != "record":
                raise Xml2DbcError(f"db_changes item {row_index} is <{row_elem.tag}>, expected <record>")
            row_fields = [_field_node(child, field_map, stats,
                                      f"/record/list[db_changes]#{row_index}/{child.tag}")
                          for child in row_elem]
            rows.append({"index": row_index, "offset": 0,
                         "field_count": len(row_fields), "fields": row_fields})

    decoded = {
        "header": {
            "root_count_or_version_word": 1,
            "magic": "chcd", "record_count_marker": "0x18",
            "announced_db_change_count": len(rows), "reserved_u32": 0,
        },
        "root_prefix_indices": [],
        "root_properties_before_files": before,
        "file_records": file_value["items"],
        "root_properties_after_files": after,
        "db_changes_table": {
            "count_word_offset": 0, "record_count": len(rows),
            "record_field_count_histogram": dict(
                sorted(Counter(str(row["field_count"]) for row in rows).items())),
            "records": rows,
        },
        "source": {},
    }
    return decoded, stats


def _wire_value_signature(node: dict[str, Any]) -> tuple[Any, ...]:
    wire_type = node.get("wire_type")
    if wire_type == "0x0a":
        fields = node.get("fields", [])
        return (wire_type, tuple(_wire_field_signature(field) for field in fields))
    if wire_type == "0x0b":
        return (wire_type, tuple(_wire_value_signature(item) for item in node.get("items", [])))
    if wire_type == "0x20":
        return (wire_type, str(node.get("raw_hex", "")).lower())
    if wire_type in ("0x04", "0x0d", "0x20"):
        return (wire_type, str(node.get("raw_hex", "")).lower())
    if wire_type == "0x19":
        return (wire_type, struct.pack("<f", float(node["value"])).hex())
    if wire_type == "0x1a":
        value = node.get("value")
        if isinstance(value, dict):
            return (wire_type, value.get("raw_hex"))
        return (wire_type, str(value).encode("utf-8").hex())
    return (wire_type, node.get("value"))


def _wire_field_signature(field: dict[str, Any]) -> tuple[str, tuple[Any, ...]]:
    code_hex = field.get("field_code_hex")
    if not code_hex:
        code_hex = str(field.get("field_code_raw", "")).encode("latin-1").hex()
    return str(code_hex).lower(), _wire_value_signature(field["value"])


def semantic_signature(decoded: dict[str, Any]) -> tuple[Any, ...]:
    """Compare XML meaning in wire-code identity, not formatting or aliases."""
    return (
        tuple(_wire_field_signature(x) for x in decoded.get("root_properties_before_files", [])),
        tuple(_wire_field_signature(x) for x in decoded.get("root_properties_after_files", [])),
        tuple(_wire_field_signature({
            "field_code_hex": "", "field_code_raw": "", "value": item
        }) for item in decoded.get("file_records", [])),
        tuple(tuple(_wire_field_signature(field) for field in row.get("fields", []))
              for row in decoded.get("db_changes_table", {}).get("records", [])),
    )


def semantic_diff(expected: dict[str, Any], actual: dict[str, Any]) -> dict[str, Any]:
    left = semantic_signature(expected)
    right = semantic_signature(actual)
    return {
        "equal": left == right,
        "expected_signature_sha256": hashlib.sha256(repr(left).encode("utf-8")).hexdigest(),
        "actual_signature_sha256": hashlib.sha256(repr(right).encode("utf-8")).hexdigest(),
        "difference_count": 0 if left == right else 1,
        "comparison": "ordered XML field/value tree projected to 4-byte wire-code identity; float32 bits, UTF-8 bytes, date raw-u32 and scalar wire types are exact",
    }


def _iter_values(value: dict[str, Any], path: str = ""):
    yield path, value
    if value.get("wire_type") == "0x0a":
        for field in value.get("fields", []):
            yield from _iter_values(field["value"], f"{path}/{field.get('field_code_raw', '')}")
    elif value.get("wire_type") == "0x0b":
        for index, item in enumerate(value.get("items", [])):
            yield from _iter_values(item, f"{path}[{index}]")


def type_evidence(decoded: dict[str, Any], source_stats: Counter[str]) -> dict[str, Any]:
    values: list[tuple[str, dict[str, Any]]] = []
    for field in decoded.get("root_properties_before_files", []):
        values.extend(_iter_values(field["value"], field.get("field_code_raw", "")))
    for field in decoded.get("root_properties_after_files", []):
        values.extend(_iter_values(field["value"], field.get("field_code_raw", "")))
    for index, record in enumerate(decoded.get("file_records", [])):
        values.extend(_iter_values(record, f"files[{index}]"))
    for row_index, row in enumerate(decoded.get("db_changes_table", {}).get("records", [])):
        for field in row.get("fields", []):
            values.extend(_iter_values(field["value"], f"db_changes[{row_index}]/{field.get('field_code_raw', '')}"))
    by_tag: dict[str, dict[str, Any]] = {}
    for path, node in values:
        wire_type = node.get("wire_type")
        tag = node.get("xml_tag")
        if tag not in SCALAR_TYPES:
            continue
        # Prefer a non-ASCII UTF-8 example so the evidence proves byte-length
        # and encoding behavior rather than merely showing an ASCII string.
        if tag in by_tag:
            prior = by_tag[tag]
            candidate_text = node.get("value") if tag == "string" else None
            prior_text = prior.get("value") if tag == "string" else None
            if not (tag == "string" and isinstance(candidate_text, str)
                    and any(ord(ch) > 127 for ch in candidate_text)
                    and not (isinstance(prior_text, str)
                             and any(ord(ch) > 127 for ch in prior_text))):
                continue
        if wire_type == "0x1a":
            raw_len = len(str(node.get("value", "")).encode("utf-8"))
            width = 4 + raw_len
            value = node.get("value")
        elif wire_type == "0x20":
            raw_len = 4
            width = 4
            value = {"xml_date": node.get("xml_date"), "packed_u32_le_hex": node.get("raw_hex")}
        else:
            raw_len = FIXED_VALUE_WIDTH.get(wire_type, 0)
            width = raw_len
            value = node.get("value")
        encoded = encode_value(node)
        by_tag[tag] = {
            "sample_path": path,
            "wire_type": wire_type,
            "value": value,
            "payload_width_bytes_excluding_marker_and_type": width,
            "encoded_value_bytes_including_marker_type": len(encoded),
            "xml_occurrences_in_source": source_stats.get(tag, 0),
        }
    return by_tag


def make_small_fixture() -> str:
    """A new four-entity competition-shaped document used for from-zero QA."""
    return '''<?xml version="1.0" encoding="utf-8"?>
<record>
  <string id="author" value="xml2dbc self-test" />
  <list id="files">
    <record>
      <string id="file_type" value="competition" />
      <integer id="DBID" value="131126" />
      <unsigned id="id" value="4294967295" />
      <large id="competition" value="8599600606880459568" />
      <string id="name" value="国际邀请赛 – UTF-8 足球🏆" />
      <boolean id="comp_inactive" value="false" />
      <float id="perc" value="45.000000" />
      <date id="start_date" year="2024" month="2" day="29" time="2045" />
      <record id="value">
        <unsigned_large id="competition" value="4000000000" />
        <integer id="Apat" value="17" />
        <real id="cash" value="100000.000000" />
      </record>
      <list id="division_levels">
        <record>
          <large id="competition" value="563181881786422" />
          <integer id="division_level_required" value="1" />
          <list id="verf"><string value="24.4.2" /></list>
        </record>
      </list>
    </record>
    <record>
      <string id="file_type" value="stage" />
      <integer id="DBID" value="200000101" />
      <large id="competition" value="8599600606880459568" />
      <integer id="number_teams" value="20" />
      <boolean id="check_clashes" value="true" />
    </record>
    <record>
      <string id="file_type" value="nation" />
      <integer id="DBID" value="110" />
      <integer id="nation" value="110" />
      <string id="name" value="Côte d’Ivoire" />
    </record>
    <record>
      <string id="file_type" value="stadium" />
      <integer id="DBID" value="23318212" />
      <integer id="capc" value="48000" />
      <boolean id="exis" value="true" />
      <boolean id="seat" value="true" />
    </record>
  </list>
  <integer id="version" value="3569" />
  <boolean id="beta" value="false" />
  <string id="description" value="from-zero nested-record test" />
  <null id="continent_rule_group" />
  <list id="verf"><string value="24.4.2" /></list>
  <list id="db_changes">
    <record>
      <integer id="database_table_type" value="10" />
      <large id="db_unique_id" value="8599600606880459568" />
      <unsigned id="property" value="1315861616" />
      <record id="new_value">
        <unsigned id="id" value="1668246896" />
        <integer id="value" value="1" />
      </record>
      <integer id="version" value="3569" />
      <integer id="db_random_id" value="848684353" />
    </record>
  </list>
</record>
'''


def _under_workspace(path: Path) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(ROOT.resolve())
    except ValueError as exc:
        raise Xml2DbcError(f"output path must remain inside workspace: {resolved}") from exc
    return resolved


def _safe_component(value: str) -> str:
    value = value.strip()
    if not value or value in (".", "..") or any(c in value for c in ("/", "\\", "\x00")):
        raise Xml2DbcError(f"unsafe output/root name {value!r}")
    return value


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _check_map_and_xml(xml_path: Path, field_map: FieldMap) -> tuple[ET.Element, dict[str, Any], Counter[str]]:
    root = ET.parse(xml_path).getroot()
    decoded, type_counts = xml_to_decoded(root, field_map)
    return root, decoded, type_counts


def _emit_fmf(decoded: dict[str, Any], source_types: Counter[str], field_map: FieldMap,
              xml_path: Path, name: str, fmf_path: Path, work: Path,
              zstd_level: int = 10) -> dict[str, Any]:
    fmf_path = _under_workspace(fmf_path)
    generated_root = (REPORTS / "editor_fmf" / "generated").resolve()
    try:
        fmf_path.relative_to(generated_root)
    except ValueError as exc:
        raise Xml2DbcError(f"FMF output must be under {generated_root}") from exc
    work = _under_workspace(work)
    work.mkdir(parents=True, exist_ok=True)
    # Persist dbc_decoded JSON first, then have the encoder consume the file.
    decoded_json_path = work / "dbc_decoded.json"
    _write_json(decoded_json_path, decoded)
    decoded = read_json(decoded_json_path)
    stage = work / "stage"
    stage.mkdir(parents=True, exist_ok=True)
    dbc_name = f"{name}.dbc"
    dbc_path = stage / dbc_name
    payload = encode_payload(decoded)
    dbc_bytes, dbc_report = build_dbc(decoded, payload, False, zstd_level)
    dbc_path.write_bytes(dbc_bytes)

    # Re-open the just-built DBC before it is put into an archive.
    first_payload, _ = obtain_payload(dbc_path)
    pre_fmf_decoded, pre_reader = parse_payload(first_payload, dbc_name)
    if pre_reader.pos != len(first_payload) or not record_tree_equal(decoded, pre_fmf_decoded):
        raise Xml2DbcError("encoded DBC failed its own decode/tree-equality check")
    if semantic_signature(decoded) != semantic_signature(pre_fmf_decoded):
        raise Xml2DbcError("XML semantic projection differs after DBC decode")

    fmf_path.parent.mkdir(parents=True, exist_ok=True)
    writer = SCRIPTS / "modding_editor_fmf_write.py"
    command = [
        sys.executable, "-I", str(writer), "--input-dir", str(stage),
        "--output", str(fmf_path), "--root-name", name, "--generate-aom",
    ]
    completed = subprocess.run(command, cwd=ROOT, text=True, encoding="utf-8",
                               errors="replace", capture_output=True)
    if completed.returncode:
        raise Xml2DbcError(
            f"FMF writer failed ({completed.returncode}):\n{completed.stdout}\n{completed.stderr}"
        )

    parsed_archive = parse_archive(fmf_path)
    dbc_members: list[tuple[dict[str, Any], bytes]] = []
    for record, envelope, body in parsed_archive["entries"]:
        if record["path"].lower().endswith(".dbc"):
            plain = decrypt_body(envelope, body)
            dbc_members.append((record, plain))
    if len(dbc_members) != 1:
        raise Xml2DbcError(f"expected exactly one decrypted DBC member, found {len(dbc_members)}")
    member_record, decrypted_bytes = dbc_members[0]
    extracted_path = work / "decrypted" / Path(member_record["path"]).name
    extracted_path.parent.mkdir(parents=True, exist_ok=True)
    extracted_path.write_bytes(decrypted_bytes)
    if decrypted_bytes != dbc_bytes:
        raise Xml2DbcError("FMF decrypted DBC bytes differ from staged DBC")

    final_payload, _ = obtain_payload(extracted_path)
    final_decoded, reader = parse_payload(final_payload, extracted_path.name)
    redecoded_json_path = work / "dbc_redecoded.json"
    _write_json(redecoded_json_path, final_decoded)
    tree_equal = record_tree_equal(decoded, final_decoded)
    wire_diff = semantic_diff(decoded, final_decoded)
    if reader.pos != len(final_payload) or not tree_equal or not wire_diff["equal"]:
        raise Xml2DbcError(
            f"FMF self-decrypt/decode failed: consumed={reader.pos}/{len(final_payload)}, "
            f"tree_equal={tree_equal}, wire_diff={wire_diff['difference_count']}"
        )
    expected_wire_counts: Counter[int] = Counter()
    tag_to_wire = {tag: int(wire, 16) for tag, (wire, _) in SCALAR_TYPES.items()}
    tag_to_wire.update({"record": 0x0a, "list": 0x0b})
    for tag, count in source_types.items():
        expected_wire_counts[tag_to_wire[tag]] += count
    if expected_wire_counts != reader.type_counts:
        raise Xml2DbcError(
            f"type-count mismatch after decode: XML={dict(expected_wire_counts)}, "
            f"DBC={dict(reader.type_counts)}"
        )
    # Rebuild XML with the existing shared read-side vocabulary and compare
    # it semantically to the original XML (not by raw wire width: game output
    # uses compact 0x11/0x12 encodings that XML alone cannot always select).
    fmedit = __import__("fmedit")
    editor_diff = __import__("editor_diff")
    read_tables = fmedit.load_codec_tables()
    # Teach only the locally validated, collision-free schema-derived aliases
    # to the XML reconstruction side; the source vocabulary file stays read-only.
    read_tables["code_to_id"].update({
        code: xml_id for xml_id, code in field_map.schema_reverse.items()
    })
    read_stats = {"unknown_codes": []}
    rebuilt_root = fmedit.wire_to_xml(final_decoded, read_tables, read_stats)
    # fmedit's standard XML serializer places document metadata after <files>.
    # A from-zero input may legally put root fields before it, so restore those
    # decoded fields here for a genuinely order-independent root conversion.
    before_fields = [field for field in final_decoded.get("root_properties_before_files", [])
                     if field.get("field_code_raw") != "self"]
    for insert_at, field in enumerate(before_fields):
        code = field.get("field_code_raw", "")
        xml_id = read_tables.get("code_to_id", {}).get(code)
        if xml_id is None:
            xml_id = code[::-1].rstrip(".")
            read_stats["unknown_codes"].append(code)
        element = fmedit._wire_value_to_elem(field["value"], xml_id, read_tables, read_stats)
        rebuilt_root.insert(insert_at, element)
    if read_stats["unknown_codes"]:
        raise Xml2DbcError(f"read-side field-code map missed output codes: {read_stats['unknown_codes'][:10]}")
    rebuilt_path = work / "rebuilt.xml"
    ET.indent(rebuilt_root, space="  ")
    ET.ElementTree(rebuilt_root).write(rebuilt_path, encoding="utf-8",
                                       xml_declaration=True, short_empty_elements=True)
    xml_diff = editor_diff.diff_files(xml_path, rebuilt_path)
    diff_summary = xml_diff["summary"]
    zero_diff = all(diff_summary[key] == 0 for key in
                    ("added_records", "removed_records", "changed_records", "changed_fields"))
    diff_path = work / "semantic-diff.json"
    markdown_path = work / "semantic-diff.md"
    _write_json(diff_path, xml_diff)
    markdown_path.write_text(editor_diff.render_markdown(xml_diff), encoding="utf-8")
    if not zero_diff:
        raise Xml2DbcError(f"XML semantic diff is not zero: {diff_summary}")

    writer_manifest_path = fmf_path.with_suffix(fmf_path.suffix + ".verification.json")
    writer_manifest = read_json(writer_manifest_path)
    evidence = type_evidence(decoded, source_types)
    return {
        "source_xml": str(xml_path),
        "source_xml_sha256": hashlib.sha256(xml_path.read_bytes()).hexdigest(),
        "dbc_path": str(dbc_path), "dbc_size": len(dbc_bytes),
        "dbc_sha256": hashlib.sha256(dbc_bytes).hexdigest(),
        "dbc_payload_size": len(payload), "dbc_payload_sha256": hashlib.sha256(payload).hexdigest(),
        "fmf_path": str(fmf_path), "fmf_size": fmf_path.stat().st_size,
        "fmf_sha256": hashlib.sha256(fmf_path.read_bytes()).hexdigest(),
        "decrypted_dbc_path": str(extracted_path),
        "redecoded_json_path": str(redecoded_json_path),
        "decrypted_dbc_byte_exact": decrypted_bytes == dbc_bytes,
        "archive_member_count": parsed_archive["entry_count"],
        "writer_verification": writer_manifest.get("verification", {}),
        "dbc_container_report": dbc_report,
        "fully_consumed": reader.pos == len(final_payload),
        "decoded_wire_tree_equal": tree_equal,
        "wire_tree_self_consistency": wire_diff,
        "rebuilt_xml_path": str(rebuilt_path),
        "semantic_diff": {
            "zero_differences": zero_diff,
            "summary": diff_summary,
            "json": str(diff_path), "markdown": str(markdown_path),
            "comparator": "scripts/editor_diff.py diff_files (existing, unmodified)",
        },
        "xml_wire_type_counts": dict(sorted(source_types.items())),
        "decoded_wire_type_counts": {f"0x{k:02x}": v for k, v in sorted(reader.type_counts.items())},
        "type_fidelity_examples": evidence,
        "file_record_count": len(decoded.get("file_records", [])),
        "db_change_count": decoded["db_changes_table"]["record_count"],
        "max_nesting_depth": reader.max_depth_seen,
        "game_or_editor_load_tested": False,
    }


def _load_map() -> FieldMap:
    return FieldMap(read_json(TABLES_PATH), read_json(PRESET_MAP_PATH), read_json(SCHEMA_PATH))


def convert(input_xml: Path, name: str | None = None, output_fmf: Path | None = None,
            work_dir: Path | None = None, zstd_level: int = 10) -> dict[str, Any]:
    input_xml = input_xml.resolve(strict=True)
    if not input_xml.is_file():
        raise Xml2DbcError(f"input is not a regular file: {input_xml}")
    name = _safe_component(name or input_xml.stem)
    safe_name = re.sub(r"[^\w.-]+", "_", name, flags=re.UNICODE).strip("._") or "xml2dbc"
    work = work_dir or (DEFAULT_WORK / safe_name)
    output_fmf = output_fmf or (DEFAULT_FMF / f"{safe_name}.fmf")
    work = _under_workspace(work)
    output_fmf = _under_workspace(output_fmf)
    field_map = _load_map()
    root, decoded, source_types = _check_map_and_xml(input_xml, field_map)
    result = _emit_fmf(decoded, source_types, field_map, input_xml, name,
                       output_fmf, work, zstd_level)
    result["mapping"] = field_map.stats
    result["mapping_sources"] = {
        "codec_tables": str(TABLES_PATH), "preset_field_map": str(PRESET_MAP_PATH),
        "schema_master": str(SCHEMA_PATH),
        "policy": "exact observed codec map first; schema 4CC reversed-code alias second; otherwise reject",
        "preset_map_role": "semantic cross-reference only; its preset code namespace is not treated as XML IDs",
    }
    result["xml_root_tag"] = root.tag
    result["report_path"] = str(work / "xml2dbc-report.json")
    _write_json(work / "xml2dbc-report.json", result)
    return result


def run_small_selftest(fmf_override: Path | None = None) -> dict[str, Any]:
    name = "xml2dbc-from-zero-competition-selftest"
    work = DEFAULT_WORK / name
    work.mkdir(parents=True, exist_ok=True)
    source = work / "source.xml"
    source.write_text(make_small_fixture(), encoding="utf-8")
    field_map = _load_map()
    root, decoded, source_types = _check_map_and_xml(source, field_map)
    # Fail closed for IDs outside the observed vocabulary and master schema.
    try:
        field_map.code_for("xml2dbc_unmapped_probe", "/self-test")
    except Xml2DbcError as exc:
        if "refusing raw-ID fallback" not in str(exc):
            raise
    else:
        raise Xml2DbcError("unknown-field policy test unexpectedly accepted an unmapped ID")
    output_fmf = fmf_override or (DEFAULT_FMF / f"{name}.fmf")
    result = _emit_fmf(decoded, source_types, field_map, source, name,
                       output_fmf, work)
    result["mapping"] = field_map.stats
    result["mapping_sources"] = {
        "codec_tables": str(TABLES_PATH), "preset_field_map": str(PRESET_MAP_PATH),
        "schema_master": str(SCHEMA_PATH),
        "policy": "exact observed codec map first; schema 4CC reversed-code alias second; otherwise reject",
        "preset_map_role": "semantic cross-reference only; its preset code namespace is not treated as XML IDs",
    }
    result["fixture_entities"] = ["competition", "stage", "nation", "stadium"]
    result["fixture_unknown_id_rejected"] = True
    result["leap_day_codec_test"] = {}
    leap = ET.fromstring('<date year="2024" month="2" day="29" time="2045"/>')
    packed = _date_to_u32(leap)
    result["leap_day_codec_test"] = {
        "input": {k: int(v) for k, v in leap.attrib.items()},
        "packed_u32_hex": f"{packed:08x}",
        "decoded": dict(zip(("year", "month", "day", "time"), _date_from_u32(packed))),
        "exact": _date_from_u32(packed) == (2024, 2, 29, 2045),
    }
    if not result["leap_day_codec_test"]["exact"]:
        raise Xml2DbcError("leap-day/time date codec test failed")
    result["report_path"] = str(work / "xml2dbc-report.json")
    _write_json(work / "xml2dbc-report.json", result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert editor-data XML from a new root into DBC, FMF, then self-decrypt/decode verify it.")
    parser.add_argument("input", nargs="?", help="editor-data XML (read-only)")
    parser.add_argument("--name", help="new FMF root/display name (defaults to XML filename stem)")
    parser.add_argument("--output-fmf", help="output FMF; must be inside reports/editor_fmf/generated/")
    parser.add_argument("--work-dir", help="workspace intermediates; defaults to reports/editor_gen/xml2dbc/<name>/")
    parser.add_argument("--zstd-level", type=int, default=10)
    parser.add_argument("--self-test", action="store_true", help="create a four-entity fixture and run XML→DBC→FMF→decrypt→decode")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            result = run_small_selftest(Path(args.output_fmf) if args.output_fmf else None)
        else:
            if not args.input:
                parser.error("input XML is required unless --self-test is used")
            result = convert(
                Path(args.input), args.name,
                Path(args.output_fmf) if args.output_fmf else None,
                Path(args.work_dir) if args.work_dir else None,
                args.zstd_level,
            )
        print(json.dumps({
            "fmf_path": result["fmf_path"], "semantic_diff": result["semantic_diff"],
            "file_record_count": result["file_record_count"],
            "db_change_count": result["db_change_count"],
            "fully_consumed": result["fully_consumed"],
            "fmf_size": result["fmf_size"],
            "report": result.get("report_path"),
        }, ensure_ascii=False, indent=2))
        return 0
    except (Xml2DbcError, OSError, ET.ParseError, ValueError, KeyError, TypeError) as exc:
        print(f"xml2dbc: error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
