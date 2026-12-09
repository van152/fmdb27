#!/usr/bin/env python3
"""Decode FM24 editor DBC payload records for static research.

Input may be an expanded chcd payload or a mode-0/mode-1 cbd. DBC container.
Output is restricted to reports/editor_fmf/dbc_decoded/.
"""
from __future__ import annotations

import argparse
import base64
import collections
import hashlib
import io
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FMF_ROOT = ROOT / "reports" / "editor_fmf"
EXPANDED_ROOT = FMF_ROOT / "dbc_expanded"
DECODED_ROOT = FMF_ROOT / "dbc_decoded"
EDITOR_DATA_ROOT = ROOT / "reports" / "editor_data"
sys.path.insert(0, str(ROOT / "tools" / "python"))
sys.stdout.reconfigure(encoding="utf-8")

import zstandard as zstd
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

DBC_MAGIC = b"cbd."
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
# Payload type byte, after the common 0x01 marker. Widths below are observed
# from complete parses; opaque types are preserved byte-for-byte.
KNOWN_TYPES = {0x00, 0x01, 0x02, 0x03, 0x04, 0x0A, 0x0B, 0x0D,
               0x0F, 0x11, 0x12, 0x13, 0x15, 0x18, 0x19, 0x1A, 0x20}
TYPE_LABELS = {
    0x00: "null", 0x01: "int32", 0x02: "uint32", 0x03: "boolean",
    0x04: "opaque4_type04_unresolved", 0x0A: "record", 0x0B: "list",
    0x0D: "opaque4_type0d_unresolved", 0x0F: "uint64_large_candidate",
    0x11: "byte_enum_or_integer", 0x12: "uint16", 0x13: "byte_type13_unresolved",
    0x15: "uint32_large_candidate", 0x18: "uint64_type18_unresolved",
    0x19: "float32", 0x1A: "utf8_string", 0x20: "opaque4_type20_unresolved",
}


def zstd_decompress(data: bytes) -> bytes:
    if not data.startswith(ZSTD_MAGIC):
        raise ValueError("missing zstd frame")
    with zstd.ZstdDecompressor().stream_reader(io.BytesIO(data), read_across_frames=False) as reader:
        return reader.read()


def original_container_metadata(expanded_path: Path, payload: bytes, input_meta: dict[str, Any]) -> dict[str, Any] | None:
    candidates: list[Path] = []
    if input_meta.get("input_kind") == "cbd_container":
        candidates.append(expanded_path)
    else:
        probe_path = FMF_ROOT / "dbc_probe.json"
        if probe_path.exists():
            for item in json.loads(probe_path.read_text(encoding="utf-8")):
                if Path(item.get("expanded_output", "")).name == expanded_path.name and item.get("file"):
                    candidates.append(Path(item["file"]))
    for source_path in candidates:
        try:
            resolved = source_path.resolve(strict=True)
            if not resolved.is_relative_to(FMF_ROOT.resolve()):
                continue
            raw = resolved.read_bytes()
            if len(raw) < 13 or raw[2:6] != DBC_MAGIC or raw[8] != 0 or not raw[9:].startswith(ZSTD_MAGIC):
                continue
            if zstd_decompress(raw[9:]) != payload:
                continue
            return {
                "source_path": str(resolved),
                "source_size": len(raw),
                "source_sha256": hashlib.sha256(raw).hexdigest(),
                "header_hex": raw[:9].hex(),
                "dbc_version": struct.unpack_from("<H", raw, 6)[0],
                "mode": raw[8],
                "zstd_frame_size": len(raw) - 9,
                "zstd_frame_sha256": hashlib.sha256(raw[9:]).hexdigest(),
                "zstd_frame_base64": base64.b64encode(raw[9:]).decode("ascii"),
                "frame_decompresses_to_payload": True,
            }
        except (OSError, ValueError):
            continue
    return None


