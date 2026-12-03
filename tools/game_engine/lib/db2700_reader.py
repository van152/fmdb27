#!/usr/bin/env python3
"""Offline, evidence-led reader for Football Manager 27's 2700_fm database.

The module only reads the installed game database.  It deliberately keeps
unproved field meanings opaque: decoded strings, indices and raw words are
reported separately from semantic claims.
"""
from __future__ import annotations

import bisect
import io
import json
import struct
import sys
from pathlib import Path
from typing import Any

import zstandard

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "lib"))
import fm27_config as cfg  # noqa: E402
import db_evolution as evo  # noqa: E402
import w2_02_containers as w2  # noqa: E402

DB_DIR = cfg.GAME_DIR / "shared" / "data" / "database" / "db" / "2700" / "2700_fm"
DAT_MAGIC = bytes.fromhex("03017461642e")
TADC_MAGIC = bytes.fromhex("030174616463")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
INNER_MAGIC = DAT_MAGIC


class DB2700Error(ValueError):
    """A failed structural invariant in the local 2700_fm database."""


def _u16(data: bytes, off: int) -> int:
    return struct.unpack_from("<H", data, off)[0]


def _u32(data: bytes, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise DB2700Error(message)


def _inflate_stream(raw: bytes, start: int, capture: int = 0) -> dict[str, Any]:
    """Inflate one Zstd frame in bounded input chunks, retaining only a prefix."""
    dobj = zstandard.ZstdDecompressor().decompressobj()
    prefix = bytearray()
    total = 0
    consumed = 0
    pos = start
    chunk_size = 1 << 20
    while pos < len(raw) and not dobj.eof:
        chunk = raw[pos:pos + chunk_size]
        out = dobj.decompress(chunk)
        total += len(out)
        if len(prefix) < capture:
            prefix.extend(out[:capture - len(prefix)])
        pos += len(chunk)
        if dobj.eof:
            consumed = pos - start - len(dobj.unused_data)
    _require(dobj.eof, f"Zstd frame at 0x{start:x} is truncated")
    trailing = len(raw) - start - consumed
    _require(trailing == 0, f"unexpected {trailing} trailing bytes after Zstd frame")
    return {"plain_bytes": total, "prefix": bytes(prefix), "compressed_bytes": consumed}


def _inflate_frame(frame: bytes, expected_size: int, label: str) -> int:
    _require(frame[:4] == ZSTD_MAGIC, f"{label}: bad Zstd frame magic")
    dobj = zstandard.ZstdDecompressor().decompressobj()
    plain = dobj.decompress(frame)
    _require(dobj.eof and not dobj.unused_data, f"{label}: frame is not exactly closed")
    _require(len(plain) == expected_size,
             f"{label}: unpacked size {len(plain)} != directory size {expected_size}")
    return len(plain)


def _find_candidate_strings(data: bytes) -> list[tuple[int, int, str]]:
    """Find plausible [u32 key][u32 byte-length][UTF-8 primary string] starts."""
    out: list[tuple[int, int, str]] = []
    for pos in range(12, len(data) - 8):
        key, size = struct.unpack_from("<II", data, pos)
        if not 0 < key < 0x80000000 or not 2 <= size <= 512 or pos + 8 + size > len(data):
            continue
        raw = data[pos + 8:pos + 8 + size]
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if text.isprintable() and not any(ord(ch) < 32 for ch in text):
            out.append((pos, key, text))
    return out


def _increasing_subsequence(rows: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    """Longest strictly increasing key subsequence in physical byte order."""
    tails: list[int] = []
    tail_indices: list[int] = []
    previous = [-1] * len(rows)
    for idx, (_pos, key, _text) in enumerate(rows):
        slot = bisect.bisect_left(tails, key)
        if slot == len(tails):
            tails.append(key)
            tail_indices.append(idx)
        else:
            tails[slot] = key
            tail_indices[slot] = idx
        if slot:
            previous[idx] = tail_indices[slot - 1]
    if not tail_indices:
        return []
    idx = tail_indices[-1]
    result = []
    while idx >= 0:
        result.append(rows[idx])
        idx = previous[idx]
    result.reverse()
    return result


def _collect_length_strings(data: bytes, start: int, end: int) -> list[str]:
    """Collect length-prefixed UTF-8 fields from one empirically bounded row."""
    values: list[str] = []
    seen: set[str] = set()
    for pos in range(start + 4, max(start + 4, end - 4)):
        size = _u32(data, pos)
        if not 1 <= size <= 512 or pos + 4 + size > end:
            continue
        try:
            text = data[pos + 4:pos + 4 + size].decode("utf-8")
        except UnicodeDecodeError:
            continue
        if not text.isprintable() or any(ord(ch) < 32 for ch in text):
            continue
        if text not in seen:
            seen.add(text)
            values.append(text)
    return values


class DB2700Reader:
    """Reader for the read-only ``2700_fm`` tree and its table/name joins."""

    def __init__(self, db_dir: Path | None = None):
        self.db_dir = Path(db_dir) if db_dir is not None else DB_DIR
        self._archives: dict[str, tuple[bytes, Any]] = {}
        self._prefixes: dict[str, bytes] = {}
        self._plain_lengths: dict[str, int] = {}
        self._file_schema: dict[str, dict[str, Any]] = {}

    def _archive(self, filename: str) -> tuple[bytes, Any]:
        if filename not in self._archives:
            raw = (self.db_dir / filename).read_bytes()
            _off, info = evo.parse_fmf(raw, filename)
            self._archives[filename] = (raw, info)
        return self._archives[filename]

    def member_info(self, filename: str, member_path: str) -> dict[str, Any]:
        _raw, info = self._archive(filename)
        hit = next((m for m in info.members if m["path"] == member_path), None)
        if hit is None:
            raise DB2700Error(f"{filename}: missing member {member_path}")
        return hit

    def read_member(self, filename: str, member_path: str) -> bytes:
        raw, info = self._archive(filename)
        member = next((m for m in info.members if m["path"] == member_path), None)
        if member is None:
            raise DB2700Error(f"{filename}: missing member {member_path}")
        start = info.base + member["offset"]
        frame = raw[start:start + member["packed_size"]]
        _require(len(frame) == member["packed_size"], f"{member_path}: truncated packed member")
        _inflate_frame(frame, member["size"], member_path)
        dobj = zstandard.ZstdDecompressor().decompressobj()
        payload = dobj.decompress(frame)
        return payload

    def _scan_fmf(self, filename: str, raw: bytes, verify_all: bool) -> dict[str, Any]:
        offset, info = evo.parse_fmf(raw, filename)
        cursor = 0
        member_rows = []
        for member in info.members:
            _require(member["offset"] == cursor,
                     f"{filename}:{member['path']}: non-contiguous member offset")
            file_start = info.base + member["offset"]
            file_end = file_start + member["packed_size"]
            _require(file_end <= info.toc, f"{filename}:{member['path']}: overlaps TOC")
            frame = raw[file_start:file_end]
            _require(frame[:4] == ZSTD_MAGIC, f"{filename}:{member['path']}: non-Zstd member")
            if verify_all:
                _inflate_frame(frame, member["size"], f"{filename}:{member['path']}")
            member_rows.append({
                **member,
                "absolute_file_start": file_start,
                "absolute_file_end_exclusive": file_end,
                "payload_header_relative_offset": 0,
                "payload_body_relative_offset": 12,
            })
            cursor += member["packed_size"]
        _require(info.base + cursor == info.toc,
                 f"{filename}: member body ends at {info.base + cursor}, TOC at {info.toc}")
        return {
            "size": len(raw),
            "family": "FMF-v8",
            "shell_len": offset,
            "header_hex": raw[:min(40, len(raw))].hex(),
            "build_word_u16_at_6": _u16(raw, 6),
            "fmf": {
                "primary_magic_offset": info.fmf_offset,
                "header_data_relative_u64_offset": info.fmf_offset + 9,
                "header_base_relative_u64_offset": info.fmf_offset + 17,
                "base_absolute_offset": info.base,
                "toc_magic_absolute_offset": info.toc,
                "data_relative": info.data_rel,
                "base_relative": info.base_rel,
                "header_extra_hex": info.header_extra_hex,
                "directory_raw_bytes": info.dir_raw_bytes,
                "directory_packed_bytes": info.dir_packed_bytes,
                "member_count": info.member_count,
                "member_kinds": info.member_kinds,
                "total_member_packed_bytes": info.total_packed,
                "total_member_unpacked_bytes": info.total_unpacked,
                "members": member_rows,
            },
        }

    def _scan_single_zstd(self, filename: str, raw: bytes) -> dict[str, Any]:
        start = raw.find(ZSTD_MAGIC, 0, 64)
        _require(start >= 0, f"{filename}: Zstd frame missing")
        if filename == "people_db.dat":
            capture = 1 << 20
        elif filename == "basic_people_db.dat":
            capture = 8192
        else:
            capture = 32 << 20
        inflated = _inflate_stream(raw, start, capture)
        self._prefixes[filename] = inflated["prefix"]
        self._plain_lengths[filename] = inflated["plain_bytes"]
        return {
            "size": len(raw),
            "family": "single-Zstd",
            "shell_len": start,
            "header_hex": raw[:min(16, len(raw))].hex(),
            "build_word_u16_at_6": _u16(raw, 6),
            "frame_start": start,
            "frame_compressed_bytes": inflated["compressed_bytes"],
            "uncompressed_bytes": inflated["plain_bytes"],
            "captured_prefix_bytes": len(inflated["prefix"]),
        }

    def _scan_tadc(self, filename: str, raw: bytes) -> dict[str, Any]:
        _require(raw[:6] == TADC_MAGIC, f"{filename}: bad TADC magic")
        fast = w2.parse_seek_table_fast(raw[8:])
        _require(fast["frame_count"] == len(fast["entries"]), f"{filename}: seek table count mismatch")
        total_plain = sum(entry["dsize"] for entry in fast["entries"])
        total_compressed = sum(entry["csize"] for entry in fast["entries"])
        _require(all(frame[:4] == ZSTD_MAGIC for frame in fast["frames"]),
                 f"{filename}: non-Zstd data frame")
        # End-to-end checksums are exercised on the first and last frame; the
        # seek table structurally tiles every data frame and carries checksums.
        checks = []
        for idx in sorted({0, len(fast["frames"]) - 1}):
            entry = fast["entries"][idx]
            plain, consumed = w2.decompress_region(fast["frames"][idx])
            _require(consumed == entry["csize"] and len(plain) == entry["dsize"],
                     f"{filename}: frame {idx} size mismatch")
            checks.append(idx)
        return {
            "size": len(raw),
            "family": "TADC-seekable-Zstd",
            "shell_len": 8,
            "header_hex": raw[:16].hex(),
            "shell_tag_u16_at_6": _u16(raw, 6),
            "seek_table_absolute_offset": 8 + fast["skip_pos"],
            "data_frame_count": fast["frame_count"],
            "seek_table_entry_count": len(fast["entries"]),
            "first_frame_unpacked_bytes": fast["entries"][0]["dsize"],
            "total_frames_compressed_bytes": total_compressed,
            "total_uncompressed_bytes": total_plain,
            "verified_frame_indices": checks,
            "frame_unpacked_size_counts": _histogram(entry["dsize"] for entry in fast["entries"]),
        }

    def scan_all_files(self, verify_all_fmf_members: bool = True) -> dict[str, dict[str, Any]]:
        paths = sorted(self.db_dir.glob("*.dat"))
        _require(bool(paths), f"database directory is empty: {self.db_dir}")
        schemas: dict[str, dict[str, Any]] = {}
        for path in paths:
            raw = path.read_bytes()
            if raw[:6] == TADC_MAGIC:
                entry = self._scan_tadc(path.name, raw)
            elif raw[:6] == DAT_MAGIC and raw.find(evo.FMF_MAGIC, 0, 64) >= 0:
                entry = self._scan_fmf(path.name, raw, verify_all_fmf_members)
                self._archives[path.name] = (raw, evo.parse_fmf(raw, path.name)[1])
            elif raw[:6] == DAT_MAGIC and raw.find(ZSTD_MAGIC, 0, 64) >= 0:
                entry = self._scan_single_zstd(path.name, raw)
            elif raw[:6] == DAT_MAGIC and raw.find(bytes.fromhex("ffffffff07"), 0, 64) >= 0:
                positions = []
                pos = 0
                sep = bytes.fromhex("ffffffff07")
                while True:
                    pos = raw.find(sep, pos)
                    if pos < 0:
                        break
                    positions.append(pos)
                    pos += 1
                entry = {
                    "size": len(raw), "family": "SUMMARY-delimited",
                    "shell_len": 12, "header_hex": raw[:16].hex(),
                    "build_word_u16_at_6": _u16(raw, 6),
                    "record_separator": "ffffffff07",
                    "separator_count": len(positions),
                    "first_separator_offset": positions[0] if positions else None,
                }
            else:
                raise DB2700Error(f"{path.name}: unclassified or bad outer header {raw[:12].hex()}")
            schemas[path.name] = entry
        self._file_schema = schemas
        return schemas

    def parse_language_table(self, table_id: int, language_id: int = 8) -> dict[str, Any]:
        member_path = f"lang_db/{language_id}_{table_id}.dat"
        payload = self.read_member("lang_db.dat", member_path)
        _require(payload[:6] == INNER_MAGIC, f"{member_path}: bad inner tad. signature")
        version_word = _u16(payload, 6)
        declared = _u32(payload, 8)
        candidates = _find_candidate_strings(payload)
        if table_id == 9:
            # Nation rows contain a second text field whose bytes can also look
            # like [u32 key][u32 length][UTF-8].  The observed stream is exactly
            # two candidates per declared row; every even candidate is the row
            # start and those keys rise strictly in file order.
            _require(len(candidates) == declared * 2,
                     f"{member_path}: expected two name-shaped candidates per nation row")
            selected = candidates[::2]
            selection = "alternating primary rows; second candidate is intra-row text-shaped data"
        else:
            selected = _increasing_subsequence(candidates)
            selection = "longest strictly increasing key subsequence in byte order"
        keys = [row[1] for row in selected]
        _require(all(a < b for a, b in zip(keys, keys[1:])),
                 f"{member_path}: selected keys are not strictly increasing")
        unresolved = max(0, declared - len(selected))
        if table_id in (21, 25, 9):
            _require(len(selected) == declared,
                     f"{member_path}: selected {len(selected)} rows != declared {declared}")
        elif table_id == 3:
            _require(unresolved <= 5,
                     f"{member_path}: too many unresolved name rows ({unresolved})")
        result_rows = []
        for idx, (start, uid, primary) in enumerate(selected):
            end = selected[idx + 1][0] if idx + 1 < len(selected) else len(payload)
            strings = _collect_length_strings(payload, start, end)
            if primary not in strings:
                strings.insert(0, primary)
            result_rows.append({
                "ordinal": idx,
                "uid": uid,
                "primary_name": primary,
                "string_fields": strings[:12],
                "member_payload_offset": start,
                "next_selected_start_offset": end,
                "span_bytes": end - start,
            })
        return {
            "member_path": member_path,
            "member_payload_bytes": len(payload),
            "inner_magic": payload[:6].hex(),
            "inner_word_u16_at_6": version_word,
            "declared_rows_u32_at_8": declared,
            "candidate_count": len(candidates),
            "selected_row_count": len(result_rows),
            "unresolved_declared_rows": unresolved,
            "row_start_hypothesis": "u32 key @+0; u32 UTF-8 byte length @+4; first UTF-8 bytes @+8",
            "selection_method": selection,
            "rows": result_rows,
        }

    def lookup_uid(self, table_id: int, uid: int, language_id: int = 8) -> dict[str, Any]:
        """Decode one language/name row by table ID and key UID."""
        table = self.parse_language_table(table_id, language_id)
        for row in table["rows"]:
            if row["uid"] == uid:
                return {"table_id": table_id, "language_id": language_id, **row}
        raise KeyError(f"no UID {uid} in lang_db/{language_id}_{table_id}.dat")

    def _table_payload(self, filename: str, table_id: int) -> bytes:
        return self.read_member(filename, f"{filename[:-4]}/table_{table_id}.dat")

    @staticmethod
    def _inner_table_header(payload: bytes, label: str) -> dict[str, Any]:
        _require(payload[:6] == INNER_MAGIC and len(payload) >= 12,
                 f"{label}: bad/short inner table header")
        return {
            "inner_magic": payload[:6].hex(),
            "inner_word_u16_at_6": _u16(payload, 6),
            "declared_rows_u32_at_8": _u32(payload, 8),
            "record_data_relative_offset": 12,
            "payload_bytes": len(payload),
        }

    def _ordinal_table(self, filename: str, table_id: int, width: int,
                       index_offset: int) -> dict[str, Any]:
        payload = self._table_payload(filename, table_id)
        header = self._inner_table_header(payload, f"{filename}:table_{table_id}")
        count = header["declared_rows_u32_at_8"]
        tail = len(payload) - 12 - count * width
        _require(tail >= 0, f"{filename}:table_{table_id}: stride exceeds payload")
        values = [_u32(payload, 12 + i * width + index_offset) for i in range(count)]
        exact = sum(value == i for i, value in enumerate(values))
        _require(exact == count,
                 f"{filename}:table_{table_id}: only {exact}/{count} row ordinals match")
        return {
            **header,
            "record_stride_bytes": width,
            "ordinal_field_relative_offset": index_offset,
            "ordinal_field_semantics": "opaque u32 whose observed values equal 0..row_count-1",
            "ordinal_matches": exact,
            "trailing_bytes_after_stride_records": tail,
            "trailing_bytes_hex": payload[-tail:].hex() if tail else "",
            "first_record_hex": payload[12:12 + width].hex(),
            "last_record_relative_offset": 12 + (count - 1) * width,
        }

    @staticmethod
    def _find_pair_near_name(payload: bytes, uid: int, name: str,
                             window: int = 160) -> dict[str, Any]:
        name_bytes = name.encode("utf-8")
        key = struct.pack("<I", uid)
        matches = []
        pos = 0
        while True:
            name_pos = payload.find(name_bytes, pos)
            if name_pos < 0:
                break
            begin = name_pos + len(name_bytes)
            stop = min(len(payload) - 8, begin + window)
            pair_pos = [q for q in range(begin, stop + 1)
                        if payload[q:q + 4] == key and payload[q + 4:q + 8] == key]
            matches.extend({"name_payload_offset": name_pos,
                            "uid_pair_payload_offset": q,
                            "uid_pair_hex": payload[q:q + 8].hex(),
                            "distance_after_name": q - begin}
                           for q in pair_pos)
            pos = name_pos + 1
        unique = {(m["name_payload_offset"], m["uid_pair_payload_offset"]) for m in matches}
        return {"matches": matches, "unique_pair_count": len({m["uid_pair_payload_offset"] for m in matches}),
                "match_count": len(unique)}

    @staticmethod
    def _find_uid_pair(payload: bytes, uid: int) -> list[int]:
        pair = struct.pack("<II", uid, uid)
        found = []
        pos = 0
        while True:
            pos = payload.find(pair, pos)
            if pos < 0:
                break
            found.append(pos)
            pos += 1
        return found

    def parse_people_name_prefix(self) -> dict[str, Any]:
        data = self._prefixes.get("people_db.dat", b"")
        _require(len(data) >= 64 and data[:2] == b"\x00\x00",
                 "people_db: expected observed two-byte zero prefix")
        # The first row has an additional person-key/name-key pair; following
        # name rows use one key.  The meaning of trailing words remains opaque.
        pos = 2
        first_uid, first_name_key = struct.unpack_from("<II", data, pos)
        marker = _u32(data, pos + 8)
        separator = data[pos + 12]
        name_len = _u32(data, pos + 13)
        name_start = pos + 17
        _require(marker == 5 and separator == 0 and 1 <= name_len <= 512,
                 "people_db: first name record prefix hypothesis failed")
        first_name = data[name_start:name_start + name_len].decode("utf-8")
        first_end = name_start + name_len
        _require(data[first_end:first_end + 8] == b"\x00" * 8,
                 "people_db: first name record zero trailer mismatch")
        trailer_key, trailer_a, trailer_b = struct.unpack_from("<III", data, first_end + 8)
        _require(trailer_key == first_name_key,
                 "people_db: first name record key trailer mismatch")
        first_record_end = first_end + 20
        records = [{
            "uid": first_uid,
            "name_key": first_name_key,
            "marker_u32": marker,
            "separator_u8": separator,
            "name": first_name,
            "start_offset": pos,
            "end_offset_exclusive": first_record_end,
            "trailer_name_key": trailer_key,
            "trailer_words_opaque": [trailer_a, trailer_b],
            "layout": "first row: u32 person-key, u32 name-key, u32 marker, u8 zero, u32 length, UTF-8, 8 zero bytes, 3 u32 trailer words",
        }]
        pos = first_record_end
        generic_count = 0
        while pos + 33 <= len(data):
            key = _u32(data, pos)
            marker = _u32(data, pos + 4)
            separator = data[pos + 8]
            size = _u32(data, pos + 9)
            if marker != 5 or separator != 0 or not 1 <= size <= 512:
                break
            name_start = pos + 13
            name_end = name_start + size
            if name_end + 20 > len(data) or data[name_end:name_end + 8] != b"\x00" * 8:
                break
            trailer_key, ts_a, ts_b = struct.unpack_from("<III", data, name_end + 8)
            if trailer_key != key:
                break
            try:
                name = data[name_start:name_end].decode("utf-8")
            except UnicodeDecodeError:
                break
            if not name.isprintable():
                break
            records.append({
                "uid": key, "name_key": key, "marker_u32": marker,
                "separator_u8": separator, "name": name,
                "start_offset": pos, "end_offset_exclusive": name_end + 20,
                "trailer_name_key": trailer_key,
                "trailer_words_opaque": [ts_a, ts_b],
                "layout": "u32 key, u32 marker, u8 zero, u32 length, UTF-8, 8 zero bytes, 3 u32 trailer words",
            })
            pos = name_end + 20
            generic_count += 1
        return {
            "prefix_bytes_available": len(data),
            "leading_u16_hex": data[:2].hex(),
            "parsed_records_in_prefix": len(records),
            "generic_records_after_special_first": generic_count,
            "parsed_through_offset": pos,
            "first_record": records[0],
            "following_records_sample": records[1:6],
            "boundary_hypothesis": "record length = 37+name_len for first special row; 33+name_len for following rows",
            "confidence": "medium-high for observed leading prefix; not asserted for the whole people_db stream",
        }

    def _decode_zstd_payload(self, filename: str) -> bytes:
        raw = (self.db_dir / filename).read_bytes()
        start = raw.find(ZSTD_MAGIC, 0, 64)
        _require(start >= 0, f"{filename}: missing Zstd frame")
        result = _inflate_stream(raw, start, 128 << 20)
        return result["prefix"]

    def analyze(self, verify_all_fmf_members: bool = True) -> tuple[dict[str, Any], dict[str, Any]]:
        files = self.scan_all_files(verify_all_fmf_members)
        required = {
            "server_db.dat", "client_db.dat", "people_db.dat", "basic_people_db.dat",
            "lang_db.dat", "pl_hist_dt.dat", "non_pl_hist_dt.dat",
            "pl_hist_id.dat", "pl_hist_index.dat", "non_pl_hist_id.dat",
            "non_pl_hist_index.dat", "lang_db_general.dat", "summary.dat",
        }
        missing = required - set(files)
        _require(not missing, f"missing expected database files: {sorted(missing)}")

        lang = {tid: self.parse_language_table(tid, 8) for tid in (3, 9, 21, 25)}
        server_t21 = self._ordinal_table("server_db.dat", 21, 181, 170)
        client_t21 = self._ordinal_table("client_db.dat", 21, 38, 27)
        client_t25 = self._ordinal_table("client_db.dat", 25, 127, 116)
        server_t3 = self._inner_table_header(self._table_payload("server_db.dat", 3), "server table_3")
        client_t3_payload = self._table_payload("client_db.dat", 3)
        client_t3 = self._inner_table_header(client_t3_payload, "client table_3")
        server_t9 = self._inner_table_header(self._table_payload("server_db.dat", 9), "server table_9")
        client_t9_payload = self._table_payload("client_db.dat", 9)
        client_t9 = self._inner_table_header(client_t9_payload, "client table_9")
        server_t25 = self._inner_table_header(self._table_payload("server_db.dat", 25), "server table_25")

        _require(lang[3]["declared_rows_u32_at_8"] == server_t3["declared_rows_u32_at_8"] == client_t3["declared_rows_u32_at_8"],
                 "club table row counts differ across files")
        _require(lang[21]["declared_rows_u32_at_8"] == server_t21["declared_rows_u32_at_8"] == client_t21["declared_rows_u32_at_8"],
                 "stadium table row counts differ across files")
        _require(lang[25]["declared_rows_u32_at_8"] == server_t25["declared_rows_u32_at_8"] == client_t25["declared_rows_u32_at_8"],
                 "competition table row counts differ across files")
        _require(client_t9["declared_rows_u32_at_8"] == server_t9["declared_rows_u32_at_8"] == 2 * lang[9]["declared_rows_u32_at_8"],
                 "nation table count ratio changed from the observed 2:1")

        table_rows = {tid: {r["uid"]: r for r in spec["rows"]} for tid, spec in lang.items()}
        member_index: dict[str, dict[str, Any]] = {}
        for filename in ("server_db.dat", "client_db.dat", "lang_db.dat"):
            info = self._archive(filename)[1]
            member_index[filename] = {m["path"]: m for m in info.members}

        client_t3_samples = []
        server_t3_payload = self._table_payload("server_db.dat", 3)
        club_ids = [600, 602, 630, 676, 679, 680, 728]
        for uid in club_ids:
            row = table_rows[3].get(uid)
            _require(row is not None, f"club UID {uid} missing from language table")
            join = self._find_pair_near_name(client_t3_payload, uid, row["primary_name"])
            _require(join["unique_pair_count"] == 1,
                     f"club UID {uid} name/UID pair not unique in client table_3")
            server_hits = []
            search = row["primary_name"].encode("utf-8")
            p = 0
            while True:
                p = server_t3_payload.find(search, p)
                if p < 0:
                    break
                server_hits.append(p)
                p += 1
            client_t3_samples.append({
                "uid": uid,
                "name": row["primary_name"],
                "language_member": lang[3]["member_path"],
                "language_record_ordinal": row["ordinal"],
                "language_record_payload_offset": row["member_payload_offset"],
                "language_string_fields": row["string_fields"],
                "client_table_member": "client_db/table_3.dat",
                "client_name_uid_pair": join["matches"],
                "server_table_member": "server_db/table_3.dat",
                "server_same_name_payload_offsets": server_hits[:8],
                "server_same_name_occurrence_count": len(server_hits),
                "join_confidence": "high: language key equals a repeated u32 UID adjacent to the same name in client table_3; server table also carries the name, but its UID field offset is not established",
            })

        competition_samples = []
        for uid in (11, 1301394):
            row = table_rows[25].get(uid)
            _require(row is not None, f"competition UID {uid} missing from language table")
            ordinal = row["ordinal"]
            _require(_u32(self._table_payload("client_db.dat", 25), 12 + ordinal * 127 + 116) == ordinal,
                     f"competition table ordinal join failed for {uid}")
            competition_samples.append({
                "uid": uid, "name": row["primary_name"],
                "language_member": lang[25]["member_path"],
                "language_record_ordinal": ordinal,
                "language_record_payload_offset": row["member_payload_offset"],
                "language_string_fields": row["string_fields"],
                "client_table_member": "client_db/table_25.dat",
                "client_record_payload_offset": 12 + ordinal * 127,
                "client_ordinal_field_offset": 12 + ordinal * 127 + 116,
                "client_ordinal_value": ordinal,
                "join_confidence": "high for row-order/key join: all 8,084 language keys map in order to the validated client ordinal field",
            })

        stadium_samples = []
        for uid in (676, 680):
            row = table_rows[21].get(uid)
            _require(row is not None, f"stadium UID {uid} missing from language table")
            ordinal = row["ordinal"]
            for filename, table_info in (("server_db.dat", server_t21), ("client_db.dat", client_t21)):
                payload = self._table_payload(filename, 21)
                value = _u32(payload, 12 + ordinal * table_info["record_stride_bytes"] + table_info["ordinal_field_relative_offset"])
                _require(value == ordinal, f"stadium {filename} ordinal join failed for UID {uid}")
            stadium_samples.append({
                "uid": uid, "name": row["primary_name"],
                "language_member": lang[21]["member_path"],
                "language_record_ordinal": ordinal,
                "language_record_payload_offset": row["member_payload_offset"],
                "language_string_fields": row["string_fields"],
                "server_table_member": "server_db/table_21.dat",
                "server_record_payload_offset": 12 + ordinal * 181,
                "server_ordinal_field_offset": 12 + ordinal * 181 + 170,
                "client_table_member": "client_db/table_21.dat",
                "client_record_payload_offset": 12 + ordinal * 38,
                "client_ordinal_field_offset": 12 + ordinal * 38 + 27,
                "join_confidence": "high for row-order join: all 52,406 rows pass exact ordinal sequence in both server and client tables",
            })

        nation_samples = []
        for uid in (765, 219003):
            row = table_rows[9].get(uid)
            _require(row is not None, f"nation UID {uid} missing from language table")
            pair_offsets = self._find_uid_pair(client_t9_payload, uid)
            _require(len(pair_offsets) == 1,
                     f"nation UID {uid} repeated-u32 pair not unique in client table_9")
            nation_samples.append({
                "uid": uid, "name": row["primary_name"],
                "language_member": lang[9]["member_path"],
                "language_record_ordinal": row["ordinal"],
                "language_record_payload_offset": row["member_payload_offset"],
                "language_string_fields": row["string_fields"],
                "client_table_member": "client_db/table_9.dat",
                "client_repeated_uid_pair_offset": pair_offsets[0],
                "client_repeated_uid_pair_hex": client_t9_payload[pair_offsets[0]:pair_offsets[0] + 8].hex(),
                "server_table_row_count": server_t9["declared_rows_u32_at_8"],
                "client_table_row_count": client_t9["declared_rows_u32_at_8"],
                "join_confidence": "high that UID bytes are present twice in client table_9; one-to-one record boundary remains unresolved because entity table declares twice the language-name row count",
            })

        people = self.parse_people_name_prefix()
        basic_prefix = self._prefixes.get("basic_people_db.dat", b"")
        _require(len(basic_prefix) >= 4, "basic_people_db: no captured bytes")
        basic_uid = _u32(basic_prefix, 0)
        person_uid = people["first_record"]["uid"]
        _require(basic_uid == person_uid,
                 f"people/basic_people UID join mismatch: {person_uid} != {basic_uid}")
        people["basic_people_first_u32_at_offset_0"] = basic_uid
        people["basic_people_header_sample_hex"] = basic_prefix[:96].hex()
        people["cross_file_uid_join"] = {
            "people_db_person_uid": person_uid,
            "people_db_name_key": people["first_record"]["name_key"],
            "people_db_name": people["first_record"]["name"],
            "basic_people_db_uid": basic_uid,
            "basic_people_uid_payload_offset": 0,
            "confidence": "medium-high: exact UID equality and name-record trailer validation; remaining basic_people fields are opaque",
        }

        history = self._history_samples()
        schema = {
            "schema_version": 1,
            "scope": "offline read-only Football Manager 27 shared/data/database/db/2700/2700_fm",
            "source_directory": str(self.db_dir),
            "files": files,
            "language_tables": {str(k): {key: value for key, value in v.items() if key != "rows"}
                                for k, v in lang.items()},
            "record_hypotheses": {
                "lang_table_name_rows": {
                    "confidence": "high for rows meeting selected stream invariants; table 3 has three unnamed/unresolved rows",
                    "layout": "row start candidate: u32 key at +0; u32 UTF-8 byte length at +4; primary UTF-8 bytes at +8; remaining bytes are row-specific and not fully typed",
                    "selection": "strictly increasing keys at candidate positions, constrained by declared row count",
                },
                "client_club_table_3": {
                    "confidence": "high for sampled name/UID pairs",
                    "evidence": "for each sample, its language key is stored twice as adjacent little-endian u32 words within 160 bytes after the same UTF-8 name",
                    "full_record_boundaries": "not yet established",
                },
                "stadium_table_21": {
                    "server": server_t21,
                    "client": client_t21,
                    "confidence": "high for fixed-stride boundary and ordinal field; meanings of other fields are opaque",
                },
                "competition_table_25": {
                    "server_header": server_t25,
                    "client": client_t25,
                    "confidence": "high for client fixed-stride boundary and ordinal field; server table row width unresolved",
                },
                "nation_table_9": {
                    "server_header": server_t9,
                    "client_header": client_t9,
                    "confidence": "high for language name-key extraction and sampled client repeated-UID bytes; one-to-one row boundaries unresolved",
                },
                "people_db_prefix": people,
                "history_tables": history["schema"],
                "semantic_field_caution": "UID/name joins are supported by byte evidence. Birth date, nationality, gender and player-attribute field meanings are not assigned without a verified decoder.",
            },
        }
        samples = {
            "source_directory": str(self.db_dir),
            "clubs": client_t3_samples,
            "competitions": competition_samples,
            "stadiums": stadium_samples,
            "nations": nation_samples,
            "people": [people["cross_file_uid_join"] | {
                "people_db_name_record_offset": people["first_record"]["start_offset"],
                "people_db_record_end_offset": people["first_record"]["end_offset_exclusive"],
                "name_key": people["first_record"]["name_key"],
                "name": people["first_record"]["name"],
                "birth_date": None,
                "nationality": None,
                "gender": None,
                "unresolved_fields_note": "basic_people row bytes are included as hex; date/nation/gender meanings are not guessed",
            }],
            "history": history["samples"],
            "verification_summary": {
                "all_top_level_dat_files_parsed": len(files),
                "all_fmf_members_decompressed_and_size_checked": verify_all_fmf_members,
                "lang_table_21_exact_rows": lang[21]["selected_row_count"],
                "lang_table_25_exact_rows": lang[25]["selected_row_count"],
                "lang_table_9_exact_rows": lang[9]["selected_row_count"],
                "lang_table_3_selected_rows": lang[3]["selected_row_count"],
                "lang_table_3_declared_rows": lang[3]["declared_rows_u32_at_8"],
            },
        }
        return schema, samples

    def _history_samples(self) -> dict[str, Any]:
        player_ids = self._decode_tadc_file("pl_hist_id.dat")
        nonplayer_ids = self._decode_tadc_file("non_pl_hist_id.dat")
        player_detail_meta = self._file_schema["pl_hist_dt.dat"]
        nonplayer_detail_meta = self._file_schema["non_pl_hist_dt.dat"]
        player_raw = (self.db_dir / "pl_hist_dt.dat").read_bytes()
        nonplayer_raw = (self.db_dir / "non_pl_hist_dt.dat").read_bytes()
        player_fast = w2.parse_seek_table_fast(player_raw[8:])
        nonplayer_fast = w2.parse_seek_table_fast(nonplayer_raw[8:])
        player_first, _ = w2.decompress_region(player_fast["frames"][0])
        nonplayer_first, _ = w2.decompress_region(nonplayer_fast["frames"][0])
        _require(len(player_ids) % 2 == 0 and len(nonplayer_ids) % 2 == 0,
                 "history ID streams are not u32 pairs")
        player_values = list(struct.unpack("<" + "I" * (len(player_ids) // 4), player_ids))
        nonplayer_values = list(struct.unpack("<" + "I" * (len(nonplayer_ids) // 4), nonplayer_ids))
        _require(all(a <= b for a, b in zip(player_values, player_values[1:])),
                 "player history offsets are not nondecreasing")
        _require(all(a <= b for a, b in zip(nonplayer_values, nonplayer_values[1:])),
                 "non-player history offsets are not nondecreasing")
        _require(all(value % 44 == 0 for value in player_values),
                 "player history offsets violate the observed 44-byte grid")
        _require(all(value % 24 == 0 for value in nonplayer_values),
                 "non-player history offsets violate the observed 24-byte grid")
        _require(len(player_first) >= 44 and len(nonplayer_first) >= 24,
                 "history detail first frame too short")
        player_first_words = list(struct.unpack("<11I", player_first[:44]))
        nonplayer_first_words = list(struct.unpack("<6I", nonplayer_first[:24]))
        player_index = self._prefixes.get("pl_hist_index.dat", b"")
        nonplayer_index = self._prefixes.get("non_pl_hist_index.dat", b"")
        pidx = _parse_index_header(player_index, "pl_hist_index.dat")
        nidx = _parse_index_header(nonplayer_index, "non_pl_hist_index.dat")
        schema = {
            "pl_hist_dt.dat": {
                "data_frame_count": player_detail_meta["data_frame_count"],
                "total_uncompressed_bytes": player_detail_meta["total_uncompressed_bytes"],
                "frame_unpacked_size_counts": player_detail_meta["frame_unpacked_size_counts"],
                "observed_record_grid_bytes": 44,
                "evidence": "every u32 offset in pl_hist_id is divisible by 44; the first detail frame begins with a 44-byte unit",
            },
            "pl_hist_id.dat": {
                "u32_offset_count": len(player_values),
                "u32_pairs": len(player_values) // 2,
                "nondecreasing": True,
                "all_offsets_mod_44_zero": True,
                "first_pairs": [player_values[i:i + 2] for i in range(0, 12, 2)],
                "last_pair": player_values[-2:],
                "maximum_offset": max(player_values),
            },
            "pl_hist_index.dat": pidx,
            "non_pl_hist_dt.dat": {
                "data_frame_count": nonplayer_detail_meta["data_frame_count"],
                "total_uncompressed_bytes": nonplayer_detail_meta["total_uncompressed_bytes"],
                "frame_unpacked_size_counts": nonplayer_detail_meta["frame_unpacked_size_counts"],
                "observed_record_grid_bytes": 24,
                "evidence": "every u32 offset in non_pl_hist_id is divisible by 24; first detail rows are 24 bytes apart",
            },
            "non_pl_hist_id.dat": {
                "u32_offset_count": len(nonplayer_values),
                "u32_pairs": len(nonplayer_values) // 2,
                "nondecreasing": True,
                "all_offsets_mod_24_zero": True,
                "first_pairs": [nonplayer_values[i:i + 2] for i in range(0, 12, 2)],
                "last_pair": nonplayer_values[-2:],
                "maximum_offset": max(nonplayer_values),
            },
            "non_pl_hist_index.dat": nidx,
        }
        samples = {
            "player_history": {
                "index_space_ordinal": 0,
                "offset_pair_from_pl_hist_id": player_values[:2],
                "range_length_bytes": player_values[1] - player_values[0],
                "first_detail_unit_offset": 0,
                "detail_unit_bytes": 44,
                "detail_unit_hex": player_first[:44].hex(),
                "detail_unit_u32_le_words_raw": player_first_words,
                "person_uid_join": None,
                "note": "actual history detail bytes; index-to-person semantic join is not asserted",
            },
            "non_player_history": {
                "first_offset_pair": nonplayer_values[:2],
                "detail_unit_bytes": 24,
                "detail_unit_hex": nonplayer_first[:24].hex(),
                "detail_unit_u32_le_words_raw": nonplayer_first_words,
                "note": "actual non-player history detail bytes; field semantics remain opaque",
            },
        }
        return {"schema": schema, "samples": samples}

    def _decode_tadc_file(self, filename: str) -> bytes:
        raw = (self.db_dir / filename).read_bytes()
        fast = w2.parse_seek_table_fast(raw[8:])
        out = bytearray()
        for idx, (frame, entry) in enumerate(zip(fast["frames"], fast["entries"])):
            plain, consumed = w2.decompress_region(frame)
            _require(consumed == entry["csize"] and len(plain) == entry["dsize"],
                     f"{filename}: frame {idx} size mismatch")
            out.extend(plain)
        return bytes(out)


def _histogram(values) -> dict[str, int]:
    counts: dict[int, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return {str(key): counts[key] for key in sorted(counts)}


def _parse_index_header(data: bytes, label: str) -> dict[str, Any]:
    _require(len(data) >= 12, f"{label}: short index payload")
    count, word = struct.unpack_from("<II", data, 0)
    tail_bytes = len(data) - 8 - max(0, count - 1) * 8
    _require(tail_bytes == 4,
             f"{label}: expected count-1 u32 pairs plus 4-byte tail, got tail {tail_bytes}")
    pair_count = count - 1
    pairs = [struct.unpack_from("<II", data, 8 + i * 8) for i in range(pair_count)]
    keys = [pair[0] for pair in pairs]
    return {
        "declared_count_u32_at_0": count,
        "opaque_word_u32_at_4": word,
        "decoded_pair_count": pair_count,
        "pairs_byte_offset": 8,
        "trailing_word_offset": len(data) - 4,
        "trailing_word_hex": data[-4:].hex(),
        "total_uncompressed_bytes": len(data),
        "first_pairs": [list(pair) for pair in pairs[:8]],
        "last_pair": list(pairs[-1]) if pairs else None,
        "key_min": min(keys) if keys else None,
        "key_max": max(keys) if keys else None,
        "distinct_key_count": len(set(keys)),
        "keys_nondecreasing": all(a <= b for a, b in zip(keys, keys[1:])),
    }


# ===========================================================================
# Artifact generation and self-test


def build_report(schema: dict[str, Any], samples: dict[str, Any]) -> str:
    files = schema["files"]
    lines = [
        "# T17：FM27 2700_fm 数据库记录级静态解析",
        "",
        "## 范围与方法",
        "",
        f"- 只读来源：`{schema['source_directory']}`；分析脚本只在仓库内写入交付物。",
        "- 外层逐文件解析 `.dat` 容器；FMF 的 TOC/目录树、成员偏移及每个成员的 Zstd 解压长度均做校验。TADC seek table 做完整结构检查，并校验首尾帧。",
        "- 记录级字段仅在字节证据能验证时命名；其余保留为原始 u32/hex，不猜测字段语义。置信度：高=跨记录不变量完整；中高=样例跨文件 UID 一致；未解=只确定边界/字节值。",
        "",
        "## 外层文件与容器偏移",
        "",
        "| 文件 | 磁盘字节 | 容器 | 壳/帧起始 | 子成员/帧数 | 解压字节 |",
        "|---|---:|---|---:|---:|---:|",
    ]
    for name, item in files.items():
        if "fmf" in item:
            count = item["fmf"]["member_count"]
            plain = item["fmf"]["total_member_unpacked_bytes"]
            detail = f"FMF成员 {count}"
        elif "data_frame_count" in item:
            count = item["data_frame_count"]
            plain = item["total_uncompressed_bytes"]
            detail = f"TADC帧 {count}"
        else:
            count = item.get("separator_count", 0) if item["family"] == "SUMMARY-delimited" else "—"
            plain = item.get("uncompressed_bytes", "—")
            detail = f"SUMMARY分隔符 {count}" if item["family"] == "SUMMARY-delimited" else "单Zstd帧"
        lines.append(f"| `{name}` | {item['size']:,} | {item['family']} | {item['shell_len']} | {detail} | {plain:,} |" if isinstance(plain, int) else f"| `{name}` | {item['size']:,} | {item['family']} | {item['shell_len']} | {detail} | {plain} |")
    total_fmf_members = sum(item["fmf"]["member_count"] for item in files.values() if "fmf" in item)
    lines += [
        "",
        f"FMF 主头 9 字节签名后有两个 little-endian u64 相对值；`base=FMF起点+9+base_rel`、`TOC=FMF起点+9+data_rel`。每个成员目录项给出精确的 `offset/packed_size/size`，并在 JSON 中附有绝对文件 `[start,end)`。四个 FMF 文件共 {total_fmf_members} 个成员全部解压并逐项校验；其中 `server_db.dat`、`client_db.dat`、`lang_db.dat` 分别为 77、31、400 个，`lang_db_general.dat` 为 400 个；各成员数据连续铺至次级 FMF/TOC。",
        "",
        "## 记录级布局与交叉验证",
        "",
        "### 1. `lang_db` 名称表与 UID",
        "",
        "所有目标子表内层头为 12 字节：`03 01 74 61 64 2e`、u16 原始版本字、u32 声明行数；第一个候选名称记录观察到 `[u32 key][u32 UTF-8字节长度][UTF-8名称]`。表号和语言号保持为路径标识，避免猜语言代码语义。",
    ]
    for tid in (3, 9, 21, 25):
        l = schema["language_tables"][str(tid)]
        lines.append(f"- `lang_db/8_{tid}.dat`：内层声明 `{l['declared_rows_u32_at_8']:,}` 行；候选 `{l['candidate_count']:,}` 个；按经验证的 key 顺序选出 `{l['selected_row_count']:,}` 行；未解析 `{l['unresolved_declared_rows']}` 行。")
    lines += [
        "- 表 3 的严格递增候选序列覆盖 100,429/100,432 行，尚有 3 行未建立名称候选，不把这个缺口伪装成完整解析。表 9 的名称候选为 2×声明行数，按重复字段形态选择每隔一个的主记录；此规则由记录数和 UID 单调性验证。",
        "",
        "### 2. Club / Competition / Stadium / Nation",
        "",
        "- `client_db/table_3.dat` 声明 100,432 行。对语言表中的俱乐部 UID，逐个在同一客户端子表验证：名称 UTF-8 字节后 160 字节内出现相邻的两个相同 little-endian u32 UID。样例包括 Liverpool (UID 676)、Manchester City (679)、Manchester United (680)。server `table_3` 也含同名文本，但其 UID 字段偏移尚未证实。",
        "- `table_21`（球场）声明 52,406 行。`server_db` 记录步长 181、ordinal 字段相对偏移 170；`client_db` 步长 38、ordinal 偏移 27。对全部行，字段值逐条精确等于 `0..52405`。因此语言表 UID→语言行序号→两边表 ordinal 的关联可全量复核。样例 UID 676=`Anfield`、UID 680=`Old Trafford`。",
        "- `client_db/table_25`（赛事/联赛名称对应表）声明 8,084 行；步长 127、ordinal 字段相对偏移 116，全部 8,084 行逐条等于 `0..8083`。样例 UID 11=`Premier League`、UID 1,301,394=`UEFA Champions League`。server table_25 行宽未定，未编造其记录布局。",
        "- `lang_db/8_9.dat` 提供 251 个主名称；server/client table_9 均声明 502 行。样例 England UID 765 与 United Kingdom UID 219003 均在 client table_9 出现唯一的重复 u32 UID 对。因表行数为语言名表的 2 倍，表 9 的一对一记录边界尚未证实。",
        "",
        "#### 已验证可读样本",
        "",
        "| 类型 | UID | 名称 | 跨文件字节证据 |",
        "|---|---:|---|---|",
    ]
    for row in samples["clubs"]:
        pair = row["client_name_uid_pair"][0]
        lines.append(f"| 俱乐部 | {row['uid']} | {row['name']} | `client_db/table_3.dat` 名称偏移 {pair['name_payload_offset']}；UID×2 偏移 {pair['uid_pair_payload_offset']} |")
    for row in samples["competitions"]:
        lines.append(f"| 赛事 | {row['uid']} | {row['name']} | 客户端 ordinal {row['client_ordinal_value']} @ payload+{row['client_ordinal_field_offset']} |")
    for row in samples["stadiums"]:
        lines.append(f"| 球场 | {row['uid']} | {row['name']} | server ordinal @+{row['server_ordinal_field_offset']}；client ordinal @+{row['client_ordinal_field_offset']} |")
    for row in samples["nations"]:
        lines.append(f"| 国家/地区 | {row['uid']} | {row['name']} | client `table_9` 重复 UID 对 @payload+{row['client_repeated_uid_pair_offset']} |")
    p = samples["people"][0]
    lines += [
        "",
        "### 3. People 与 basic_people",
        "",
        f"`people_db.dat` 的解压前缀从 2 个零字节开始。首条特殊记录（payload 偏移 {p['people_db_name_record_offset']}）满足：person-key `{p['people_db_person_uid']}`、name-key `{p['name_key']}`、marker u32=5、零分隔字节、长度前缀 UTF-8 名称 `{p['name']}`、8 个零字节及重复 name-key trailer。`basic_people_db.dat` 解压 payload 偏移 0 的首 u32 同为 `{p['basic_people_db_uid']}`，形成实际跨文件 UID join。后续前缀记录按 `33+name_len` 走读且重复 key trailer 匹配。",
        "- `basic_people_db` 属性块只以原始 hex 保存。当前没有对出生日期、国籍、性别或属性字节赋予字段含义，因此不报告男女分布或 DOB 统计，避免将猜测写成事实。",
        "",
        "### 4. 历史履历区",
        "",
        f"`pl_hist_id.dat` 解压后有 {schema['record_hypotheses']['history_tables']['pl_hist_id.dat']['u32_offset_count']:,} 个 u32 偏移（{schema['record_hypotheses']['history_tables']['pl_hist_id.dat']['u32_pairs']:,} 对），全局非递减且全体值对 44 取模为 0；`pl_hist_dt.dat` seek table 有 {schema['record_hypotheses']['history_tables']['pl_hist_dt.dat']['data_frame_count']:,} 帧。偏移 0 处 44 字节记录原样输出于 samples JSON。",
        f"`non_pl_hist_id.dat` 有 {schema['record_hypotheses']['history_tables']['non_pl_hist_id.dat']['u32_offset_count']:,} 个 u32 偏移，全体值对 24 取模为 0；`non_pl_hist_dt.dat` 首帧包含按 24 字节对齐的履历单元。履历字段语义和 offset→person 的最终主键映射仍标为未解；JSON 保存首部偏移对与记录 hex。",
        "",
        "## 限制与置信度",
        "",
        "1. 高置信：所有外层 `.dat` 容器、FMF 目录成员边界/解压尺寸、TADC seek-table 帧边界；球场与赛事客户端步长/ordinal 不变量；俱乐部样例 UID×2 字节 join；人员首条 UID 与 basic_people 首 u32 join。",
        "2. 中高置信：语言记录的 key+长度+UTF-8 名称行起点；表 3 有 3 个未命名记录，表 9 有 2:1 行数差异。",
        "3. 未解：table_3/table_9/table_25 server 完整变长行边界；basic_people 属性字段 DOB/国籍/性别；历史明细字段语义及历史索引到 person UID 的全量映射。报告不对这些作语义断言。",
        "4. 所有 byte offsets 在文件内按绝对偏移标注，或明确标为 FMF 成员解压 payload 相对偏移；不会把解压后的偏移冒充磁盘偏移。",
        "",
        "## 机器可复核",
        "",
        "- 结构规格：`db2700_schema_spec.json`（包括每个 FMF 子成员的精确偏移与尺寸）。",
        "- 样本与跨文件连接：`db2700_decoded_samples.json`。",
        "- 自检：`py -V:3.12 -B scripts/t17_verify.py --selftest`。",
        "",
    ]
    return "\n".join(lines)


def build_done(schema: dict[str, Any], samples: dict[str, Any]) -> str:
    return (
        "# T17 DONE\n\n"
        f"- 已解析 `{len(schema['files'])}` 个 2700_fm `.dat` 文件及各 FMF/TADC 子结构。\n"
        f"- 输出语言/实体样本：{len(samples['clubs'])} 俱乐部、{len(samples['competitions'])} 赛事、"
        f"{len(samples['stadiums'])} 球场、{len(samples['nations'])} 国家/地区、{len(samples['people'])} 人员及两类履历原始记录。\n"
        "- 交付物：`lib/db2700_reader.py`、`scripts/t17_verify.py`、`out/db2700_schema_spec.json`、"
        "`out/db2700_decoded_samples.json`、`out/REPORT.md`。\n"
        "- DOB/国籍/性别属性语义及少量变长表边界仍明确标记为未解，不作猜测。\n"
    )


def write_products(schema: dict[str, Any], samples: dict[str, Any]) -> Path:
    out = REPO_ROOT / "tracks" / "t17_db2700_records" / "out"
    out.mkdir(parents=True, exist_ok=True)
    (out / "db2700_schema_spec.json").write_text(
        json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "db2700_decoded_samples.json").write_text(
        json.dumps(samples, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "REPORT.md").write_text(build_report(schema, samples), encoding="utf-8")
    (out / "DONE.md").write_text(build_done(schema, samples), encoding="utf-8")
    return out


__all__ = ["DB2700Reader", "DB2700Error", "DB_DIR", "REPO_ROOT", "build_report", "write_products"]
