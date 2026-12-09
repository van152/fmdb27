#!/usr/bin/env python3
"""Write and self-verify FM24 editor-data afe. archives.

Generated archives and verification manifests are restricted to the workspace
reports/editor_fmf/repacked/ and reports/editor_fmf/generated/ directories. Input members are read-only.
Optional `--generate-aom` adds a validated version-4 details.aom member in memory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import struct
import sys
import time
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FMF_ROOT = ROOT / "reports" / "editor_fmf"
DEFAULT_OUT = FMF_ROOT / "repacked"
GENERATED_OUT = FMF_ROOT / "generated"
DEFAULT_SOURCE_INDEX = FMF_ROOT / "index.json"
sys.path.insert(0, str(ROOT / "tools" / "python"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import zstandard as zstd
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from modding_read_fmf import DirectoryReader
from modding_editor_fmf_crypto import decrypt_body, parse_archive

AFE_MAGIC = bytes.fromhex("02016166652e080000")
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
ENVELOPE_SIZE = 40
DATA_BASE = 26
AOM_MAGIC = b"\x03\x01moa."
AOM_VERSION = 4
AOM_HANDLER = "LEAGUE_DATA_UPDATE_TYPE_HANDLER"
AOM_DEFAULT_AUTHOR = "VAN♂"
AOM_DEFAULT_PROFILE_ID = 0x34EB2875  # observed together with the default author label
AOM_UNKNOWN_PREFIX = b"\x01\x00\x01\x00\x02"
AOM_UNKNOWN_SUFFIX = b"\x01\x00\x10\x01"


def _aom_string(value: str, label: str) -> bytes:
    if not isinstance(value, str) or "\x00" in value:
        raise ValueError(f"AOM {label} must be a NUL-free string")
    encoded = value.encode("utf-8")
    if len(encoded) > 0xFFFFFFFF:
        raise ValueError(f"AOM {label} is too long")
    return struct.pack("<I", len(encoded)) + encoded


def parse_aom(data: bytes) -> dict[str, Any]:
    """Parse the fully observed FM24 details.aom v4 envelope and strings."""
    if len(data) < 8 or data[:6] != AOM_MAGIC:
        raise ValueError(f"unsupported AOM magic: {data[:8].hex()}")
    version = struct.unpack_from("<H", data, 6)[0]
    if version != AOM_VERSION:
        raise ValueError(f"unsupported AOM version {version}")
    pos = 8

    def take_string(label: str) -> tuple[str, int]:
        nonlocal pos
        if pos + 4 > len(data):
            raise ValueError(f"truncated AOM {label} length")
        size = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if size > 1024 * 1024 or pos + size > len(data):
            raise ValueError(f"invalid AOM {label} byte length {size}")
        start = pos
        try:
            value = data[pos:pos + size].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"AOM {label} is not UTF-8") from exc
        pos += size
        return value, start

    handler, handler_offset = take_string("handler")
    if handler != AOM_HANDLER:
        raise ValueError(f"unexpected AOM handler {handler!r}")
    display_name, name_offset = take_string("display_name")
    if pos + 26 > len(data):
        raise ValueError("truncated AOM fixed metadata")
    zero_block = data[pos:pos + 10]
    pos += 10
    ones_block = data[pos:pos + 16]
    pos += 16
    if zero_block != b"\x00" * 10 or ones_block != b"\xff" * 16:
        raise ValueError("AOM fixed metadata sentinel mismatch")
    author, author_offset = take_string("author")
    trailer = data[pos:]
    if len(trailer) != 13 or trailer[:5] != AOM_UNKNOWN_PREFIX or trailer[9:] != AOM_UNKNOWN_SUFFIX:
        raise ValueError(f"unrecognized AOM 13-byte trailer: {trailer.hex()}")
    profile_id = struct.unpack_from("<I", trailer, 5)[0]
    return {
        "magic": data[:6].decode("latin-1"),
        "version": version,
        "handler": handler,
        "handler_offset": handler_offset,
        "display_name": display_name,
        "display_name_offset": name_offset,
        "fixed_zero10": zero_block.hex(),
        "fixed_ff16": ones_block.hex(),
        "author_label": author,
        "author_offset": author_offset,
        "trailer_prefix_hex": trailer[:5].hex(),
        "profile_id_candidate": profile_id,
        "trailer_suffix_hex": trailer[9:].hex(),
        "size": len(data),
    }


def build_aom(display_name: str, author_label: str = AOM_DEFAULT_AUTHOR,
              profile_id: int = AOM_DEFAULT_PROFILE_ID) -> bytes:
    """Build observed AOM v4 structure; profile_id remains a candidate semantic."""
    if not display_name:
        raise ValueError("AOM display_name must not be empty")
    if not author_label:
        raise ValueError("AOM author_label must not be empty")
    if not isinstance(profile_id, int) or not 0 <= profile_id <= 0xFFFFFFFF:
        raise ValueError("AOM profile_id must be an unsigned 32-bit integer")
    data = (
        AOM_MAGIC + struct.pack("<H", AOM_VERSION)
        + _aom_string(AOM_HANDLER, "handler")
        + _aom_string(display_name, "display_name")
        + b"\x00" * 10 + b"\xff" * 16
        + _aom_string(author_label, "author")
        + AOM_UNKNOWN_PREFIX + struct.pack("<I", profile_id) + AOM_UNKNOWN_SUFFIX
    )
    parsed = parse_aom(data)
    if parsed["display_name"] != display_name or parsed["author_label"] != author_label:
        raise AssertionError("AOM builder/parser disagreement")
    return data


def u32_string(value: str) -> bytes:
    encoded = value.encode("utf-8")
    if len(encoded) > 0xFFFFFFFF:
        raise ValueError(f"directory string too long: {value!r}")
    return struct.pack("<I", len(encoded)) + encoded


def validate_component(name: str) -> None:
    if not name or name in (".", "..") or "/" in name or "\\" in name or "\x00" in name:
        raise ValueError(f"unsafe directory component: {name!r}")


def source_times(source_index: Path | None, archive_stem: str | None) -> dict[str, list[int]]:
    if source_index is None or not source_index.exists():
        return {}
    entries = json.loads(source_index.read_text(encoding="utf-8"))
    archive = None
    if archive_stem:
        archive = next((item for item in entries
                        if Path(item.get("file", "")).stem == archive_stem), None)
    if archive is None:
        return {}
    return {item["path"]: [int(x) for x in item.get("time_fields", [0, 0])]
            for item in archive.get("entries", [])}


def collect_members(input_root: Path, root_name: str, preserved_times: dict[str, list[int]]) -> tuple[dict[str, Any], dict[str, bytes]]:
    input_root = input_root.resolve(strict=True)
    if not input_root.is_dir():
        raise ValueError(f"input path is not a directory: {input_root}")
    validate_component(root_name)
    timestamp = int(time.time())
    tree: dict[str, Any] = {"name": root_name, "files": [], "directories": {}}
    contents: dict[str, bytes] = {}
    for current, dirnames, filenames in os.walk(input_root, topdown=True, followlinks=False):
        current_path = Path(current)
        rel_dir = current_path.relative_to(input_root)
        node = tree
        for component in rel_dir.parts:
            node = node["directories"].setdefault(component, {"name": component, "files": [], "directories": {}})
        dirnames[:] = sorted(dirnames)
        for dirname in list(dirnames):
            child = current_path / dirname
            if child.is_symlink():
                raise ValueError(f"symlink directories are not supported: {child}")
            validate_component(dirname)
        for filename in sorted(filenames):
            source_path = current_path / filename
            if source_path.is_symlink() or not source_path.is_file():
                raise ValueError(f"only regular files are supported: {source_path}")
            validate_component(filename)
            rel_path = PurePosixPath(*rel_dir.parts, filename) if rel_dir.parts else PurePosixPath(filename)
            archive_path = str(PurePosixPath(root_name) / rel_path)
            if archive_path in contents:
                raise ValueError(f"duplicate archive member path: {archive_path}")
            data = source_path.read_bytes()
            contents[archive_path] = data
            suffix = Path(filename).suffix
            stem = filename[:-len(suffix)] if suffix else filename
            times = preserved_times.get(archive_path, [timestamp, timestamp])
            if len(times) != 2 or any(x < 0 or x > 0xFFFFFFFFFFFFFFFF for x in times):
                raise ValueError(f"invalid directory time fields for {archive_path}: {times}")
            node["files"].append({
                "path": archive_path,
                "name": stem,
                "extension": suffix,
                "size": len(data),
                "time_fields": times,
                "source_path": str(source_path),
                "plaintext": data,
            })
    if not contents:
        raise ValueError("input directory contains no files")
    return tree, contents


def add_generated_aom(root: dict[str, Any], contents: dict[str, bytes], root_name: str,
                      display_name: str, author_label: str, profile_id: int) -> dict[str, Any]:
    """Add a generated details.aom member in memory without touching the input tree."""
    if root.get("name") != root_name:
        raise ValueError("AOM root name differs from the FMF directory root")
    if display_name != root_name:
        raise ValueError("observed AOM display_name must equal the FMF directory root")
    path = str(PurePosixPath(root_name) / "_data" / "details.aom")
    if path in contents:
        raise ValueError(f"refusing to overwrite existing AOM member {path}")
    aom = build_aom(display_name, author_label, profile_id)
    directory = root["directories"].setdefault(
        "_data", {"name": "_data", "files": [], "directories": {}})
    now = int(time.time())
    directory["files"].append({
        "path": path, "name": "details", "extension": ".aom",
        "size": len(aom), "time_fields": [now, now],
        "source_path": "<generated in memory by build_aom>",
        "plaintext": aom,
    })
    contents[path] = aom
    return parse_aom(aom)


def serialize_directory(root: dict[str, Any], offsets: dict[str, dict[str, int]]) -> bytes:
    output = bytearray()

    def write_node(node: dict[str, Any]) -> None:
        name = node["name"]
        validate_component(name)
        output.extend(u32_string(name))
        files = node["files"]
        output.extend(struct.pack("<I", len(files)))
        for item in files:
            output.extend(u32_string(item["name"]))
            output.extend(u32_string(item["extension"]))
            entry = offsets[item["path"]]
            times = item["time_fields"]
            output.extend(struct.pack("<5Q", entry["offset"], entry["packed_size"], entry["size"], times[0], times[1]))
        directories = [node["directories"][key] for key in sorted(node["directories"])]
        output.extend(struct.pack("<I", len(directories)))
        for child in directories:
            write_node(child)

    write_node(root)
    return bytes(output)


def build_archive(root: dict[str, Any], contents: dict[str, bytes], compress_level: int = 3) -> tuple[bytes, dict[str, Any]]:
    members: list[dict[str, Any]] = []

    def flatten(node: dict[str, Any]) -> None:
        members.extend(node["files"])
        for key in sorted(node["directories"]):
            flatten(node["directories"][key])

    flatten(root)
    if set(item["path"] for item in members) != set(contents):
        raise ValueError("member-tree/content path sets differ")

    data_region = bytearray()
    directory_offsets: dict[str, dict[str, int]] = {}
    for item in members:
        plaintext = contents[item["path"]]
        key = secrets.token_bytes(16)
        iv = secrets.token_bytes(16)
        encryptor = Cipher(algorithms.AES(key), modes.CTR(iv)).encryptor()
        ciphertext = encryptor.update(plaintext) + encryptor.finalize()
        if len(ciphertext) != len(plaintext):
            raise ValueError("AES-CTR changed member length unexpectedly")
        envelope = struct.pack("<II", 16, 16) + key + iv
        offset = len(data_region)
        packed = envelope + ciphertext
        data_region.extend(packed)
        directory_offsets[item["path"]] = {
            "offset": offset, "packed_size": len(packed), "size": len(plaintext),
        }

    directory_payload = serialize_directory(root, directory_offsets)
    frame = zstd.ZstdCompressor(level=compress_level, write_content_size=False).compress(directory_payload)
    if not frame.startswith(ZSTD_MAGIC):
        raise ValueError("zstd compressor returned an invalid frame")
    if zstd.frame_content_size(frame) not in (-1, zstd.CONTENTSIZE_UNKNOWN):
        raise ValueError("directory zstd frame unexpectedly declares content size")

    toc_offset = DATA_BASE + len(data_region)
    header = AFE_MAGIC + struct.pack("<QQ", toc_offset - 9, DATA_BASE - 9) + b"\x00"
    if len(header) != DATA_BASE:
        raise AssertionError(f"AFE header length is {len(header)}, expected {DATA_BASE}")
    archive = header + bytes(data_region) + FMF_MAGIC + frame
    manifest = {
        "data_base": DATA_BASE,
        "toc_offset": toc_offset,
        "data_region_size": len(data_region),
        "directory_payload_size": len(directory_payload),
        "directory_frame_size": len(frame),
        "member_count": len(members),
        "members": [
            {"path": item["path"], **directory_offsets[item["path"]],
             "sha256": hashlib.sha256(contents[item["path"]]).hexdigest(),
             "time_fields": item["time_fields"]}
            for item in members
        ],
    }
    return archive, manifest


def verify_roundtrip(archive_path: Path, contents: dict[str, bytes]) -> dict[str, Any]:
    parsed = parse_archive(archive_path)
    decoded: dict[str, bytes] = {}
    rows = []
    aom_checks = []
    for record, envelope, body in parsed["entries"]:
        path = record["path"]
        if path in decoded:
            raise ValueError(f"reader returned duplicate member path: {path}")
        plaintext = decrypt_body(envelope, body)
        decoded[path] = plaintext
        row = {"path": path, "size": len(plaintext), "sha256": hashlib.sha256(plaintext).hexdigest()}
        if PurePosixPath(path).suffix.lower() == ".aom":
            aom_info = parse_aom(plaintext)
            row["aom_parse"] = aom_info
            aom_checks.append({"path": path, **aom_info})
        rows.append(row)
    input_paths = set(contents)
    output_paths = set(decoded)
    if input_paths != output_paths:
        raise ValueError(f"member-path round trip mismatch: missing={sorted(input_paths-output_paths)} extra={sorted(output_paths-input_paths)}")
    differences = []
    for path in sorted(input_paths):
        if decoded[path] != contents[path]:
            expected, actual = contents[path], decoded[path]
            mismatch = next((i for i, (a, b) in enumerate(zip(expected, actual)) if a != b), min(len(expected), len(actual)))
            differences.append({"path": path, "expected_size": len(expected), "actual_size": len(actual), "first_difference_offset": mismatch})
    if differences:
        raise ValueError(f"byte-exact member verification failed: {differences[:3]}")
    return {
        "reader": "scripts/modding_editor_fmf_crypto.py parse_archive + decrypt_body",
        "reader_entry_count": parsed["entry_count"],
        "reader_data_base": parsed["data_base"],
        "reader_toc_offset": parsed["toc_offset"],
        "member_paths_equal": True,
        "byte_exact_member_content": True,
        "byte_differences": 0,
        "aom_documents_semantically_parsed": len(aom_checks),
        "aom_documents": aom_checks,
        "verified_members": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build and self-verify editor-data afe. archives")
    parser.add_argument("--input-dir", required=True, help="directory containing the plaintext member tree")
    parser.add_argument("--output", required=True, help="output .fmf path; must be under reports/editor_fmf/repacked/ or generated/")
    parser.add_argument("--root-name", help="root directory name stored in the FMF directory (default: input directory basename)")
    parser.add_argument("--source-index", default=str(DEFAULT_SOURCE_INDEX), help="optional decrypted-archive index for preserving the two directory time fields")
    parser.add_argument("--source-archive-stem", help="source archive stem in source-index, e.g. 世界0.26.2; used to preserve time fields")
    parser.add_argument("--zstd-level", type=int, default=3)
    parser.add_argument("--generate-aom", action="store_true",
                        help="add a new _data/details.aom member in memory (input tree remains unchanged)")
    parser.add_argument("--aom-name", help="optional assertion of AOM display name; must equal --root-name")
    parser.add_argument("--aom-author", default=AOM_DEFAULT_AUTHOR,
                        help=f"AOM author/profile label (observed default: {AOM_DEFAULT_AUTHOR})")
    parser.add_argument("--aom-profile-id", type=lambda value: int(value, 0), default=AOM_DEFAULT_PROFILE_ID,
                        help="u32 trailer/profile-id candidate; accepts decimal or 0x-prefixed value")
    args = parser.parse_args()

    input_root = Path(args.input_dir)
    root_name = args.root_name or input_root.name
    output_path = Path(args.output).resolve()
    allowed_output_roots = (DEFAULT_OUT.resolve(), GENERATED_OUT.resolve())
    if not any(output_path.is_relative_to(folder) for folder in allowed_output_roots):
        raise SystemExit("output must be inside reports/editor_fmf/repacked/ or reports/editor_fmf/generated/")
    if output_path.suffix.lower() != ".fmf":
        raise SystemExit("output filename must end in .fmf")
    if input_root.resolve(strict=True) == output_path:
        raise SystemExit("output path cannot replace the input directory")

    if args.aom_name and not args.generate_aom:
        raise SystemExit("--aom-name requires --generate-aom")
    times = source_times(Path(args.source_index) if args.source_index else None, args.source_archive_stem)
    tree, contents = collect_members(input_root, root_name, times)
    generated_aom = None
    if args.generate_aom:
        generated_aom = add_generated_aom(tree, contents, root_name,
                                          args.aom_name or root_name,
                                          args.aom_author, args.aom_profile_id)
    archive, build_manifest = build_archive(tree, contents, args.zstd_level)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(archive)
    try:
        verification = verify_roundtrip(output_path, contents)
    except Exception:
        output_path.unlink(missing_ok=True)
        raise

    result = {
        "output": str(output_path),
        "archive_size": len(archive),
        "archive_sha256": hashlib.sha256(archive).hexdigest(),
        "format": "afe. header + per-member 40-byte envelope/AES-128-CTR + fmf. zstd directory frame",
        "build": build_manifest,
        "generated_aom": generated_aom,
        "verification": verification,
        "game_or_editor_load_tested": False,
        "warning": "Container and byte-exact member round-trip were verified with the local reader/decryptor only; the archive has not been loaded by FM24 or the Pre-Game Editor.",
    }
    manifest_path = output_path.with_suffix(output_path.suffix + ".verification.json")
    manifest_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "output": str(output_path), "size": len(archive), "sha256": result["archive_sha256"],
        "members": verification["reader_entry_count"], "byte_exact_member_content": True,
        "verification_manifest": str(manifest_path),
        "game_or_editor_load_tested": False,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