def obtain_payload(path: Path) -> tuple[bytes, dict[str, Any]]:
    raw = path.read_bytes()
    meta: dict[str, Any] = {
        "input_path": str(path), "input_size": len(raw),
        "input_sha256": hashlib.sha256(raw).hexdigest(),
    }
    if len(raw) >= 8 and raw[4:8] == b"chcd":
        payload = raw
        meta["input_kind"] = "expanded_chcd_payload"
    elif len(raw) >= 9 and raw[:2] in (b"\x02\x01", b"\x03\x01") and raw[2:6] == DBC_MAGIC:
        meta["input_kind"] = "cbd_container"
        meta["dbc_version"] = struct.unpack_from("<H", raw, 6)[0]
        mode = raw[8]
        meta["dbc_mode"] = mode
        if mode == 0 and raw[9:13] == ZSTD_MAGIC:
            payload = zstd_decompress(raw[9:])
            meta["outer_compression"] = "zstd"
        elif mode == 1:
            if len(raw) < 49:
                raise ValueError("truncated DBC AES envelope")
            envelope = raw[9:49]
            key_size, iv_size = struct.unpack_from("<II", envelope)
            if (key_size, iv_size) != (16, 16):
                raise ValueError(f"unsupported DBC key/IV sizes {key_size}/{iv_size}")
            decryptor = Cipher(algorithms.AES(envelope[8:24]), modes.CTR(envelope[24:40])).decryptor()
            plaintext = decryptor.update(raw[49:]) + decryptor.finalize()
            if plaintext.startswith(ZSTD_MAGIC):
                payload = zstd_decompress(plaintext)
                meta["outer_compression"] = "AES-128-CTR + zstd"
            elif len(plaintext) >= 8 and plaintext[4:8] == ZSTD_MAGIC:
                payload = zstd_decompress(plaintext[4:])
                meta["outer_compression"] = "AES-128-CTR + u32-prefix + zstd"
                meta["outer_prefix_u32"] = struct.unpack_from("<I", plaintext)[0]
            else:
                raise ValueError(f"decrypted DBC body not zstd: {plaintext[:12].hex()}")
        else:
            raise ValueError(f"unsupported cbd. mode {mode}")
    else:
        raise ValueError(f"not a chcd payload or supported cbd. file: {raw[:16].hex()}")
    if len(payload) < 18 or payload[4:8] != b"chcd":
        raise ValueError(f"payload signature invalid: {payload[:12].hex()}")
    meta["payload_size"] = len(payload)
    meta["payload_sha256"] = hashlib.sha256(payload).hexdigest()
    return payload, meta


class PayloadReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.type_counts: collections.Counter[int] = collections.Counter()
        self.max_depth_seen = 0

    def take(self, size: int) -> bytes:
        if size < 0 or size > 64 * 1024 * 1024 or self.pos + size > len(self.data):
            raise ValueError(f"read outside payload at {self.pos:#x} (size={size})")
        value = self.data[self.pos:self.pos + size]
        self.pos += size
        return value

    def u8(self) -> int:
        return self.take(1)[0]

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def field_key(self) -> tuple[bytes, int]:
        start = self.pos
        end_limit = min(start + 64, len(self.data) - 1)
        for pos in range(start, end_limit):
            if self.data[pos] == 0x01 and self.data[pos + 1] in KNOWN_TYPES:
                if pos == start:
                    raise ValueError(f"empty field code at {start:#x}")
                code = self.data[start:pos]
                self.pos = pos
                return code, start
        raise ValueError(f"no field-code terminator at {start:#x}: {self.data[start:start+48].hex()}")

    def field(self, depth: int = 0) -> dict[str, Any]:
        code, offset = self.field_key()
        return {
            "field_code_raw": code.decode("latin-1"),
            "field_code_reversed_candidate": code[::-1].decode("latin-1").strip(),
            "field_code_hex": code.hex(),
            "offset": offset,
            "value": self.value(depth),
        }

    def value(self, depth: int = 0) -> dict[str, Any]:
        if depth > 160:
            raise ValueError("maximum record nesting exceeded")
        self.max_depth_seen = max(self.max_depth_seen, depth)
        offset = self.pos
        marker, type_code = self.take(2)
        if marker != 0x01:
            raise ValueError(f"invalid value marker {marker:#x} at {offset:#x}")
        self.type_counts[type_code] += 1
        node: dict[str, Any] = {
            "wire_type": f"0x{type_code:02x}",
            "type_name": TYPE_LABELS.get(type_code, f"unknown_0x{type_code:02x}"),
            "offset": offset,
        }
        if type_code == 0x00:
            return node
        if type_code == 0x01:
            raw = self.take(4)
            node["value"] = struct.unpack("<i", raw)[0]
            if all(32 <= byte <= 126 for byte in raw):
                node["little_endian_ascii_candidate"] = raw.decode("ascii")
                node["reversed_ascii_candidate"] = raw[::-1].decode("ascii")
        elif type_code == 0x02:
            raw = self.take(4)
            node["value"] = struct.unpack("<I", raw)[0]
            if all(32 <= byte <= 126 for byte in raw):
                node["little_endian_ascii_candidate"] = raw.decode("ascii")
                node["reversed_ascii_candidate"] = raw[::-1].decode("ascii")
        elif type_code == 0x03:
            node["value"] = bool(self.u8())
        elif type_code == 0x04:
            node["raw_hex"] = self.take(4).hex()
        elif type_code == 0x0D:
            # Official DBC corpora show 0x0d as four opaque bytes. In Stadium
            # improvements, reading only one byte made the remaining three
            # bytes appear to prefix the following 4CC.
            node["raw_hex"] = self.take(4).hex()
        elif type_code in (0x11, 0x13):
            raw_byte = self.u8()
            node["value"] = raw_byte
            node["signed_value_candidate"] = raw_byte - 256 if raw_byte >= 128 else raw_byte
        elif type_code == 0x0A:
            count = self.u32()
            if count > 100_000:
                raise ValueError(f"record field count {count} at {offset:#x}")
            node["field_count"] = count
            node["fields"] = [self.field(depth + 1) for _ in range(count)]
        elif type_code == 0x0B:
            count = self.u32()
            if count > 2_000_000:
                raise ValueError(f"list item count {count} at {offset:#x}")
            node["item_count"] = count
            node["items"] = [self.value(depth + 1) for _ in range(count)]
        elif type_code in (0x0F, 0x18):
            node["value"] = int.from_bytes(self.take(8), "little")
        elif type_code == 0x12:
            node["value"] = struct.unpack("<H", self.take(2))[0]
        elif type_code == 0x15:
            raw = self.take(4)
            node["value"] = struct.unpack("<I", raw)[0]
            if all(32 <= byte <= 126 for byte in raw):
                node["little_endian_ascii_candidate"] = raw.decode("ascii")
                node["reversed_ascii_candidate"] = raw[::-1].decode("ascii")
        elif type_code == 0x19:
            node["value"] = struct.unpack("<f", self.take(4))[0]
        elif type_code == 0x1A:
            size = self.u32()
            if size > 32 * 1024 * 1024:
                raise ValueError(f"string byte length {size} at {offset:#x}")
            raw = self.take(size)
            try:
                node["value"] = raw.decode("utf-8")
            except UnicodeDecodeError:
                node["value"] = {"raw_hex": raw.hex()}
            node["byte_length"] = size
        elif type_code == 0x20:
            node["raw_hex"] = self.take(4).hex()
        else:
            raise ValueError(f"unimplemented value type 0x{type_code:02x} at {offset:#x}")
        return node


def is_ascii_key_start(data: bytes, pos: int) -> bool:
    return 32 <= data[pos] <= 126


