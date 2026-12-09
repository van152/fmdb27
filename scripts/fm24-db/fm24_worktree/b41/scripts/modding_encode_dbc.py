#!/usr/bin/env python3
"""Encode decoded FM24 chcd records back to cbd. DBC containers.

The record tree is always rebuilt from JSON. Optionally, after verifying that
its Zstd decompression is byte-identical to the rebuilt payload, the original
Zstd frame can be reused as an opaque compression representation for an exact
whole-file round trip. Canonical mode emits a fresh valid Zstd frame instead.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FMF_ROOT = ROOT / "reports" / "editor_fmf"
INPUT_ROOT = FMF_ROOT / "dbc_decoded"
DEFAULT_OUTPUT = FMF_ROOT / "dbc_encoded"
sys.path.insert(0, str(ROOT / "tools" / "python"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import zstandard as zstd
from modding_decode_dbc import DBC_MAGIC, ZSTD_MAGIC, obtain_payload, parse_payload, zstd_decompress

DEFAULT_DBC_HEADER = bytes.fromhex("03016362642e060000")
KNOWN_TYPES = {0x00, 0x01, 0x02, 0x03, 0x04, 0x0A, 0x0B, 0x0D,
               0x0F, 0x11, 0x12, 0x13, 0x15, 0x18, 0x19, 0x1A, 0x20}
BYTE_TYPES = {0x03, 0x11, 0x13}


def json_bytes(node: dict[str, Any]) -> bytes:
    if "raw_hex" in node:
        return bytes.fromhex(node["raw_hex"])
    value = node.get("value")
    if isinstance(value, str):
        return value.encode("utf-8")
    if isinstance(value, dict) and "raw_hex" in value:
        return bytes.fromhex(value["raw_hex"])
    raise ValueError(f"no raw bytes/string value to encode: {node}")


def encode_value(node: dict[str, Any]) -> bytes:
    wire = node.get("wire_type")
    if not isinstance(wire, str) or not wire.startswith("0x"):
        raise ValueError(f"missing wire_type: {node}")
    type_code = int(wire, 16)
    if type_code not in KNOWN_TYPES:
        raise ValueError(f"unsupported DBC value type {wire}")
    out = bytearray((0x01, type_code))
    if type_code == 0x00:
        return bytes(out)
    if type_code == 0x01:
        out.extend(struct.pack("<i", int(node["value"])))
    elif type_code == 0x02:
        out.extend(struct.pack("<I", int(node["value"])))
    elif type_code == 0x03:
        out.append(1 if bool(node["value"]) else 0)
    elif type_code == 0x04:
        raw = json_bytes(node)
        if len(raw) != 4:
            raise ValueError(f"opaque type 0x04 requires four raw bytes, got {len(raw)}")
        out.extend(raw)
    elif type_code == 0x0D:
        raw = json_bytes(node)
        if len(raw) != 4:
            raise ValueError(f"opaque type 0x0d requires four raw bytes, got {len(raw)}")
        out.extend(raw)
    elif type_code in (0x11, 0x13):
        value = int(node["value"])
        if not 0 <= value <= 255:
            raise ValueError(f"byte value out of range for {wire}: {value}")
        out.append(value)
    elif type_code == 0x0A:
        fields = node.get("fields", [])
        if int(node.get("field_count", len(fields))) != len(fields):
            raise ValueError("record field_count does not match fields length")
        out.extend(struct.pack("<I", len(fields)))
        for field in fields:
            out.extend(encode_field(field))
    elif type_code == 0x0B:
        items = node.get("items", [])
        if int(node.get("item_count", len(items))) != len(items):
            raise ValueError("list item_count does not match items length")
        out.extend(struct.pack("<I", len(items)))
        for item in items:
            out.extend(encode_value(item))
    elif type_code in (0x0F, 0x18):
        out.extend(struct.pack("<Q", int(node["value"])))
    elif type_code == 0x12:
        out.extend(struct.pack("<H", int(node["value"])))
    elif type_code == 0x15:
        out.extend(struct.pack("<I", int(node["value"])))
    elif type_code == 0x19:
        out.extend(struct.pack("<f", float(node["value"])))
    elif type_code == 0x1A:
        raw = json_bytes(node)
        out.extend(struct.pack("<I", len(raw)))
        out.extend(raw)
    elif type_code == 0x20:
        raw = json_bytes(node)
        if len(raw) != 4:
            raise ValueError(f"opaque type 0x20 requires four raw bytes, got {len(raw)}")
        out.extend(raw)
    else:
        raise AssertionError(f"encoder branch missing for type {wire}")
    return bytes(out)


def encode_field(field: dict[str, Any]) -> bytes:
    code_hex = field.get("field_code_hex")
    if code_hex:
        code = bytes.fromhex(code_hex)
    else:
        code = str(field["field_code_raw"]).encode("latin-1")
    if len(code) != 4:
        raise ValueError(f"observed DBC field codes are four bytes; got {len(code)} for {field!r}")
    return code + encode_value(field["value"])


def encode_payload(decoded: dict[str, Any]) -> bytes:
    header = decoded["header"]
    if header.get("magic") != "chcd" or header.get("record_count_marker") != "0x18":
        raise ValueError("unsupported chcd header values")
    row_count = int(decoded["db_changes_table"]["record_count"])
    if int(header["announced_db_change_count"]) != row_count:
        raise ValueError("header/db_changes_table record counts differ")

    out = bytearray(struct.pack("<I", int(header["root_count_or_version_word"])))
    out.extend(b"chcd\x01\x18")
    out.extend(struct.pack("<II", row_count, int(header.get("reserved_u32", 0))))

    root_tokens: list[tuple[int, bytes]] = []
    for field in decoded["root_properties_before_files"]:
        root_tokens.append((int(field["offset"]), encode_field(field)))
    for prefix in decoded.get("root_prefix_indices", []):
        root_tokens.append((int(prefix["offset"]), struct.pack("<I", int(prefix["value"]))))
    root_tokens.sort(key=lambda item: item[0])
    if len({offset for offset, _ in root_tokens}) != len(root_tokens):
        raise ValueError("overlapping root property/prefix offsets")
    for _, token in root_tokens:
        out.extend(token)

    for field in decoded["root_properties_after_files"]:
        out.extend(encode_field(field))
    out.extend(struct.pack("<I", row_count))
    records = decoded["db_changes_table"]["records"]
    if len(records) != row_count:
        raise ValueError("db_changes record array length differs from header")
    for record in records:
        fields = record.get("fields", [])
        if int(record.get("field_count", len(fields))) != len(fields):
            raise ValueError(f"record {record.get('index')} field_count mismatch")
        out.extend(struct.pack("<I", len(fields)))
        for field in fields:
            out.extend(encode_field(field))
    return bytes(out)


def values_equal(left: dict[str, Any], right: dict[str, Any]) -> bool:
    if left.get("wire_type") != right.get("wire_type") or left.get("type_name") != right.get("type_name"):
        return False
    kind = left.get("type_name")
    if kind == "record":
        a, b = left.get("fields", []), right.get("fields", [])
        return len(a) == len(b) and all(fields_equal(x, y) for x, y in zip(a, b))
    if kind == "list":
        a, b = left.get("items", []), right.get("items", [])
        return len(a) == len(b) and all(values_equal(x, y) for x, y in zip(a, b))
    return left.get("value") == right.get("value") and left.get("raw_hex") == right.get("raw_hex")


def fields_equal(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_code = left.get("field_code_hex") or bytes(str(left.get("field_code_raw", "")), "latin-1").hex()
    right_code = right.get("field_code_hex") or bytes(str(right.get("field_code_raw", "")), "latin-1").hex()
    return left_code == right_code and values_equal(left["value"], right["value"])


def record_tree_equal(left: dict[str, Any], right: dict[str, Any]) -> bool:
    keys = ("root_count_or_version_word", "magic", "record_count_marker", "announced_db_change_count", "reserved_u32")
    if any(left["header"].get(key) != right["header"].get(key) for key in keys):
        return False
    if [x["value"] for x in left.get("root_prefix_indices", [])] != [x["value"] for x in right.get("root_prefix_indices", [])]:
        return False
    for group in ("root_properties_before_files", "root_properties_after_files"):
        a, b = left.get(group, []), right.get(group, [])
        if len(a) != len(b) or not all(fields_equal(x, y) for x, y in zip(a, b)):
            return False
    a = left["db_changes_table"]["records"]
    b = right["db_changes_table"]["records"]
    if len(a) != len(b):
        return False
    for row_a, row_b in zip(a, b):
        fields_a, fields_b = row_a.get("fields", []), row_b.get("fields", [])
        if len(fields_a) != len(fields_b) or not all(fields_equal(x, y) for x, y in zip(fields_a, fields_b)):
            return False
    return True


def build_dbc(decoded: dict[str, Any], payload: bytes, reuse_source_frame: bool, zstd_level: int) -> tuple[bytes, dict[str, Any]]:
    source = decoded.get("source", {})
    original = source.get("original_container")
    if original:
        header = bytes.fromhex(original["header_hex"])
    else:
        header = DEFAULT_DBC_HEADER
    if len(header) != 9 or header[2:6] != DBC_MAGIC or header[8] != 0:
        raise ValueError(f"unsupported DBC outer header: {header.hex()}")

    frame_reused = False
    if reuse_source_frame:
        if not original or not original.get("zstd_frame_base64"):
            raise ValueError("--reuse-source-frame requires original_container metadata in the records JSON")
        frame = base64.b64decode(original["zstd_frame_base64"], validate=True)
        if zstd_decompress(frame) != payload:
            raise ValueError("preserved source Zstd frame does not decompress to the newly encoded records payload")
        frame_reused = True
    else:
        frame = zstd.ZstdCompressor(level=zstd_level, write_content_size=False, write_checksum=True).compress(payload)
        if not frame.startswith(ZSTD_MAGIC):
            raise ValueError("Zstandard encoder emitted invalid frame")
        if zstd_decompress(frame) != payload:
            raise ValueError("canonical Zstandard frame failed decompression verification")
    container = header + frame
    report = {
        "dbc_header_hex": header.hex(),
        "zstd_frame_size": len(frame),
        "zstd_frame_sha256": hashlib.sha256(frame).hexdigest(),
        "zstd_source_frame_reused": frame_reused,
        "original_container_sha256": original.get("source_sha256") if original else None,
        "output_container_sha256": hashlib.sha256(container).hexdigest(),
        "whole_file_identical_to_original": bool(original and hashlib.sha256(container).hexdigest() == original.get("source_sha256")),
    }
    return container, report


def under_fmf_root(path: Path) -> bool:
    try:
        path.resolve().relative_to(FMF_ROOT.resolve())
        return True
    except ValueError:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Encode decoded DBC record JSON into cbd. version-6 mode-0 containers")
    parser.add_argument("inputs", nargs="*", help="decoded DBC JSON files; default: all dbc_decoded/*.json except index.json")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT), help="workspace output directory under reports/editor_fmf/")
    parser.add_argument("--reuse-source-frame", action="store_true",
                        help="after rebuilding and byte-validating the payload, reuse its verified original Zstd frame for byte-exact container round trips")
    parser.add_argument("--zstd-level", type=int, default=10, help="canonical Zstd level when not reusing an original frame")
    args = parser.parse_args()

    output_dir = Path(args.output_dir).resolve()
    if not under_fmf_root(output_dir):
        raise SystemExit("output directory must remain inside reports/editor_fmf/")
    inputs = [Path(item) for item in args.inputs] if args.inputs else sorted(
        path for path in INPUT_ROOT.glob("*.json") if path.name != "index.json")
    if not inputs:
        raise SystemExit("no decoded record JSON inputs found")
    output_dir.mkdir(parents=True, exist_ok=True)

    index: list[dict[str, Any]] = []
    for json_path in inputs:
        row: dict[str, Any] = {"input": str(json_path)}
        try:
            decoded = json.loads(json_path.read_text(encoding="utf-8"))
            payload = encode_payload(decoded)
            payload_sha256 = hashlib.sha256(payload).hexdigest()
            source_payload_sha = decoded.get("payload_sha256")
            payload_matches_source = payload_sha256 == source_payload_sha
            original = decoded.get("source", {}).get("original_container")
            if args.reuse_source_frame and not payload_matches_source:
                raise ValueError("rebuilt payload differs from source payload; refusing to reuse the source frame")
            dbc_bytes, container_report = build_dbc(decoded, payload, args.reuse_source_frame, args.zstd_level)
            output_path = output_dir / f"{json_path.stem}.dbc"
            output_path.write_bytes(dbc_bytes)

            verified_payload, _ = obtain_payload(output_path)
            reparsed, _ = parse_payload(verified_payload, output_path.name)
            tree_equal = record_tree_equal(decoded, reparsed)
            if verified_payload != payload:
                raise ValueError("decode of emitted DBC returned a different payload")
            if not tree_equal:
                raise ValueError("decoded emitted DBC differs from input records JSON")
            original_sha = original.get("source_sha256") if original else None
            output_sha = hashlib.sha256(dbc_bytes).hexdigest()
            whole_file_equal = bool(original_sha and output_sha == original_sha)
            row.update({
                "status": "encoded_and_redecoded",
                "output": str(output_path),
                "output_size": len(dbc_bytes),
                "payload_size": len(payload),
                "payload_sha256": payload_sha256,
                "payload_byte_exact_to_source": payload_matches_source,
                "record_tree_equal_after_decode": tree_equal,
                "whole_file_byte_exact_to_source": whole_file_equal,
                "original_container_frame_reused": container_report["zstd_source_frame_reused"],
                "container": container_report,
            })
            print(f"[ok] {json_path.name}: rows={decoded['db_changes_table']['record_count']} payload_exact={payload_matches_source} tree_equal={tree_equal} file_exact={whole_file_equal}")
        except Exception as exc:
            row.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}"})
            print(f"[fail] {json_path.name}: {exc}")
        index.append(row)

    index_path = output_dir / "index.json"
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    succeeded = sum(item.get("status") == "encoded_and_redecoded" for item in index)
    print(f"WROTE {index_path} encoded={succeeded}/{len(index)}")
    if succeeded != len(index):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
