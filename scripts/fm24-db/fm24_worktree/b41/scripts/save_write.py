#!/usr/bin/env python3
"""FM24 save write-back prototype (b37): container-level rebuild of a ``.fm`` save.

Scope and honesty boundary
--------------------------
This tool rewrites the *container* of a real FM24 save: it keeps every untouched
member's compressed frame byte-for-byte, replaces the target member's frame with a
fresh single Zstandard frame (checksum regenerated, window descriptor 1 MiB, no
dictionary, no declared content size), re-patches the directory entry fields and
re-emits the directory frame plus the outer header. Everything it claims is
verified locally against the original save (decoded SHA-256 per member, frame
parameters, TOC re-parse).

It does **not** claim that FM24 accepts the result. Game loading is L4 evidence
and this workspace has 0 L4 items; running the game/editor is forbidden here.
Nothing outside the workspace is written; the source save is copied into
``reports/save_decode/samples/`` before any byte is inspected.

Usage
-----
    python -I scripts/save_write.py --selftest
    python -I scripts/save_write.py --members
    python -I scripts/save_write.py --patch "1 1-大连人/game_db.dat" 0x1C52362 d430

Exit codes: 0 = checks passed, 1 = a data check failed, 2 = usage / fatal error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SAVE_ROOT = ROOT / "reports" / "save_decode"
SAMPLES = SAVE_ROOT / "samples"
WRITEBACK = SAVE_ROOT / "writeback"
DEFAULT_SAVE = SAMPLES / "1 1-大连人.fm"
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
MAX_DIRECTORY_SIZE = 64 * 1024 * 1024
WINDOW_1MIB_DESCRIPTOR = 0x50  # window_log = 10 + (0x50 >> 3) = 20 -> 1 MiB, mantissa 0
ZSTD_LEVEL = 2  # reproduces the sample directory frame's compressed blocks byte-for-byte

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

import modding_read_save as save_reader  # read-only reuse: sample copy + TOC validation


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def workspace_path(path: Path) -> Path:
    resolved = path.expanduser().resolve()
    if not resolved.is_relative_to(ROOT):
        raise ValueError(f"output must stay inside the workspace: {resolved}")
    return resolved


# --------------------------------------------------------------------------- #
# directory (de)serialisation with byte positions
# --------------------------------------------------------------------------- #
def walk_directory(payload: bytes) -> list[dict[str, Any]]:
    """Parse the decompressed directory, recording each entry's 40-byte record position.

    Mirrors ``modding_read_fmf.DirectoryReader`` / reports/save_decode/SAVE_FORMAT.md
    and additionally keeps ``fixed_pos`` so single fields can be patched in place.
    """
    entries: list[dict[str, Any]] = []
    pos = 0

    def u32() -> int:
        nonlocal pos
        value = struct.unpack_from("<I", payload, pos)[0]
        pos += 4
        return value

    def string() -> str:
        nonlocal pos
        length = u32()
        if length > 4096 or pos + length > len(payload):
            raise ValueError(f"invalid directory string length {length} at 0x{pos - 4:x}")
        value = payload[pos : pos + length].decode("utf-8")
        pos += length
        return value

    def node(folder: str, depth: int) -> None:
        nonlocal pos
        if depth > 40:
            raise ValueError("excessive directory nesting")
        name = string()
        full_folder = f"{folder}/{name}" if folder else name
        count = u32()
        if count > 200000:
            raise ValueError(f"excessive file count {count}")
        for _ in range(count):
            file_name = string()
            extension = string()
            fixed_pos = pos
            offset, packed, size, time1, time2 = struct.unpack_from("<5Q", payload, pos)
            pos += 40
            entries.append({
                "path": f"{full_folder}/{file_name}{extension}",
                "folder": full_folder,
                "name": file_name,
                "extension": extension,
                "offset": offset,
                "packed_size": packed,
                "size": size,
                "time_fields": [time1, time2],
                "fixed_pos": fixed_pos,
            })
        children = u32()
        if children > 200000:
            raise ValueError(f"excessive folder count {children}")
        for _ in range(children):
            node(full_folder, depth + 1)

    node("", 0)
    if pos != len(payload):
        raise ValueError(f"unparsed directory bytes: {len(payload) - pos}")
    return entries


def parse_container(path: Path) -> dict[str, Any]:
    """Container facts (outer header + directory payload + positioned entries)."""
    data = path.read_bytes()
    if len(data) < 26 or data[:9] != FMF_MAGIC:
        raise ValueError(f"unsupported save fmf. signature: {data[:9].hex()}")
    toc = 9 + struct.unpack_from("<Q", data, 9)[0]
    data_base = 9 + struct.unpack_from("<Q", data, 17)[0]
    header_byte_25 = data[25]
    if not (26 <= data_base <= toc < len(data)):
        raise ValueError("save offsets outside file")
    if data[toc : toc + 9] != FMF_MAGIC:
        raise ValueError("missing nested fmf. directory header")
    directory_frame = data[toc + 9 :]
    payload = zstd.ZstdDecompressor().decompress(
        directory_frame, max_output_size=MAX_DIRECTORY_SIZE, allow_extra_data=False)
    entries = walk_directory(payload)
    for entry in entries:
        entry["absolute_offset"] = data_base + int(entry["offset"])
        if entry["absolute_offset"] + int(entry["packed_size"]) > toc:
            raise ValueError(f"member outside data region: {entry['path']}")
    intervals = sorted((e["absolute_offset"], e["absolute_offset"] + int(e["packed_size"]))
                       for e in entries)
    gaps = [(intervals[i][1], intervals[i + 1][0]) for i in range(len(intervals) - 1)
            if intervals[i][1] != intervals[i + 1][0]]
    return {
        "path": str(path), "data": data, "file_size": len(data), "sha256": sha256_bytes(data),
        "toc_offset": toc, "data_base": data_base, "header_byte_25": header_byte_25,
        "header_len": data_base,
        "directory_frame": directory_frame, "directory_frame_size": len(directory_frame),
        "directory_payload": payload, "directory_payload_size": len(payload),
        "entry_count": len(entries), "entries": entries, "member_region_gaps": gaps,
    }


# --------------------------------------------------------------------------- #
# zstd frame helpers
# --------------------------------------------------------------------------- #
def compression_params() -> zstd.ZstdCompressionParameters:
    """Match the sample writer: level-2 family, 1 MiB window, checksum, no size/dict."""
    return zstd.ZstdCompressionParameters.from_level(
        ZSTD_LEVEL, window_log=20, force_max_window=True,
        write_checksum=True, write_content_size=False, write_dict_id=False)


def compress_frame(raw: bytes) -> bytes:
    return zstd.ZstdCompressor(compression_params=compression_params()).compress(raw)


def force_declared_window(frame: bytes) -> bytes:
    """Declare a 1 MiB window in the frame header when the layout allows it.

    zstandard shrinks the declared window for small inputs; every member frame in the
    four real saves declares 1 MiB (window descriptor 0x50), so the prototype does the
    same. Only frames without a dictionary id / content size / single-segment flag
    (header size 6) are touched; the content is re-verified afterwards.
    """
    if len(frame) < 6 or frame[:4] != bytes.fromhex("28b52ffd"):
        raise ValueError("not a Zstandard frame")
    header_size = zstd.frame_header_size(frame)
    descriptor = frame[4]
    single_segment = bool(descriptor & 0x20)
    has_dict_id = bool(descriptor & 0x03)
    if header_size == 6 and not single_segment and not has_dict_id:
        if frame[5] != WINDOW_1MIB_DESCRIPTOR:
            frame = frame[:5] + bytes([WINDOW_1MIB_DESCRIPTOR]) + frame[6:]
    return frame


def frame_facts(frame: bytes) -> dict[str, Any]:
    params = zstd.get_frame_parameters(frame)
    return {
        "frame_size": len(frame),
        "content_size": zstd.frame_content_size(frame),
        "window_size": params.window_size,
        "dict_id": params.dict_id,
        "has_checksum": params.has_checksum,
        "header_size": zstd.frame_header_size(frame),
    }


def check_frame_contract(facts: dict[str, Any]) -> list[str]:
    """Single-frame export contract from SAVE_FORMAT.md; returns problem strings."""
    problems = []
    if facts["window_size"] != 1 << 20:
        problems.append(f"window_size={facts['window_size']} != 1048576")
    if facts["dict_id"] != 0:
        problems.append(f"dict_id={facts['dict_id']} != 0")
    if not facts["has_checksum"]:
        problems.append("frame checksum flag not set")
    if facts["content_size"] != -1:
        problems.append(f"content_size={facts['content_size']} != unknown(-1)")
    return problems


def recompress_member(original_frame: bytes, raw: bytes) -> dict[str, Any]:
    """Recompress ``raw`` and self-verify the new frame decodes back to the same bytes."""
    frame = force_declared_window(compress_frame(raw))
    decoded = zstd.ZstdDecompressor().decompress(
        frame, max_output_size=max(1, len(raw)), allow_extra_data=False)
    if decoded != raw:
        raise ValueError("recompressed frame does not decode back to the input bytes")
    return {
        "frame": frame,
        "facts": frame_facts(frame),
        "decoded_sha256": sha256_bytes(decoded),
        "bytes_identical_to_original_frame": frame == original_frame,
    }


# --------------------------------------------------------------------------- #
# the rewrite itself
# --------------------------------------------------------------------------- #
def select_entry(container: dict[str, Any], member: str) -> dict[str, Any]:
    entries = container["entries"]
    exact = [e for e in entries if e["path"] == member]
    if exact:
        return exact[0]
    by_base = [e for e in entries if Path(e["path"]).name == member or e["name"] == member]
    if len(by_base) == 1:
        return by_base[0]
    if len(by_base) > 1:
        raise ValueError(f"ambiguous member name {member!r}: {len(by_base)} matches")
    raise ValueError(f"member not found: {member!r}")


def apply_patches(raw: bytearray, patches: list[tuple[int, bytes]]) -> bytearray:
    for offset, payload in patches:
        if offset < 0 or offset + len(payload) > len(raw):
            raise ValueError(f"patch range 0x{offset:x}+{len(payload)} outside member "
                             f"({len(raw)} bytes)")
        raw[offset : offset + len(payload)] = payload
    return raw


def write_back(source: Path, member: str, patches: list[tuple[int, bytes]],
               output: Path | None) -> dict[str, Any]:
    """Rewrite the container with one member replaced; returns a report dictionary."""
    sample = save_reader.ensure_save_copy(source)
    container = parse_container(sample)
    if container["member_region_gaps"]:
        raise ValueError("member region has gaps; this prototype only rebuilds tight layouts")
    target = select_entry(container, member)
    data = container["data"]

    original_frame = data[target["absolute_offset"]:
                          target["absolute_offset"] + int(target["packed_size"])]
    raw = save_reader.decompress_frame(original_frame, int(target["size"]))
    if len(raw) != int(target["size"]):
        raise ValueError("member decoded size mismatch")
    patched = apply_patches(bytearray(raw), patches)
    changed_byte_count = sum(1 for offset, payload in patches
                             if bytes(raw[offset:offset + len(payload)]) != payload)
    result = recompress_member(original_frame, bytes(patched))

    payload = bytearray(container["directory_payload"])
    parts: list[bytes] = []
    running = 0
    for entry in sorted(container["entries"], key=lambda e: e["absolute_offset"]):
        if entry["path"] == target["path"]:
            frame = result["frame"]
            unpacked = len(patched)
        else:
            frame = data[entry["absolute_offset"]:
                         entry["absolute_offset"] + int(entry["packed_size"])]
            unpacked = int(entry["size"])
        struct.pack_into("<3Q", payload, entry["fixed_pos"], running, len(frame), unpacked)
        parts.append(frame)
        running += len(frame)
    member_region = b"".join(parts)
    new_toc = container["data_base"] + len(member_region)

    directory_frame = force_declared_window(compress_frame(bytes(payload)))
    directory_decoded = zstd.ZstdDecompressor().decompress(
        directory_frame, max_output_size=MAX_DIRECTORY_SIZE, allow_extra_data=False)
    if directory_decoded != bytes(payload):
        raise ValueError("recompressed directory frame does not decode back")

    output = workspace_path(output or (WRITEBACK / f"{sample.stem}-edited.fm"))
    output.parent.mkdir(parents=True, exist_ok=True)
    header = bytearray(data[: container["header_len"]])
    struct.pack_into("<Q", header, 9, new_toc - 9)
    output.write_bytes(bytes(header) + member_region + FMF_MAGIC + directory_frame)

    return {
        "source_sample": str(sample),
        "source_sha256": container["sha256"],
        "member": target["path"],
        "member_offset_in_file": target["absolute_offset"],
        "member_frame_size_before": len(original_frame),
        "member_frame_size_after": len(result["frame"]),
        "member_unpacked_size": len(patched),
        "member_unpacked_sha256_before": sha256_bytes(raw),
        "member_unpacked_sha256_after": sha256_bytes(bytes(patched)),
        "patches": [{"offset": hex(o), "bytes": p.hex()} for o, p in patches],
        "patch_changed_bytes": changed_byte_count,
        "recompressed_frame_facts": result["facts"],
        "recompressed_frame_byte_identical": result["bytes_identical_to_original_frame"],
        "directory": {
            "payload_size": len(payload),
            "frame_size_before": container["directory_frame_size"],
            "frame_size_after": len(directory_frame),
            "facts": frame_facts(directory_frame),
        },
        "container": {
            "new_toc_absolute": new_toc,
            "new_data_base": container["data_base"],
            "header_byte_at_25": container["header_byte_25"],
            "member_region_bytes": len(member_region),
            "entry_count": container["entry_count"],
        },
        "output": str(output),
        "output_size": output.stat().st_size,
        "output_sha256": sha256_bytes(output.read_bytes()),
    }


# --------------------------------------------------------------------------- #
# verification of an output save against the source save
# --------------------------------------------------------------------------- #
def verify_output(source: Path, output: Path, target_member: str,
                  patch_ranges: list[tuple[int, int]]) -> dict[str, Any]:
    """Compare an output save with its source save member by member.

    ``patch_ranges`` are the (offset, length) edits requested for the target member;
    an empty list means the run must be a pure round trip (content identical).
    """
    expect_content_change = bool(patch_ranges)
    source_sample = save_reader.ensure_save_copy(source)
    before = save_reader.parse_save(source_sample)
    after = save_reader.parse_save(output)
    before_data = source_sample.read_bytes()
    after_data = output.read_bytes()

    names_before = [e["path"] for e in before["entries"]]
    names_after = [e["path"] for e in after["entries"]]
    per_member: list[dict[str, Any]] = []
    content_same = 0
    target_content_same = False
    target_delta_confined = True
    frame_same = 0
    frame_problems: list[str] = []
    after_by_path = {e["path"]: e for e in after["entries"]}
    for entry in before["entries"]:
        old_frame = before_data[entry["absolute_offset"]:
                                entry["absolute_offset"] + int(entry["packed_size"])]
        new_entry = after_by_path.get(entry["path"])
        if new_entry is None:
            per_member.append({"path": entry["path"], "error": "missing in output"})
            continue
        new_frame = after_data[new_entry["absolute_offset"]:
                               new_entry["absolute_offset"] + int(new_entry["packed_size"])]
        old_raw = save_reader.decompress_frame(old_frame, int(entry["size"]))
        new_raw = save_reader.decompress_frame(new_frame, int(new_entry["size"]))
        same_content = old_raw == new_raw
        same_frame = old_frame == new_frame
        content_same += same_content
        frame_same += same_frame
        is_target = entry["path"] == target_member
        if is_target:
            target_content_same = same_content
            allowed = set()
            for offset, length in patch_ranges:
                allowed.update(range(offset, offset + length))
            target_delta_confined = all(
                old_raw[i] == new_raw[i]
                for i in range(min(len(old_raw), len(new_raw))) if i not in allowed)
        problems = check_frame_contract(frame_facts(new_frame))
        if problems:
            frame_problems.append(f"{entry['path']}: {', '.join(problems)}")
        per_member.append({
            "path": entry["path"],
            "is_target": is_target,
            "decoded_sha256_before": sha256_bytes(old_raw),
            "decoded_sha256_after": sha256_bytes(new_raw),
            "decoded_content_identical": same_content,
            "packed_frame_identical": same_frame,
            "frame_facts": frame_facts(new_frame),
        })

    directory_problems = check_frame_contract(
        frame_facts(after_data[after["directory_frame_offset"]:]))
    report = {
        "source_sample": str(source_sample),
        "output": str(output),
        "member_count_before": len(names_before),
        "member_count_after": len(names_after),
        "member_names_identical": names_before == names_after,
        "header": {
            "before": {k: before[k] for k in ("container_magic", "data_base_absolute",
                                              "toc_offset_absolute", "header_byte_at_25",
                                              "directory_payload_size")},
            "after": {k: after[k] for k in ("container_magic", "data_base_absolute",
                                            "toc_offset_absolute", "header_byte_at_25",
                                            "directory_payload_size")},
            "data_base_unchanged": before["data_base_absolute"] == after["data_base_absolute"],
            "header_byte_25_unchanged": before["header_byte_at_25"] == after["header_byte_at_25"],
            "toc_field_points_at_marker": (9 + after["toc_field_u64_at_9"]
                                           == after["toc_offset_absolute"]),
            "member_region_gaps_after": after["uncovered_member_region_bytes"],
            "last_member_ends_at_toc": after["last_member_gap_to_toc"] == 0,
        },
        "decoded_content_identical_members": content_same,
        "packed_frame_identical_members": frame_same,
        "target_member": target_member,
        "target_member_frame_differs": any(
            m.get("is_target") and not m.get("packed_frame_identical") for m in per_member),
        "target_member_content_changed": not target_content_same,
        "target_member_delta_confined_to_patch_ranges": target_delta_confined,
        "non_target_members_byte_identical": frame_same >= len(names_before) - 1,
        "non_target_member_contents_identical": (
            content_same - int(target_content_same) == len(names_before) - 1),
        "frame_contract_problems": frame_problems,
        "directory_frame_contract_problems": directory_problems,
        "members": per_member,
    }
    # Whole-output independent validation (decompress every member, checksum + size).
    validation = save_reader.validate_all_members(output, after)
    report["full_member_validation"] = {
        "member_count": validation["member_count"],
        "frame_checksum_count": validation["frame_checksum_count"],
        "total_decoded_bytes": validation["total_decoded_bytes"],
    }
    checks = {
        "member_names_identical": report["member_names_identical"],
        "all_non_target_members_byte_identical": frame_same == len(names_before) - 1,
        "all_non_target_member_contents_identical": (
            content_same - int(target_content_same) == len(names_before) - 1),
        "frame_contract_ok": not frame_problems,
        "directory_frame_contract_ok": not directory_problems,
        "toc_reparses": True,
        "all_frames_checksum_verified": validation["frame_checksum_count"] == len(names_before),
    }
    if expect_content_change:
        checks["target_content_changed"] = report["target_member_content_changed"]
        checks["target_delta_confined_to_patch_ranges"] = target_delta_confined
    else:
        checks["all_member_contents_identical"] = content_same == len(names_before)
    report["checks"] = checks
    return report


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def cmd_members(source: Path) -> int:
    container = parse_container(save_reader.ensure_save_copy(source))
    print(json.dumps({k: container[k] for k in (
        "path", "file_size", "sha256", "data_base", "toc_offset", "header_byte_25",
        "directory_payload_size", "entry_count")}, ensure_ascii=False, indent=2))
    for entry in container["entries"][:20]:
        print(f"  {entry['offset']:>12} {entry['packed_size']:>10} {entry['size']:>12} "
              f"{entry['path']}")
    print(f"  ... {max(0, container['entry_count'] - 20)} more")
    return 0


def cmd_selftest(source: Path, output: Path | None = None) -> int:
    started = time.time()
    container = parse_container(save_reader.ensure_save_copy(source))
    target = next((e for e in container["entries"] if e["path"].endswith("game_db.dat")), None)
    if target is None:
        target = max(container["entries"], key=lambda e: int(e["size"]))
    print(f"selftest: {container['entry_count']} members, empty edit on {target['path']}")
    result = write_back(source, target["path"], [], output)
    report = verify_output(source, Path(result["output"]), target["path"], [])
    report["selftest"] = {
        "mode": "replace the target member with itself (no byte patches)",
        "target_member": target["path"],
        "elapsed_seconds": round(time.time() - started, 1),
        "writeback": result,
        "expectation": ("every member's decoded content is identical; all non-target frames are "
                        "byte-identical; the target frame may differ byte-wise; the new TOC must "
                        "re-parse and every frame must satisfy the export contract"),
    }
    report["overall_pass"] = all(report["checks"].values())
    out_json = Path(result["output"]).with_suffix(".selftest.json")
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    checks = report["checks"]
    for name, ok in checks.items():
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    print(f"  decoded content identical: {report['decoded_content_identical_members']}"
          f"/{report['member_count_before']}")
    print(f"  packed frames identical:   {report['packed_frame_identical_members']}"
          f"/{report['member_count_before']}")
    print(f"  target frame: {result['member_frame_size_before']} -> "
          f"{result['member_frame_size_after']} bytes "
          f"(byte-identical={result['recompressed_frame_byte_identical']})")
    print(f"  member-region gaps after rewrite: {report['header']['member_region_gaps_after']}")
    print(f"  output: {result['output']}")
    print(f"  report: {out_json}")
    print(f"  overall: {'PASS' if report['overall_pass'] else 'FAIL'} "
          f"({report['selftest']['elapsed_seconds']}s)")
    return 0 if report["overall_pass"] else 1


def cmd_audit_recompress(source: Path) -> int:
    """How many members can this prototype's compressor settings reproduce byte-exactly?

    Evidence for the writer configuration: the sample directory frame's compressed blocks
    are byte-identical at level 2 (only the window descriptor differs and is normalised),
    and a large share of members round-trip byte-exactly. Members that do not are still
    content-identical after decompression.
    """
    container = parse_container(save_reader.ensure_save_copy(source))
    data = container["data"]
    exact = wd_only = other = 0
    window_original = {}
    for entry in container["entries"]:
        frame = data[entry["absolute_offset"]:
                     entry["absolute_offset"] + int(entry["packed_size"])]
        raw = save_reader.decompress_frame(frame, int(entry["size"]))
        candidate = force_declared_window(compress_frame(raw))
        window_original[frame[5]] = window_original.get(frame[5], 0) + 1
        if candidate == frame:
            exact += 1
        else:
            same_after_window_patch = (len(candidate) == len(frame) and frame[4] == candidate[4])
            if same_after_window_patch:
                wd_only += 1
            else:
                other += 1
        if candidate != frame:
            decoded = zstd.ZstdDecompressor().decompress(
                candidate, max_output_size=max(1, len(raw)), allow_extra_data=False)
            if decoded != raw:
                raise ValueError(f"recompression broke content for {entry['path']}")
    report = {
        "source_sample": container["path"],
        "member_count": container["entry_count"],
        "byte_exact_reproduction": exact,
        "same_frame_length_but_different_blocks": wd_only,
        "different_compressed_blocks": other,
        "all_members_content_identical_after_recompression": True,
        "original_window_descriptor_histogram": {hex(k): v for k, v in window_original.items()},
        "note": ("the window descriptor is normalised to 0x50 (1 MiB), matching all 1,092 "
                 "sample frames; the remaining members differ only in how zstd split/encoded "
                 "the blocks (decoded content verified identical for every member)"),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_patch(source: Path, patches_raw: list[list[str]], output: Path | None) -> int:
    patches: list[tuple[int, bytes]] = []
    for member_text, offset_text, bytes_text in patches_raw:
        member = member_text
        offset = int(offset_text, 16)
        payload = bytes.fromhex(bytes_text)
        patches.append((offset, payload))
    member = patches_raw[0][0]
    if any(item[0] != member for item in patches_raw):
        print("error: all --patch entries in one run must target the same member", file=sys.stderr)
        return 2
    result = write_back(source, member, patches, output)
    ranges = [(offset, len(payload)) for offset, payload in patches]
    report = verify_output(source, Path(result["output"]), result["member"], ranges)
    report["patch"] = result
    report["overall_pass"] = all(report["checks"].values())
    out_json = Path(result["output"]).with_suffix(".patch.json")
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in (
        "member", "member_offset_in_file", "member_frame_size_before",
        "member_frame_size_after", "patches", "patch_changed_bytes",
        "member_unpacked_sha256_before", "member_unpacked_sha256_after",
        "recompressed_frame_byte_identical", "output", "output_size")},
        ensure_ascii=False, indent=2))
    for name, ok in report["checks"].items():
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    print(f"  report: {out_json}")
    print(f"  overall: {'PASS' if report['overall_pass'] else 'FAIL'}")
    return 0 if report["overall_pass"] else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="FM24 save write-back prototype (container-level, L1/L3 evidence only)")
    parser.add_argument("--save", type=Path, default=DEFAULT_SAVE,
                        help=f"source save (default {DEFAULT_SAVE.relative_to(ROOT)})")
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--selftest", action="store_true",
                         help="empty edit of game_db.dat plus full per-member verification")
    actions.add_argument("--members", action="store_true", help="list container members")
    actions.add_argument("--audit-recompress", action="store_true",
                         help="count members this prototype's zstd settings reproduce byte-exactly")
    actions.add_argument("--patch", nargs=3, action="append", metavar=("MEMBER", "HEX_OFFSET",
                                                                       "HEX_BYTES"),
                         help="equal-length in-place byte edit inside a member's decoded data")
    parser.add_argument("--out", type=Path, default=None,
                        help="output path (default reports/save_decode/writeback/<stem>-edited.fm)")
    args = parser.parse_args()
    try:
        if args.selftest:
            return cmd_selftest(args.save, args.out)
        if args.members:
            return cmd_members(args.save)
        if args.audit_recompress:
            return cmd_audit_recompress(args.save)
        return cmd_patch(args.save, args.patch, args.out)
    except (OSError, ValueError, KeyError, zstd.ZstdError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
