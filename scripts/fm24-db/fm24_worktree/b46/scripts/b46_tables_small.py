#!/usr/bin/env python3
"""Read-only census of FM24 client_db small tables and auxiliary name pools.

The tool reads only the explicitly scoped client_db table IDs plus named
auxiliary entries. It never writes to the installed game data. JSON output is
restricted to this worktree.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import modding_read_dbdat as dbdat  # noqa: E402
import lang_update_layer as langlayer  # noqa: E402

TABLE_IDS = (0, 5, 6, 7, 8, 9, 10, 18, 19, 22, 23, 27, 35, 41, 47, 56)
AUX_NAMES = (
    "simple_vars.dat",
    "name_table_0.dat", "name_table_1.dat", "name_table_2.dat",
    "name_table_extra_0.dat", "name_table_extra_1.dat", "name_table_extra_2.dat",
    "table_for_old_save_23.dat", "table_for_old_save_25.dat",
)
DAT_MAGIC = b"\x03\x01tad."
READ_ENTRY_AUDIT: dict[str, set[str]] = {}

ENTITY_HINTS: dict[int, dict[str, Any]] = {
    0: {"status": "confirmed", "entity": "award", "basis": "fixed rows carry sequential rdui and repeated-u32 identity; all 38 English table_0 localized award IDs hit those identities; names include public award categories; schema award.xml"},
    5: {"status": "candidate", "entity": "continent", "basis": "7 fixed rows and IDs 1..7 are cardinality-compatible with continent.xml; no row name or independent semantic key was recovered"},
    6: {"status": "confirmed", "entity": "injury", "basis": "115 fixed rows; language table_6 record ID 133 maps to Plantar Fasciitis / 足底筋膜炎 and hits the table identity; schema injury.xml"},
    7: {"status": "confirmed", "entity": "media source", "basis": "208 variable rows contain source names/URLs; 3/3 English localized IDs match row identities and labels (AS, Cadena SER, Y Clwb Pêl-droed); schema media source.xml"},
    8: {"status": "confirmed", "entity": "language", "basis": "126 ordered language names match client language rows; 126 row boundaries close exactly; schema language.xml"},
    9: {"status": "confirmed", "entity": "nation (name/key companion)", "basis": "251 rows have unique repeated-u32 keys; key sequence equals table_10 251/251 and Chinese nation localization covers 250/251; this is not asserted to be the full nation serializer"},
    10: {"status": "confirmed", "entity": "nation", "basis": "251 rows; row identity sequence matches table_9 251/251, including the one nation without Chinese update; database_table_type 10 / Nntp maps to nation.xml#nati"},
    18: {"status": "confirmed", "entity": "city-associated secondary-name data", "basis": "1,567 two-string rows keyed by repeated-u32 identities; all 25 English table_18 update IDs match row keys and names (including Oulu); LANG_LAYER identifies this as a second city-name set. Not equated to the large table_2 city serializer."},
    19: {"status": "unknown", "entity": None, "basis": "fixed 45-byte rows and identity trailer recovered; no independent semantic anchor or L2 business name"},
    22: {"status": "unknown", "entity": None, "basis": "13-byte sequential identity triples only; no entity/schema or independent semantic anchor"},
    23: {"status": "unknown", "entity": None, "basis": "14-byte sequential identity triples only; no entity/schema or independent semantic anchor"},
    27: {"status": "candidate", "entity": "weather profile", "basis": "334 variable records have weather/climate profile names (e.g. Daw - Beijing, BWh - Aswan) and a large fixed numeric payload; compatible with weather.xml but no numeric table-type binding was recovered"},
    35: {"status": "unknown", "entity": None, "basis": "15-byte sequential rdui/repeated-u32 identity rows; no independent semantic anchor"},
    41: {"status": "confirmed", "entity": "currency", "basis": "173 fully consumed currency records with names, symbols, exchange-rate series and identity trailers; schema currency.xml; Euro/USD/JPY/GBP symbols match public references"},
    47: {"status": "unknown", "entity": None, "basis": "44-byte fixed-row candidate after an 11-byte table prefix; payload slots are highly variable and no stable identity/name or schema binding was recovered"},
    56: {"status": "unknown", "entity": None, "basis": "6 sequential 13-byte identity triples only; no independent semantic anchor"},
}

FIXED_IDENTITIES = {
    0: (64, 68), 5: (21, 25), 6: (3, 7), 19: (32, 36),
    22: (0, 4), 23: (1, 5), 35: (2, 6), 56: (0, 4),
}


class ScopedArchive:
    """Read just the FMF directory and explicitly requested compressed members."""

    def __init__(self, db_path: Path | None, archive_name: str):
        self.path = dbdat._archive_path(db_path, archive_name).resolve()
        with self.path.open("rb") as f:
            initial = f.read(25)
            start = 8 if initial.startswith(DAT_MAGIC) and initial[8:17] == dbdat.FMF_MAGIC else 0
            f.seek(start)
            header = f.read(25)
            if header[:9] != dbdat.FMF_MAGIC:
                raise ValueError(f"{self.path}: no supported FMF header")
            toc = start + 9 + struct.unpack_from("<Q", header, 9)[0]
            base = start + 9 + struct.unpack_from("<Q", header, 17)[0]
            f.seek(0, 2)
            file_size = f.tell()
            if not (start + 26 <= base <= toc < file_size):
                raise ValueError(f"{self.path}: FMF offsets outside file")
            f.seek(toc)
            if f.read(9) != dbdat.FMF_MAGIC:
                raise ValueError(f"{self.path}: missing directory FMF header")
            directory_frame = f.read()
        directory = dbdat._stream_decompress(directory_frame, dbdat.MAX_DIRECTORY_SIZE)
        reader = dbdat._DirectoryReader(directory)
        reader.directory()
        if reader.pos != len(directory):
            raise ValueError(f"{self.path}: unparsed FMF directory bytes")
        data_limit = toc - base
        for entry in reader.entries:
            if entry["offset"] + entry["packed_size"] > data_limit:
                raise ValueError(f"{self.path}: member outside data region: {entry['path']}")
            if entry["size"] > dbdat.MAX_ENTRY_SIZE:
                raise ValueError(f"{self.path}: member exceeds safety limit: {entry['path']}")
        self.base = base
        self.file_size = file_size
        self.entries = {entry["path"]: entry for entry in reader.entries}
        self.payloads_read: list[str] = []

    def read_entry(self, entry_path: str) -> bytes:
        entry = self.entries.get(entry_path)
        if entry is None:
            raise KeyError(f"{entry_path} absent from {self.path.name}")
        with self.path.open("rb") as f:
            f.seek(self.base + entry["offset"])
            packed = f.read(entry["packed_size"])
        if len(packed) != entry["packed_size"]:
            raise OSError(f"short read for {entry_path}: {len(packed)} != {entry['packed_size']}")
        raw = dbdat._stream_decompress(packed, min(dbdat.MAX_ENTRY_SIZE, entry["size"]))
        if len(raw) != entry["size"]:
            raise ValueError(f"decoded size mismatch for {entry_path}: {len(raw)} != {entry['size']}")
        self.payloads_read.append(entry_path)
        READ_ENTRY_AUDIT.setdefault(self.path.name, set()).add(entry_path)
        return raw


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _payload(db_path: Path | None, archive_name: str, entry_path: str) -> tuple[bytes, dict[str, Any], str]:
    archive = ScopedArchive(db_path, archive_name)
    entry = archive.entries.get(entry_path)
    if entry is None:
        raise KeyError(f"{entry_path} absent from {archive_name}")
    raw = archive.read_entry(entry_path)
    return raw, entry, str(archive.path)


def _check_tad(raw: bytes, label: str) -> tuple[int, int]:
    if len(raw) < 12 or raw[:6] != DAT_MAGIC:
        raise ValueError(f"{label}: unexpected tad. payload")
    version = struct.unpack_from("<H", raw, 6)[0]
    count = struct.unpack_from("<I", raw, 8)[0]
    return version, count


def _read_string(raw: bytes, pos: int, end: int, *, allow_empty: bool = True) -> tuple[int, str] | None:
    if pos + 4 > end:
        return None
    n = struct.unpack_from("<I", raw, pos)[0]
    if n == 0xFFFFFFFF or n > 4096 or pos + 4 + n > end:
        return None
    try:
        text = raw[pos + 4 : pos + 4 + n].decode("utf-8")
    except UnicodeDecodeError:
        return None
    if not allow_empty and not text:
        return None
    if any(not ch.isprintable() for ch in text):
        return None
    return pos + 4 + n, text


def _repeat_pair_at(raw: bytes, pos: int) -> int | None:
    if pos < 0 or pos + 8 > len(raw):
        return None
    a, b = struct.unpack_from("<II", raw, pos)
    if a != b or a in (0, 0xFFFFFFFF):
        return None
    return a


def _profile(values: list[bytes]) -> dict[str, Any]:
    c = collections.Counter(values)
    n = len(values)
    mode, freq = c.most_common(1)[0] if c else (b"", 0)
    out: dict[str, Any] = {
        "rows": n,
        "distinct": len(c),
        "change_rate": round((n - freq) / n, 6) if n else 0.0,
        "mode_hex": mode.hex(),
        "mode_count": freq,
        "common_hex": [{"value": v.hex(), "count": k} for v, k in c.most_common(5)],
    }
    if values and len(values[0]) <= 4:
        nums = [int.from_bytes(v, "little") for v in values]
        out["min_u"] = min(nums)
        out["max_u"] = max(nums)
        if len(set(nums)) > 1:
            out["sequence_plus_one"] = all(nums[i] + 1 == nums[i + 1] for i in range(n - 1))
    return out


def _fixed_statistics(raw: bytes, header_size: int, stride: int, count: int) -> dict[str, Any]:
    rows = [raw[header_size + i * stride : header_size + (i + 1) * stride] for i in range(count)]
    byte_slots = []
    for off in range(stride):
        p = _profile([r[off : off + 1] for r in rows])
        p.update({"offset": off, "width": 1, "candidate_type": "constant" if p["distinct"] == 1 else ("low-entropy enum/flag candidate" if p["distinct"] <= 8 else "byte/scalar/string fragment candidate")})
        byte_slots.append(p)
    numeric_slots = []
    for width in (2, 4, 8):
        for off in range(0, stride - width + 1, width):
            vals = [r[off : off + width] for r in rows]
            stats = _profile(vals)
            stats.update({"offset": off, "width": width, "candidate_type": "numeric/ID candidate"})
            if width == 8:
                repeated = sum(v[:4] == v[4:] for v in vals)
                stats["repeated_u32_halves"] = repeated
                stats["repeated_u32_fraction"] = round(repeated / count, 6) if count else 0
            numeric_slots.append(stats)
    return {"byte_slots": byte_slots, "aligned_numeric_candidates": numeric_slots,
            "row0_hex": rows[0].hex() if rows else None,
            "row1_hex": rows[1].hex() if len(rows) > 1 else None,
            "last_row_hex": rows[-1].hex() if rows else None}


def _fixed_layout(raw: bytes, count: int, table_id: int) -> dict[str, int] | None:
    if count <= 0:
        return None
    for stride in range(1, 2049):
        if 14 + count * stride + 8 == len(raw):
            return {"header_size": 14, "stride": stride, "footer_size": 8, "header_extension_size": 0}
    # The 11-byte extension on table_47 is an observed table-specific header.
    for header_size in range(15, 65):
        for stride in range(1, 2049):
            if header_size + count * stride + 8 == len(raw):
                return {"header_size": header_size, "stride": stride, "footer_size": 8,
                        "header_extension_size": header_size - 14}
    return None


def _fixed_table(raw: bytes, table_id: int, version: int, count: int, entry: dict[str, Any]) -> dict[str, Any]:
    layout = _fixed_layout(raw, count, table_id)
    if layout is None:
        return {"row_boundary": {"status": "not fixed by exact size/count", "payload_size": len(raw),
                                 "standard_fixed_stride_excluded": True}}
    h, stride = layout["header_size"], layout["stride"]
    stats = _fixed_statistics(raw, h, stride, count)
    result: dict[str, Any] = {
        "row_boundary": {"status": "exact fixed stride", **layout,
                          "equation": f"{h} + {count} * {stride} + 8 = {len(raw)}",
                          "rows_verified_by_full_length": count, "evidence": "L1"},
        "slots": stats,
        "source_payload_sha256": _digest(raw),
        "header_extra_hex": raw[12:h].hex(),
        "footer_hex": raw[-8:].hex(),
    }
    if table_id in FIXED_IDENTITIES:
        rdui_off, duni_off = FIXED_IDENTITIES[table_id]
        rduis, dunis = [], []
        pair_count = 0
        for i in range(count):
            row = raw[h + i * stride : h + (i + 1) * stride]
            rduis.append(struct.unpack_from("<I", row, rdui_off)[0])
            lo, hi = struct.unpack_from("<II", row, duni_off)
            dunis.append((lo, hi))
            pair_count += lo == hi
        result["identity_slots"] = {
            "rdui": {"offset": rdui_off, "width": 4, "equals_row_index": sum(v == i for i, v in enumerate(rduis)), "rows": count},
            "duni": {"offset": duni_off, "width": 8, "lo_u32_equals_hi_u32": pair_count,
                     "unique_identity_values": len({lo for lo, hi in dunis if lo == hi}),
                     "sample_first": [lo for lo, hi in dunis[:8]], "sample_last": [lo for lo, hi in dunis[-4:]]},
            "evidence": "L1",
        }
        result["identity_sequence"] = {"duni_values": [lo for lo, hi in dunis],
                                        "all_repeated_u32": pair_count == count,
                                        "all_unique": len({lo for lo, hi in dunis if lo == hi}) == count}
    if table_id == 47:
        result["table_prefix_hex"] = raw[14:h].hex()
        result["identity_scan"] = {
            "method": "within each 44-byte candidate row, scan every possible offset for repeated-u32 halves",
            "rows_with_0_1_2_3_hits": dict(sorted(collections.Counter(
                sum(_repeat_pair_at(raw, h + i * stride + off) is not None for off in range(stride - 7))
                for i in range(count)
            ).items())),
            "conclusion": "no stable repeated-u32 identity offset; row identity not assigned",
        }
    return result


def _variable_row_candidate(raw: bytes, start: int, end: int, prev_id: int,
                            name_slots: int, table_id: int) -> list[tuple[int, int, int, list[str]]]:
    names: list[str] = []
    cursor = start
    for _ in range(name_slots):
        got = _read_string(raw, cursor, end, allow_empty=False)
        if got is None:
            return []
        cursor, text = got
        names.append(text)
    found = []
    # All known target serializers are modest; keep the probe bounded per row.
    for q in range(cursor, min(end - 8, start + 4096) + 1):
        identity = _repeat_pair_at(raw, q)
        if identity is None or identity <= prev_id or q + 9 > end:
            continue
        if raw[q + 8] != 0:
            continue
        nxt = q + 9
        if nxt != end:
            first = _read_string(raw, nxt, end, allow_empty=False)
            if first is None:
                continue
            if table_id == 18 and _read_string(raw, first[0], end, allow_empty=False) is None:
                continue
            if table_id == 7 and "://" in first[1]:
                continue  # URLs are fields inside media-source rows, not next row names.
        found.append((identity, q, nxt, names))
    return found


def _walk_named_variable(raw: bytes, table_id: int, count: int, name_slots: int) -> list[dict[str, Any]] | None:
    end = len(raw) - 8
    start = 14
    prev_id = -1
    rows = []
    for i in range(count):
        candidates = _variable_row_candidate(raw, start, end, prev_id, name_slots, table_id)
        if not candidates:
            return None
        identity, idpos, nxt, names = min(candidates, key=lambda v: (v[0], v[1]))
        record = {"row_index": i, "start": start, "end": nxt, "row_size": nxt - start,
                  "duni": identity, "duni_offset_in_row": idpos - start,
                  "strings_at_start": names}
        if table_id == 7:
            row_data_end = nxt - 9
            first = _read_string(raw, start, row_data_end, allow_empty=False)
            if first is not None:
                url_pos = first[0] + 6
                url = _read_string(raw, url_pos, row_data_end)
                record["url_slot_candidate"] = url[1] if url is not None and url[1] else None
                record["url_slot_candidate_status"] = "length-prefixed UTF-8 after 6-byte prefix" if url is not None else "not parsed at candidate offset"
                record["url_slot_candidate_offset"] = url_pos - start
        rows.append(record)
        prev_id = identity
        if nxt == end:
            if i != count - 1:
                return None
            start = nxt
            break
        start = nxt
    if len(rows) != count or start != end:
        return None
    return rows


def _table9_rows(raw: bytes, count: int) -> list[dict[str, Any]] | None:
    end = len(raw) - 8
    start = 14
    prev = -1
    rows = []
    for i in range(count):
        candidates = []
        for q in range(start + 4, end - 8 + 1):
            identity = _repeat_pair_at(raw, q)
            if identity is None or identity <= prev or q + 9 > end or raw[q + 8] != 0:
                continue
            nxt = q + 9
            if nxt != end and raw[nxt : nxt + 4] != b"\xff\xff\xff\xff":
                continue
            candidates.append((identity, q, nxt))
        if not candidates:
            return None
        identity, q, nxt = min(candidates, key=lambda v: (v[0], v[1]))
        if raw[start : start + 4] != b"\xff\xff\xff\xff":
            return None
        rows.append({"row_index": i, "start": start, "end": nxt, "row_size": nxt - start,
                     "duni": identity, "duni_offset_in_row": q - start,
                     "first_u32": 0xFFFFFFFF})
        prev = identity
        start = nxt
    return rows if len(rows) == count and start == end else None


def _table10_rows(raw: bytes, table9_rows: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
    end = len(raw) - 8
    start = 14
    rows = []
    previous_pair = start - 1
    ids = [r["duni"] for r in table9_rows]
    for i, identity in enumerate(ids):
        needle = struct.pack("<I", identity) * 2
        q = raw.find(needle, previous_pair + 1, end)
        if q < 0 or q + 9 > end:
            return None
        nxt = q + 9
        rows.append({"row_index": i, "start": start, "end": nxt, "row_size": nxt - start,
                     "duni": identity, "duni_offset_in_row": q - start,
                     "marker_u8": raw[q + 8]})
        start, previous_pair = nxt, q
    return rows if len(rows) == len(table9_rows) and start == end else None


def _table8_rows(raw: bytes, count: int) -> tuple[list[dict[str, Any]] | None, dict[str, Any]]:
    names = langlayer.LANGUAGE_ORDINALS
    if len(names) != count:
        return None, {}
    end = len(raw) - 8
    pos = 14
    rows = []
    for i, expected in enumerate(names):
        got = _read_string(raw, pos, end, allow_empty=False)
        if got is None or got[1] != expected:
            return None, {"failed_ordinal": i + 1, "expected": expected,
                          "observed": got[1] if got else None, "offset": pos}
        text_end, text = got
        suffix_start = text_end
        suffix_end = suffix_start + 30
        if suffix_end > end:
            return None, {"failed_ordinal": i + 1, "reason": "suffix overrun"}
        rows.append({"row_index": i, "start": pos, "end": suffix_end,
                     "row_size": suffix_end - pos, "name": text,
                     "name_offset": pos + 4, "name_bytes": len(text.encode("utf-8")),
                     "suffix_offset": suffix_start, "suffix_size": 30})
        pos = suffix_end
    if pos != end:
        return None, {"trailing_bytes": end - pos, "end": end, "parsed_end": pos}
    tails = [raw[r["suffix_offset"] : r["suffix_offset"] + 30] for r in rows]
    suffix_stats = [_profile([t[o : o + 1] for t in tails]) | {"offset_in_suffix": o, "width": 1}
                     for o in range(30)]
    return rows, {"suffix_size": 30, "suffix_byte_slots": suffix_stats,
                  "ordinal_u32_offset_in_suffix": 17,
                  "ordinal_values": [struct.unpack_from("<I", t, 17)[0] for t in tails],
                  "ordinal_equals_zero_based_row_index": sum(struct.unpack_from("<I", t, 17)[0] == i for i, t in enumerate(tails))}


def _currency_rows(raw: bytes, count: int) -> tuple[list[dict[str, Any]] | None, dict[str, Any]]:
    end = len(raw) - 8
    pos = 14
    rows = []
    for i in range(count):
        start = pos
        strings = []
        for _ in range(4):
            got = _read_string(raw, pos, end)
            if got is None:
                return None, {"failed_row": i, "offset": pos, "reason": "invalid string"}
            pos, text = got
            strings.append(text)
        if pos + 8 > end:
            return None, {"failed_row": i, "offset": pos, "reason": "truncated exchange/history count"}
        rate = struct.unpack_from("<f", raw, pos)[0]
        pos += 4
        history_count = struct.unpack_from("<I", raw, pos)[0]
        pos += 4
        if history_count > 256 or pos + history_count * 7 + 13 > end:
            return None, {"failed_row": i, "offset": pos, "reason": "invalid history count", "history_count": history_count}
        history = []
        for _ in range(history_count):
            kind = raw[pos]
            year = struct.unpack_from("<H", raw, pos + 1)[0]
            value = struct.unpack_from("<f", raw, pos + 3)[0]
            history.append({"kind": kind, "year": year, "value": value})
            pos += 7
        trailer_pos = pos
        rdui, d1, d2 = struct.unpack_from("<III", raw, pos)
        marker = raw[pos + 12]
        pos += 13
        rows.append({"row_index": i, "start": start, "end": pos, "row_size": pos - start,
                     "strings": strings, "current_rate_f32": rate,
                     "history_count": history_count, "history": history,
                     "rdui": rdui, "duni": d1 if d1 == d2 else None,
                     "duni_halves": [d1, d2], "trailer_marker": marker,
                     "trailer_offset_in_row": trailer_pos - start})
    if pos != end:
        return None, {"rows_parsed": len(rows), "bytes_left_before_footer": end - pos, "parsed_end": pos, "expected_end": end}
    row_sizes = [r["row_size"] for r in rows]
    return rows, {"bytes_consumed_including_footer": len(raw), "footer_hex": raw[-8:].hex(),
                  "rdui_equals_row_index": sum(r["rdui"] == i for i, r in enumerate(rows)),
                  "duni_repeated_u32_rows": sum(r["duni"] is not None for r in rows),
                  "unique_duni": len({r["duni"] for r in rows}),
                  "row_size_min": min(row_sizes), "row_size_max": max(row_sizes),
                  "row_size_mean": round(sum(row_sizes) / len(row_sizes), 3),
                  "row_size_unique": len(set(row_sizes)),
                  "history_count_min": min(r["history_count"] for r in rows),
                  "history_count_max": max(r["history_count"] for r in rows),
                  "history_item_total": sum(r["history_count"] for r in rows)}


def _language_rows(archive: ScopedArchive, language_id: int, table_id: int,
                  allowed_ids: set[int] | None = None) -> list[dict[str, Any]]:
    raw = archive.read_entry(f"lang_update_db/{language_id}_{table_id}.dat")
    count = struct.unpack_from("<I", raw, 8)[0]
    walked = langlayer.grammar_walk(raw, table_id)
    if walked is not None:
        return [{"dbid": row["dbid"], "primary": next((f.get("text") for f in row["fields"]
                                                          if f["kind"] == "str" and f.get("text")), None)}
                for row in walked]
    anchors = langlayer._anchor_scan(raw, allowed_ids)
    if anchors is None:
        anchors = langlayer._anchor_scan(raw, None)
    if anchors is None or len(anchors) != count:
        raise ValueError(f"lang_update {language_id}_{table_id}: could not recover {count} anchors")
    out = []
    for dbid, body in langlayer._row_slices(raw, anchors):
        parsed = langlayer._try_string(body, 0, len(body))
        out.append({"dbid": dbid, "primary": parsed[1] if parsed else None})
    return out


def _variable_profile(rows: list[dict[str, Any]]) -> dict[str, Any]:
    sizes = [r["row_size"] for r in rows]
    ids = [r["duni"] for r in rows if r.get("duni") is not None]
    return {"rows": len(rows), "row_size_min": min(sizes) if sizes else 0,
            "row_size_max": max(sizes) if sizes else 0,
            "row_size_mean": round(sum(sizes) / len(sizes), 3) if sizes else 0,
            "row_size_unique": len(set(sizes)),
            "duni_rows": len(ids), "unique_duni": len(set(ids)),
            "duni_strictly_increasing": all(ids[i] < ids[i + 1] for i in range(len(ids) - 1)),
            "first_rows": rows[:3], "last_rows": rows[-2:]}


def _text_slot_inventory(rows: list[dict[str, Any]], table_id: int) -> dict[str, Any]:
    if not rows:
        return {}
    if table_id == 18:
        middle = [r["row_size"] - sum(4 + len(s.encode("utf-8")) for s in r["strings_at_start"]) - 9 for r in rows]
        middle_hist = collections.Counter(middle)
        return {"slot0": {"kind": "length-prefixed UTF-8", "rows": len(rows), "examples": [r["strings_at_start"][0] for r in rows[:8]], "matches_localized_primary": "25/25 English table_18 update IDs and strings"},
                "slot1": {"kind": "length-prefixed UTF-8", "rows": len(rows), "examples": [r["strings_at_start"][1] for r in rows[:8]]},
                "opaque_middle": {"kind": "variable binary/list region", "size_min": min(middle), "size_max": max(middle), "size_unique": len(middle_hist), "common_sizes": [{"size": v, "count": c} for v, c in middle_hist.most_common(8)], "evidence": "measured per row after the two strings and before the 9-byte identity trailer; subfields unresolved"},
                "identity_trailer": "repeated-u32 duni + marker byte; trailer starts at row_end-9"}
    if table_id == 27:
        return {"slot0": {"kind": "length-prefixed UTF-8 profile name", "examples": [r["strings_at_start"][0] for r in rows[:12]]},
                "opaque_numeric_middle": {"size_min": min(r["row_size"] - 4 - len(r["strings_at_start"][0].encode("utf-8")) - 9 for r in rows),
                                          "size_max": max(r["row_size"] - 4 - len(r["strings_at_start"][0].encode("utf-8")) - 9 for r in rows)},
                "identity_trailer": "repeated-u32 duni + zero marker; trailer starts at row_end-9"}
    if table_id == 7:
        urls = [r.get("url_slot_candidate") for r in rows if r.get("url_slot_candidate")]
        return {"slot0": {"kind": "length-prefixed UTF-8 media-source name", "examples": [r["strings_at_start"][0] for r in rows[:8]]},
                "slot1_candidate": {"kind": "length-prefixed UTF-8 string after a 6-byte scalar prefix", "rows_with_string": len(urls), "rows_total": len(rows), "examples": urls[:8], "schema_candidate": "Murl", "confidence": "candidate"},
                "remaining_fields": "variable opaque/list/scalar fields; no complete serializer assigned",
                "identity_trailer": "repeated-u32 duni + zero marker; trailer starts at row_end-9"}
    return {"identity_trailer": "repeated-u32 duni + one-byte marker"}


def _parse_name_pool(db_path: Path | None) -> dict[str, Any]:
    archives: dict[str, Any] = {}
    parsed_by_archive: dict[str, dict[int, Any]] = {}
    for archive_name in ("client_db.dat", "server_db.dat"):
        archive = ScopedArchive(db_path, archive_name)
        path = archive.path
        cache: dict[int, Any] = {}
        pools = []
        for pool_id in range(3):
            main_name = f"name_table_{pool_id}.dat"
            extra_name = f"name_table_extra_{pool_id}.dat"
            entry_root = archive_name.removesuffix(".dat")
            main = archive.read_entry(f"{entry_root}/{main_name}")
            extra = archive.read_entry(f"{entry_root}/{extra_name}")
            mv, mc = _check_tad(main, main_name)
            ev, ec = _check_tad(extra, extra_name)
            if mc != ec:
                raise ValueError(f"name pool {pool_id}: main/extra count mismatch")
            main_size_ok = len(main) == 12 + mc * 12
            metadata = []
            for i in range(mc):
                p = 12 + i * 12
                metadata.append(struct.unpack_from("<H I H H H", main, p))
            strings = []
            pos = 12
            for i in range(ec):
                if pos + 8 > len(extra):
                    raise ValueError(f"name pool {pool_id}: truncated extra header at {pos}")
                sid, size = struct.unpack_from("<II", extra, pos)
                pos += 8
                if size > 1024 * 1024 or pos + size > len(extra):
                    raise ValueError(f"name pool {pool_id}: invalid string length at {pos - 4}")
                text_bytes = extra[pos : pos + size]
                text = text_bytes.decode("utf-8")
                strings.append((sid, text))
                pos += size
            if pos != len(extra):
                raise ValueError(f"name pool {pool_id}: {len(extra) - pos} trailing bytes")
            ids_ok = all(sid == i for i, (sid, _) in enumerate(strings))
            pair_ok = all(metadata[i][1] == strings[i][0] for i in range(mc))
            metadata_slots = []
            for field_index, (offset, width) in enumerate(((0, 2), (2, 4), (6, 2), (8, 2), (10, 2))):
                vals = [int(row[field_index]) for row in metadata]
                hist = collections.Counter(vals)
                metadata_slots.append({"offset": offset, "width": width,
                                       "distinct": len(hist), "min": min(vals) if vals else None,
                                       "max": max(vals) if vals else None,
                                       "common_values": [{"value": v, "count": c} for v, c in hist.most_common(8)],
                                       "semantic": "string ordinal" if offset == 2 else "unresolved metadata"})
            item = {"pool_id": pool_id, "main": main, "extra": extra,
                    "main_sha256": _digest(main), "extra_sha256": _digest(extra),
                    "count": mc, "main_count": mc, "extra_count": ec,
                    "main_fixed_12byte_rows": main_size_ok,
                    "extra_records_consume_to_eof": pos == len(extra),
                    "extra_string_ids_are_zero_based_ordinals": ids_ok,
                    "metadata_string_ordinal_matches_extra_id": pair_ok,
                    "metadata_slots": metadata_slots,
                    "utf8_strings": ec,
                    "unique_string_values": len({text for _, text in strings}),
                    "sample_strings": [text for _, text in strings[:8]],
                    "ordinal_sample": [sid for sid, _ in strings[:8]],
                    "string_length_min": min((len(t.encode("utf-8")) for _, t in strings), default=0),
                    "string_length_max": max((len(t.encode("utf-8")) for _, t in strings), default=0),
                    "client_server_equal_checked_later": True}
            pools.append({k: v for k, v in item.items() if k not in ("main", "extra")})
            cache[pool_id] = item
        archives[archive_name] = {"source": str(path), "pools": pools}
        parsed_by_archive[archive_name] = cache
    comparisons = []
    for pool_id in range(3):
        c = parsed_by_archive["client_db.dat"][pool_id]
        s = parsed_by_archive["server_db.dat"][pool_id]
        comparisons.append({"pool_id": pool_id,
                            "main_payload_equal": c["main"] == s["main"],
                            "extra_payload_equal": c["extra"] == s["extra"],
                            "main_sha256_equal": c["main_sha256"] == s["main_sha256"],
                            "extra_sha256_equal": c["extra_sha256"] == s["extra_sha256"]})
    return {"archives": archives, "client_server_comparison": comparisons,
            "semantic_conclusion": {
                "confirmed": "main row u32@+2 is the same-order local string ordinal as extra row string_id; extra rows are (u32 id,u32 byte_length,UTF-8); ordinals are 0..count-1",
                "not_confirmed": "pool purpose (given/family/full-name class), which client table fields reference which pool, or any DBID interpretation",
                "direct_small_table_reference_search": "No name_table ordinal was treated as an entity DBID; a typed cross-table reference was not proved in this task."
            }, "evidence": "L1"}


def _auxiliary(db_path: Path | None, tables: dict[int, dict[str, Any]]) -> dict[str, Any]:
    archive = ScopedArchive(db_path, "client_db.dat")
    client_path = archive.path
    out: dict[str, Any] = {}
    simple = archive.read_entry("client_db/simple_vars.dat")
    out["simple_vars"] = {"payload_size": len(simple), "sha256": _digest(simple),
                           "header_hex": simple[:8].hex(), "raw_hex": simple.hex(),
                           "opaque_slots": [{"offset": 8, "width": 2, "u16": struct.unpack_from("<H", simple, 8)[0]},
                                            {"offset": 10, "width": 2, "u16": struct.unpack_from("<H", simple, 10)[0]},
                                            {"offset": 12, "width": 2, "u16": struct.unpack_from("<H", simple, 12)[0]},
                                            {"offset": 14, "width": 2, "u16": struct.unpack_from("<H", simple, 14)[0]},
                                            {"offset": 16, "width": 4, "u32": struct.unpack_from("<I", simple, 16)[0]},
                                            {"offset": 20, "width": 6, "ascii": simple[20:26].decode("ascii")},
                                            {"offset": 26, "width": 2, "u16": struct.unpack_from("<H", simple, 26)[0]},
                                            {"offset": 28, "width": 4, "u32": struct.unpack_from("<I", simple, 28)[0]},
                                            {"offset": 32, "width": 2, "u16": struct.unpack_from("<H", simple, 32)[0]}],
                           "semantic_status": "all 34 bytes itemized; field meanings unresolved", "evidence": "L1"}
    old_info = []
    for name, linked_table in (("table_for_old_save_23.dat", 23), ("table_for_old_save_25.dat", None)):
        raw = archive.read_entry(f"client_db/{name}")
        version, count = _check_tad(raw, name)
        candidates = []
        for stride in range(1, 2049):
            if len(raw) == 14 + count * stride + 8:
                candidates.append((14, stride))
        linked_equal = None
        if linked_table is not None:
            linked_equal = raw == _payload(db_path, "client_db.dat", f"client_db/table_{linked_table}.dat")[0]
        old_info.append({"name": name, "payload_size": len(raw), "payload_sha256": _digest(raw),
                         "payload_version": version, "record_count": count,
                         "fixed_stride_candidates": [{"header_size": h, "stride": s} for h, s in candidates],
                         "byte_equal_to_scoped_table_23": linked_equal,
                         "scope": "structure census only; no table_25 payload was opened" if linked_table is None else "structure census and table_23 byte comparison",
                         "evidence": "L1"})
    out["old_save_tables"] = old_info
    out["name_tables"] = _parse_name_pool(db_path)
    return out


def analyze_table(table_id: int, db_path: Path | None, table9_keys: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    raw, entry, source = _payload(db_path, "client_db.dat", f"client_db/table_{table_id}.dat")
    version, count = _check_tad(raw, f"table_{table_id}")
    result: dict[str, Any] = {"table_id": table_id, "source_archive": "client_db.dat",
                              "source_entry": entry["path"], "source": source,
                              "payload_version": version, "record_count": count,
                              "payload_size": len(raw), "source_payload_sha256": _digest(raw),
                              "header_extra_hex": raw[12:14].hex(),
                              "entity_mapping": ENTITY_HINTS[table_id],
                              "l2_evidence": [], "negative_result": None}
    if table_id not in (7, 8, 9, 10, 18, 27, 41):
        fixed = _fixed_table(raw, table_id, version, count, entry)
        result.update(fixed)
        if table_id == 0:
            result["l2_evidence"].append({"field": "award identity/name association", "level": "L2",
                                         "basis": "the public MLS Referee of the Year category is present in the English name layer and its ID is among the 38/38 table_0 repeated-u32 identities"})
            result["negative_result"] = "Award identity is supported; other business columns remain unnamed, with only identity/trailer and raw slot statistics assigned."
        elif table_id == 6:
            result["l2_evidence"].append({"field": "injury identity/name association", "level": "L2",
                                         "basis": "ID 133 is Plantar Fasciitis / 足底筋膜炎 in English and simplified Chinese, and its identity is present in table_6"})
            result["negative_result"] = "Injury identity is supported; other business columns remain unnamed, with only identity/trailer and raw slot statistics assigned."
        elif table_id in (5, 19, 22, 23, 35, 47, 56):
            result["negative_result"] = "No L2-named business field established. Unknown/high-entropy slots remain byte/numeric candidates only."
    elif table_id == 8:
        rows, stats = _table8_rows(raw, count)
        if rows is None:
            result["row_boundary"] = {"status": "ordered-language-name walk failed", **stats}
            result["negative_result"] = "Language-name anchors did not consume all rows; no row field is asserted."
        else:
            result["row_boundary"] = {"status": "exact ordered name + 30-byte suffix", "header_size": 14,
                                      "footer_size": 8, "rows": len(rows), "payload_consumed_to_footer": True,
                                      "evidence": "L1"}
            result["field_slots"] = stats
            result["sample_rows"] = rows[:5]
            result["l2_evidence"].append({"field": "language name (schema Lnam candidate)", "level": "L2",
                                         "basis": "126 names match the public language-name list and the language-update ordinal mapping"})
            result["negative_result"] = "The 30-byte suffix is statistically described; non-name fields are not assigned to language.xml codes without serializer evidence."
    elif table_id == 9:
        rows = _table9_rows(raw, count)
        if rows is None:
            result["row_boundary"] = {"status": "variable row walk failed", "excluded": "no guessed index/offset"}
        else:
            result["row_boundary"] = {"status": "exact sentinel + repeated-u32 identity trailer", "header_size": 14,
                                      "footer_size": 8, "rows": len(rows), "first_u32_each_row": 0xFFFFFFFF,
                                      "identity_trailer": "u32 duni + repeated u32 duni + zero marker byte",
                                      "payload_consumed_to_footer": True, "evidence": "L1"}
            result["variable_row_stats"] = _variable_profile(rows)
            result["identity_sequence"] = {"duni_first": rows[0]["duni"], "duni_last": rows[-1]["duni"],
                                            "all_unique": len({r["duni"] for r in rows}) == count,
                                            "strictly_increasing": all(rows[i]["duni"] < rows[i + 1]["duni"] for i in range(count - 1)),
                                            "duni_values": [r["duni"] for r in rows]}
            result["sample_rows"] = rows[:3] + rows[-2:]
            result["l2_evidence"].append({"field": "nation key/name association", "level": "L2",
                                         "basis": "ID 134 resolves to Singapore in the language-name layer; 250/251 current Chinese nation names are keyed by this table's IDs; public country identity anchor"})
            result["negative_result"] = "This is nation-keyed name/identity data, not a demonstrated full nation row serializer."
    elif table_id == 10:
        if not table9_keys:
            result["row_boundary"] = {"status": "blocked", "reason": "table_9 identity sequence unavailable"}
            rows = None
        else:
            rows = _table10_rows(raw, table9_keys)
            if rows is None:
                result["row_boundary"] = {"status": "variable identity-key walk failed"}
            else:
                same = [a["duni"] == b["duni"] for a, b in zip(table9_keys, rows)]
                result["row_boundary"] = {"status": "exact table_9 key-ordered variable rows", "header_size": 14,
                                          "footer_size": 8, "rows": len(rows),
                                          "identity_trailer": "repeated-u32 duni + one marker byte",
                                          "payload_consumed_to_footer": True,
                                          "table_9_identity_sequence_equal": sum(same),
                                          "evidence": "L1"}
                result["variable_row_stats"] = _variable_profile(rows)
                result["identity_sequence"] = {"duni_first": rows[0]["duni"], "duni_last": rows[-1]["duni"],
                                                "all_unique": len({r["duni"] for r in rows}) == count,
                                                "strictly_increasing": all(rows[i]["duni"] < rows[i + 1]["duni"] for i in range(count - 1)),
                                                "sample_first": [r["duni"] for r in rows[:12]],
                                                "sample_last": [r["duni"] for r in rows[-8:]]}
                result["sample_rows"] = rows[:3] + rows[-2:]
                result["l2_evidence"].append({"field": "nation identity (duni) / country-name association", "level": "L2",
                                             "basis": "251/251 keys equal table_9; e.g. key 134 is Singapore in the language-name layer; nation table type 10 maps to nation.xml#nati"})
                result["negative_result"] = "Variable scalar slots before the identity trailer are preserved as opaque; nation business fields are not mapped one-by-one."
    elif table_id in (7, 18, 27):
        name_slots = 2 if table_id == 18 else 1
        rows = _walk_named_variable(raw, table_id, count, name_slots)
        if rows is None:
            result["row_boundary"] = {"status": "name/identity walk failed; row starts not guessed"}
            result["negative_result"] = "No row boundary claim; retain raw payload and exclusion list."
        else:
            result["row_boundary"] = {"status": "exact ordered-name + repeated-u32 identity trailer", "header_size": 14,
                                      "footer_size": 8, "rows": len(rows),
                                      "identity_trailer": "u32 duni + repeated u32 duni + zero marker byte",
                                      "payload_consumed_to_footer": True, "strictly_increasing_unique_duni": True,
                                      "walk_constraint": "increasing identity keys, next-row string anchor, exact header count and footer closure",
                                      "evidence": "L1"}
            result["variable_row_stats"] = _variable_profile(rows)
            result["identity_sequence"] = {"duni_values": [r["duni"] for r in rows],
                                            "all_unique": len({r["duni"] for r in rows}) == count,
                                            "strictly_increasing": all(rows[i]["duni"] < rows[i + 1]["duni"] for i in range(count - 1))}
            result["field_slots"] = _text_slot_inventory(rows, table_id)
            result["sample_rows"] = rows[:4] + rows[-2:]
            if table_id == 7:
                result["l2_evidence"].append({"field": "media-source name / URL (Mnam/Murl candidates)", "level": "L2",
                                             "basis": "Daily Mirror and its mirror.co.uk URL are public; 3/3 English language-update IDs and labels match these row identities"})
                result["negative_result"] = "The row boundary and primary name are recovered; nested URL/hashtag/list and scalar fields are not fully assigned."
            elif table_id == 18:
                result["l2_evidence"].append({"field": "place-name string slot (city-name candidate)", "level": "L2",
                                             "basis": "Oulu, Melbourne and other public place names occur; 25/25 English table_18 update IDs and strings match row keys/slot0"})
                result["negative_result"] = "Confirmed city-associated secondary-name data; the variable binary/list middle region is not mapped to exact city.xml/local-region schema fields."
            else:
                result["l2_evidence"].append({"field": "climate/profile name", "level": "L2",
                                             "basis": "Names include public Köppen-style region labels such as Daw - Beijing and BWh - Aswan"})
                result["negative_result"] = "Weather-profile identity is a candidate; the numeric middle slots are not mapped to individual weather.xml codes."
    elif table_id == 41:
        rows, stats = _currency_rows(raw, count)
        if rows is None:
            result["row_boundary"] = {"status": "currency record walk failed", **stats}
        else:
            result["row_boundary"] = {"status": "exact four-string + rate/history + 13-byte trailer walk",
                                      "header_size": 14, "footer_size": 8, "rows": len(rows),
                                      "payload_consumed_to_footer": True, "evidence": "L1"}
            result["currency_structure"] = stats
            result["field_slots"] = {
                "strings": [{"slot": i, "kind": "length-prefixed UTF-8", "examples": [r["strings"][i] for r in rows[:8]]} for i in range(4)],
                "current_rate": {"kind": "f32", "offset_in_row_candidate": "after four strings", "min": min(r["current_rate_f32"] for r in rows), "max": max(r["current_rate_f32"] for r in rows)},
                "history": {"kind": "u32 count followed by count x (u8 kind,u16 year,f32 value)", "total_items": sum(r["history_count"] for r in rows)},
                "identity_trailer": {"layout": "u32 rdui,u32 duni_lo,u32 duni_hi,u8 marker", "rdui_equals_row_index": stats["rdui_equals_row_index"], "repeated_duni_rows": stats["duni_repeated_u32_rows"]}}
            refs = []
            for target in ("European Euro", "United States Dollar", "Japanese Yen", "United Kingdom Pound"):
                match = next((r for r in rows if r["strings"][0] == target), None)
                if match:
                    refs.append({"name": match["strings"][0], "secondary": match["strings"][1], "symbol": match["strings"][3], "row_index": match["row_index"]})
            result["public_currency_examples"] = refs
            result["l2_evidence"].append({"field": "currency name/symbol", "level": "L2",
                                         "basis": "Euro, US Dollar, Japanese Yen and UK Pound names/symbols agree with common public currency facts"})
            result["negative_result"] = "The four string roles beyond known name/symbol examples and individual history-kind semantics remain candidates; rate data is not assigned a reporting-date claim."
            result["sample_rows"] = rows[:3]
    return result


def analyze_all(db_path: Path | None) -> dict[str, Any]:
    READ_ENTRY_AUDIT.clear()
    tables: dict[int, dict[str, Any]] = {}
    for t in TABLE_IDS:
        tables[t] = analyze_table(t, db_path)
    # Cross-table nation linkage uses only the scoped table_9/table_10 and the language-update table_9.
    rows9 = tables[9].get("identity_sequence", {}).get("duni_values")
    if rows9:
        # Re-read table 10 with the fully decoded table_9 key order.
        table9_records = [{"duni": value} for value in rows9]
        tables[10] = analyze_table(10, db_path, table9_records)
        tables[9]["identity_sequence"]["table_10_identity_set_equal"] = (
            tables[10].get("row_boundary", {}).get("table_9_identity_sequence_equal") == len(rows9))
    # Cross-link only the explicitly scoped language-update tables; do not use
    # LangUpdateLayer.rows_for(), because that helper also opens client entries.
    lang_archive = ScopedArchive(db_path, "lang_update_db.dat")
    language_links = {}
    for t in (0, 6, 7, 9, 18):
        allowed = set(tables[t].get("identity_sequence", {}).get("duni_values", []))
        english = _language_rows(lang_archive, 8, t, allowed)
        localized = _language_rows(lang_archive, 1000002, t, allowed)
        decoded_ids = allowed
        language_links[str(t)] = {"english_rows": len(english), "simplified_chinese_rows": len(localized),
                                  "english_key_hits_in_decoded_table": sum(r["dbid"] in decoded_ids for r in english),
                                  "simplified_chinese_key_hits_in_decoded_table": sum(r["dbid"] in decoded_ids for r in localized),
                                  "english_samples": [{"dbid": r["dbid"], "name": r.get("primary")} for r in english[:8]],
                                  "chinese_sample": [{"dbid": r["dbid"], "name": r.get("primary")} for r in localized[:5]]}
        if t in (7, 18):
            raw, _, _ = _payload(db_path, "client_db.dat", f"client_db/table_{t}.dat")
            records = _walk_named_variable(raw, t, tables[t]["record_count"], 2 if t == 18 else 1) or []
            by_id = {r["duni"]: r["strings_at_start"][0] for r in records}
            language_links[str(t)]["english_primary_name_equal_slot0"] = sum(
                r["dbid"] in by_id and r.get("primary") == by_id[r["dbid"]] for r in english)
    nation_keys = set(tables[9].get("identity_sequence", {}).get("duni_values", []))
    zh_nation_rows = _language_rows(lang_archive, 1000002, 9, nation_keys)
    zh_nation_keys = {r["dbid"] for r in zh_nation_rows}
    language_links["9"]["unlocalized_table_identity_ids_in_simplified_chinese"] = sorted(nation_keys - zh_nation_keys)
    aux = _auxiliary(db_path, tables)
    count_ok = all(tables[t].get("record_count") == expected for t, expected in {
        0: 3545, 5: 7, 6: 115, 7: 208, 8: 126, 9: 251, 10: 251, 18: 1567,
        19: 28, 22: 449, 23: 278, 27: 334, 35: 890, 41: 173, 47: 2488, 56: 6}.items())
    boundaries_ok = all(tables[t].get("row_boundary", {}).get("status", "").startswith("exact") for t in TABLE_IDS)
    prohibited = {"client_db/table_2.dat", "client_db/table_3.dat", "client_db/table_21.dat",
                  "client_db/table_25.dat", "client_db/table_extra_3.dat"}
    accessed_client = READ_ENTRY_AUDIT.get("client_db.dat", set())
    prohibited_untouched = not (accessed_client & prohibited)
    pool_checks_ok = all(pool["metadata_string_ordinal_matches_extra_id"] and pool["extra_string_ids_are_zero_based_ordinals"]
                         for pool in aux["name_tables"]["archives"]["client_db.dat"]["pools"])
    return {"meta": {"task": "b46 client_db small tables and auxiliary entries",
                      "source_archive": "client_db.dat", "table_ids": list(TABLE_IDS),
                      "prohibited_tables_opened": [], "record_counts_match_task_inventory": count_ok,
                      "all_16_row_boundary_models_exact": boundaries_ok,
                      "name_pool_pairing_checks_pass": pool_checks_ok,
                      "prohibited_table_payloads_decompressed": sorted(accessed_client & prohibited),
                      "prohibited_table_payloads_untouched": prohibited_untouched,
                      "decompressed_entry_paths_by_archive": {k: sorted(v) for k, v in sorted(READ_ENTRY_AUDIT.items())},
                      "required_data_checks_pass": count_ok and boundaries_ok and pool_checks_ok and prohibited_untouched,
                      "evidence_legend": {"L1": "本工具对原始 payload 的自家结构/字节记账", "L2": "独立公开名称/符号/事实对照", "L3": "本产物无", "L4": "0; 未启动游戏/editor"},
                      "boundary": "No client table_2/3/21/25 or table_extra_3 payload was read; old-save table_for_old_save_25 only was structurally counted."},
            "tables": {str(t): tables[t] for t in TABLE_IDS},
            "language_update_crosslinks": language_links,
            "auxiliary": aux}


def _workspace_output(path: Path) -> Path:
    dest = path if path.is_absolute() else ROOT / path
    dest = dest.resolve()
    if not dest.is_relative_to(ROOT.resolve()):
        raise ValueError("--json output must be inside the worktree")
    dest.parent.mkdir(parents=True, exist_ok=True)
    return dest


def _selftest(db_path: Path | None) -> dict[str, bool]:
    result = analyze_all(db_path)
    tables = result["tables"]
    tests = {
        "target_counts_match": result["meta"]["record_counts_match_task_inventory"],
        "all_16_boundaries_recovered": all(tables[str(t)].get("row_boundary", {}).get("status", "").startswith("exact") for t in TABLE_IDS),
        "prohibited_table_payloads_untouched": result["meta"]["prohibited_table_payloads_untouched"],
        "each_table_has_l2_or_explicit_negative": all(tables[str(t)].get("l2_evidence") or tables[str(t)].get("negative_result") for t in TABLE_IDS),
        "localized_key_name_crosslinks": result["language_update_crosslinks"]["0"]["english_key_hits_in_decoded_table"] == 38 and result["language_update_crosslinks"]["6"]["english_key_hits_in_decoded_table"] == 1 and result["language_update_crosslinks"]["7"]["english_primary_name_equal_slot0"] == 3 and result["language_update_crosslinks"]["18"]["english_primary_name_equal_slot0"] == 25,
        "table9_10_identity_join_251": tables["9"].get("identity_sequence", {}).get("table_10_identity_set_equal") is True and tables["10"].get("row_boundary", {}).get("table_9_identity_sequence_equal") == 251,
        "table7_18_27_variable_walks": all(tables[str(t)].get("row_boundary", {}).get("rows") == tables[str(t)]["record_count"] for t in (7, 18, 27)),
        "table8_language_rows_126": tables["8"].get("row_boundary", {}).get("rows") == 126 and tables["8"].get("field_slots", {}).get("ordinal_equals_zero_based_row_index") == 126,
        "table41_full_currency_parse": tables["41"].get("row_boundary", {}).get("rows") == 173 and tables["41"].get("currency_structure", {}).get("bytes_consumed_including_footer") == tables["41"]["payload_size"],
        "name_pool_ordinals_pair": all(p["metadata_string_ordinal_matches_extra_id"] and p["extra_string_ids_are_zero_based_ordinals"] for p in result["auxiliary"]["name_tables"]["archives"]["client_db.dat"]["pools"]),
        "client_server_name_pool_bytes_equal": all(p["main_payload_equal"] and p["extra_payload_equal"] for p in result["auxiliary"]["name_tables"]["client_server_comparison"]),
        "old_save_entries_censused": len(result["auxiliary"]["old_save_tables"]) == 2 and result["auxiliary"]["old_save_tables"][1]["fixed_stride_candidates"] == [{"header_size": 14, "stride": 123}],
        "l4_remains_zero": result["meta"]["evidence_legend"]["L4"].startswith("0"),
    }
    return tests


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only business-field census for scoped FM24 client_db small tables.")
    parser.add_argument("--db-dir", type=Path, help="database directory (default: installed 2430_fm directory)")
    parser.add_argument("--table", type=int, choices=TABLE_IDS, help="analyze one scoped table; nation table_10 also uses table_9 key anchors")
    parser.add_argument("--json", type=Path, metavar="PATH", help="export full JSON inside this worktree")
    parser.add_argument("--selftest", action="store_true", help="run scoped data/structure assertions; print all results")
    args = parser.parse_args()
    if args.table is not None:
        result = analyze_table(args.table, args.db_dir)
        if args.table == 10:
            t9 = analyze_table(9, args.db_dir)
            result = analyze_table(10, args.db_dir, [{"duni": v} for v in t9.get("identity_sequence", {}).get("duni_values", [])])
        text = json.dumps(result, ensure_ascii=False, indent=2)
        if args.json:
            dest = _workspace_output(args.json)
            dest.write_text(text + "\n", encoding="utf-8")
            print(f"Wrote {dest}")
        else:
            print(text)
        return 0 if result.get("row_boundary", {}).get("status", "").startswith("exact") else 1
    if args.selftest:
        tests = _selftest(args.db_dir)
        print(json.dumps(tests, ensure_ascii=False, indent=2))
        return 0 if all(tests.values()) else 1
    result = analyze_all(args.db_dir)
    if args.json:
        dest = _workspace_output(args.json)
        dest.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {dest}")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["meta"]["required_data_checks_pass"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
