#!/usr/bin/env python3
"""Read and extract unencrypted FM24 save-game fmf. containers.

The input save is copied into reports/save_decode/samples/ before it is parsed.
All reports/extracted members stay under reports/save_decode/; the source save
and user Documents are never modified.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import io
import json
import shutil
import struct
import sys
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SAVE_ROOT = ROOT / "reports" / "save_decode"
SAMPLES = SAVE_ROOT / "samples"
MAX_DIRECTORY_SIZE = 64 * 1024 * 1024
MAX_MEMBER_SIZE = 1024 * 1024 * 1024
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")

if str(ROOT / "tools" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools" / "python"))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
sys.dont_write_bytecode = True

import zstandard as zstd
from modding_read_fmf import DirectoryReader


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def ensure_save_copy(input_path: Path) -> Path:
    """Copy an external input to samples before inspecting any bytes."""
    source = input_path.expanduser().resolve(strict=True)
    if not source.is_file():
        raise ValueError(f"save input is not a regular file: {source}")
    try:
        source.relative_to(SAMPLES.resolve())
        return source
    except ValueError:
        pass

    SAMPLES.mkdir(parents=True, exist_ok=True)
    temporary = SAMPLES / (source.name + ".copying")
    if temporary.exists():
        temporary.unlink()
    shutil.copyfile(source, temporary)
    copied_hash = hashlib.sha256(temporary.read_bytes()).hexdigest()
    preferred = SAMPLES / source.name
    if preferred.exists():
        existing_hash = hashlib.sha256(preferred.read_bytes()).hexdigest()
        if existing_hash == copied_hash:
            temporary.unlink()
            return preferred
        preferred = SAMPLES / f"{source.stem}-{copied_hash[:12]}{source.suffix}"
        if preferred.exists():
            if hashlib.sha256(preferred.read_bytes()).hexdigest() == copied_hash:
                temporary.unlink()
                return preferred
            raise FileExistsError(f"sample hash-name collision: {preferred}")
    temporary.replace(preferred)
    return preferred


def safe_workspace_path(path: Path, base: Path = SAVE_ROOT) -> Path:
    result = path.expanduser().resolve()
    if not result.is_relative_to(base.resolve()):
        raise ValueError(f"output must stay inside {base}: {result}")
    return result


def decompress_frame(frame: bytes, max_size: int) -> bytes:
    if not frame.startswith(ZSTD_MAGIC):
        raise ValueError(f"missing Zstandard frame: {frame[:8].hex()}")
    with zstd.ZstdDecompressor().stream_reader(
        io.BytesIO(frame), read_across_frames=False
    ) as reader:
        result = reader.read(max_size + 1)
    if len(result) > max_size:
        raise ValueError(f"decompressed data exceeds safety limit ({max_size} bytes)")
    return result


def parse_save(path: Path) -> dict[str, Any]:
    """Parse directory metadata only; does not decompress member contents."""
    data = path.read_bytes()
    if len(data) < 26 or data[:9] != FMF_MAGIC:
        raise ValueError(f"unsupported save fmf. signature/header: {data[:9].hex()}")
    toc_field = struct.unpack_from("<Q", data, 9)[0]
    base_field = struct.unpack_from("<Q", data, 17)[0]
    # Like other FM24 fmf. variants, the stored offsets are relative to byte 9.
    toc = 9 + toc_field
    data_base = 9 + base_field
    header_byte_25 = data[25]
    if not (26 <= data_base <= toc < len(data)):
        raise ValueError(f"save offsets outside file: base={data_base}, toc={toc}, size={len(data)}")
    if data[toc : toc + 9] != FMF_MAGIC:
        raise ValueError(f"missing nested fmf. directory header at 0x{toc:x}")
    directory_frame = data[toc + 9 :]
    directory_params = zstd.get_frame_parameters(directory_frame)
    directory = zstd.ZstdDecompressor().decompress(
        directory_frame, max_output_size=MAX_DIRECTORY_SIZE, allow_extra_data=False
    )
    if len(directory) > MAX_DIRECTORY_SIZE:
        raise ValueError(f"decompressed directory exceeds safety limit ({MAX_DIRECTORY_SIZE} bytes)")
    reader = DirectoryReader(directory)
    reader.directory()
    if reader.pos != len(directory):
        raise ValueError(f"unparsed save directory bytes: {len(directory) - reader.pos}")

    seen: set[str] = set()
    intervals: list[tuple[int, int, str]] = []
    for entry in reader.entries:
        relative = PurePosixPath(entry["path"])
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise ValueError(f"unsafe save member path: {entry['path']!r}")
        if entry["path"] in seen:
            raise ValueError(f"duplicate save member path: {entry['path']}")
        seen.add(entry["path"])
        if entry["size"] > MAX_MEMBER_SIZE:
            raise ValueError(f"save member exceeds extraction safety limit: {entry['path']}")
        start = data_base + int(entry["offset"])
        end = start + int(entry["packed_size"])
        if start < data_base or end > toc or end < start:
            raise ValueError(f"save member outside data region: {entry['path']}")
        intervals.append((start, end, entry["path"]))
        entry["absolute_offset"] = start
    ordered = sorted(intervals)
    for left, right in zip(ordered, ordered[1:]):
        if left[1] > right[0]:
            raise ValueError(f"overlapping save members: {left[2]} and {right[2]}")
    packed_member_total = sum(end - start for start, end, _ in intervals)
    member_region_size = toc - data_base
    last_member_end = max((end for _, end, _ in intervals), default=data_base)

    return {
        "source_sample": str(path),
        "file_size": len(data),
        "sha256": sha256_bytes(data),
        "container_magic": data[:9].hex(),
        "toc_field_u64_at_9": toc_field,
        "toc_offset_absolute": toc,
        "data_base_field_u64_at_17": base_field,
        "data_base_absolute": data_base,
        "header_byte_at_25": header_byte_25,
        "header_byte_at_25_semantics": (
            "unresolved; this byte is not the leaf member count in the inspected save"
        ),
        "toc_prefix_9_bytes": data[toc - 9 : toc].hex(),
        "toc_prefix_9_semantics": (
            "raw bytes immediately before the directory marker; in the four fully checked "
            "saves, the last member ends exactly at this marker, so these bytes are the tail "
            "of the final member frame, not a separate 9-byte gap"
        ),
        "member_region_size": member_region_size,
        "packed_member_bytes_total": packed_member_total,
        "uncovered_member_region_bytes": member_region_size - packed_member_total,
        "last_member_end_absolute": last_member_end,
        "last_member_gap_to_toc": toc - last_member_end,
        "directory_magic": data[toc : toc + 9].hex(),
        "directory_frame_offset": toc + 9,
        "directory_frame_size": len(directory_frame),
        "directory_frame_parameters": {
            "content_size": zstd.frame_content_size(directory_frame),
            "window_size": directory_params.window_size,
            "dict_id": directory_params.dict_id,
            "has_checksum": directory_params.has_checksum,
            "header_size": zstd.frame_header_size(directory_frame),
        },
        "directory_payload_size": len(directory),
        "toc_entry_fixed_record_size": 40,
        "directory_wire_layout": [
            "recursive node: u32le folder-name byte length + UTF-8 folder name",
            "u32le file-entry count",
            "for each file: u32le name length + UTF-8 name; u32le extension length + UTF-8 extension; 5 x u64le fields",
            "u32le child-directory count, followed by recursive child nodes",
        ],
        "toc_entry_wire_layout": [
            "u32le name byte length + UTF-8 name",
            "u32le extension byte length + UTF-8 extension",
            "u64le member offset relative to data_base",
            "u64le compressed frame byte length",
            "u64le decompressed member byte length",
            "u64le time_field_1",
            "u64le time_field_2",
            "no explicit hash/type field in the observed 40-byte fixed record",
        ],
        "directory_entry_count": len(reader.entries),
        "entries": reader.entries,
    }


def extract_member(path: Path, info: dict[str, Any], member_name: str,
                   output_dir: Path) -> dict[str, Any]:
    entries = info["entries"]
    matches = [entry for entry in entries if entry["path"] == member_name]
    if not matches:
        basename_matches = [entry for entry in entries
                            if PurePosixPath(entry["path"]).name == member_name]
        if len(basename_matches) == 1:
            matches = basename_matches
        elif len(basename_matches) > 1:
            raise KeyError(f"ambiguous member basename {member_name!r}; pass the full archive path")
    if not matches:
        raise KeyError(f"save member not found: {member_name!r}")
    entry = matches[0]
    data = path.read_bytes()
    start = int(entry["absolute_offset"])
    packed = data[start : start + int(entry["packed_size"])]
    decoded = decompress_frame(packed, int(entry["size"]))
    if len(decoded) != int(entry["size"]):
        raise ValueError(f"decoded member size mismatch: {len(decoded)} != {entry['size']}")

    relative = PurePosixPath(entry["path"])
    destination = safe_workspace_path(output_dir / Path(*relative.parts))
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(decoded)
    return {
        "source_sample": str(path),
        "member": entry["path"],
        "offset": entry["offset"],
        "absolute_offset": start,
        "packed_size": entry["packed_size"],
        "decoded_size": len(decoded),
        "declared_size": entry["size"],
        "member_prefix_hex_32": decoded[:32].hex(),
        "compressed_sha256": sha256_bytes(packed),
        "decoded_sha256": sha256_bytes(decoded),
        "output": str(destination),
    }


def validate_all_members(path: Path, info: dict[str, Any]) -> dict[str, Any]:
    """Decompress every declared member, require exactly one frame and verify its checksum."""
    data = path.read_bytes()
    results: list[dict[str, Any]] = []
    checksum_frames = 0
    decoded_total = 0
    for entry in info["entries"]:
        start = int(entry["absolute_offset"])
        end = start + int(entry["packed_size"])
        frame = data[start:end]
        if not frame.startswith(ZSTD_MAGIC):
            raise ValueError(f"member frame magic mismatch: {entry['path']}")
        params = zstd.get_frame_parameters(frame)
        raw = zstd.ZstdDecompressor().decompress(
            frame, max_output_size=max(1, int(entry["size"])), allow_extra_data=False
        )
        if len(raw) != int(entry["size"]):
            raise ValueError(f"decoded member size mismatch for {entry['path']}: "
                             f"{len(raw)} != {entry['size']}")
        checksum_frames += int(params.has_checksum)
        decoded_total += len(raw)
        results.append({
            "path": entry["path"],
            "frame_size": len(frame),
            "frame_content_size": zstd.frame_content_size(frame),
            "window_size": params.window_size,
            "dict_id": params.dict_id,
            "has_checksum": params.has_checksum,
            "header_size": zstd.frame_header_size(frame),
            "decoded_size": len(raw),
            "decoded_sha256": sha256_bytes(raw),
            "validation": "one complete Zstandard frame decompressed; size and any frame checksum verified",
        })
    return {
        "member_count": len(results),
        "decompressed_member_count": len(results),
        "frame_checksum_count": checksum_frames,
        "total_decoded_bytes": decoded_total,
        "members": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only FM24 save fmf. directory reader/extractor")
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--list", metavar="SAVE", help="list every member and write a JSON index")
    actions.add_argument("--toc", metavar="SAVE",
                         help="dump all TOC fields and fully decompress/check every member")
    actions.add_argument("--extract", nargs=2, metavar=("SAVE", "MEMBER"),
                         help="extract one member by full path or unique basename")
    parser.add_argument("--output-dir", type=Path,
                        help="workspace extraction root (default reports/save_decode/extracted/<save stem>)")
    args = parser.parse_args()

    try:
        archive_arg = Path(args.list if args.list is not None else
                           args.toc if args.toc is not None else args.extract[0])
        sample_path = ensure_save_copy(archive_arg)
        info = parse_save(sample_path)
        if args.toc is not None:
            validation = validate_all_members(sample_path, info)
            toc_path = safe_workspace_path(SAVE_ROOT / "toc" / f"{sample_path.stem}.toc.json")
            toc_path.parent.mkdir(parents=True, exist_ok=True)
            dump = {key: value for key, value in info.items() if key != "entries"}
            dump["toc_entry_count"] = len(info["entries"])
            dump["toc_entries"] = info["entries"]
            dump["full_member_validation"] = validation
            toc_path.write_text(json.dumps(dump, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
            print(json.dumps({key: dump[key] for key in (
                "source_sample", "file_size", "sha256", "data_base_absolute",
                "toc_offset_absolute", "directory_payload_size", "toc_entry_count",
                "full_member_validation") if key != "full_member_validation"},
                ensure_ascii=False, indent=2))
            print(json.dumps({key: validation[key] for key in (
                "decompressed_member_count", "frame_checksum_count", "total_decoded_bytes")},
                ensure_ascii=False, indent=2))
            print("full TOC dump:", toc_path)
            return 0
        if args.list is not None:
            list_dir = safe_workspace_path(SAVE_ROOT / "lists")
            list_dir.mkdir(parents=True, exist_ok=True)
            index_path = list_dir / f"{sample_path.stem}.members.json"
            index_path.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n",
                                  encoding="utf-8")
            extension_counts = collections.Counter(PurePosixPath(e["path"]).suffix.lower()
                                                   for e in info["entries"])
            print(json.dumps({key: info[key] for key in (
                "source_sample", "file_size", "sha256", "data_base_absolute",
                "toc_offset_absolute", "header_byte_at_25", "directory_entry_count",
                "directory_payload_size")}, ensure_ascii=False, indent=2))
            print("extensions:", json.dumps(dict(extension_counts), ensure_ascii=False, sort_keys=True))
            print("full member list:", index_path)
            return 0

        member_name = args.extract[1]
        output_dir = args.output_dir or (SAVE_ROOT / "extracted" / sample_path.stem)
        output_dir = safe_workspace_path(output_dir)
        result = extract_member(sample_path, info, member_name, output_dir)
        report_dir = safe_workspace_path(SAVE_ROOT / "extractions")
        report_dir.mkdir(parents=True, exist_ok=True)
        report_name = f"{sample_path.stem}-{Path(PurePosixPath(result['member']).name).name}.json"
        report_path = report_dir / report_name
        report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print(f"extraction report: {report_path}")
        return 0
    except (OSError, ValueError, KeyError, zstd.ZstdError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
