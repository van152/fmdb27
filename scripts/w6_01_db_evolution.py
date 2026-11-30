#!/usr/bin/env python3
"""Read-only structural scanner for FM23-FM27 ``*.dat`` database containers.

The scanner classifies FMF, single/multi-frame Zstd, seekable Zstd (TADC), raw
TAD, and summary envelopes. It reports byte-backed structure only; unknown
words stay opaque and arithmetic stride candidates are not field semantics.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
from typing import Iterator
import zlib

import zstandard

import fm27_config as cfg
import w2_02_containers as w2

# ------------------------------------------------------------------ constants
DAT_MAGIC = b"\x03\x01tad."
TADC_MAGIC = b"\x03\x01tadc"
FMF_MAGIC = w2.FMF_MAGIC
ZSTD_MAGIC = w2.ZSTD_MAGIC
SKIP_MAGIC = w2.SKIP_MAGIC
SUMMARY_SEP = w2.SUMMARY_SEP

VERSIONS = ("2300", "2330", "2340", "2400", "2430", "2600", "2620", "2700")
CORE_DAT = (
    "server_db.dat", "client_db.dat", "people_db.dat", "basic_people_db.dat",
    "lang_db.dat", "lang_update_db.dat", "lang_db_general.dat",
    "pl_hist_dt.dat", "pl_hist_id.dat", "pl_hist_index.dat",
    "non_pl_hist_dt.dat", "non_pl_hist_id.dat", "non_pl_hist_index.dat",
    "summary.dat",
)
# The leading people-name table is sampled only from this bounded plaintext
# prefix; no full people_db payload is retained.
PEOPLE_SCAN_LIMIT = 32_000_000
# Observed 5-byte marker for leading people-name entries (often record+8).
RECORD_MARKER = bytes.fromhex("0500000000")
class ScannerError(ValueError):
    """Structural claim this scanner cannot back with bytes."""


# ------------------------------------------------------------------ helpers
def find_zstd(raw: bytes, limit: int = 64) -> int | None:
    """Return the offset of the first Zstd frame magic within ``limit`` bytes."""
    hit = raw.find(ZSTD_MAGIC, 0, limit)
    return hit if hit >= 0 else None


def inflate_single(raw: bytes, start: int) -> tuple[bytes, int]:
    """Inflate exactly one closed Zstd frame beginning at ``start``."""
    dobj = zstandard.ZstdDecompressor().decompressobj()
    payload = dobj.decompress(raw[start:])
    if not dobj.eof:
        raise ScannerError("truncated Zstd frame")
    consumed = len(raw) - start - len(dobj.unused_data)
    return payload, consumed


def inflate_head(raw: bytes, start: int, want: int = 4_000_000) -> bytes:
    """Inflate the Zstd frame at ``start`` and keep only its first ``want`` bytes.

    ``people_db.dat`` plaintexts run to hundreds of MB; the leading people
    table lives in the first few MB, so the streaming reader drops everything
    past ``want`` instead of materialising the whole payload.
    """
    dobj = zstandard.ZstdDecompressor().decompressobj()
    out = bytearray()
    for pos in range(start, len(raw), 1 << 20):
        if dobj.eof:
            break
        out += dobj.decompress(raw[pos:pos + (1 << 20)])
        if len(out) >= want:
            del out[want:]
            break
    return bytes(out[:want])


# ------------------------------------------------------------------ dataclasses
@dataclass
class DatHeader:
    """Everything provable from the leading bytes of one ``*.dat`` file."""

    path: str
    size: int
    family: str
    magic_hex: str
    header_prefix_hex: str         # exact first min(128, size) bytes
    shell_len: int                 # bytes before the payload proper
    build_word: int | None = None  # counter word at offset 6 (all versions)
    trailing_word: int | None = None  # opaque 4-byte word at offset 8..12 (raw hex kept too)
    trailing_word_hex: str | None = None
    fmf: dict | None = None        # FMF archive structure
    zstd: dict | None = None       # one/multi-frame Zstd stream structure
    tadc: dict | None = None       # seekable Zstd structure
    summary: dict | None = None
    people_table: dict | None = None
    payload_len: int | None = None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class FmfInfo:
    """FMF v8 archive structure (server/client/lang databases)."""

    fmf_offset: int
    base: int
    toc: int
    data_rel: int
    base_rel: int
    header_extra_hex: str
    member_count: int
    member_kinds: dict
    root: str
    members: list[dict]
    total_packed: int
    total_unpacked: int
    dir_raw_bytes: int
    dir_packed_bytes: int

    def to_dict(self) -> dict:
        return asdict(self)


# ------------------------------------------------------------------ family parsers
def parse_fmf(raw: bytes, name: str) -> tuple[int, FmfInfo]:
    """Parse an FMF-v8 archive using offsets relative to its embedded magic."""
    offset = raw.find(FMF_MAGIC, 0, 64)
    if offset < 0 or offset + 25 > len(raw):
        raise ScannerError(f"{name}: no complete FMF signature")
    data_rel, base_rel = struct.unpack_from("<QQ", raw, offset + 9)
    toc = offset + 9 + data_rel
    base = offset + 9 + base_rel
    if not (offset + 25 <= base <= toc < len(raw)):
        raise ScannerError(f"{name}: FMF offsets outside file")
    if raw[toc:toc + 9] != FMF_MAGIC:
        raise ScannerError(f"{name}: bad secondary FMF header at 0x{toc:x}")
    header_extra = raw[offset + 25:base]
    toc_tail = raw[toc + 9:]
    dir_start = toc_tail.find(ZSTD_MAGIC, 0, 64)
    if dir_start < 0:
        raise ScannerError(f"{name}: no compressed directory frame in TOC")
    try:
        dir_raw, dir_consumed = w2.decompress_region(toc_tail[dir_start:])
    except w2.ContainerError as exc:
        raise ScannerError(f"{name}: invalid directory frame: {exc}") from exc
    if dir_consumed != len(toc_tail) - dir_start:
        raise ScannerError(f"{name}: trailing bytes after directory frame")
    tree, consumed = w2.parse_directory_tree(dir_raw)
    if consumed != len(dir_raw):
        raise ScannerError(f"{name}: {len(dir_raw) - consumed} unparsed directory bytes")
    members_flat = list(w2.flatten_files(tree))
    kinds: dict[str, int] = {}
    total_packed = total_unpacked = 0
    members = []
    for m in members_flat:
        start = base + m["offset"]
        frame = raw[start:start + m["packed_size"]]
        prefixed_zstd = len(frame) >= 8 and frame[4:8] == ZSTD_MAGIC
        kind = ("zstd" if frame[:4] == ZSTD_MAGIC
                else "zstd_u32_prefixed" if prefixed_zstd
                else "zlib" if len(frame) >= 2 and frame[0] & 15 == 8
                and int.from_bytes(frame[:2], "big") % 31 == 0
                else "stored")
        kinds[kind] = kinds.get(kind, 0) + 1
        total_packed += m["packed_size"]
        total_unpacked += m["size"]
        members.append({"path": m["path"], "offset": m["offset"],
                        "packed_size": m["packed_size"], "size": m["size"],
                        "kind": kind,
                        "leading_word_u32": int.from_bytes(frame[:4], "little") if prefixed_zstd else None})
    roots = {m["path"].split("/")[0] for m in members_flat}
    info = FmfInfo(
        fmf_offset=offset, base=base, toc=toc,
        data_rel=data_rel, base_rel=base_rel,
        header_extra_hex=header_extra.hex(),
        member_count=len(members_flat), member_kinds=kinds,
        root="/".join(sorted(roots)),
        members=members, total_packed=total_packed,
        total_unpacked=total_unpacked,
        dir_raw_bytes=len(dir_raw),
        dir_packed_bytes=dir_consumed,
    )
    return offset, info


def inspect_fmf_members(raw: bytes, fmf: dict, name: str) -> None:
    """Verify each FMF member and extract its literal 12-byte inner header.

    The ``u32`` at inner offset 8 is preserved as a declared value; only
    arithmetic divisibility is reported as a stride candidate, not asserted as
    a record layout.
    """
    data_cursor = 0
    for member in fmf["members"]:
        if member["offset"] != data_cursor:
            raise ScannerError(f"{name}:{member['path']}: non-contiguous member offset")
        start = fmf["base"] + member["offset"]
        end = start + member["packed_size"]
        if end > fmf["toc"] or end > len(raw):
            raise ScannerError(f"{name}:{member['path']}: member overlaps TOC or EOF")
        frame = raw[start:end]
        if frame[:4] == ZSTD_MAGIC or (len(frame) >= 8 and frame[4:8] == ZSTD_MAGIC):
            chunks = []
            member_cursor = 0
            while member_cursor < len(frame):
                expected_size = None
                if frame[member_cursor:member_cursor + 4] == ZSTD_MAGIC:
                    frame_start = member_cursor
                elif (member_cursor + 8 <= len(frame)
                      and frame[member_cursor + 4:member_cursor + 8] == ZSTD_MAGIC):
                    expected_size = struct.unpack_from("<I", frame, member_cursor)[0]
                    frame_start = member_cursor + 4
                else:
                    raise ScannerError(f"{name}:{member['path']}: unrecognized member frame at +0x{member_cursor:x}")
                dobj = zstandard.ZstdDecompressor().decompressobj()
                plain = dobj.decompress(frame[frame_start:])
                if not dobj.eof:
                    raise ScannerError(f"{name}:{member['path']}: truncated member Zstd frame")
                consumed = len(frame) - frame_start - len(dobj.unused_data)
                if expected_size is not None and expected_size != consumed:
                    raise ScannerError(f"{name}:{member['path']}: leading u32 {expected_size} != frame bytes {consumed}")
                if consumed <= 0:
                    raise ScannerError(f"{name}:{member['path']}: member Zstd frame made no progress")
                chunks.append(plain)
                member_cursor = frame_start + consumed
            payload = b"".join(chunks)
        elif len(frame) >= 2 and frame[0] & 15 == 8 and int.from_bytes(frame[:2], "big") % 31 == 0:
            try:
                payload = zlib.decompress(frame)
            except zlib.error as exc:
                raise ScannerError(f"{name}:{member['path']}: invalid zlib member: {exc}") from exc
        else:
            payload = frame
        if len(payload) != member["size"]:
            raise ScannerError(f"{name}:{member['path']}: payload size {len(payload)} != {member['size']}")
        member["absolute_start"] = start
        member["absolute_end_exclusive"] = end
        if payload[:6] == DAT_MAGIC and len(payload) >= 12:
            count = struct.unpack_from("<I", payload, 8)[0]
            row_bytes = len(payload) - 12
            exact = count > 0 and row_bytes % count == 0
            member["inner_header"] = {
                "magic_hex": payload[:6].hex(),
                "version_word_u16_at_6": struct.unpack_from("<H", payload, 6)[0],
                "declared_count_u32_at_8": count,
                "header_bytes": 12,
                "payload_bytes": len(payload),
                "bytes_after_header": row_bytes,
                "exact_stride_candidate_bytes": row_bytes // count if exact else None,
                "bytes_after_candidate_strides": row_bytes % count if count else row_bytes,
                "stride_candidate_note": "arithmetic only; not a semantic or boundary claim",
            }
        else:
            member["inner_header"] = {
                "magic_hex": payload[:6].hex(),
                "header_prefix_hex": payload[:min(12, len(payload))].hex(),
                "payload_bytes": len(payload),
                "parsed_as_tad_header": False,
            }
        data_cursor += member["packed_size"]
    if fmf["base"] + data_cursor != fmf["toc"]:
        raise ScannerError(f"{name}: member data end does not equal TOC offset")


def parse_zstd1(raw: bytes, name: str, head_limit: int = 64_000_000) -> tuple[int, dict]:
    """Count all Zstd frames and plaintext bytes without retaining plaintext.

    Some historical files are concatenated multi-frame streams; others are
    single large frames without a declared content size.  Stream small input
    chunks through each frame so people_db is never materialized as a
    multi-hundred-megabyte byte string.  ``head_limit`` remains accepted for
    API compatibility; prefix capture is handled separately by ``inflate_head``.
    """
    start = find_zstd(raw)
    if start is None:
        raise ScannerError(f"{name}: no Zstd frame")
    pos = start
    frames: list[dict] = []
    prefix_bytes = 0
    pending_size: int | None = None
    chunk_size = 1 << 16
    while pos < len(raw):
        if raw[pos:pos + 4] != ZSTD_MAGIC:
            raise ScannerError(f"{name}: non-Zstd frame at 0x{pos:x}")
        frame_start = pos
        dobj = zstandard.ZstdDecompressor().decompressobj()
        fed = 0
        plain_size = 0
        while frame_start + fed < len(raw) and not dobj.eof:
            chunk = raw[frame_start + fed:frame_start + fed + chunk_size]
            out = dobj.decompress(chunk)
            plain_size += len(out)
            fed += len(chunk)
        if not dobj.eof:
            raise ScannerError(f"{name}: truncated Zstd frame at 0x{frame_start:x}")
        consumed = fed - len(dobj.unused_data)
        if consumed <= 0:
            raise ScannerError(f"{name}: Zstd frame made no progress at 0x{frame_start:x}")
        if pending_size is not None and consumed != pending_size:
            raise ScannerError(f"{name}: frame at 0x{frame_start:x} compressed size "
                               f"{consumed} != preceding u32 {pending_size}")
        frames.append({"offset": frame_start, "compressed": consumed,
                       "uncompressed": plain_size,
                       "preceding_size_u32": pending_size})
        pos = frame_start + consumed
        pending_size = None
        if pos == len(raw):
            break
        if raw[pos:pos + 4] == ZSTD_MAGIC:
            continue
        # FM23 stores a little-endian compressed-size word before subsequent
        # frames; later eras commonly concatenate frames directly.
        if pos + 8 <= len(raw) and raw[pos + 4:pos + 8] == ZSTD_MAGIC:
            pending_size = struct.unpack_from("<I", raw, pos)[0]
            if pending_size <= 0:
                raise ScannerError(f"{name}: zero frame-size word at 0x{pos:x}")
            prefix_bytes += 4
            pos += 4
            continue
        raise ScannerError(f"{name}: unrecognized bytes after frame at 0x{pos:x}: "
                           f"{raw[pos:pos + 8].hex()}")
    total_plain = sum(frame["uncompressed"] for frame in frames)
    return start, {
        "frame_start": start,
        "compressed": len(raw) - start,
        "compressed_frame_bytes": sum(frame["compressed"] for frame in frames),
        "inter_frame_prefix_bytes": prefix_bytes,
        "uncompressed": total_plain,
        "first_frame_compressed": frames[0]["compressed"],
        "first_frame_uncompressed": frames[0]["uncompressed"],
        "tail_after_frame": 0,
        "frame_count": len(frames),
        "frames": frames,
        "fully_inflated": True,
        "plaintext_retained": False,
    }


def parse_tadc(raw: bytes, name: str) -> tuple[int, dict]:
    """Parse a seekable Zstd stream from its exact trailing seek table.

    The table supplies all frame sizes, so the whole payload is tiled without
    inflating it.  A bounded set of frames (first/last and periodic samples)
    is decompressed and checked against both stored sizes and XXH64 checksums.
    """
    payload = raw[8:]
    if payload[:4] != ZSTD_MAGIC:
        raise ScannerError(f"{name}: tadc payload does not start with Zstd magic")
    fast = w2.parse_seek_table_fast(payload)
    if not fast["entries"]:
        raise ScannerError(f"{name}: seek table declares no data frames")
    frame_offsets = []
    frame_cursor = 8
    for entry in fast["entries"]:
        frame_offsets.append((frame_cursor, frame_cursor + entry["csize"]))
        frame_cursor += entry["csize"]
    if frame_cursor != 8 + fast["skip_pos"]:
        raise ScannerError(f"{name}: frame sizes do not end at seek-table offset")
    sample_indices = sorted({0, min(1, len(fast["entries"]) - 1),
                             min(2, len(fast["entries"]) - 1),
                             max(0, len(fast["entries"]) - 3),
                             max(0, len(fast["entries"]) - 2),
                             len(fast["entries"]) - 1})
    size_histogram: dict[str, int] = {}
    for entry in fast["entries"]:
        key = str(entry["dsize"])
        size_histogram[key] = size_histogram.get(key, 0) + 1
    info = {"data_frames": fast["frame_count"], "skippable_frames": 1,
            "skippable_magic": f"0x{SKIP_MAGIC:08x}",
            "seek_table_entries": fast["frame_count"],
            "seek_table_absolute_offset": 8 + fast["skip_pos"],
            "seek_table_bytes": len(payload) - fast["skip_pos"],
            "frame0_decompressed": fast["entries"][0]["dsize"],
            "payload_bytes": len(payload),
            "data_frame_offset_samples": [
                {"index": i, "absolute_start": frame_offsets[i][0],
                 "absolute_end_exclusive": frame_offsets[i][1],
                 "compressed_bytes": fast["entries"][i]["csize"],
                 "uncompressed_bytes": fast["entries"][i]["dsize"],
                 "seek_table_checksum_u32": fast["entries"][i]["stored"]}
                for i in sample_indices],
            "frame_unpacked_size_counts": size_histogram}
    selected = sorted({0, len(fast["entries"]) - 1,
                       *range(0, len(fast["entries"]), max(1, len(fast["entries"]) // 6))})
    verified = []
    for i, entry in enumerate(fast["entries"]):
        frame = fast["frames"][i]
        if frame[:4] != ZSTD_MAGIC:
            raise ScannerError(f"{name}: frame {i} lost Zstd magic")
    for i in selected:
        entry = fast["entries"][i]
        plain, used = w2.decompress_region(fast["frames"][i])
        if used != entry["csize"] or len(plain) != entry["dsize"]:
            raise ScannerError(f"{name}: frame {i} size mismatch")
        checksum = w2.zstd_frame_checksum(plain)
        if checksum != entry["stored"]:
            raise ScannerError(f"{name}: frame {i} seek-table checksum mismatch")
        verified.append(i)
    info["frames_inflated"] = len(verified)
    info["sampled_frame_indices"] = verified
    info["uncompressed"] = sum(entry["dsize"] for entry in fast["entries"])
    info["checksum_verified_frames"] = len(verified)
    info["uncompressed_total_source"] = "sum of all seek-table dsize entries"
    return 8, info


def parse_summary(raw: bytes) -> dict:
    """Count the ``FF FF FF FF 07`` delimited record segments of summary.dat."""
    positions = []
    pos = 0
    while True:
        j = raw.find(SUMMARY_SEP, pos)
        if j < 0:
            break
        positions.append(j)
        pos = j + 1
    return {"record_segments": len(positions),
            "first_separator_offset": positions[0] if positions else None,
            "header_bytes": positions[0] if positions else len(raw)}


def classify(raw: bytes, name: str) -> tuple[str, int, dict]:
    """Classify one ``*.dat`` file and return ``(family, shell_len, extra)``."""
    if raw[:6] == TADC_MAGIC:
        if raw[8:12] == ZSTD_MAGIC:
            _s, extra = parse_tadc(raw, name)
            return "TADC", 8, {"tadc": extra}
        return "TADC", 8, {"notes": ["tadc shell without a Zstd payload"]}
    if raw[:6] != DAT_MAGIC:
        raise ScannerError(f"{name}: bad tad./tadc magic {raw[:6].hex()}")
    if raw.find(FMF_MAGIC, 0, 64) >= 0:
        offset, info = parse_fmf(raw, name)
        return "FMF", offset, {"fmf": info.to_dict()}
    if raw[:12].count(DAT_MAGIC) == 1 and raw.find(SUMMARY_SEP, 0, 64) >= 0 \
            and find_zstd(raw) is None:
        return "SUMMARY", 12, {"summary": parse_summary(raw)}
    start = find_zstd(raw)
    if start is not None:
        _s, extra = parse_zstd1(raw, name)
        return "ZSTD1", start, {"zstd": extra}
    return "TAD", 8, {"notes": ["raw uncompressed table bytes"]}


def scan_dat(path: Path, people_limit: int = 4_000_000) -> DatHeader:
    """Full structural scan of one ``*.dat`` file."""
    raw = path.read_bytes()
    name = path.name
    if len(raw) < 8:
        raise ScannerError(f"{name}: file shorter than 8-byte shell")
    family, shell, extra = classify(raw, name)
    header = DatHeader(path=name, size=len(raw), family=family,
                       magic_hex=raw[:6].hex(),
                       header_prefix_hex=raw[:128].hex(), shell_len=shell,
                       build_word=int.from_bytes(raw[6:8], "little"))
    # The opaque word that some shells carry at offset 8..12 (raw, never given
    # a fabricated meaning).
    if shell >= 12:
        header.trailing_word = int.from_bytes(raw[8:12], "little")
        header.trailing_word_hex = raw[8:12].hex()
    if "fmf" in extra:
        header.fmf = extra["fmf"]
        inspect_fmf_members(raw, header.fmf, name)
        header.payload_len = extra["fmf"]["total_unpacked"]
    if "zstd" in extra:
        header.zstd = extra["zstd"]
        header.payload_len = extra["zstd"]["uncompressed"]
    if "tadc" in extra:
        header.tadc = extra["tadc"]
        header.payload_len = extra["tadc"].get("uncompressed")
    if "summary" in extra:
        header.summary = extra["summary"]
        header.payload_len = len(raw) - shell
    if family == "TAD":
        header.payload_len = len(raw) - shell
    header.notes = list(extra.get("notes", []))
    # The bounded leading people-name prefix is parsed separately; the entire
    # uncompressed people_db stream is never retained in memory.
    if name == "people_db.dat" and header.zstd:
        head = inflate_head(raw, header.zstd["frame_start"], people_limit + 4096)
        header.people_table = parse_people_table(head, people_limit).to_dict()
        del head
    return header


# ------------------------------------------------------------------ people table
@dataclass
class PeopleTable:
    """Bounded byte-validated sample of leading marker-anchored name rows."""

    scanned_records: int
    scanned_bytes: int
    scan_limit: int
    header_pad_bytes: int
    record_stride: int
    record_stride_constant: bool
    stride_overhead_min: int | None
    stride_overhead_max: int | None
    first_trailer_u32: int
    last_trailer_u32: int
    trailer_u32_strictly_increasing: bool
    trailer_u32_unique: bool
    marker_bytes: str
    preceding_u32_matches_trailer: int
    preceding_u32_checks: int
    valid_utf8_names: int
    min_name_len: int
    max_name_len: int
    avg_name_len: float

    def to_dict(self) -> dict:
        return asdict(self)


def parse_people_table(payload: bytes, limit: int = 32_000_000) -> PeopleTable:
    """Walk complete marker-anchored records within a bounded plaintext prefix."""
    span = min(len(payload), limit)
    first = payload.find(RECORD_MARKER, 0, span)
    if first < 0 or first + 9 > span:
        return PeopleTable(
            scanned_records=0, scanned_bytes=0, scan_limit=span,
            header_pad_bytes=0, record_stride=0, record_stride_constant=True,
            stride_overhead_min=None, stride_overhead_max=None,
            first_trailer_u32=-1, last_trailer_u32=-1,
            trailer_u32_strictly_increasing=True, trailer_u32_unique=True,
            marker_bytes=RECORD_MARKER.hex(),
            preceding_u32_matches_trailer=0, preceding_u32_checks=0,
            valid_utf8_names=0,
            min_name_len=0, max_name_len=0, avg_name_len=0.0)
    pos = first
    lengths: list[int] = []
    gaps: list[int] = []
    overheads: list[int] = []
    keys: list[int] = []
    key_matches = key_checks = valid_utf8 = 0
    end = first
    while pos + 9 <= span:
        name_len = struct.unpack_from("<I", payload, pos + 5)[0]
        name_end = pos + 9 + name_len
        trailer_end = name_end + 20
        if name_len > 4096 or trailer_end > span:
            break
        if payload[name_end:name_end + 8] != b"\x00" * 8:
            break
        try:
            payload[pos + 9:name_end].decode("utf-8")
            valid_utf8 += 1
        except UnicodeDecodeError:
            break
        trailer_word0, _opaque_a, _opaque_b = struct.unpack_from("<III", payload, name_end + 8)
        keys.append(trailer_word0)
        lengths.append(name_len)
        if pos >= 4:
            preceding_u32 = struct.unpack_from("<I", payload, pos - 4)[0]
            key_checks += 1
            key_matches += int(preceding_u32 == trailer_word0)
        end = trailer_end
        nxt = payload.find(RECORD_MARKER, trailer_end, min(span, trailer_end + 65))
        if nxt < 0:
            break
        gap = nxt - pos
        gaps.append(gap)
        overheads.append(gap - name_len)
        pos = nxt
        end = nxt
    count = len(lengths)
    return PeopleTable(
        scanned_records=count, scanned_bytes=end - first, scan_limit=span,
        header_pad_bytes=first, record_stride=gaps[0] if gaps else 0,
        record_stride_constant=len(set(gaps)) <= 1,
        stride_overhead_min=min(overheads) if overheads else None,
        stride_overhead_max=max(overheads) if overheads else None,
        first_trailer_u32=keys[0] if keys else -1,
        last_trailer_u32=keys[-1] if keys else -1,
        trailer_u32_strictly_increasing=all(a < b for a, b in zip(keys, keys[1:])),
        trailer_u32_unique=len(set(keys)) == count,
        marker_bytes=RECORD_MARKER.hex(),
        preceding_u32_matches_trailer=key_matches,
        preceding_u32_checks=key_checks,
        valid_utf8_names=valid_utf8,
        min_name_len=min(lengths) if lengths else 0,
        max_name_len=max(lengths) if lengths else 0,
        avg_name_len=(sum(lengths) / count) if count else 0.0)


# ------------------------------------------------------------------ version walk
def version_dir(db_root: Path, version: str) -> Path:
    return db_root / version / f"{version}_fm"


def list_dat(db_root: Path, version: str) -> list[Path]:
    return sorted(version_dir(db_root, version).glob("*.dat"))


def scan_version(db_root: Path, version: str,
                 people_limit: int = PEOPLE_SCAN_LIMIT) -> dict:
    """Scan every ``*.dat`` of one database version directory."""
    files: dict[str, dict] = {}
    for path in list_dat(db_root, version):
        header = scan_dat(path, people_limit)
        entry = header.to_dict()
        files[path.name] = entry
    return {"version": version, "directory": f"{version}/{version}_fm",
            "file_count": len(files), "files": files}


def build_matrix(db_root: Path, versions=VERSIONS,
                 people_limit: int = PEOPLE_SCAN_LIMIT) -> dict:
    """Cross-version asset + header matrix for every core ``*.dat``."""
    per_version = {v: scan_version(db_root, v, people_limit) for v in versions}
    all_names = sorted({n for v in per_version.values() for n in v["files"]})
    presence = {n: [v for v in versions if n in per_version[v]["files"]]
                for n in all_names}
    sizes = {n: {v: per_version[v]["files"][n]["size"] for v in versions
                 if n in per_version[v]["files"]} for n in all_names}
    families = {n: {v: per_version[v]["files"][n]["family"] for v in versions
                    if n in per_version[v]["files"]} for n in all_names}
    payload = {n: {v: per_version[v]["files"][n].get("payload_len") for v in versions
                   if n in per_version[v]["files"]} for n in all_names}
    build_words = {v: {n: per_version[v]["files"][n]["build_word"]
                       for n in per_version[v]["files"]} for v in versions}
    people_tables = {v: per_version[v]["files"].get("people_db.dat", {}).get("people_table")
                     for v in versions}
    total_sizes = {v: sum(item["size"] for item in per_version[v]["files"].values())
                   for v in versions}
    total_payload = {v: sum((item.get("payload_len") or 0)
                            for item in per_version[v]["files"].values())
                     for v in versions}
    inner_tables = {
        v: {f"{filename}:{member['path']}": member["inner_header"]
            for filename, item in per_version[v]["files"].items()
            if item.get("fmf")
            for member in item["fmf"]["members"]}
        for v in versions}
    return {"versions": list(versions),
            "core_dat": list(CORE_DAT), "per_version": per_version,
            "presence": presence, "sizes": sizes, "families": families,
            "uncompressed_payload": payload, "build_words": build_words,
            "total_on_disk_bytes": total_sizes,
            "total_uncompressed_payload_bytes": total_payload,
            "inner_tables": inner_tables,
            "people_tables": people_tables,
            "people_table_scope_note": "bounded leading-prefix sample only; not a full people/person count"}


# ------------------------------------------------------------------ transitions
def diff_versions(matrix: dict, before: str, after: str) -> dict:
    """Quantify the structure delta between two adjacent database versions."""
    b, a = matrix["per_version"][before], matrix["per_version"][after]
    added = sorted(set(a["files"]) - set(b["files"]))
    removed = sorted(set(b["files"]) - set(a["files"]))
    common = sorted(set(a["files"]) & set(b["files"]))
    size_delta = {n: a["files"][n]["size"] - b["files"][n]["size"] for n in common}
    payload_before = {n: b["files"][n].get("payload_len") for n in common}
    payload_after = {n: a["files"][n].get("payload_len") for n in common}
    payload_delta = {
        n: (payload_after[n] - payload_before[n]
            if payload_before[n] is not None and payload_after[n] is not None else None)
        for n in common
    }
    family_changes = {n: [b["files"][n]["family"], a["files"][n]["family"]]
                      for n in common
                      if b["files"][n]["family"] != a["files"][n]["family"]}
    fmf_member_delta = {}
    for n in common:
        fb, fa = b["files"][n].get("fmf"), a["files"][n].get("fmf")
        if fb and fa and fb["member_count"] != fa["member_count"]:
            fmf_member_delta[n] = [fb["member_count"], fa["member_count"]]
    shell_changes = {n: [b["files"][n]["shell_len"], a["files"][n]["shell_len"]]
                     for n in common
                     if b["files"][n]["shell_len"] != a["files"][n]["shell_len"]}
    people = {}
    for label, ver in (("before", before), ("after", after)):
        table = matrix["people_tables"].get(ver)
        if table:
            people[label] = table
    tadc_changes = {}
    inner_member_changes = {}
    inner_declared_count_changes = {}
    exact_stride_candidate_changes = {}
    inner_payload_size_changes = {}
    for n in common:
        tb, ta = b["files"][n].get("tadc"), a["files"][n].get("tadc")
        if tb and ta and tb.get("data_frames") != ta.get("data_frames"):
            tadc_changes[n] = [tb.get("data_frames"), ta.get("data_frames")]
        fb, fa = b["files"][n].get("fmf"), a["files"][n].get("fmf")
        if not (fb and fa):
            continue
        bm = {m["path"]: m for m in fb["members"]}
        am = {m["path"]: m for m in fa["members"]}
        added_members = sorted(set(am) - set(bm))
        removed_members = sorted(set(bm) - set(am))
        if added_members or removed_members:
            inner_member_changes[n] = {"added": added_members, "removed": removed_members}
        for path in sorted(set(bm) & set(am)):
            bh, ah = bm[path].get("inner_header", {}), am[path].get("inner_header", {})
            key = f"{n}:{path}"
            if "declared_count_u32_at_8" in bh and "declared_count_u32_at_8" in ah:
                if bh["declared_count_u32_at_8"] != ah["declared_count_u32_at_8"]:
                    inner_declared_count_changes[key] = [bh["declared_count_u32_at_8"],
                                                         ah["declared_count_u32_at_8"]]
                if bh["payload_bytes"] != ah["payload_bytes"]:
                    inner_payload_size_changes[key] = [bh["payload_bytes"], ah["payload_bytes"]]
                bs, ass = bh.get("exact_stride_candidate_bytes"), ah.get("exact_stride_candidate_bytes")
                if bs != ass:
                    exact_stride_candidate_changes[key] = [bs, ass]
    return {"before": before, "after": after,
            "files_added": added, "files_removed": removed,
            "files_common": len(common),
            "on_disk_size_delta": size_delta,
            "uncompressed_payload_before": payload_before,
            "uncompressed_payload_after": payload_after,
            "uncompressed_payload_delta": payload_delta,
            "family_changes": family_changes,
            "fmf_member_count_changes": fmf_member_delta,
            "fmf_inner_member_changes": inner_member_changes,
            "inner_declared_count_changes": inner_declared_count_changes,
            "inner_payload_size_changes": inner_payload_size_changes,
            "exact_stride_candidate_changes": exact_stride_candidate_changes,
            "stride_candidate_caveat": "exact arithmetic quotient only; not proof of fixed-width record boundaries",
            "tadc_frame_count_changes": tadc_changes,
            "shell_len_changes": shell_changes,
            "build_word_before": {n: b["files"][n]["build_word"] for n in b["files"]},
            "build_word_after": {n: a["files"][n]["build_word"] for n in a["files"]},
            "people_table": people}


def build_transitions(matrix: dict, pairs=None) -> dict:
    pairs = pairs or list(zip(matrix["versions"], matrix["versions"][1:]))
    return {"transitions": [diff_versions(matrix, b, a) for b, a in pairs]}


def iter_version_dat(db_root: Path, version: str) -> Iterator[Path]:
    yield from list_dat(db_root, version)


def _fixture_fmf(shell: bytes, payload: bytes) -> bytes:
    frame = w2.compress_frame(payload)
    tree = {
        "name": "db",
        "files": [{"name": "table", "ext": ".dat", "path": "db/table.dat",
                   "offset": 0, "packed_size": len(frame), "size": len(payload),
                   "t1": 0, "t2": 0}],
        "subdirs": [],
    }
    directory = w2.compress_frame(w2.serialize_directory_tree(tree))
    base_rel = 17
    data_rel = base_rel + len(frame)
    return b"".join((
        shell, FMF_MAGIC, struct.pack("<QQ", data_rel, base_rel), b"\0",
        frame, FMF_MAGIC, directory,
    ))


def _fixture_tree(root: Path) -> None:
    for version, shell_len in (("2600", 12), ("2700", 20)):
        directory = version_dir(root, version)
        directory.mkdir(parents=True)
        shell = DAT_MAGIC + struct.pack("<H", 0x0FA0)
        shell += struct.pack("<I", 0) if shell_len == 12 else b"ABCDEFGHIJKL"
        rows = struct.pack("<II", 11, 22)
        inner = DAT_MAGIC + struct.pack("<HI", 0x0FA0, 2) + rows
        (directory / "server_db.dat").write_bytes(_fixture_fmf(shell, inner))
        (directory / "people_db.dat").write_bytes(
            shell + w2.compress_frame(b"synthetic people payload"))
        if version == "2600":
            history = DAT_MAGIC + struct.pack("<H", 0x0FA0) + b"raw history"
        else:
            chunks = (b"history-a", b"history-b")
            frames = [w2.compress_frame(chunk) for chunk in chunks]
            table = bytearray()
            for frame, chunk in zip(frames, chunks):
                table += struct.pack("<IHH", len(frame), len(chunk), 0)
                table += struct.pack("<I", w2.zstd_frame_checksum(chunk))
            table += struct.pack("<I", len(frames)) + b"\0"
            table += struct.pack("<I", w2.SEEK_FOOTER_MAGIC)
            history = TADC_MAGIC + b"\x01\x00" + b"".join(frames)
            history += struct.pack("<II", w2.SKIP_MAGIC, len(table)) + table
        (directory / "pl_hist_id.dat").write_bytes(history)
    summary_dir = version_dir(root, "2700")
    (summary_dir / "summary.dat").write_bytes(
        DAT_MAGIC + struct.pack("<HI", 0x0003, 3) + b"head" + SUMMARY_SEP + b"record")


def run_offline_checks() -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _fixture_tree(root)
        matrix = build_matrix(root, ("2600", "2700"), people_limit=1024)
        transitions = build_transitions(matrix)["transitions"]
        if matrix["per_version"]["2700"]["files"]["server_db.dat"]["shell_len"] != 20:
            raise ScannerError("synthetic FMF shell evolution was not detected")
        if transitions[0]["family_changes"].get("pl_hist_id.dat") != ["TAD", "TADC"]:
            raise ScannerError("synthetic history container transition was not detected")
        if transitions[0]["files_added"] != ["summary.dat"]:
            raise ScannerError("synthetic file addition was not detected")
        families = sorted({item["family"] for version in matrix["per_version"].values()
                           for item in version["files"].values()})
        if families != ["FMF", "SUMMARY", "TAD", "TADC", "ZSTD1"]:
            raise ScannerError(f"synthetic family coverage mismatch: {families}")
        return {"versions": 2, "dat_files": 7, "families": families,
                "transitions": len(transitions), "validation_scope": "synthetic offline fixture"}


def selftest(verbose: bool = True) -> int:
    result = run_offline_checks()
    if verbose:
        print("DB evolution selftest: PASS; " +
              ", ".join(f"{key}={value}" for key, value in result.items()))
    return 0


def _inside(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


def scan_tree(db_root: Path, versions, output: Path) -> dict:
    root = db_root.expanduser().resolve()
    destination = output.expanduser().resolve()
    if _inside(destination, root):
        raise ScannerError("output directory must be outside the read-only database root")
    game_setting = os.environ.get("FM27_GAME_DIR")
    if game_setting and _inside(destination, Path(game_setting).expanduser().resolve()):
        raise ScannerError("output directory must be outside the read-only game directory")
    for version in versions:
        directory = version_dir(root, version)
        if not directory.is_dir() or not list_dat(root, version):
            raise ScannerError(f"missing database version directory: {version}")
    matrix = build_matrix(root, versions)
    transitions = build_transitions(matrix)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "matrix.json").write_text(
        json.dumps(matrix, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (destination / "transitions.json").write_text(
        json.dumps(transitions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"versions": len(versions),
            "dat_files": sum(item["file_count"] for item in matrix["per_version"].values()),
            "output": str(destination)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true", help="run synthetic offline checks")
    parser.add_argument("--db-root", type=Path, help="directory containing <version>/<version>_fm")
    parser.add_argument("--versions", nargs="+", choices=VERSIONS, default=list(VERSIONS))
    parser.add_argument("--output", type=Path, default=cfg.WORK_DIR / "db_evolution")
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    try:
        db_root = args.db_root
        if db_root is None:
            configured = os.environ.get("FM27_DATABASE_ROOT")
            db_root = Path(configured) if configured else Path(
                cfg.GAME_DIR / "shared" / "data" / "database" / "db")
        result = scan_tree(db_root, args.versions, args.output)
    except (OSError, ValueError, cfg.ConfigurationError, zstandard.ZstdError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print("DB evolution scan: PASS; " +
          ", ".join(f"{key}={value}" for key, value in result.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