def parse_payload(payload: bytes, file_name: str) -> tuple[dict[str, Any], PayloadReader]:
    if payload[4:8] != b"chcd":
        raise ValueError("missing chcd magic")
    reader = PayloadReader(payload)
    header_count = struct.unpack_from("<I", payload, 0)[0]
    marker = payload[8:10]
    if marker != b"\x01\x18":
        raise ValueError(f"unsupported chcd header marker: {marker.hex()}")
    announced_db_record_count = struct.unpack_from("<I", payload, 10)[0]
    reserved = struct.unpack_from("<I", payload, 14)[0]
    reader.pos = 18

    leading_indices: list[dict[str, int]] = []
    root_before_files: list[dict[str, Any]] = []
    while reader.pos < len(payload):
        # A u32 metadata/index word precedes some root fields (24 for the
        # files list in world samples; 14 for verf in the China sample).
        if not is_ascii_key_start(payload, reader.pos):
            off = reader.pos
            leading_indices.append({"offset": off, "value": reader.u32()})
            continue
        item = reader.field()
        root_before_files.append(item)
        if item["field_code_raw"] == "self":
            break
        if len(root_before_files) > 128:
            raise ValueError("excessive root properties before files")
    else:
        raise ValueError("files/self list not found")

    files_node = root_before_files[-1]["value"]
    if files_node["type_name"] != "list":
        raise ValueError("self field is not a list")

    root_after_files: list[dict[str, Any]] = []
    while reader.pos + 4 <= len(payload):
        # The first u32 equal to the header's announced count begins the
        # flattened database-change table. This is stronger than testing its
        # low byte for printability (counts such as 10,058 start with ASCII J).
        if struct.unpack_from("<I", payload, reader.pos)[0] == announced_db_record_count:
            table_count_offset = reader.pos
            table_count = reader.u32()
            break
        root_after_files.append(reader.field())
        if len(root_after_files) > 256:
            raise ValueError("excessive root metadata after files")
    else:
        raise ValueError("database-change count word not found")

    if table_count != announced_db_record_count:
        raise ValueError(f"header/table count mismatch: {announced_db_record_count} vs {table_count}")
    db_records: list[dict[str, Any]] = []
    field_count_histogram: collections.Counter[int] = collections.Counter()
    for index in range(table_count):
        record_offset = reader.pos
        field_count = reader.u32()
        if field_count > 100_000:
            raise ValueError(f"invalid db record field count {field_count} at index {index}, offset {record_offset:#x}")
        field_count_histogram[field_count] += 1
        fields = [reader.field() for _ in range(field_count)]
        db_records.append({"index": index, "offset": record_offset, "field_count": field_count, "fields": fields})
    if reader.pos != len(payload):
        raise ValueError(f"trailing {len(payload)-reader.pos} bytes at {reader.pos:#x}")

    result = {
        "source_file": file_name,
        "payload_size": len(payload),
        "payload_sha256": hashlib.sha256(payload).hexdigest(),
        "header": {
            "root_count_or_version_word": header_count,
            "magic": "chcd",
            "record_count_marker": "0x18",
            "announced_db_change_count": announced_db_record_count,
            "reserved_u32": reserved,
            "header_semantics_note": "The meaning of the first u32 and reserved word is not fully established; the 0x18 count exactly matches the flattened db_changes row count in the 12 tested payloads.",
        },
        "root_prefix_indices": leading_indices,
        "root_properties_before_files": root_before_files,
        "file_records": files_node["items"],
        "root_properties_after_files": root_after_files,
        "db_changes_table": {
            "count_word_offset": table_count_offset,
            "record_count": table_count,
            "record_field_count_histogram": {str(k): v for k, v in sorted(field_count_histogram.items())},
            "records": db_records,
        },
        "parse_validation": {
            "fully_consumed": True,
            "consumed_bytes": reader.pos,
            "trailing_bytes": 0,
            "file_record_count": files_node["item_count"],
            "db_record_count_header_equals_table": announced_db_record_count == table_count,
        },
    }
    return result, reader


def find_xml_node(root: dict[str, Any], tag: str, ident: str | None = None) -> dict[str, Any] | None:
    if root.get("tag") == tag and (ident is None or root.get("id") == ident):
        return root
    for child in root.get("children", []):
        found = find_xml_node(child, tag, ident)
        if found is not None:
            return found
    return None


def scalar_xml_value(node: dict[str, Any]) -> Any:
    value = node.get("value")
    tag = node.get("tag")
    if tag in ("integer", "unsigned", "large"):
        try:
            return int(value)
        except (ValueError, TypeError):
            return value
    if tag in ("real", "float"):
        try:
            return float(value)
        except (ValueError, TypeError):
            return value
    if tag == "boolean":
        return str(value).lower() == "true"
    return value


