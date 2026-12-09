#!/usr/bin/env python3
"""Read-only experiments for FM24 variable-length database tables.

This module deliberately does not modify modding_read_dbdat.py. It records
what can be established from table_extra_N payloads, candidate Club row
anchors, and a streamed full-file candidate segmentation of people_db.dat.
"""
from __future__ import annotations

import bisect
import collections
import hashlib
import json
import mmap
import struct
import sys
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import modding_read_dbdat as dbdat  # noqa: E402

U32_MAX = 0xFFFFFFFF
PEOPLE_TEMP_PATH = ROOT / "archive" / "people_bins" / "people_db_streamed_b22.bin"
PEOPLE_MARKER = b"\xff\xff\xff\xff\x00"


def _u32(raw: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(raw):
        raise ValueError(f"u32 outside payload at {offset}")
    return struct.unpack_from("<I", raw, offset)[0]


def _u64(raw: bytes, offset: int) -> int:
    if offset < 0 or offset + 8 > len(raw):
        raise ValueError(f"u64 outside payload at {offset}")
    return struct.unpack_from("<Q", raw, offset)[0]


def _entries(db_path: str | Path | None, archive: str):
    path, data, layout = dbdat._entries(db_path, archive)
    return path, data, layout["data_base"], layout["entries"]


def _payload(db_path: str | Path | None, archive: str, filename: str) -> bytes:
    _, data, base, entries = _entries(db_path, archive)
    entry = next((e for e in entries if Path(e["path"]).name == filename), None)
    if entry is None:
        raise KeyError(f"{filename} not present in {archive}")
    return dbdat._decompress_entry(data, base, entry)


def _header_count(raw: bytes) -> int | None:
    if len(raw) >= 12 and raw[:6] == dbdat.DAT_MAGIC:
        return _u32(raw, 8)
    return None


def inspect_extra_tables(db_path: str | Path | None = None) -> dict[str, Any]:
    """Compare every table_extra_N entry with its table_N partner."""
    archives: dict[str, Any] = {}
    for archive in ("client_db.dat", "server_db.dat"):
        _, container, layout = dbdat._entries(db_path, archive)
        entries = layout["entries"]
        by_name = {Path(entry["path"]).name: entry for entry in entries}
        extra_names = sorted(
            name for name in by_name
            if name.startswith("table_extra_") and name.endswith(".dat")
        )
        tables = []
        for extra_name in extra_names:
            suffix = extra_name[len("table_extra_") : -len(".dat")]
            if not suffix.isdecimal():
                continue
            table_id = int(suffix)
            extra = dbdat._decompress_entry(
                container, layout["data_base"], by_name[extra_name]
            )
            main_name = f"table_{table_id}.dat"
            main = None
            if main_name in by_name:
                main = dbdat._decompress_entry(
                    container, layout["data_base"], by_name[main_name]
                )
            extra_count = _header_count(extra)
            main_count = _header_count(main) if main is not None else None
            first_words = [
                _u32(extra, offset)
                for offset in range(12, min(len(extra) - 3, 12 + 24), 4)
            ]
            direct_indexes = {}
            if extra_count is not None:
                for header_size, footer_size in ((12, 0), (14, 8), (12, 8), (14, 0)):
                    for entry_count in (extra_count, extra_count + 1):
                        for width in (2, 4, 8):
                            expected = header_size + entry_count * width + footer_size
                            direct_indexes[
                                f"n{entry_count}_h{header_size}_w{width}_f{footer_size}"
                            ] = len(extra) == expected
            fixed_body_stride = None
            if extra_count and len(extra) >= 12 and (len(extra) - 12) % extra_count == 0:
                fixed_body_stride = (len(extra) - 12) // extra_count
            readable_strings = []
            for pos in range(12, min(len(extra) - 4, 256)):
                length = _u32(extra, pos)
                if not 2 <= length <= 96 or pos + 4 + length > len(extra):
                    continue
                try:
                    value = extra[pos + 4 : pos + 4 + length].decode("utf-8")
                except UnicodeDecodeError:
                    continue
                if value and all(ch.isprintable() for ch in value) and any(ch.isalpha() for ch in value):
                    readable_strings.append({"length_offset": pos, "value": value})
                    if len(readable_strings) >= 3:
                        break
            tables.append(
                {
                    "table_id": table_id,
                    "extra_entry": extra_name,
                    "extra_size": len(extra),
                    "extra_header_count": extra_count,
                    "main_entry_present": main is not None,
                    "main_size": len(main) if main is not None else None,
                    "main_header_count": main_count,
                    "counts_equal": extra_count is not None and extra_count == main_count,
                    "extra_body_bytes_after_12": len(extra) - 12,
                    "fixed_stride_if_body_starts_at_12": fixed_body_stride,
                    "size_matches_simple_offset_or_pair_index": any(direct_indexes.values()),
                    "simple_index_size_checks": direct_indexes,
                    "first_u32_words_after_offset_12": first_words,
                    "readable_length_prefixed_strings_near_start": readable_strings,
                    "first_48_bytes_hex": extra[:48].hex(),
                }
            )
        archives[archive] = {
            "extra_entries": extra_names,
            "table_extra_21_present": "table_extra_21.dat" in by_name,
            "tables": tables,
        }
    return {
        "schema_version": 1,
        "source": "installed database archives (read-only)",
        "conclusion": "header counts align with table_N counts, but payloads are not simple row-offset or (offset,length) arrays",
        "archives": archives,
    }


def _is_printable_name(raw: bytes, start: int, length: int) -> str | None:
    if not 2 <= length <= 128 or start < 0 or start + length > len(raw):
        return None
    chunk = raw[start : start + length]
    if b"\x00" in chunk:
        return None
    try:
        value = chunk.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if not value or not any(ch.isalpha() for ch in value):
        return None
    if not all(ch.isprintable() for ch in value):
        return None
    return value


def _team_duni_values(raw: bytes) -> set[int]:
    """Collect repeated-u32 values observed anywhere in table_24."""
    found: set[int] = set()
    for offset in range(0, len(raw) - 7):
        value = _u64(raw, offset)
        low, high = value & U32_MAX, value >> 32
        if low == high and low not in (0, U32_MAX):
            found.add(value)
    return found


def _club_name_candidates(table3: bytes, team_values: set[int]) -> list[dict[str, Any]]:
    by_name_offset: dict[int, dict[str, Any]] = {}
    for length_offset in range(14, len(table3) - 4):
        length = _u32(table3, length_offset)
        if not 2 <= length <= 128:
            continue
        name_offset = length_offset + 4
        name = _is_printable_name(table3, name_offset, length)
        if name is None:
            continue
        options = []
        for delta in (39, 40):
            identity_offset = name_offset - delta
            if identity_offset < 14 or identity_offset + 8 > len(table3):
                continue
            duni = _u64(table3, identity_offset)
            low, high = duni & U32_MAX, duni >> 32
            if low == high and low not in (0, U32_MAX) and duni in team_values:
                options.append(
                    {"identity_offset": identity_offset, "dbid_candidate": low, "name_delta": delta}
                )
        if options:
            by_name_offset[name_offset] = {
                "name_payload_offset": name_offset,
                "name": name,
                "options": options,
                "sort_key": min(option["dbid_candidate"] for option in options),
            }
    return sorted(by_name_offset.values(), key=lambda item: min(o["identity_offset"] for o in item["options"]))


def _choose_identity(options: list[dict[str, int]]) -> dict[str, int]:
    """Resolve the observed one-byte overlap when it has the DBID*256 shape."""
    if len(options) == 1:
        return options[0]
    ordered = sorted(options, key=lambda item: item["dbid_candidate"])
    low, high = ordered[0], ordered[-1]
    if high["dbid_candidate"] == low["dbid_candidate"] * 256 and high["dbid_candidate"] >= 65536:
        return high
    return low


def _increasing_anchor_sequence(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Select the long increasing-DUNI anchor chain observed in table_3."""
    ordered = sorted(
        candidates,
        key=lambda item: (
            min(o["identity_offset"] for o in item["options"]),
            item["name_payload_offset"],
        ),
    )
    tails: list[int] = []
    tail_indices: list[int] = []
    previous = [-1] * len(ordered)
    for index, candidate in enumerate(ordered):
        key = candidate["sort_key"]
        slot = bisect.bisect_left(tails, key)
        if slot == len(tails):
            tails.append(key)
            tail_indices.append(index)
        else:
            tails[slot] = key
            tail_indices[slot] = index
        if slot:
            previous[index] = tail_indices[slot - 1]
    selected: list[dict[str, Any]] = []
    current = tail_indices[-1] if tail_indices else -1
    while current >= 0:
        selected.append(ordered[current])
        current = previous[current]
    selected.reverse()
    # Keep at most one anchor at a byte position if overlapping strings found it twice.
    unique: list[dict[str, Any]] = []
    seen: set[int] = set()
    for item in selected:
        identity = _choose_identity(item["options"])
        position = identity["identity_offset"]
        if position in seen:
            continue
        seen.add(position)
        item = dict(item)
        item["selected_identity"] = identity
        unique.append(item)
    return unique


def candidate_club_rows(db_path: str | Path | None = None) -> dict[str, Any]:
    """Build evidence-weighted table_3 row slices; boundaries remain candidate."""
    table3 = _payload(db_path, "server_db.dat", "table_3.dat")
    table24 = _payload(db_path, "server_db.dat", "table_24.dat")
    if len(table3) < 22 or table3[:6] != dbdat.DAT_MAGIC:
        raise ValueError("server table_3 header invalid")
    record_count = _u32(table3, 8)
    team_values = _team_duni_values(table24)
    candidates = _club_name_candidates(table3, team_values)
    anchors = _increasing_anchor_sequence(candidates)
    rows: list[dict[str, Any]] = []
    # The first table_3 row has a distinct 8-byte preamble before its repeated-u32 identity.
    first_name_offset = 44
    first_length = _u32(table3, first_name_offset - 4)
    first_name = _is_printable_name(table3, first_name_offset, first_length)
    if first_name:
        rows.append(
            {
                "start_offset": 14,
                "identity_offset": 22,
                "dbid_candidate": _u32(table3, 14),
                "name": first_name,
                "name_payload_offset": first_name_offset,
                "identity_delta_from_name": -22,
                "anchor_kind": "first-row special prefix",
            }
        )
    for anchor in anchors:
        identity = anchor["selected_identity"]
        start = identity["identity_offset"]
        rows.append(
            {
                "start_offset": start,
                "identity_offset": start,
                "dbid_candidate": identity["dbid_candidate"],
                "name": anchor["name"],
                "name_payload_offset": anchor["name_payload_offset"],
                "identity_delta_from_name": -identity["name_delta"],
                "anchor_kind": "repeated-u32 DUNI/name/team-chain candidate",
            }
        )
    rows.sort(key=lambda item: item["start_offset"])
    data_end = len(table3) - 8
    for index, row in enumerate(rows):
        row["candidate_order_index"] = index
        row["end_offset"] = rows[index + 1]["start_offset"] if index + 1 < len(rows) else data_end
        row["candidate_length"] = row["end_offset"] - row["start_offset"]
    return {
        "table_id": 3,
        "archive": "server_db.dat",
        "record_count_header": record_count,
        "rows_emitted": len(rows),
        "anchor_candidates_before_chain": len(candidates),
        "increasing_identity_chain_count": len(anchors),
        "uncovered_header_rows": record_count - len(rows),
        "row_boundaries_verified_for_all_rows": False,
        "method": (
            "length-prefixed printable name + adjacent repeated-u32 identity shared with table_24; "
            "a long increasing identity chain selects anchors. The first row has an observed prefix exception."
        ),
        "confidence": "candidate segmentation; exact generic row serializer not recovered",
        "rows": rows,
    }


def _strings_in_row(row: bytes) -> list[dict[str, Any]]:
    strings: list[dict[str, Any]] = []
    for length_offset in range(0, max(0, len(row) - 4)):
        length = _u32(row, length_offset)
        value = _is_printable_name(row, length_offset + 4, length)
        if value is not None:
            strings.append(
                {
                    "relative_length_offset": length_offset,
                    "relative_payload_offset": length_offset + 4,
                    "byte_length": length,
                    "value": value,
                }
            )
    return strings


def decode_club_fields(
    query: str, db_path: str | Path | None = None
) -> dict[str, Any]:
    """Return the candidate row slice and only evidence-backed field candidates."""
    result = candidate_club_rows(db_path)
    numeric: int | None
    try:
        numeric = int(query, 0)
    except ValueError:
        numeric = None
    if numeric is not None and numeric > U32_MAX:
        numeric &= U32_MAX
    matches = [
        row for row in result["rows"]
        if (row["dbid_candidate"] == numeric if numeric is not None else row["name"].casefold() == query.casefold())
    ]
    if not matches:
        raise LookupError(f"no candidate table_3 row anchor for club query: {query}")
    if len(matches) > 1:
        # Exact-name duplicates are retained instead of choosing a club silently.
        return {
            "query": query,
            "status": "ambiguous",
            "matches": [
                {k: row[k] for k in ("dbid_candidate", "name", "start_offset", "end_offset", "candidate_order_index")}
                for row in matches
            ],
        }
    row_info = matches[0]
    table3 = _payload(db_path, "server_db.dat", "table_3.dat")
    row_raw = table3[row_info["start_offset"] : row_info["end_offset"]]
    strings = _strings_in_row(row_raw)
    identity_offset = row_info["identity_offset"] - row_info["start_offset"]
    if identity_offset + 8 > len(row_raw):
        raise ValueError("candidate identity falls outside sliced club row")
    duni = _u64(row_raw, identity_offset)
    duni_low, duni_high = duni & U32_MAX, duni >> 32
    # The three repeated small references around the row prefix are only candidates;
    # the schema's Nation fields are not fully assigned to byte slots yet.
    small_refs = []
    for offset in range(identity_offset + 8, min(identity_offset + 36, len(row_raw) - 3)):
        value = _u32(row_raw, offset)
        if 1 <= value <= 251:
            small_refs.append({"relative_offset": offset, "value_candidate": value})
    ref_counts: dict[int, int] = {}
    for item in small_refs:
        ref_counts[item["value_candidate"]] = ref_counts.get(item["value_candidate"], 0) + 1
    repeated_refs = [
        {"value_candidate": value, "occurrence_offsets": [x["relative_offset"] for x in small_refs if x["value_candidate"] == value]}
        for value, count in ref_counts.items() if count >= 2
    ]
    fields = [
        {
            "field": "duni",
            "value": duni,
            "value_hex": f"0x{duni:016x}",
            "confidence": "high" if duni_low == duni_high else "invalid identity candidate",
        },
        {"field": "dbnm", "value": row_info["name"], "confidence": "high; first anchored name string"},
    ]
    if len(strings) >= 2:
        fields.append(
            {
                "field": "Csnm",
                "value": strings[1]["value"],
                "confidence": "candidate; second string matches the schema short-name role in inspected clubs",
                "raw_string_offset": strings[1]["relative_payload_offset"],
            }
        )
    if repeated_refs:
        country = max(repeated_refs, key=lambda item: len(item["occurrence_offsets"]))
        first_country_offset = min(country["occurrence_offsets"])
        fields.extend(
            [
                {
                    "field": "Cnti",
                    "value_candidate": country["value_candidate"],
                    "relative_offset_candidate": first_country_offset,
                    "confidence": "candidate; repeated low-ID reference aligns with Nation schema",
                },
                {
                    "field": "Cbni",
                    "value_candidate": None if any(
                        _u32(row_raw, offset) == U32_MAX
                        for offset in range(identity_offset + 8, min(identity_offset + 36, len(row_raw) - 3))
                    ) else "unresolved",
                    "confidence": "candidate; 0xffffffff sentinel occurs in the same prefix window for inspected rows",
                },
                {
                    "field": "Cccn",
                    "value_candidate": country["value_candidate"],
                    "relative_offset_candidates": country["occurrence_offsets"][1:],
                    "confidence": "candidate; repeated reference, exact slot boundary not proven",
                },
            ]
        )
    name_delta = row_info["name_payload_offset"] - row_info["identity_offset"]
    city_offset = row_info["name_payload_offset"] - row_info["start_offset"] - 14
    if 0 <= city_offset <= len(row_raw) - 8:
        city_id = _u32(row_raw, city_offset)
        fields.append(
            {
                "field": "Ccty",
                "value_candidate": city_id,
                "relative_offset_candidate": city_offset,
                "confidence": "candidate; values track the club's city across Albania, England, Angola and Argentina rows",
            }
        )
        local_region = struct.unpack_from("<H", row_raw, city_offset + 5)[0]
        fields.append(
            {
                "field": "Clri",
                "value_candidate": local_region,
                "relative_offset_candidate": city_offset + 5,
                "confidence": "low-confidence candidate; 16-bit slot follows Ccty candidate",
            }
        )
        fields.extend(
            [
                {
                    "field": "Cext",
                    "raw_value_candidate": row_raw[city_offset + 4],
                    "boolean_low_bit_candidate": bool(row_raw[city_offset + 4] & 0x01),
                    "relative_offset_candidate": city_offset + 4,
                    "confidence": "low-confidence byte-slot candidate; no serializer proof",
                },
                {
                    "field": "PLgn",
                    "value_candidate": struct.unpack_from("<H", row_raw, city_offset + 5)[0],
                    "relative_offset_candidate": city_offset + 5,
                    "confidence": "low-confidence enum-slot candidate; not validated against the enum table",
                },
                {
                    "field": "Cedp",
                    "raw_value_candidate": row_raw[city_offset + 7],
                    "relative_offset_candidate": city_offset + 7,
                    "confidence": "low-confidence byte-slot candidate; not validated against MLS records",
                },
            ]
        )
    unresolved = [
        {"field": code, "name": name, "status": "not decoded from this payload slice"}
        for code, name in (
            ("rdui", "Random ID"), ("NDBC", "Number Of Changes"), ("FDBC", "Number Of Failed Changes"),
            ("Cyfn", "Year Founded"), ("ttcl", "Foreground Colour"), ("tbcl", "Background Colour"),
            ("Csti", "Stadium"), ("Crep", "Reputation"), ("CLat/CLon", "Coordinates"),
        )
    ]
    return {
        "query": query,
        "status": "candidate row sliced",
        "table_id": 3,
        "row_boundary": {
            "start_offset": row_info["start_offset"],
            "end_offset": row_info["end_offset"],
            "byte_length": row_info["candidate_length"],
            "candidate_order_index": row_info["candidate_order_index"],
            "method": row_info["anchor_kind"],
            "confidence": result["confidence"],
            "record_count_header": result["record_count_header"],
            "rows_emitted_by_anchor_chain": result["rows_emitted"],
            "header_rows_not_accounted_for": result["uncovered_header_rows"],
        },
        "club_dbid_candidate": row_info["dbid_candidate"],
        "strings": strings,
        "field_candidates": fields,
        "unresolved_schema_fields": unresolved,
        "repeated_u32_identity_valid": duni_low == duni_high == row_info["dbid_candidate"],
        "raw_prefix_hex": row_raw[:96].hex(),
    }


def sample_people_records(
    people_path: str | Path | None = None, limit: int = 20
) -> dict[str, Any]:
    """Stream and validate the first small sequence of person-like records."""
    if people_path is None:
        people_path = dbdat.DEFAULT_DB_DIR / "people_db.dat"
    path = Path(people_path)
    if not path.is_file():
        raise FileNotFoundError(path)
    if not 1 <= limit <= 100:
        raise ValueError("people sample limit must be in 1..100")
    zstd = dbdat._zstd_module()
    with path.open("rb") as source:
        outer_header = source.read(8)
        if outer_header[:6] != dbdat.DAT_MAGIC or source.read(4)[:4] != dbdat.ZSTD_MAGIC:
            raise ValueError("people_db.dat is not tad. + direct zstd at offset 8")
        source.seek(8)
        with zstd.ZstdDecompressor().stream_reader(source, read_across_frames=False) as reader:
            decoded = reader.read(1024 * 1024)
    if len(decoded) < 256:
        raise ValueError("people_db decoded prefix too short")
    preamble = decoded[:6]
    cursor = 6
    records = []
    for index in range(limit):
        if cursor + 13 > len(decoded):
            break
        record_start = cursor
        identity_key = _u32(decoded, cursor)
        kind_candidate = _u32(decoded, cursor + 4)
        name_length = _u32(decoded, cursor + 9)
        if not 1 <= name_length <= 128:
            break
        name_start = cursor + 13
        name = _is_printable_name(decoded, name_start, name_length)
        if name is None:
            break
        name_end = name_start + name_length
        tail_start = name_end
        record_end = tail_start + 20
        if record_end > len(decoded):
            break
        tail = decoded[tail_start:record_end]
        repeated_key = _u32(tail, 8)
        tail_u64 = _u64(tail, 12)
        tail_low, tail_high = tail_u64 & U32_MAX, tail_u64 >> 32
        if repeated_key != identity_key or tail_low != tail_high:
            break
        records.append(
            {
                "sample_index": index,
                "start_offset": record_start,
                "end_offset": record_end,
                "byte_length": record_end - record_start,
                "identity_key_candidate": identity_key,
                "record_type_candidate": kind_candidate,
                "name": name,
                "name_length": name_length,
                "tail_zero_prefix_bytes": len(tail[:8]) - len(tail[:8].rstrip(b"\x00")),
                "identity_repeated_at_tail": repeated_key == identity_key,
                "tail_repeated_u32_candidate": tail_low,
                "tail_repeated_u32_hex": f"0x{tail_u64:016x}",
            }
        )
        cursor = record_end
    return {
        "source": str(path),
        "compressed_size": path.stat().st_size,
        "outer_header_hex": outer_header.hex(),
        "decoded_prefix_bytes_read": len(decoded),
        "decoded_preamble_hex": preamble.hex(),
        "records_validated": len(records),
        "records": records,
        "record_pattern": "u32 key + u32 type candidate + u8 + u32 name length + UTF-8 name + 8-byte zero region + repeated key + repeated-u32 tail candidate",
        "identity_and_name_shape_validated": len(records) == limit,
        "history_arrays_decoded": False,
        "confidence": "person-like prefix rows are structurally consistent; type/tail semantics and later history/list sections are unresolved",
    }


def _stream_people_to_file(source_path: Path, output_path: Path) -> dict[str, Any]:
    """Stream a direct-Zstandard people_db frame to a workspace file."""
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    written = 0
    with source_path.open("rb") as source:
        outer_header = source.read(8)
        if outer_header[:6] != dbdat.DAT_MAGIC:
            raise ValueError("people_db outer tad. header is invalid")
        source.seek(8)
        if source.read(4) != dbdat.ZSTD_MAGIC:
            raise ValueError("people_db does not contain a direct Zstandard frame at offset 8")
        source.seek(8)
        zstd = dbdat._zstd_module()
        with zstd.ZstdDecompressor().stream_reader(
            source, read_across_frames=False
        ) as reader, output_path.open("wb") as target:
            while True:
                chunk = reader.read(1024 * 1024)
                if not chunk:
                    break
                target.write(chunk)
                digest.update(chunk)
                written += len(chunk)
    return {
        "source": str(source_path),
        "compressed_size": source_path.stat().st_size,
        "outer_header_hex": outer_header.hex(),
        "streamed_output": str(output_path),
        "decompressed_size": written,
        "decompressed_sha256": digest.hexdigest(),
        "chunk_size": 1024 * 1024,
        "frame_has_content_size": False,
    }


def _valid_person_name(raw: mmap.mmap, offset: int, length: int) -> str | None:
    if not 2 <= length <= 128 or offset < 0 or offset + length > len(raw):
        return None
    chunk = raw[offset : offset + length]
    if b"\x00" in chunk:
        return None
    try:
        value = chunk.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if not value or not any(ch.isalpha() for ch in value) or not all(ch.isprintable() for ch in value):
        return None
    return value


def _scan_people_rows(path: Path) -> dict[str, Any]:
    """Index the length-prefixed name/DOB anchors without loading the 400 MB file."""
    if not path.is_file():
        raise FileNotFoundError(path)
    simple_records: list[dict[str, Any]] = []
    anchors: list[dict[str, Any]] = []
    with path.open("rb") as handle:
        raw = mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ)
        if len(raw) < 14:
            raise ValueError("people_db decompressed payload is too short")
        preamble = raw[:6]

        # The opening name/index run uses a separate compact pattern (b22's
        # first 20 records). It is counted separately rather than merged into
        # the later name+birth-date stream.
        cursor = 6
        while cursor + 33 <= len(raw):
            key, kind = struct.unpack_from("<II", raw, cursor)
            name_length = struct.unpack_from("<I", raw, cursor + 9)[0]
            if name_length > 128 or cursor + 33 + name_length > len(raw):
                break
            name_bytes = raw[cursor + 13 : cursor + 13 + name_length]
            if name_length:
                try:
                    name = name_bytes.decode("utf-8")
                except UnicodeDecodeError:
                    break
                if not name or not any(ch.isalpha() for ch in name) or not all(ch.isprintable() for ch in name):
                    break
            else:
                name = ""
            tail = cursor + 13 + name_length
            repeated_key = struct.unpack_from("<I", raw, tail + 8)[0]
            repeated_pair = struct.unpack_from("<Q", raw, tail + 12)[0]
            if repeated_key != key or (repeated_pair & U32_MAX) != (repeated_pair >> 32):
                break
            row_end = tail + 20
            if len(simple_records) < 32:
                simple_records.append(
                    {
                        "start_offset": cursor,
                        "end_offset": row_end,
                        "identity_key_candidate": key,
                        "type_candidate": kind,
                        "name": name,
                        "name_byte_length": name_length,
                        "tail_repeated_u32_candidate": repeated_pair & U32_MAX,
                    }
                )
            cursor = row_end
        simple_record_count = 0
        # Recount the simple opening run cheaply from the validated endpoint.
        p = 6
        while p < cursor:
            n = struct.unpack_from("<I", raw, p + 9)[0]
            p += 33 + n
            simple_record_count += 1
        simple_run_end = cursor

        # Main person-like rows have a 5-byte sentinel, a u32 byte length,
        # UTF-8 name, and a packed DOB word immediately after the name. The
        # next such anchor bounds a candidate row; nested/secondary strings
        # are retained as raw bytes and not promoted to separate people.
        scan = 0
        while True:
            start = raw.find(PEOPLE_MARKER, scan)
            if start < 0:
                break
            scan = start + 1
            length_pos = start + len(PEOPLE_MARKER)
            if length_pos + 4 > len(raw):
                continue
            name_length = _u32(raw, length_pos)
            name_pos = length_pos + 4
            name = _valid_person_name(raw, name_pos, name_length)
            if name is None:
                continue
            date_pos = name_pos + name_length
            if date_pos + 4 > len(raw):
                continue
            packed_dob = _u32(raw, date_pos)
            year = packed_dob >> 16
            day_of_year = packed_dob & 0xFFFF
            max_doy = 366 if (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)) else 365
            if not 1800 <= year <= 2025 or not 1 <= day_of_year <= max_doy:
                continue
            anchors.append(
                {
                    "start_offset": start,
                    "name_length_offset": length_pos,
                    "name_offset": name_pos,
                    "name_byte_length": name_length,
                    "name": name,
                    "dob_offset": date_pos,
                    "dob_packed": packed_dob,
                    "dob_packed_hex": f"0x{packed_dob:08x}",
                    "birth_year": year,
                    "birth_day_of_year": day_of_year,
                }
            )
        for index, row in enumerate(anchors):
            row["candidate_row_index"] = index
            row["end_offset"] = anchors[index + 1]["start_offset"] if index + 1 < len(anchors) else len(raw)
            row["candidate_row_bytes"] = row["end_offset"] - row["start_offset"]
            row["head_hex"] = raw[row["start_offset"] : min(row["start_offset"] + 48, row["end_offset"])].hex()
            row["tail_hex"] = raw[max(row["start_offset"], row["end_offset"] - 16) : row["end_offset"]].hex()
        gaps = {
            "before_first_dob_anchor_bytes": anchors[0]["start_offset"] if anchors else len(raw),
            "between_simple_name_run_and_first_dob_anchor_bytes": max(
                0, (anchors[0]["start_offset"] if anchors else len(raw)) - simple_run_end
            ),
            "after_last_anchor_bytes": max(0, len(raw) - anchors[-1]["end_offset"]) if anchors else 0,
        }
        years = [row["birth_year"] for row in anchors]
        day_values = [row["birth_day_of_year"] for row in anchors]
        unique_names = len({row["name"] for row in anchors})
        size = len(raw)
        raw.close()
    return {
        "source": str(path),
        "decompressed_size": size,
        "preamble_hex": preamble.hex(),
        "simple_opening_run": {
            "row_count": simple_record_count,
            "validated_rows_sampled": len(simple_records),
            "first_rows": simple_records[:20],
            "last_validated_offset": simple_run_end,
            "boundary_pattern": "u32 key, u32 type-candidate, u8, u32 UTF-8 byte length, name, 8 bytes, repeated key, repeated-u32 tail candidate",
            "identity_semantics": "unresolved",
        },
        "dob_name_anchors": {
            "candidate_rows": len(anchors),
            "unique_names": unique_names,
            "birth_year_range": [min(years), max(years)] if years else None,
            "day_of_year_range": [min(day_values), max(day_values)] if day_values else None,
            "row_boundary_status": "candidate segmentation by next validated name+packed-DOB anchor; nested strings remain inside the slice",
            "date_word_layout": "u32: high16=year, low16=1-based day-of-year",
        },
        "unparsed_or_unbounded_bytes": gaps,
        "rows": anchors,
    }


def dump_people_jsonl(
    source: Path, output: Path, *, include_raw_hex: bool = False
) -> dict[str, Any]:
    """Write every candidate person slice to JSONL in the workspace."""
    indexed = _scan_people_rows(source)
    rows = indexed["rows"]
    output.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as raw, output.open("w", encoding="utf-8", newline="\n") as target:
        for row in rows:
            record = dict(row)
            if include_raw_hex:
                record["raw_row_hex"] = raw[row["start_offset"] : row["end_offset"]].hex()
            target.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
    return {
        "output": str(output),
        "rows_written": len(rows),
        "raw_hex_included": include_raw_hex,
        "output_size": output.stat().st_size,
    }


def _indexed_extra_strings(raw: bytes, count: int, *, max_length: int = 128) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for length_offset in range(16, len(raw) - 4):
        row_index = _u32(raw, length_offset - 4)
        if row_index >= count:
            continue
        length = _u32(raw, length_offset)
        if not 2 <= length <= max_length or length_offset + 4 + length > len(raw):
            continue
        try:
            text = raw[length_offset + 4 : length_offset + 4 + length].decode("utf-8")
        except UnicodeDecodeError:
            continue
        if not text or not any(ch.isalpha() for ch in text) or not all(ch.isprintable() for ch in text):
            continue
        found.append(
            {
                "row_index_candidate": row_index,
                "length_offset": length_offset,
                "length": length,
                "text": text,
            }
        )
    return found


def inspect_extra_structures(db_path: str | Path | None = None) -> dict[str, Any]:
    """Decode the evidenced index/string parts of extra_9 and extra_24."""
    archives: dict[str, Any] = {}
    client_nation_names: dict[int, dict[str, Any]] = {}
    for archive in ("client_db.dat", "server_db.dat"):
        _, container, layout = dbdat._entries(db_path, archive)
        by_name = {Path(entry["path"]).name: entry for entry in layout["entries"]}
        out: dict[str, Any] = {}
        for table_id in (3, 9, 24):
            main_name = f"table_{table_id}.dat"
            extra_name = f"table_extra_{table_id}.dat"
            if extra_name not in by_name:
                continue
            extra = dbdat._decompress_entry(container, layout["data_base"], by_name[extra_name])
            main = dbdat._decompress_entry(container, layout["data_base"], by_name[main_name]) if main_name in by_name else b""
            count = _header_count(extra)
            main_count = _header_count(main) if main else None
            if table_id == 9:
                strings = _indexed_extra_strings(extra, count or 0)
                by_index: dict[int, dict[str, Any]] = {}
                for item in strings:
                    by_index.setdefault(item["row_index_candidate"], item)
                row_indexes = sorted(by_index)
                missing_indexes = sorted(set(range(count or 0)) - set(row_indexes))
                if archive == "client_db.dat":
                    client_nation_names = by_index
                    row_string_samples = [by_index[index] for index in row_indexes[:24]]
                    server_crosscheck = None
                else:
                    crosscheck = []
                    for index, item in client_nation_names.items():
                        name_bytes = item["text"].encode("utf-8")
                        cursor = 0
                        matched = []
                        while (name_pos := extra.find(name_bytes, cursor)) >= 0:
                            cursor = name_pos + 1
                            length_offset = name_pos - 4
                            if length_offset < 4 or _u32(extra, length_offset) != len(name_bytes):
                                continue
                            if _u32(extra, length_offset - 4) == index:
                                matched.append(name_pos)
                        crosscheck.append({"row_index": index, "text": item["text"], "server_name_positions": matched[:3]})
                    row_string_samples = [by_index[index] for index in row_indexes[:24]]
                    server_crosscheck = {
                        "client_indexed_names_checked": len(crosscheck),
                        "same_text_length_and_row_index_matches": sum(bool(item["server_name_positions"]) for item in crosscheck),
                        "missing_or_mismatched": [item for item in crosscheck if not item["server_name_positions"]][:20],
                    }
                les_pos = extra.find(b"Les Fennecs")
                out["table_extra_9"] = {
                    "size": len(extra),
                    "header_count": count,
                    "main_table_count": main_count,
                    "counts_equal": count == main_count,
                    "candidate_row_index_plus_length_prefixed_strings": len(strings),
                    "unique_row_index_candidates": len(row_indexes),
                    "row_index_range": [row_indexes[0], row_indexes[-1]] if row_indexes else None,
                    "row_indexes_without_scanned_nickname_string": missing_indexes,
                    "first_indexed_string_samples": row_string_samples,
                    "client_to_server_crosscheck": server_crosscheck,
                    "first_32_bytes_hex": extra[:32].hex(),
                    "les_fennecs": {
                        "length_offset": les_pos - 4 if les_pos >= 0 else None,
                        "name_offset": les_pos if les_pos >= 0 else None,
                        "row_index_candidate": _u32(extra, les_pos - 8) if les_pos >= 8 else None,
                        "length_prefix": _u32(extra, les_pos - 4) if les_pos >= 4 else None,
                    },
                    "interpretation": "at least one length-prefixed nation nickname/name-pool string is keyed by a u32 row ordinal; nested server name-pool strings create additional heuristic hits and are not counted as extra rows",
                }
            elif table_id == 24:
                body_bytes = len(extra) - 12
                stride = body_bytes // count if count else None
                exact = bool(count) and body_bytes % count == 0
                serials = []
                samples = []
                variable_bytes: list[dict[str, Any]] = []
                body_variant_count = None
                u16_counter: collections.Counter[int] = collections.Counter()
                tail_counter: collections.Counter[int] = collections.Counter()
                if exact and stride == 82:
                    body_records = []
                    for index in range(count):
                        record_start = 12 + index * stride
                        serial = _u32(extra, record_start)
                        record = extra[record_start : record_start + stride]
                        body_records.append(record[4:])
                        u16_counter[struct.unpack_from("<H", record, 10)[0]] += 1
                        tail_counter[record[81]] += 1
                        if index < 4 or index == count - 1:
                            samples.append(
                                {
                                    "row_index": index,
                                    "stored_serial": serial,
                                    "record_hex": record.hex(),
                                }
                            )
                        serials.append(serial)
                    body_variant_count = len(set(body_records))
                    for rel in range(4, stride):
                        values = {extra[12 + index * stride + rel] for index in range(count)}
                        if len(values) > 1:
                            variable_bytes.append({"record_offset": rel, "distinct_values": len(values), "values": sorted(values)[:32]})
                out["table_extra_24"] = {
                    "size": len(extra),
                    "header_count": count,
                    "main_table_count": main_count,
                    "counts_equal": count == main_count,
                    "body_bytes_after_12": body_bytes,
                    "stride_if_fixed": stride,
                    "fixed_82_bytes_per_record": exact and stride == 82,
                    "serial_field_offset_in_record": 0 if exact and stride == 82 else None,
                    "serials_equal_0_to_count_minus_1": serials == list(range(count)) if serials else False,
                    "distinct_body_variants_after_serial": body_variant_count,
                    "variable_byte_offsets_after_serial": variable_bytes,
                    "u16_at_record_offset_10": {
                        "distinct_values": len(u16_counter),
                        "min": min(u16_counter) if u16_counter else None,
                        "max": max(u16_counter) if u16_counter else None,
                        "most_common": u16_counter.most_common(12),
                    },
                    "byte_at_record_offset_81_counts": dict(sorted(tail_counter.items())),
                    "samples": samples,
                    "interpretation": "82-byte table_extra_24 records keyed by table_24 row ordinal; offset +10 has a varying u16 and +81 a small flag-like byte, while the semantic team fields remain unresolved",
                }
            else:
                out["table_extra_3"] = {
                    "size": len(extra),
                    "header_count": count,
                    "main_table_count": main_count,
                    "counts_equal": count == main_count,
                    "body_bytes_after_12": len(extra) - 12,
                    "fixed_stride_if_body_begins_at_12": (len(extra) - 12) // count if count and (len(extra) - 12) % count == 0 else None,
                    "first_64_bytes_hex": extra[:64].hex(),
                    "interpretation": "count-aligned club auxiliary payload; no generic per-row boundary or semantic field map established",
                }
        archives[archive] = out
    return {
        "source": "installed database archive payloads (read-only)",
        "archives": archives,
        "confidence_note": "extra_9 index/length-prefix strings and extra_24 row serial/stride are byte-level observations; other field meanings remain candidates",
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Read-only FM24 variable-row experiments")
    parser.add_argument("--inspect-extras", action="store_true")
    parser.add_argument("--club", help="emit a candidate table_3 Club row slice")
    parser.add_argument("--people-sample", action="store_true", help="validate first 20 people_db rows")
    parser.add_argument("--people", action="store_true", help="stream-decompress and index all candidate people rows")
    parser.add_argument("--extra", action="store_true", help="inspect extra_3/9/24 substructures")
    parser.add_argument("--db-path", help="installed database directory or archive path")
    parser.add_argument("--people-path", help="people_db.dat or an already-decompressed payload (read-only)")
    parser.add_argument("--decompressed-path", help="workspace path for streamed people_db output")
    parser.add_argument("--output", help="workspace JSONL dump path for --people candidate rows")
    parser.add_argument("--raw-row-hex", action="store_true", help="include each full candidate row as raw hex in --output")
    args = parser.parse_args()
    result: Any
    if args.people:
        source = Path(args.people_path) if args.people_path else dbdat.DEFAULT_DB_DIR / "people_db.dat"
        if not source.is_file():
            raise FileNotFoundError(source)
        with source.open("rb") as handle:
            prefix = handle.read(12)
        if prefix[:6] == dbdat.DAT_MAGIC and prefix[8:12] == dbdat.ZSTD_MAGIC:
            payload = Path(args.decompressed_path) if args.decompressed_path else PEOPLE_TEMP_PATH
            stream_info = _stream_people_to_file(source, payload)
        else:
            payload = source
            stream_info = {"source_is_already_decompressed": True, "path": str(payload), "decompressed_size": payload.stat().st_size}
        indexed = _scan_people_rows(payload)
        rows = indexed.pop("rows")
        indexed["stream_decompression"] = stream_info
        indexed["dob_name_anchor_samples"] = rows[:20]
        indexed["dob_name_anchor_tail_samples"] = rows[-5:]
        if args.output:
            indexed["full_candidate_row_dump"] = dump_people_jsonl(payload, Path(args.output), include_raw_hex=args.raw_row_hex)
        result = indexed
    elif args.extra:
        result = inspect_extra_structures(args.db_path)
    elif args.inspect_extras:
        result = inspect_extra_tables(args.db_path)
    elif args.club is not None:
        result = decode_club_fields(args.club, args.db_path)
    elif args.people_sample:
        result = sample_people_records(args.people_path)
    else:
        result = inspect_extra_structures(args.db_path)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