def scalar_wire_value(node: dict[str, Any]) -> Any:
    return node.get("value")


def mapping_context(path: str, xml: dict[str, Any], wire: dict[str, Any], field_code: str | None) -> str:
    parent = path.rsplit("/", 1)[0] if "/" in path else ""
    import re
    parent = re.sub(r"#\d+", "", parent)
    return f"{field_code or '?'}|{wire.get('wire_type')}|{parent}/{xml.get('tag')}[{xml.get('id') or ''}]"


def compare_node_pairs(wire: dict[str, Any], xml: dict[str, Any], path: str,
                       stats: dict[str, Any], code_map: dict[str, collections.Counter[str]],
                       value_map: dict[str, dict[int, collections.Counter[str]]],
                       mismatches: list[dict[str, Any]], field_code: str | None = None,
                       learn: bool = False) -> bool:
    kind = wire["type_name"]
    xml_tag = xml.get("tag")
    if kind == "record" and xml_tag == "record":
        stats["record_pairs"] += 1
        fields = wire.get("fields", [])
        children = xml.get("children", [])
        same_count = len(fields) == len(children)
        if same_count:
            stats["record_child_count_equal"] += 1
        else:
            stats["structure_mismatches"] += 1
            if len(mismatches) < 80:
                mismatches.append({"path": path, "issue": "record_child_count", "dbc": len(fields), "xml": len(children)})
        all_equal = same_count
        for i, (field, child) in enumerate(zip(fields, children)):
            key = field["field_code_raw"]
            xml_id = child.get("id")
            if xml_id is not None:
                code_map.setdefault(key, collections.Counter())[str(xml_id)] += 1
                if field.get("field_code_reversed_candidate", "").lower() == str(xml_id).lower():
                    stats["reversed_code_matches"] += 1
                stats["field_code_pairs"] += 1
            child_path = f"{path}/{child.get('tag')}[{xml_id or ''}]#{i+1}"
            equal = compare_node_pairs(field["value"], child, child_path, stats, code_map, value_map,
                                       mismatches, field_code=key, learn=learn)
            if not equal:
                all_equal = False
        if all_equal:
            stats["container_equal"] += 1
        return all_equal
    if kind == "list" and xml_tag == "list":
        stats["list_pairs"] += 1
        items = wire.get("items", [])
        children = xml.get("children", [])
        same_count = len(items) == len(children)
        if same_count:
            stats["list_child_count_equal"] += 1
        else:
            stats["structure_mismatches"] += 1
            if len(mismatches) < 80:
                mismatches.append({"path": path, "issue": "list_child_count", "dbc": len(items), "xml": len(children)})
        all_equal = same_count
        for i, (item, child) in enumerate(zip(items, children)):
            equal = compare_node_pairs(item, child, f"{path}/record#{i+1}", stats, code_map, value_map,
                                       mismatches, field_code=field_code, learn=learn)
            all_equal = all_equal and equal
        if all_equal:
            stats["container_equal"] += 1
        return all_equal
    if kind in ("record", "list") or xml_tag in ("record", "list"):
        stats["structure_mismatches"] += 1
        if len(mismatches) < 80:
            mismatches.append({"path": path, "issue": "node_type", "dbc_type": kind, "xml_tag": xml_tag})
        return False

    expected = scalar_xml_value(xml)
    actual = scalar_wire_value(wire)
    wire_type = wire.get("wire_type")
    if xml_tag == "integer" and isinstance(actual, int) and wire_type in ("0x04", "0x0d", "0x11", "0x13") and actual >= 128:
        actual = actual - 256
    equal = False
    symbolic_equal = False
    if isinstance(actual, (int, float)) and not isinstance(actual, bool) and isinstance(expected, (int, float)) and not isinstance(expected, bool):
        equal = math.isclose(float(actual), float(expected), rel_tol=0, abs_tol=1e-6)
    elif actual == expected:
        equal = True
    elif isinstance(actual, int) and isinstance(expected, str):
        context = mapping_context(path, xml, wire, field_code)
        raw_value = scalar_wire_value(wire)
        if learn:
            value_map.setdefault(context, {}).setdefault(raw_value, collections.Counter())[expected] += 1
        else:
            choices = value_map.get(context, {}).get(raw_value, collections.Counter())
            if expected in choices:
                equal = True
                symbolic_equal = True
    if equal:
        stats["scalar_pairs"] += 1
        if symbolic_equal:
            stats["symbolically_encoded_string_matches"] += 1
        else:
            stats["scalar_equal_direct"] += 1
    else:
        stats["scalar_pairs"] += 1
        stats["scalar_mismatches"] += 1
        if len(mismatches) < 80:
            mismatches.append({"path": path, "issue": "scalar_value", "dbc_type": wire.get("type_name"),
                              "dbc_value": scalar_wire_value(wire), "xml_tag": xml_tag, "xml_value": expected,
                              "wire_type": wire_type})
    return equal


def empty_compare_stats() -> dict[str, int]:
    return {
        "record_pairs": 0, "record_child_count_equal": 0,
        "list_pairs": 0, "list_child_count_equal": 0,
        "container_equal": 0, "structure_mismatches": 0,
        "field_code_pairs": 0, "reversed_code_matches": 0,
        "scalar_pairs": 0, "scalar_equal_direct": 0,
        "symbolically_encoded_string_matches": 0, "scalar_mismatches": 0,
    }


def learn_value_mappings(pairs: list[tuple[dict[str, Any], dict[str, Any], str]],
                         code_map: dict[str, collections.Counter[str]],
                         value_map: dict[str, dict[int, collections.Counter[str]]]) -> None:
    ignored = empty_compare_stats()
    for wire, xml, path in pairs:
        compare_node_pairs(wire, xml, path, ignored, code_map, value_map, [], learn=True)


def mapping_summary(value_map: dict[str, dict[int, collections.Counter[str]]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    ambiguous = 0
    for context, values in sorted(value_map.items()):
        result[context] = {}
        for number, choices in sorted(values.items()):
            if len(choices) > 1:
                ambiguous += 1
            result[context][str(number)] = choices.most_common(4)
    return {"mappings": result, "ambiguous_numeric_contexts": ambiguous}


def summarize_validation(decoded: dict[str, Any], xml_path: Path | None, exact_version_match: bool) -> dict[str, Any] | None:
    if xml_path is None or not xml_path.exists():
        return None
    xml_root = json.loads(xml_path.read_text(encoding="utf-8"))
    xml_files = find_xml_node(xml_root, "list", "files")
    xml_changes = find_xml_node(xml_root, "list", "db_changes")
    result: dict[str, Any] = {
        "xml_tree_path": str(xml_path),
        "same_stem_xml_available": exact_version_match,
        "comparison_scope": "ordered file records and ordered db_changes rows; wire scalar values are compared directly where types agree, with byte/enum/string translations reported separately as empirical mappings",
        "files": None,
        "db_changes": None,
    }
    if xml_files:
        stats = empty_compare_stats()
        code_map: dict[str, collections.Counter[str]] = {}
        value_map: dict[str, dict[int, collections.Counter[str]]] = {}
        mismatches: list[dict[str, Any]] = []
        dbc_files = decoded["file_records"]
        xml_file_items = xml_files.get("children", [])
        file_count_pairs = min(len(dbc_files), len(xml_file_items))
        pairs = [(dbc_files[i], xml_file_items[i], f"/files/record#{i+1}") for i in range(file_count_pairs)]
        learn_value_mappings(pairs, code_map, value_map)
        code_map.clear()
        equal_records = 0
        direct_equal_records = 0
        for dbc_file, xml_file, path in pairs:
            before_mismatches = stats["structure_mismatches"] + stats["scalar_mismatches"]
            before_symbolic = stats["symbolically_encoded_string_matches"]
            ok = compare_node_pairs(dbc_file, xml_file, path, stats, code_map, value_map, mismatches)
            if ok:
                equal_records += 1
            after_symbolic = stats["symbolically_encoded_string_matches"]
            if ok and after_symbolic == before_symbolic:
                direct_equal_records += 1
        result["files"] = {
            "dbc_record_count": len(dbc_files), "xml_record_count": len(xml_file_items),
            "paired_records": file_count_pairs,
            "fully_equal_records_after_observed_value_translation": equal_records,
            "fully_equal_records_by_direct_wire_values_only": direct_equal_records,
            "stats": stats,
            "wire_code_to_xml_id_top": {k: v.most_common(3) for k, v in sorted(code_map.items())},
            "observed_numeric_to_string_mappings": mapping_summary(value_map),
            "mismatch_examples": mismatches[:80],
        }
    if xml_changes:
        dbc_rows = decoded["db_changes_table"]["records"]
        xml_rows = xml_changes.get("children", [])
        pair_count = min(len(dbc_rows), len(xml_rows))
        pairs = [({"type_name": "record", "fields": dbc_rows[i]["fields"]},
                  xml_rows[i], f"/db_changes/record#{i+1}") for i in range(pair_count)]
        stats = empty_compare_stats()
        code_map: dict[str, collections.Counter[str]] = {}
        value_map: dict[str, dict[int, collections.Counter[str]]] = {}
        learn_value_mappings(pairs, code_map, value_map)
        code_map.clear()
        mismatches: list[dict[str, Any]] = []
        equal_rows = 0
        direct_equal_rows = 0
        shape_equal_rows = 0
        for dbc_row, xml_row, path in pairs:
            before_structure = stats["structure_mismatches"]
            before_symbolic = stats["symbolically_encoded_string_matches"]
            ok = compare_node_pairs(dbc_row, xml_row, path, stats, code_map, value_map, mismatches)
            if ok:
                equal_rows += 1
            if ok and stats["symbolically_encoded_string_matches"] == before_symbolic:
                direct_equal_rows += 1
            if stats["structure_mismatches"] == before_structure:
                shape_equal_rows += 1
        result["db_changes"] = {
            "dbc_record_count": len(dbc_rows), "xml_record_count": len(xml_rows),
            "paired_rows": pair_count, "unpaired_dbc_rows": max(0, len(dbc_rows)-pair_count),
            "unpaired_xml_rows": max(0, len(xml_rows)-pair_count),
            "fully_equal_rows_after_observed_value_translation": equal_rows,
            "fully_equal_rows_by_direct_wire_values_only": direct_equal_rows,
            "shape_equal_rows": shape_equal_rows,
            "stats": stats,
            "wire_code_to_xml_id_top": {k: v.most_common(3) for k, v in sorted(code_map.items())},
            "observed_numeric_to_string_mappings": mapping_summary(value_map),
            "mismatch_examples": mismatches[:80],
        }
    return result


def find_xml_anchor(stem: str) -> tuple[Path | None, bool]:
    exact = EDITOR_DATA_ROOT / f"{stem}.tree.json"
    if exact.exists():
        return exact, True
    fallback = {
        "世界0.26.2": "世界0.26.1",
        "世界0.26.2-test": "世界0.26.1",
    }.get(stem)
    if fallback:
        candidate = EDITOR_DATA_ROOT / f"{fallback}.tree.json"
        return (candidate, False) if candidate.exists() else (None, False)
    return None, False


def aggregate_stats(decoded: dict[str, Any], reader: PayloadReader) -> dict[str, Any]:
    code_counts: collections.Counter[str] = collections.Counter()
    record_counts: collections.Counter[int] = collections.Counter()
    list_counts: collections.Counter[int] = collections.Counter()

    def walk(node: dict[str, Any]) -> None:
        kind = node.get("type_name")
        if kind == "record":
            fields = node.get("fields", [])
            record_counts[len(fields)] += 1
            for field in fields:
                code_counts[field["field_code_raw"]] += 1
                walk(field["value"])
        elif kind == "list":
            items = node.get("items", [])
            list_counts[len(items)] += 1
            for item in items:
                walk(item)

    for field in decoded["root_properties_before_files"]:
        if field["field_code_raw"] != "self":
            walk(field["value"])
    for field in decoded["root_properties_after_files"]:
        walk(field["value"])
    for item in decoded["file_records"]:
        walk(item)
    for record in decoded["db_changes_table"]["records"]:
        record_counts[record["field_count"]] += 1
        for field in record["fields"]:
            code_counts[field["field_code_raw"]] += 1
            walk(field["value"])
    return {
        "wire_type_counts": {f"0x{k:02x}": v for k, v in sorted(reader.type_counts.items())},
        "field_code_counts": dict(sorted(code_counts.items())),
        "record_arity_counts": {str(k): v for k, v in sorted(record_counts.items())},
        "list_arity_counts": {str(k): v for k, v in sorted(list_counts.items())},
        "maximum_nesting_depth": reader.max_depth_seen,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Decode FM24 chcd DBC payloads to ordered record JSON")
    parser.add_argument("inputs", nargs="*", help="expanded payloads or supported cbd. DBC containers; default scans dbc_expanded/")
    parser.add_argument("--output-dir", default=str(DECODED_ROOT), help="output directory (default reports/editor_fmf/dbc_decoded)")
    args = parser.parse_args()
    output_dir = Path(args.output_dir).resolve()
    allowed_root = FMF_ROOT.resolve()
    if not output_dir.is_relative_to(allowed_root):
        raise SystemExit("output directory must remain inside reports/editor_fmf/")
    paths = [Path(p) for p in args.inputs] if args.inputs else sorted(EXPANDED_ROOT.glob("*.dbc"))
    output_dir.mkdir(parents=True, exist_ok=True)
    index: list[dict[str, Any]] = []
    for path in paths:
        record: dict[str, Any] = {"file": str(path)}
        try:
            payload, source_meta = obtain_payload(path)
            original_container = original_container_metadata(path, payload, source_meta)
            if original_container is not None:
                source_meta["original_container"] = original_container
            decoded, reader = parse_payload(payload, path.name)
            decoded["source"] = source_meta
            decoded["statistics"] = aggregate_stats(decoded, reader)
            xml_path, exact_match = find_xml_anchor(path.stem)
            validation = summarize_validation(decoded, xml_path, exact_match)
            if validation is not None:
                decoded["xml_validation"] = validation
            destination = output_dir / f"{path.stem}.json"
            destination.write_text(json.dumps(decoded, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
            record.update({
                "status": "decoded", "output": str(destination),
                "payload_size": len(payload),
                "root_count_or_version_word": decoded["header"]["root_count_or_version_word"],
                "db_change_count": decoded["db_changes_table"]["record_count"],
                "file_record_count": len(decoded["file_records"]),
                "wire_type_counts": decoded["statistics"]["wire_type_counts"],
                "fully_consumed": decoded["parse_validation"]["fully_consumed"],
                "original_container_frame_available": original_container is not None,
                "xml_validation": validation,
            })
            print(f"[ok] {path.name}: files={record['file_record_count']} db_changes={record['db_change_count']} fully_consumed=True")
        except Exception as exc:
            record.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}"})
            print(f"[fail] {path.name}: {exc}")
        index.append(record)
    index_path = output_dir / "index.json"
    merged: dict[str, dict[str, Any]] = {}
    if index_path.exists():
        try:
            for entry in json.loads(index_path.read_text(encoding="utf-8")):
                if isinstance(entry, dict) and entry.get("file"):
                    merged[entry["file"]] = entry
        except Exception as exc:
            print(f"[warn] 既有 index.json 读取失败，按全新索引处理: {exc}")
    for entry in index:
        if entry.get("file"):
            merged[entry["file"]] = entry
    final_index = list(merged.values())
    index_path.write_text(json.dumps(final_index, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    decoded_count = sum(1 for item in final_index if item.get("status") == "decoded")
    print(f"WROTE {index_path} decoded={decoded_count}/{len(final_index)}（合并既有条目）")
    if decoded_count != len(final_index):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
