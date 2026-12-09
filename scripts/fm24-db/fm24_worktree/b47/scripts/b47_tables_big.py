#!/usr/bin/env python3
"""Evidence-weighted probes for the large client_db/server_db tables in b47.

The tool is read-only with respect to installed game archives. It imports the
workspace database reader and writes only explicit --output paths inside this
worktree. Unmapped byte ranges remain opaque instead of receiving guessed names.
"""
from __future__ import annotations

import argparse
import bisect
import collections
import hashlib
import json
import math
import statistics
import struct
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import modding_read_dbdat as dbdat  # noqa: E402
import modding_varlen_rows as varlen  # noqa: E402

DAT_MAGIC = dbdat.DAT_MAGIC


def payload(db_dir: str | Path | None, archive: str, entry_name: str) -> bytes:
    """Decompress one named FMF member using the established read-only reader."""
    path, container, layout = dbdat._entries(db_dir, archive)
    entry = next((item for item in layout["entries"] if Path(item["path"]).name == entry_name), None)
    if entry is None:
        raise KeyError(f"{entry_name} is missing from {path.name}")
    return dbdat._decompress_entry(container, layout["data_base"], entry)


def fixed_table(raw: bytes, stride: int, *, header: int = 14, footer: int = 8) -> list[bytes]:
    if len(raw) < header + footer or raw[:6] != DAT_MAGIC:
        raise ValueError("invalid tad. fixed-table payload")
    count = struct.unpack_from("<I", raw, 8)[0]
    expected = header + count * stride + footer
    if len(raw) != expected:
        raise ValueError(f"fixed-table size mismatch: {len(raw)} != {expected}")
    return [raw[header + i * stride : header + (i + 1) * stride] for i in range(count)]


def byte_column_stats(rows: list[bytes]) -> list[dict[str, Any]]:
    if not rows:
        return []
    width = len(rows[0])
    if any(len(row) != width for row in rows):
        raise ValueError("byte-column stats require equal-width rows")
    result = []
    for offset in range(width):
        counts = collections.Counter(row[offset] for row in rows)
        result.append({
            "offset": offset,
            "unique_values": len(counts),
            "zero_rows": counts.get(0, 0),
            "min_u8": min(counts),
            "max_u8": max(counts),
            "top_u8": [[value, count] for value, count in counts.most_common(5)],
        })
    return result


def u16_column_stats(rows: list[bytes], offsets: list[int]) -> list[dict[str, Any]]:
    result = []
    for offset in offsets:
        values = [struct.unpack_from("<H", row, offset)[0] for row in rows]
        counts = collections.Counter(values)
        result.append({
            "offset": offset,
            "unique_values": len(counts),
            "zero_rows": counts.get(0, 0),
            "min_u16": min(values),
            "max_u16": max(values),
            "top_u16": [[value, count] for value, count in counts.most_common(5)],
        })
    return result


def u32_column_stats(rows: list[bytes], offsets: list[int]) -> list[dict[str, Any]]:
    result = []
    for offset in offsets:
        values = [struct.unpack_from("<I", row, offset)[0] for row in rows]
        counts = collections.Counter(values)
        result.append({
            "offset": offset,
            "unique_values": len(counts),
            "zero_rows": counts.get(0, 0),
            "min_u32": min(values),
            "max_u32": max(values),
            "top_u32": [[value, count] for value, count in counts.most_common(8)],
        })
    return result


def fixed_stride_framing_probe(
    raw: bytes, count: int, *, identity_offset: int, duni_offset: int,
    max_header: int = 256, max_footer: int = 256,
) -> dict[str, Any]:
    """Exhaust all small framing sizes and verify candidate row identity lanes."""
    candidates = []
    for header in range(max_header + 1):
        for footer in range(max_footer + 1):
            body = len(raw) - header - footer
            if body <= 0 or body % count:
                continue
            stride = body // count
            if identity_offset + 4 > stride or duni_offset + 8 > stride:
                continue
            rdui_matches = 0
            repeated_matches = 0
            unique_ids: set[int] = set()
            for index in range(count):
                start = header + index * stride
                rdui_matches += struct.unpack_from("<I", raw, start + identity_offset)[0] == index
                value = struct.unpack_from("<Q", raw, start + duni_offset)[0]
                repeated_matches += (value & 0xFFFFFFFF) == (value >> 32)
                unique_ids.add(value)
            candidates.append({
                "header_bytes": header,
                "footer_bytes": footer,
                "stride_bytes": stride,
                "rdui_equals_row_index": rdui_matches,
                "repeated_u32_duni": repeated_matches,
                "unique_duni": len(unique_ids),
            })
    accepted = [
        item for item in candidates
        if item["rdui_equals_row_index"] == count
        and item["repeated_u32_duni"] == count
        and item["unique_duni"] == count
    ]
    return {
        "search": f"all header/footer lengths 0..{max_header}/0..{max_footer}; exact size arithmetic",
        "arithmetic_candidates": len(candidates),
        "identity_consistent_candidates": accepted,
        "candidate_samples": candidates[:32],
    }


def decode_city_rows(raw: bytes) -> tuple[list[bytes], dict[str, Any]]:
    """Decode the fixed identity/coordinate substructure used by Scti joins."""
    rows = fixed_table(raw, 43)
    count = len(rows)
    rdui_ok = sum(struct.unpack_from("<I", row, 30)[0] == index for index, row in enumerate(rows))
    duni = [struct.unpack_from("<Q", row, 34)[0] for row in rows]
    repeated = sum((value & 0xFFFFFFFF) == (value >> 32) for value in duni)
    latlon_ok = sum(
        math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180
        for lat, lon in (struct.unpack_from("<ff", row, 1) for row in rows)
    )
    return rows, {
        "record_count": count,
        "stride_bytes": 43,
        "size_equation": f"14 + {count}*43 + 8",
        "rdui_at_30_equals_row_index": rdui_ok,
        "repeated_u32_duni_at_34": repeated,
        "unique_duni": len(set(duni)),
        "valid_lat_lon_at_1_5": latlon_ok,
    }


def _candidate_rows_for_payload(raw: bytes, team_values: set[int]) -> tuple[list[dict[str, Any]], int, int, list[dict[str, Any]], list[dict[str, Any]]]:
    """Apply the existing Club DUNI/name chain to one archive without calling it a full parser."""
    candidates = varlen._club_name_candidates(raw, team_values)
    anchors = varlen._increasing_anchor_sequence(candidates)
    rows: list[dict[str, Any]] = []
    first_length = struct.unpack_from("<I", raw, 40)[0] if len(raw) >= 48 else 0
    first_name = varlen._is_printable_name(raw, 44, first_length)
    if first_name:
        rows.append({
            "start_offset": 14,
            "identity_offset": 22,
            "dbid_candidate": struct.unpack_from("<I", raw, 14)[0],
            "name": first_name,
            "name_payload_offset": 44,
            "anchor_kind": "first-row special prefix",
        })
    for anchor in anchors:
        identity = anchor["selected_identity"]
        rows.append({
            "start_offset": identity["identity_offset"],
            "identity_offset": identity["identity_offset"],
            "dbid_candidate": identity["dbid_candidate"],
            "name": anchor["name"],
            "name_payload_offset": anchor["name_payload_offset"],
            "anchor_kind": "repeated-u32 DUNI/name/team-chain candidate",
        })
    rows.sort(key=lambda item: item["start_offset"])
    data_end = len(raw) - 8
    for index, row in enumerate(rows):
        row["candidate_order_index"] = index
        row["end_offset"] = rows[index + 1]["start_offset"] if index + 1 < len(rows) else data_end
        row["candidate_length"] = row["end_offset"] - row["start_offset"]
    return rows, len(candidates), len(anchors), candidates, anchors


def _strict_unselected_language_gap_probe(
    candidates: list[dict[str, Any]], anchors: list[dict[str, Any]], language_dbids_by_name: dict[str, set[int]]
) -> dict[str, Any]:
    selected_positions = {anchor["selected_identity"]["identity_offset"] for anchor in anchors}
    selected = sorted(
        (anchor["selected_identity"]["identity_offset"], anchor["selected_identity"]["dbid_candidate"], anchor["name"])
        for anchor in anchors
    )
    offsets = [item[0] for item in selected]
    unselected_count = 0
    language_key_matches = 0
    language_key_examples = []
    local_gap_matches = []
    for candidate in candidates:
        identity = varlen._choose_identity(candidate["options"])
        identity_offset = identity["identity_offset"]
        if identity_offset in selected_positions:
            continue
        unselected_count += 1
        normalized = _normalize_club_name(candidate["name"])
        language_dbids = language_dbids_by_name.get(normalized, set())
        if not language_dbids:
            continue
        dbid_candidate = identity["dbid_candidate"]
        matching_dbids = [
            dbid for dbid in language_dbids
            if dbid_candidate in (((dbid - 1) & 0xFFFFFFFF), (((dbid - 1) * 256) & 0xFFFFFFFF), dbid)
        ]
        if not matching_dbids:
            continue
        language_key_matches += 1
        index = bisect.bisect_left(offsets, identity_offset)
        previous = selected[index - 1] if index > 0 else None
        following = selected[index] if index < len(selected) else None
        example = {
            "identity_offset": identity_offset,
            "name": candidate["name"],
            "dbid_candidate": dbid_candidate,
            "matching_language_dbids": sorted(matching_dbids),
            "previous": {"name": previous[2], "dbid_candidate": previous[1]} if previous else None,
            "following": {"name": following[2], "dbid_candidate": following[1]} if following else None,
        }
        language_key_examples.append(example)
        if previous and following and previous[1] < dbid_candidate < following[1]:
            local_gap_matches.append({
                "name": candidate["name"],
                "dbid_candidate": dbid_candidate,
                "matching_language_dbids": sorted(matching_dbids),
                "previous": {"name": previous[2], "dbid_candidate": previous[1]},
                "following": {"name": following[2], "dbid_candidate": following[1]},
            })
    return {
        "unselected_printable_candidate_count": unselected_count,
        "unselected_candidates_matching_normalized_language_and_DUNI_key": language_key_matches,
        "language_key_candidate_examples": language_key_examples[:20],
        "unselected_candidates_filling_local_monotonic_DUNI_gap": len(local_gap_matches),
        "gap_matches": local_gap_matches[:20],
        "scope": "printable name candidates using the existing +39/+40 adjacent-DUNI scanner; non-printable candidates are reported separately",
    }


def _all_language_name_gap_probe(
    raw: bytes,
    team_values: set[int],
    language_dbids_by_name: dict[str, set[int]],
    anchors: list[dict[str, Any]],
) -> dict[str, Any]:
    """Sweep language-layer names against repeated DUNI at every nearby prefix distance."""
    selected = sorted(
        (anchor["selected_identity"]["identity_offset"], anchor["selected_identity"]["dbid_candidate"], anchor["name"])
        for anchor in anchors
    )
    offsets = [item[0] for item in selected]
    selected_positions = set(offsets)
    seen: set[tuple[int, int]] = set()
    language_name_occurrences = 0
    duni_language_candidates = 0
    unselected_candidates = 0
    local_gap_matches = []
    for length_offset in range(14, len(raw) - 4):
        byte_length = struct.unpack_from("<I", raw, length_offset)[0]
        if not 2 <= byte_length <= 128:
            continue
        name_offset = length_offset + 4
        if name_offset + byte_length > len(raw):
            continue
        try:
            name = raw[name_offset:name_offset + byte_length].decode("utf-8")
        except UnicodeDecodeError:
            continue
        normalized = _normalize_club_name(name)
        language_dbids = language_dbids_by_name.get(normalized, set())
        if not language_dbids:
            continue
        language_name_occurrences += 1
        for name_delta in range(8, 129):
            identity_offset = name_offset - name_delta
            if identity_offset < 14:
                continue
            duni = struct.unpack_from("<Q", raw, identity_offset)[0]
            low, high = duni & 0xFFFFFFFF, duni >> 32
            if low != high or duni not in team_values:
                continue
            matching_dbids = [
                dbid for dbid in language_dbids
                if low in (((dbid - 1) & 0xFFFFFFFF), (((dbid - 1) * 256) & 0xFFFFFFFF), dbid)
            ]
            key = (identity_offset, name_offset)
            if not matching_dbids or key in seen:
                continue
            seen.add(key)
            duni_language_candidates += 1
            if identity_offset in selected_positions:
                continue
            unselected_candidates += 1
            index = bisect.bisect_left(offsets, identity_offset)
            previous = selected[index - 1] if index else None
            following = selected[index] if index < len(selected) else None
            if previous and following and previous[1] < low < following[1]:
                local_gap_matches.append({
                    "identity_offset": identity_offset,
                    "name_payload_offset": name_offset,
                    "name_delta_from_identity": name_delta,
                    "name": name,
                    "normalized_name": normalized,
                    "printable": name.isprintable(),
                    "dbid_candidate": low,
                    "matching_language_dbids": sorted(matching_dbids),
                    "previous": {"name": previous[2], "dbid_candidate": previous[1]},
                    "following": {"name": following[2], "dbid_candidate": following[1]},
                })
    return {
        "name_delta_bytes_tested": [8, 128],
        "length_prefixed_language_name_occurrences": language_name_occurrences,
        "repeated_DUNI_team_language_key_candidates": duni_language_candidates,
        "unselected_language_DUNI_candidates": unselected_candidates,
        "unselected_candidates_filling_local_monotonic_DUNI_gap": len(local_gap_matches),
        "gap_matches": local_gap_matches[:20],
        "scope": "all decoded length-prefixed English club names and repeated-u32 DUNI/team pairs within 8..128 bytes; only candidates with language-key relation count",
    }


def _normalize_club_name(value: str) -> str:
    value = unicodedata.normalize("NFKC", value)
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Cf" and ch != "\u00ad")
    return " ".join(value.split()).casefold()


def _unicode_name_candidates_for_payload(
    raw: bytes, team_values: set[int], language_dbids_by_name: dict[str, set[int]]
) -> list[dict[str, Any]]:
    """Find non-printable UTF-8 Club names that normalize to a language-layer name."""
    found: dict[tuple[int, int], dict[str, Any]] = {}
    for length_offset in range(14, len(raw) - 4):
        byte_length = struct.unpack_from("<I", raw, length_offset)[0]
        if not 2 <= byte_length <= 128:
            continue
        name_offset = length_offset + 4
        if name_offset + byte_length > len(raw):
            continue
        try:
            name = raw[name_offset:name_offset + byte_length].decode("utf-8")
        except UnicodeDecodeError:
            continue
        if name.isprintable():
            continue
        normalized = _normalize_club_name(name)
        language_dbids = language_dbids_by_name.get(normalized, set())
        if not language_dbids:
            continue
        for name_delta in range(8, 129):
            identity_offset = name_offset - name_delta
            if identity_offset < 14 or identity_offset + 8 > len(raw):
                continue
            duni = struct.unpack_from("<Q", raw, identity_offset)[0]
            low, high = duni & 0xFFFFFFFF, duni >> 32
            if low != high or duni not in team_values:
                continue
            matching_dbids = [
                dbid for dbid in language_dbids
                if low in (((dbid - 1) & 0xFFFFFFFF), (((dbid - 1) * 256) & 0xFFFFFFFF), dbid)
            ]
            if not matching_dbids:
                continue
            found[(identity_offset, name_offset)] = {
                "start_offset": identity_offset,
                "identity_offset": identity_offset,
                "dbid_candidate": low,
                "name": name,
                "normalized_name": normalized,
                "name_payload_offset": name_offset,
                "name_delta": name_delta,
                "language_dbids": sorted(matching_dbids),
                "anchor_kind": "non-printable UTF-8 name normalized to language layer + repeated-u32 DUNI/team candidate",
            }
    return sorted(found.values(), key=lambda item: item["start_offset"])


def _ordinal_starts(
    raw: bytes, count: int, *, client_year_signature: bool = False
) -> tuple[list[int], list[dict[str, int]]]:
    """Find ordered u32 ordinals; client extra_3 can disambiguate with Cyfn@+4."""
    starts: list[int] = []
    rejected: list[dict[str, int]] = []
    cursor = 12
    for ordinal in range(count):
        marker = struct.pack("<I", ordinal)
        position = raw.find(marker, cursor)
        while position >= 0:
            if not client_year_signature:
                break
            if position + 6 > len(raw):
                position = -1
                break
            year = struct.unpack_from("<H", raw, position + 4)[0]
            if year == 0 or year == 0xFFFF or 1800 <= year <= 2100:
                break
            rejected.append({"ordinal": ordinal, "position": position, "u16_at_plus_4": year})
            position = raw.find(marker, position + 1)
        if position < 0:
            break
        starts.append(position)
        cursor = position + 4
    return starts, rejected


def _row_length_stats(raw: bytes, starts: list[int]) -> dict[str, Any]:
    if not starts:
        return {"rows": 0, "strictly_increasing": False}
    ends = starts[1:] + [len(raw)]
    lengths = [end - start for start, end in zip(starts, ends)]
    return {
        "rows": len(starts),
        "strictly_increasing": all(a < b for a, b in zip(starts, starts[1:])),
        "min_bytes": min(lengths),
        "median_bytes": statistics.median(lengths),
        "mean_bytes": round(statistics.mean(lengths), 4),
        "max_bytes": max(lengths),
        "last_row_bytes_to_eof": lengths[-1],
        "unconsumed_tail_bytes": len(raw) - (starts[-1] + lengths[-1]),
    }


def _extra3_route_probes(raw: bytes, count: int) -> dict[str, Any]:
    """Record the three required table_extra_3 layout routes with counterexamples."""
    first_u32 = [struct.unpack_from("<I", raw, 12 + 4 * i)[0] for i in range(8)]
    first_u64 = [struct.unpack_from("<Q", raw, 12 + 8 * i)[0] for i in range(8)]
    offset_candidates = []
    for offset in range(12, min(65, len(raw) - 4 * 8), 2):
        values = [struct.unpack_from("<I", raw, offset + 4 * i)[0] for i in range(8)]
        if all(a < b for a, b in zip(values, values[1:])) and values[-1] < len(raw):
            offset_candidates.append({"offset": offset, "first_values": values})
    length_sums: dict[str, Any] = {}
    for width, fmt in ((2, "<H"), (4, "<I")):
        end = 12 + count * width
        if end > len(raw):
            length_sums[str(width)] = {"fits": False}
            continue
        total = sum(struct.unpack_from(fmt, raw, 12 + width * i)[0] for i in range(count))
        length_sums[str(width)] = {
            "fits": True,
            "sum": total,
            "body_bytes": len(raw) - 12,
            "all_positive_and_bounded": all(
                0 < struct.unpack_from(fmt, raw, 12 + width * i)[0] <= len(raw) - 12
                for i in range(count)
            ),
            "sum_matches_body": total == len(raw) - 12,
        }
    stride_candidates = []
    for header in range(257):
        for footer in range(257):
            body = len(raw) - header - footer
            if body > 0 and body % count == 0:
                stride_candidates.append({
                    "header_bytes": header,
                    "footer_bytes": footer,
                    "stride_bytes": body // count,
                })
    return {
        "offset_length_index_route": {
            "status": "falsified for simple offset/length arrays",
            "first_u32_at_body": first_u32,
            "first_u32_strictly_increasing": all(a < b for a, b in zip(first_u32, first_u32[1:])),
            "first_u64_at_body": first_u64,
            "monotonic_u32_arrays_at_offsets_12_to_64_step_2": offset_candidates,
            "length_array_tests": length_sums,
            "counterexample": "body begins with non-monotone values; neither u16 nor u32 count-length array sums to the body",
        },
        "fixed_stride_route": {
            "status": "falsified",
            "search": "all exact header/footer sizes 0..256 bytes",
            "arithmetic_candidates": stride_candidates,
            "body_after_12_div_count": [len(raw) - 12, (len(raw) - 12) / count],
        },
        "template_ordinal_route": {
            "status": "client boundaries recovered with ordinal+Cyfn domain; server boundaries cross-checked by the same ordinal and matching client Cyfn values",
            "record_count": count,
            "ordinal_tags_required": "0..count-1",
            "template_anchor": "client extra_3 u32 ordinal + Cyfn candidate u16 at +4; server has repeated 00 6c 07 01 (1900) template bytes",
        },
    }


def analyze_extra3(db_dir: str | Path | None = None) -> dict[str, Any]:
    client = payload(db_dir, "client_db.dat", "table_extra_3.dat")
    server = payload(db_dir, "server_db.dat", "table_extra_3.dat")
    main_client = payload(db_dir, "client_db.dat", "table_3.dat")
    main_server = payload(db_dir, "server_db.dat", "table_3.dat")
    count = struct.unpack_from("<I", client, 8)[0]
    if struct.unpack_from("<I", server, 8)[0] != count:
        raise ValueError("client/server table_extra_3 counts differ")
    client_starts, rejected = _ordinal_starts(client, count, client_year_signature=True)
    client_greedy, _ = _ordinal_starts(client, count)
    server_starts, _ = _ordinal_starts(server, count)
    client_lengths = _row_length_stats(client, client_starts)
    server_lengths = _row_length_stats(server, server_starts)
    valid_years = [
        struct.unpack_from("<H", client, start + 4)[0]
        for start in client_starts
        if start + 6 <= len(client)
    ]
    year_counts = collections.Counter(
        "year" if 1800 <= year <= 2100 else "null"
        for year in valid_years
    )
    server_year_cross_checks = 0
    server_year_total = 0
    server_year_offsets: collections.Counter[int] = collections.Counter()
    for ordinal, start in enumerate(client_starts):
        year = struct.unpack_from("<H", client, start + 4)[0]
        if not 1800 <= year <= 2100 or ordinal >= len(server_starts):
            continue
        server_year_total += 1
        server_end = server_starts[ordinal + 1] if ordinal + 1 < len(server_starts) else len(server)
        server_row = server[server_starts[ordinal] : server_end]
        found_at = server_row.find(struct.pack("<H", year), 4)
        if found_at >= 0:
            server_year_cross_checks += 1
            server_year_offsets[found_at] += 1
    terminal_rows = []
    terminal_client_raw: list[bytes] = []
    terminal_server_raw: list[bytes] = []
    for ordinal in range(max(0, count - 9), count):
        client_start = client_starts[ordinal]
        client_end = client_starts[ordinal + 1] if ordinal + 1 < count else len(client)
        server_start = server_starts[ordinal]
        server_end = server_starts[ordinal + 1] if ordinal + 1 < count else len(server)
        client_row = client[client_start:client_end]
        server_row = server[server_start:server_end]
        terminal_client_raw.append(client_row)
        terminal_server_raw.append(server_row)
        terminal_rows.append({
            "ordinal": ordinal,
            "client_bytes": len(client_row),
            "client_Cyfn_u16": struct.unpack_from("<H", client_row, 4)[0],
            "server_bytes": len(server_row),
            "client_length_prefixed_strings": len(varlen._strings_in_row(client_row)),
            "server_length_prefixed_strings": len(varlen._strings_in_row(server_row)),
        })
    return {
        "table_id": "extra_3",
        "entity": "club auxiliary rows",
        "evidence_level": "L1 ordinal/row-shape; L2 Cyfn on named club anchors; no L4",
        "model": {
            "kind": "ordinal_tagged_variable_rows",
            "record_count": count,
            "client_payload_bytes": len(client),
            "server_payload_bytes": len(server),
            "client_count_matches_table_3": count == struct.unpack_from("<I", main_client, 8)[0],
            "server_count_matches_table_3": count == struct.unpack_from("<I", main_server, 8)[0],
            "client_first_row_offset": client_starts[0] if client_starts else None,
            "server_first_row_offset": server_starts[0] if server_starts else None,
        },
        "boundary_validation": {
            "client_ordinal_year_signature": {
                **client_lengths,
                "all_ordinals_0_to_count_minus_1": len(client_starts) == count,
                "valid_year_or_null_at_plus_4": dict(year_counts),
                "greedy_ordinal_positions_rejected_by_signature": len(rejected),
                "corrected_positions_vs_greedy": sum(
                    left != right for left, right in zip(client_starts, client_greedy)
                ),
                "rejected_greedy_samples": rejected[:16],
            },
            "server_ordinal_sequence": {
                **server_lengths,
                "all_ordinals_0_to_count_minus_1": len(server_starts) == count,
                "client_Cyfn_value_found_in_same_ordinal_server_row": server_year_cross_checks,
                "nonzero_client_Cyfn_rows_checked": server_year_total,
                "most_common_server_offsets_for_matching_Cyfn": server_year_offsets.most_common(12),
                "retained_caveat": "server row starts use the complete ordered ordinal scan; 5-byte minimum records are retained rather than rejected solely by size",
            },
        },
        "route_tests": {
            "client": _extra3_route_probes(client, count),
            "server": _extra3_route_probes(server, count),
        },
        "terminal_records": {
            "rows": terminal_rows,
            "tail_template_probe": {
                "client_suffix_after_ordinal_and_Cyfn_is_constant": (
                    len({row[6:] for row in terminal_client_raw}) == 1
                ),
                "client_suffix_after_ordinal_and_Cyfn_sha256": (
                    hashlib.sha256(terminal_client_raw[0][6:]).hexdigest() if terminal_client_raw else None
                ),
                "client_suffix_after_ordinal_and_Cyfn_hex": terminal_client_raw[0][6:].hex() if terminal_client_raw else None,
                "server_body_bytes_after_ordinal": max(0, min((len(row) for row in terminal_server_raw), default=4) - 4),
                "server_varying_byte_offsets": [
                    offset for offset in range(4, min((len(row) for row in terminal_server_raw), default=4))
                    if len({row[offset] for row in terminal_server_raw}) > 1
                ],
                "server_fixed_byte_positions_after_ordinal": (
                    sum(1 for offset in range(4, min((len(row) for row in terminal_server_raw), default=4))
                        if len({row[offset] for row in terminal_server_raw}) == 1)
                ),
                "server_per_position_distinct_value_counts": dict(collections.Counter(
                    len({row[offset] for row in terminal_server_raw})
                    for offset in range(4, min((len(row) for row in terminal_server_raw), default=4))
                )),
                "interpretation": "template-shape diagnostic only; does not identify any Club or name these varying slots",
            },
            "terminal_rows_have_no_client_inline_strings": all(
                item["client_length_prefixed_strings"] == 0 for item in terminal_rows
            ),
            "terminal_rows_have_no_server_inline_strings": all(
                item["server_length_prefixed_strings"] == 0 for item in terminal_rows
            ),
        },
        "negative_results": [
            "Simple offset/length arrays and fixed stride were exhaustively falsified by the route probes.",
            "The old greedy ordinal scan can select row-internal false markers; client boundaries were reselected using ordinal + Cyfn-domain validation, and the corrections are retained.",
            "The server ordinal scan is independently cross-checked against same-ordinal client Cyfn values; residual rows without Cyfn do not provide that secondary check.",
            "No server-side schema field beyond the ordinal/template and cross-checked Cyfn occurrences is named.",
        ],
        "source_payload_sha256": {
            "client": hashlib.sha256(client).hexdigest(),
            "server": hashlib.sha256(server).hexdigest(),
        },
    }


def analyze_table3(db_dir: str | Path | None = None) -> dict[str, Any]:
    client = payload(db_dir, "client_db.dat", "table_3.dat")
    server = payload(db_dir, "server_db.dat", "table_3.dat")
    table24 = payload(db_dir, "server_db.dat", "table_24.dat")
    client_extra = payload(db_dir, "client_db.dat", "table_extra_3.dat")
    server_extra = payload(db_dir, "server_db.dat", "table_extra_3.dat")
    server_extra_count = struct.unpack_from("<I", server_extra, 8)[0]
    server_extra_starts, _ = _ordinal_starts(server_extra, server_extra_count)
    team_values = varlen._team_duni_values(table24)
    client_rows, client_name_candidates, client_chain, client_strict_candidates, client_strict_anchors = _candidate_rows_for_payload(
        client, team_values
    )
    server_rows, server_name_candidates, server_chain, server_strict_candidates, server_strict_anchors = _candidate_rows_for_payload(
        server, team_values
    )
    count = struct.unpack_from("<I", server, 8)[0]
    if struct.unpack_from("<I", client, 8)[0] != count:
        raise ValueError("client/server table_3 counts differ")
    if len(client_rows) != len(server_rows):
        raise ValueError("client/server table_3 candidate row counts differ")
    client_extra_starts, _ = _ordinal_starts(client_extra, count, client_year_signature=True)
    client_extra_greedy, _ = _ordinal_starts(client_extra, count)

    try:
        import modding_db_names as db_names
    except ImportError:
        db_names = None
    name_index = None
    club_lang_by_name: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    normalized_club_name_dbids: dict[str, set[int]] = collections.defaultdict(set)
    english_primary_name_byte_lengths: list[int] = []
    city_lang_by_dbid: dict[int, str] = {}
    nation_by_ordinal: dict[int, str] = {}
    if db_names is not None:
        name_index = db_names.DatabaseNameIndex()
        for layer in (name_index.update_layer, name_index.base_layer):
            if layer is None:
                continue
            for item in layer.rows_for(8, 3):
                if item.get("primary"):
                    club_lang_by_name[item["primary"].casefold()].append(item)
                    normalized_club_name_dbids[_normalize_club_name(item["primary"])].add(item["dbid"])
                    english_primary_name_byte_lengths.append(len(item["primary"].encode("utf-8")))
            for item in layer.rows_for(8, 2):
                if item.get("primary"):
                    city_lang_by_dbid[item["dbid"]] = item["primary"]
        for ordinal, item in enumerate(name_index.base_layer.rows_for(8, 9)):
            if item.get("primary"):
                nation_by_ordinal[ordinal] = item["primary"]

    client_all_language_gap_probe = _all_language_name_gap_probe(
        client, team_values, normalized_club_name_dbids, client_strict_anchors
    )
    server_all_language_gap_probe = _all_language_name_gap_probe(
        server, team_values, normalized_club_name_dbids, server_strict_anchors
    )
    client_unselected_gap_probe = _strict_unselected_language_gap_probe(
        client_strict_candidates, client_strict_anchors, normalized_club_name_dbids
    )
    server_unselected_gap_probe = _strict_unselected_language_gap_probe(
        server_strict_candidates, server_strict_anchors, normalized_club_name_dbids
    )
    client_unicode_candidates = _unicode_name_candidates_for_payload(
        client, team_values, normalized_club_name_dbids
    )
    server_unicode_candidates = _unicode_name_candidates_for_payload(
        server, team_values, normalized_club_name_dbids
    )

    def has_monotonic_neighbors(rows: list[dict[str, Any]], candidate: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
        previous = next((row for row in reversed(rows) if row["start_offset"] < candidate["start_offset"]), None)
        following = next((row for row in rows if row["start_offset"] > candidate["start_offset"]), None)
        valid = (
            previous is not None and following is not None
            and previous["dbid_candidate"] < candidate["dbid_candidate"] < following["dbid_candidate"]
        )
        return valid, {
            "previous": {"name": previous["name"], "dbid_candidate": previous["dbid_candidate"]} if previous else None,
            "following": {"name": following["name"], "dbid_candidate": following["dbid_candidate"]} if following else None,
        }

    client_hidden_by_name = collections.defaultdict(list)
    server_hidden_by_name = collections.defaultdict(list)
    for candidate in client_unicode_candidates:
        client_hidden_by_name[candidate["normalized_name"]].append(candidate)
    for candidate in server_unicode_candidates:
        server_hidden_by_name[candidate["normalized_name"]].append(candidate)
    unicode_name_recoveries = []
    for normalized in sorted(client_hidden_by_name.keys() & server_hidden_by_name.keys()):
        if len(client_hidden_by_name[normalized]) != 1 or len(server_hidden_by_name[normalized]) != 1:
            continue
        c_hidden = client_hidden_by_name[normalized][0]
        s_hidden = server_hidden_by_name[normalized][0]
        if (
            c_hidden["dbid_candidate"] != s_hidden["dbid_candidate"]
            or c_hidden["language_dbids"] != s_hidden["language_dbids"]
            or c_hidden["name"] != s_hidden["name"]
        ):
            continue
        c_ordered, c_neighbors = has_monotonic_neighbors(client_rows, c_hidden)
        s_ordered, s_neighbors = has_monotonic_neighbors(server_rows, s_hidden)
        if not (c_ordered and s_ordered):
            continue
        client_rows.append(c_hidden)
        server_rows.append(s_hidden)
        unicode_name_recoveries.append({
            "name": c_hidden["name"],
            "normalized_name": normalized,
            "dbid_candidate": c_hidden["dbid_candidate"],
            "language_dbids": c_hidden["language_dbids"],
            "client_identity_offset": c_hidden["identity_offset"],
            "server_identity_offset": s_hidden["identity_offset"],
            "client_name_payload_offset": c_hidden["name_payload_offset"],
            "server_name_payload_offset": s_hidden["name_payload_offset"],
            "client_name_delta_from_identity": c_hidden["name_delta"],
            "server_name_delta_from_identity": s_hidden["name_delta"],
            "between_adjacent_DUNI_candidates": True,
            "client_neighbors": c_neighbors,
            "server_neighbors": s_neighbors,
            "confidence": "cross-archive candidate anchor; normalized name and key-1 identity fill a monotonic DUNI gap; not a generic serializer proof",
        })
    for rows, raw in ((client_rows, client), (server_rows, server)):
        rows.sort(key=lambda row: row["start_offset"])
        data_end = len(raw) - 8
        for index, row in enumerate(rows):
            row["candidate_order_index"] = index
            row["end_offset"] = rows[index + 1]["start_offset"] if index + 1 < len(rows) else data_end
            row["candidate_length"] = row["end_offset"] - row["start_offset"]
    for recovery in unicode_name_recoveries:
        client_row = next(row for row in client_rows if row["start_offset"] == recovery["client_identity_offset"])
        server_row = next(row for row in server_rows if row["start_offset"] == recovery["server_identity_offset"])
        ordinal = client_row["candidate_order_index"]
        recovery["candidate_order_index"] = ordinal
        if ordinal < len(client_extra_starts) and ordinal < len(server_extra_starts):
            recovery["client_extra3_u16_at_plus_4"] = struct.unpack_from("<H", client_extra, client_extra_starts[ordinal] + 4)[0]
            recovery["server_extra3_u16_at_plus_4"] = struct.unpack_from("<H", server_extra, server_extra_starts[ordinal] + 4)[0]
        recovery["server_candidate_order_index"] = server_row["candidate_order_index"]
    client_chain += len(unicode_name_recoveries)
    server_chain += len(unicode_name_recoveries)
    recovery_keys = {
        (_normalize_club_name(item["name"]), item["dbid_candidate"])
        for item in unicode_name_recoveries
    }
    broad_gap_recovery_crosscheck = {
        "client_matches_recoveries": {
            (_normalize_club_name(item["name"]), item["dbid_candidate"])
            for item in client_all_language_gap_probe["gap_matches"]
        } == recovery_keys,
        "server_matches_recoveries": {
            (_normalize_club_name(item["name"]), item["dbid_candidate"])
            for item in server_all_language_gap_probe["gap_matches"]
        } == recovery_keys,
    }
    if len(client_rows) != len(server_rows):
        raise ValueError("client/server table_3 candidate row counts differ after Unicode recovery")

    city_rows, _ = decode_city_rows(payload(db_dir, "client_db.dat", "table_2.dat"))
    city_row_names: dict[int, str] = {}
    for city_index, city_row in enumerate(city_rows):
        duni = struct.unpack_from("<Q", city_row, 34)[0]
        city_row_names[city_index] = city_lang_by_dbid.get(duni & 0xFFFFFFFF, "")

    by_name: dict[str, dict[str, Any]] = {}
    for row in client_rows:
        by_name.setdefault(row["name"].casefold(), row)
        by_name.setdefault(_normalize_club_name(row["name"]), row)
    raw_stats = {key: collections.Counter() for key in ("Cext_slot_u8", "PLgn_slot_u16", "Cedp_slot_u8")}
    cedp_one_samples: list[str] = []
    invalid_city_offsets = 0
    for row in client_rows:
        start, end = row["start_offset"], row["end_offset"]
        raw_row = client[start:end]
        city_offset = row["name_payload_offset"] - start - 14
        if city_offset < 0 or city_offset + 8 > len(raw_row):
            invalid_city_offsets += 1
            continue
        raw_stats["Cext_slot_u8"][raw_row[city_offset + 4]] += 1
        raw_stats["PLgn_slot_u16"][struct.unpack_from("<H", raw_row, city_offset + 5)[0]] += 1
        cedp_value = raw_row[city_offset + 7]
        raw_stats["Cedp_slot_u8"][cedp_value] += 1
        if cedp_value == 1 and len(cedp_one_samples) < 12:
            cedp_one_samples.append(row["name"])

    ccty_expected = {
        "Liverpool": "Liverpool",
        "Manchester City": "Manchester",
        "Arsenal": "London",
        "Chelsea": "London",
        "Cardiff City": "Cardiff",
        "FC Vaduz": "Vaduz",
        "F.C. Andorra": "Andorra la Vella",
        "Wellington Phoenix Football Club": "Wellington",
        "Derry City": "Londonderry",
        "FC Bayern München": "München",
        "Paris Saint-Germain": "Paris",
        "Shanghai Port": "Shanghai",
    }
    ccty_checks = []
    for club, expected_city in ccty_expected.items():
        row = by_name.get(club.casefold())
        if row is None:
            ccty_checks.append({"club": club, "found": False})
            continue
        start = row["start_offset"]
        city_offset = row["name_payload_offset"] - start - 14
        city_ref = struct.unpack_from("<I", client, start + city_offset)[0]
        city_name = city_row_names.get(city_ref, "") if city_ref != 0xFFFFFFFF else None
        ccty_checks.append({
            "club": club,
            "candidate_order_index": row["candidate_order_index"],
            "city_rdui_candidate": city_ref,
            "city_name_from_table2_and_english_language": city_name,
            "expected_city": expected_city,
            "matched": city_name.casefold() == expected_city.casefold() if city_name else False,
            "client_table3_relative_offset": city_offset,
        })

    short_name_checks = []
    for club in (
        "Liverpool", "Manchester City", "Arsenal", "Chelsea", "FC Bayern München",
        "Barcelona", "Juventus", "Paris Saint-Germain", "Newcastle United",
        "Tottenham Hotspur", "Borussia Dortmund", "AFC Ajax",
        "FC Internazionale Milano", "Associazione Calcio Milan",
    ):
        row = by_name.get(club.casefold())
        lang_items = club_lang_by_name.get(club.casefold(), [])
        if row is None or not lang_items:
            short_name_checks.append({"club": club, "found": False})
            continue
        start, end = row["start_offset"], row["end_offset"]
        strings = varlen._strings_in_row(client[start:end])
        language_short = next((
            f["text"] for f in lang_items[0].get("fields", [])
            if f.get("slot") == 2 and f.get("kind") == "str"
        ), None)
        observed_short = strings[1]["value"] if len(strings) >= 2 else None
        short_name_checks.append({
            "club": club,
            "candidate_order_index": row["candidate_order_index"],
            "inline_second_string": observed_short,
            "english_language_slot_2": language_short,
            "matched": observed_short == language_short if language_short is not None else False,
        })

    nation_expectations = {
        "Cardiff City": (139, 175, 139),
        "FC Vaduz": (172, 152, 152),
        "F.C. Andorra": (170, 127, 170),
        "Wellington Phoenix Football Club": (177, 180, 177),
        "Derry City": (163, 159, 163),
    }
    nation_checks = []
    for club, expected in nation_expectations.items():
        row = by_name.get(club.casefold())
        if row is None:
            nation_checks.append({"club": club, "found": False})
            continue
        start = row["start_offset"]
        observed = [struct.unpack_from("<I", client, start + offset)[0] for offset in (10, 18, 22)]
        nation_checks.append({
            "club": club,
            "candidate_order_index": row["candidate_order_index"],
            "candidate_prefix_offsets": {"Cnti": 10, "Cbni": 18, "Cccn": 22},
            "observed_ordinals": observed,
            "nation_names": [nation_by_ordinal.get(value) for value in observed],
            "expected_ordinals": list(expected),
            "matched": tuple(observed) == expected,
        })

    cyfn_expected = {
        "Liverpool": 1892,
        "Manchester City": 1880,
        "Arsenal": 1886,
        "Chelsea": 1905,
        "FC Bayern München": 1900,
        "Barcelona": 1899,
        "Juventus": 1897,
        "Paris Saint-Germain": 1970,
        "Newcastle United": 1892,
        "Tottenham Hotspur": 1882,
        "Borussia Dortmund": 1909,
        "AFC Ajax": 1900,
        "FC Internazionale Milano": 1908,
        "Associazione Calcio Milan": 1899,
    }
    cyfn_checks = []
    for club, expected_year in cyfn_expected.items():
        row = by_name.get(club.casefold())
        if row is None or row["candidate_order_index"] >= len(client_extra_starts):
            cyfn_checks.append({"club": club, "found": False})
            continue
        ordinal = row["candidate_order_index"]
        observed = struct.unpack_from("<H", client_extra, client_extra_starts[ordinal] + 4)[0]
        cyfn_checks.append({
            "club": club,
            "candidate_order_index": ordinal,
            "client_extra_3_u16_at_row_plus_4": observed,
            "external_year_anchor": expected_year,
            "matched": observed == expected_year,
            "note": "Manchester City origin is often dated 1880; the database stores 1894 (formal club formation), retained as a convention mismatch." if club == "Manchester City" and observed != expected_year else None,
        })

    color_anchors = {
        "Liverpool": (0xC8, 0x10, 0x2E),
        "Manchester City": (0x6C, 0xAB, 0xDD),
        "Arsenal": (0xEF, 0x01, 0x07),
        "Chelsea": (0x03, 0x46, 0x94),
    }
    color_probe = []
    csti_probe = []
    stadium_anchors = {
        "Dalian Yifang": (18602, 23226089),
        "Dalian Chaoyue": (2112, 131141),
        "Liverpool": (67, 676),
        "Manchester City": (7716, 5114325),
        "Arsenal": (7718, 5114336),
        "Chelsea": (27, 630),
        "FC Bayern München": (12048, 8700726),
        "Newcastle United": (79, 688),
        "Borussia Dortmund": (642, 1293),
    }
    for club, rgb in color_anchors.items():
        row = by_name.get(club.casefold())
        if row is None:
            continue
        ordinal = row["candidate_order_index"]
        client_start, client_end = row["start_offset"], row["end_offset"]
        server_row = server_rows[ordinal]
        client_extra_end = client_extra_starts[ordinal + 1] if ordinal + 1 < len(client_extra_starts) else len(client_extra)
        server_extra_end = server_extra_starts[ordinal + 1] if ordinal + 1 < len(server_extra_starts) else len(server_extra)
        sources = {
            "client_table3": client[client_start:client_end],
            "server_table3": server[server_row["start_offset"]:server_row["end_offset"]],
            "client_extra3": client_extra[client_extra_starts[ordinal]:client_extra_end],
            "server_extra3": server_extra[server_extra_starts[ordinal]:server_extra_end],
        }
        patterns = {
            bytes(rgb), bytes(rgb[::-1]), bytes((0, *rgb)), bytes((*rgb, 0)),
            bytes((0xFF, *rgb)), bytes((*rgb, 0xFF)),
        }
        color_probe.append({
            "club": club,
            "rgb_anchor": list(rgb),
            "literal_pattern_occurrences": {
                source: sum(data.count(pattern) for pattern in patterns)
                for source, data in sources.items()
            },
        })
    for club, (stadium_rdui, stadium_dbid) in stadium_anchors.items():
        row = by_name.get(club.casefold())
        if row is None:
            continue
        ordinal = row["candidate_order_index"]
        client_end = row["end_offset"]
        server_row = server_rows[ordinal]
        client_extra_end = client_extra_starts[ordinal + 1] if ordinal + 1 < len(client_extra_starts) else len(client_extra)
        server_extra_end = server_extra_starts[ordinal + 1] if ordinal + 1 < len(server_extra_starts) else len(server_extra)
        sources = {
            "client_table3": client[row["start_offset"]:client_end],
            "server_table3": server[server_row["start_offset"]:server_row["end_offset"]],
            "client_extra3": client_extra[client_extra_starts[ordinal]:client_extra_end],
            "server_extra3": server_extra[server_extra_starts[ordinal]:server_extra_end],
        }
        duni = struct.pack("<II", stadium_dbid, stadium_dbid)
        rdui_hit_offsets = {
            source: [
                off for off in range(max(0, len(data) - 3))
                if struct.unpack_from("<I", data, off)[0] == stadium_rdui
            ]
            for source, data in sources.items()
        }
        csti_probe.append({
            "club": club,
            "candidate_order_index": ordinal,
            "team_Tsti_rdui": stadium_rdui,
            "table21_stadium_dbid": stadium_dbid,
            "raw_rdui_occurrences": {source: len(offsets) for source, offsets in rdui_hit_offsets.items()},
            "raw_rdui_hit_offsets": rdui_hit_offsets,
            "single_u32_stadium_DBID_occurrences": {
                source: data.count(struct.pack("<I", stadium_dbid))
                for source, data in sources.items()
            },
            "repeated_stadium_DUNI_occurrences": {
                source: data.count(duni) for source, data in sources.items()
            },
        })

    coordinate_probe = []
    coordinate_anchors = list(ccty_expected) + [
        "Barcelona", "Juventus", "Newcastle United", "Tottenham Hotspur",
        "Borussia Dortmund", "AFC Ajax", "FC Internazionale Milano",
        "Associazione Calcio Milan", "Dalian Yifang", "Dalian Chaoyue",
    ]
    for club in dict.fromkeys(coordinate_anchors):
        row = by_name.get(club.casefold())
        if row is None:
            continue
        ordinal = row["candidate_order_index"]
        city_offset = row["name_payload_offset"] - row["start_offset"] - 14
        if city_offset < 0 or city_offset + 4 > row["candidate_length"]:
            continue
        city_rdui = struct.unpack_from("<I", client, row["start_offset"] + city_offset)[0]
        if city_rdui >= len(city_rows):
            continue
        latitude, longitude = struct.unpack_from("<ff", city_rows[city_rdui], 1)
        server_row = server_rows[ordinal]
        client_extra_end = client_extra_starts[ordinal + 1] if ordinal + 1 < len(client_extra_starts) else len(client_extra)
        server_extra_end = server_extra_starts[ordinal + 1] if ordinal + 1 < len(server_extra_starts) else len(server_extra)
        sources = {
            "client_table3": client[row["start_offset"]:row["end_offset"]],
            "server_table3": server[server_row["start_offset"]:server_row["end_offset"]],
            "client_extra3": client_extra[client_extra_starts[ordinal]:client_extra_end],
            "server_extra3": server_extra[server_extra_starts[ordinal]:server_extra_end],
        }
        latitude_bytes = struct.pack("<f", latitude)
        longitude_bytes = struct.pack("<f", longitude)
        coordinate_probe.append({
            "club": club,
            "candidate_order_index": ordinal,
            "city_rdui": city_rdui,
            "city_latitude_longitude": [latitude, longitude],
            "exact_f32_coordinate_occurrences": {
                source: {
                    "latitude": data.count(latitude_bytes),
                    "longitude": data.count(longitude_bytes),
                }
                for source, data in sources.items()
            },
        })

    reputation_anchors = [
        "Liverpool", "Manchester City", "Arsenal", "Chelsea", "FC Bayern München",
        "Juventus", "Tottenham Hotspur", "Borussia Dortmund", "Newcastle United",
        "AFC Ajax", "FC Internazionale Milano", "Associazione Calcio Milan",
    ]
    reputation_records: dict[str, list[tuple[bytes, int, int]]] = collections.defaultdict(list)
    reputation_reference = []
    for club in reputation_anchors:
        row = by_name.get(club.casefold())
        if row is None:
            continue
        duni = struct.pack("<II", row["dbid_candidate"], row["dbid_candidate"])
        team_offset = table24.find(duni)
        if team_offset < 0 or team_offset + 14 > len(table24):
            continue
        team_value = struct.unpack_from("<H", table24, team_offset + 12)[0]
        ordinal = row["candidate_order_index"]
        client_row = client_rows[ordinal]
        client_data = client[client_row["start_offset"]:client_row["end_offset"]]
        server_row = server_rows[ordinal]
        server_data = server[server_row["start_offset"]:server_row["end_offset"]]
        strings = varlen._strings_in_row(server_data)
        primary_end = strings[0]["relative_payload_offset"] + strings[0]["byte_length"] if strings else 0
        short_end = strings[1]["relative_payload_offset"] + strings[1]["byte_length"] if len(strings) > 1 else primary_end
        client_extra_end = client_extra_starts[ordinal + 1] if ordinal + 1 < len(client_extra_starts) else len(client_extra)
        server_extra_end = server_extra_starts[ordinal + 1] if ordinal + 1 < len(server_extra_starts) else len(server_extra)
        reputation_records["client_table3"].append((client_data, primary_end, short_end))
        reputation_records["server_table3"].append((server_data, primary_end, short_end))
        reputation_records["client_extra3"].append((client_extra[client_extra_starts[ordinal]:client_extra_end], 0, 0))
        reputation_records["server_extra3"].append((server_extra[server_extra_starts[ordinal]:server_extra_end], 0, 0))
        reputation_reference.append({
            "club": club,
            "candidate_order_index": ordinal,
            "table24_u16_at_DUNI_plus_12": team_value,
            "interpretation": "exploratory Team.Reputation ranking proxy; the raw slot itself is not independently established",
        })

    def _ranks(values: list[int]) -> list[float]:
        order = sorted(range(len(values)), key=lambda index: values[index])
        ranks = [0.0] * len(values)
        start = 0
        while start < len(order):
            end = start + 1
            while end < len(order) and values[order[end]] == values[order[start]]:
                end += 1
            rank = (start + end + 1) / 2
            for index in order[start:end]:
                ranks[index] = rank
            start = end
        return ranks

    def _spearman(values: list[int], reference: list[int]) -> float:
        left, right = _ranks(values), _ranks(reference)
        left_mean, right_mean = sum(left) / len(left), sum(right) / len(right)
        denominator = math.sqrt(
            sum((value - left_mean) ** 2 for value in left)
            * sum((value - right_mean) ** 2 for value in right)
        )
        return (
            sum((a - left_mean) * (b - right_mean) for a, b in zip(left, right)) / denominator
            if denominator else 0.0
        )

    reputation_rank_scan = []
    reference_values = [item["table24_u16_at_DUNI_plus_12"] for item in reputation_reference]
    scan_sources = ("client_table3", "server_table3", "client_extra3", "server_extra3")
    for source in scan_sources:
        records = reputation_records[source]
        if len(records) != len(reference_values) or not records:
            continue
        bases = (("row_start", 0), ("primary_name_end", 1), ("short_name_end", 2)) if source.endswith("table3") else (("row_start", 0),)
        candidates = []
        tested_offsets = 0
        for basis_name, basis_index in bases:
            max_offset = min(len(data) - (0, primary, short)[basis_index] for data, primary, short in records)
            for width, fmt in ((2, "<H"), (4, "<I")):
                for offset in range(max(0, max_offset - width + 1)):
                    values = [
                        struct.unpack_from(fmt, data, (0, primary, short)[basis_index] + offset)[0]
                        for data, primary, short in records
                    ]
                    tested_offsets += 1
                    if max(values) > 10000 or sum(value != 0 for value in values) < 8 or len(set(values)) < 7:
                        continue
                    candidates.append({
                        "spearman_rho": round(_spearman(values, reference_values), 4),
                        "basis": basis_name,
                        "width_bytes": width,
                        "offset_from_basis": offset,
                        "values": values,
                    })
        candidates.sort(key=lambda item: item["spearman_rho"], reverse=True)
        reputation_rank_scan.append({
            "source": source,
            "anchor_count": len(records),
            "tested_lane_positions": tested_offsets,
            "filter": "unsigned u16/u32 <=10000; at least 8 nonzero values and 7 distinct values",
            "best_candidates": candidates[:3],
            "strong_match_threshold": 0.8,
            "strong_match_found": bool(candidates and candidates[0]["spearman_rho"] >= 0.8),
        })

    public_reputation_anchors = {
        "Liverpool": (8900, "https://fmplayer.net/club/fm-24/liverpool-676"),
        "Juventus": (8500, "https://fmplayer.net/club/fm-24/juventus-1139"),
        "Tottenham Hotspur": (7800, "https://fmplayer.net/club/fm-24/tottenham-728"),
    }
    public_reputation_probe = []
    for club, (expected_value, source_url) in public_reputation_anchors.items():
        row = by_name.get(club.casefold())
        if row is None:
            continue
        ordinal = row["candidate_order_index"]
        client_row = client_rows[ordinal]
        server_row = server_rows[ordinal]
        client_extra_end = client_extra_starts[ordinal + 1] if ordinal + 1 < len(client_extra_starts) else len(client_extra)
        server_extra_end = server_extra_starts[ordinal + 1] if ordinal + 1 < len(server_extra_starts) else len(server_extra)
        sources = {
            "client_table3": client[client_row["start_offset"]:client_row["end_offset"]],
            "server_table3": server[server_row["start_offset"]:server_row["end_offset"]],
            "client_extra3": client_extra[client_extra_starts[ordinal]:client_extra_end],
            "server_extra3": server_extra[server_extra_starts[ordinal]:server_extra_end],
        }
        public_reputation_probe.append({
            "club": club,
            "candidate_order_index": ordinal,
            "published_FM24_reputation": expected_value,
            "source_url": source_url,
            "specific_patch_identified": False,
            "literal_little_endian_hits": {
                source: {
                    "u16": data.count(struct.pack("<H", expected_value)),
                    "u32": data.count(struct.pack("<I", expected_value)),
                }
                for source, data in sources.items()
            },
            "caveat": "FMPlayer page identifies FM24 but not a specific patch; literal-match absence is only a negative probe, not proof that the field is absent or differently valued in this installed build.",
        })

    candidate_tail = client_rows[-1]
    extra_tail_ordinals = list(range(len(client_rows), count))
    extra_tail = []
    for ordinal in extra_tail_ordinals:
        if ordinal >= len(client_extra_starts):
            continue
        start = client_extra_starts[ordinal]
        end = client_extra_starts[ordinal + 1] if ordinal + 1 < count else len(client_extra)
        row_data = client_extra[start:end]
        server_start = server_extra_starts[ordinal]
        server_end = server_extra_starts[ordinal + 1] if ordinal + 1 < len(server_extra_starts) else len(server_extra)
        server_row_data = server_extra[server_start:server_end]
        extra_tail.append({
            "ordinal": ordinal,
            "client_bytes": len(row_data),
            "server_bytes": len(server_row_data),
            "client_Cyfn_u16_at_plus_4": struct.unpack_from("<H", row_data, 4)[0],
            "client_length_prefixed_strings": len(varlen._strings_in_row(row_data)),
            "server_length_prefixed_strings": len(varlen._strings_in_row(server_row_data)),
        })

    english_club_names = {
        _normalize_club_name(item["primary"])
        for layer in ((name_index.update_layer, name_index.base_layer) if name_index else ())
        if layer is not None
        for item in layer.rows_for(8, 3)
        if item.get("primary")
    }
    english_name_matches = sum(_normalize_club_name(row["name"]) in english_club_names for row in server_rows)
    same_names = sum(a["name"] == b["name"] for a, b in zip(client_rows, server_rows))
    same_tail4 = 0
    for crow, srow in zip(client_rows, server_rows):
        ctail = client[crow["end_offset"] - 4 : crow["end_offset"]]
        stail = server[srow["end_offset"] - 4 : srow["end_offset"]]
        same_tail4 += ctail == stail

    return {
        "table_id": 3,
        "entity": "club",
        "evidence_level": "L1 candidate segmentation/field slots; L2 language, city/nation and founding-year anchors; no L4",
        "model": {
            "client": {"payload_bytes": len(client), "record_count": struct.unpack_from("<I", client, 8)[0]},
            "server": {"payload_bytes": len(server), "record_count": count},
            "kind": "variable_length_name_and_identity_anchors",
            "fixed_stride_check": {
                "client_data_bytes_after_14_8": len(client) - 22,
                "client_stride_float": (len(client) - 22) / count,
                "client_remainder": (len(client) - 22) % count,
                "server_data_bytes_after_14_8": len(server) - 22,
                "server_stride_float": (len(server) - 22) / count,
                "server_remainder": (len(server) - 22) % count,
            },
        },
        "boundary_diagnostic": {
            "header_count": count,
            "client_candidate_rows": len(client_rows),
            "server_candidate_rows": len(server_rows),
            "client_name_candidates_before_chain": client_name_candidates,
            "server_name_candidates_before_chain": server_name_candidates,
            "client_increasing_DUNI_chain": client_chain,
            "server_increasing_DUNI_chain": server_chain,
            "header_rows_not_accounted_for": count - len(server_rows),
            "client_server_candidate_names_equal": same_names,
            "client_server_candidate_tail4_equal": same_tail4,
            "candidate_names_found_in_English_club_layer": english_name_matches,
            "candidate_name_comparison": "Unicode NFKC/format/control normalization; includes two previously unprintable names",
            "unicode_name_recovery_count": len(unicode_name_recoveries),
            "english_club_language_primary_name_lengths_utf8": {
                "records": len(english_primary_name_byte_lengths),
                "min_bytes": min(english_primary_name_byte_lengths) if english_primary_name_byte_lengths else None,
                "max_bytes": max(english_primary_name_byte_lengths) if english_primary_name_byte_lengths else None,
                "over_128_bytes": sum(length > 128 for length in english_primary_name_byte_lengths),
            },
            "unicode_name_candidate_scan": {
                "name_delta_bytes_tested": [8, 128],
                "client_nonprintable_language_DUNI_candidates": len(client_unicode_candidates),
                "server_nonprintable_language_DUNI_candidates": len(server_unicode_candidates),
                "accepted_cross_archive_monotonic_gaps": len(unicode_name_recoveries),
            },
            "unicode_name_recoveries": unicode_name_recoveries,
            "all_language_name_identity_gap_probe": {
                "client": client_all_language_gap_probe,
                "server": server_all_language_gap_probe,
            },
            "broad_gap_probe_matches_recovered_unicode_anchors": broad_gap_recovery_crosscheck,
            "strict_unselected_language_gap_probe": {
                "client": client_unselected_gap_probe,
                "server": server_unselected_gap_probe,
            },
            "expected_named_candidate_rows": len(server_rows),
            "client_last_candidate": {
                "candidate_order_index": candidate_tail["candidate_order_index"],
                "name": candidate_tail["name"],
                "start_offset": candidate_tail["start_offset"],
                "end_offset": candidate_tail["end_offset"],
                "ends_at_data_end": candidate_tail["end_offset"] == len(client) - 8,
            },
            "extra3_terminal_suffix_after_named_candidate_chain": {
                "ordinals": extra_tail_ordinals,
                "count": len(extra_tail_ordinals),
                "rows": extra_tail,
                "root_cause": "Two non-printable UTF-8 Club names were recovered in both main archives by normalized language-name and key-1 DUNI checks; each fills an adjacent monotonic identity gap. After those two additional candidate anchors, seven terminal extra_3 ordinals (84252..84258; each 25 B client/238 B server, with no length-prefixed strings on either side) remain beyond the last candidate index 84251. Their identities and any corresponding main-table byte slices remain unassigned rather than guessed.",
            },
            "field_probe_decision": "Two cross-archive Unicode/name/identity anchors close two of the former nine-row discrepancy; the remaining seven terminal auxiliary ordinals are not treated as seven guessed main-table row slices.",
        },
        "slot_map": [
            {"field": "duni", "status": "high-confidence structural candidate", "layout": "repeated-u32 identity adjacent to the primary name; 84,252 cross-archive candidate anchors including two normalized Unicode names"},
            {"field": "dbnm", "status": "high-confidence semantic candidate", "layout": "first anchored length-prefixed UTF-8 string; English-layer primary-name matches after Unicode normalization"},
            {"field": "Csnm", "status": "L2", "layout": "second inline string; matches English club language slot 2 on named anchors", "checks": short_name_checks},
            {"field": "Cnti", "status": "L2 candidate", "layout": "canonical prefix u32@+10; competition/nation ordinal", "checks": nation_checks},
            {"field": "Cbni", "status": "L2 candidate", "layout": "canonical prefix u32@+18; based-nation ordinal", "checks": nation_checks},
            {"field": "Cccn", "status": "L2 candidate", "layout": "canonical prefix u32@+22; continental-cup nation ordinal", "checks": nation_checks},
            {"field": "Ccty", "status": "L2", "layout": "u32 at primary-name payload offset -14; value is table_2 rdui", "checks": ccty_checks},
            {"field": "Cyfn", "status": "L2", "layout": "client table_extra_3 ordinal row u16@+4", "checks": cyfn_checks},
            {"field": "Cext", "status": "candidate raw slot falsified", "candidate": "client row city_offset+4 u8", "domain": raw_stats["Cext_slot_u8"].most_common(), "reason": "observed raw values include 2 and one 111; not a scalar boolean slot, and no independent extinct-club positive anchor"},
            {"field": "PLgn", "status": "candidate raw slot falsified", "candidate": "client row city_offset+5 u16", "domain": raw_stats["PLgn_slot_u16"].most_common(), "schema_enum": {"male": 0, "female": 1}, "reason": "the candidate lane has many values outside enum IDs 0/1"},
            {"field": "Cedp", "status": "candidate raw slot falsified", "candidate": "client row city_offset+7 u8", "domain": raw_stats["Cedp_slot_u8"].most_common(), "value_1_examples": cedp_one_samples, "reason": "value 1 occurs in 323 rows, including non-MLS Hellerup/Guiseley/Workington-type clubs; it is not an MLS-only slot"},
            {"field": "Clri", "status": "candidate withdrawn", "reason": "schema does not mark it client-side; the adjacent u16 hypothesis overlaps the falsified PLgn lane and has no local-region row-reference proof"},
            {"field": "ttcl/tbcl", "status": "unlocated", "literal_color_probe": color_probe},
            {"field": "Csti", "status": "single named direct-reference candidate; generic lane unlocated", "direct_reference_probe": csti_probe, "note": "Dalian Yifang has one server table_3 u32 equal to Team.Tsti/table_21 rdui 18602 at candidate offset +124; Dalian Chaoyue and seven major-club controls have no direct hit for their respective Team.Tsti expected rdui/DBID encoding. This is a candidate, not a general serializer proof."},
            {"field": "Crep", "status": "unlocated; no strong rank lane", "rank_scan": reputation_rank_scan, "reference_values": reputation_reference, "public_value_probe": public_reputation_probe},
            {"field": "CLat/CLon", "status": "unlocated as direct slots", "exact_f32_probe": coordinate_probe, "negative_probe": "22 city-linked Club samples have no exact table_2 float32 latitude/longitude hit in the candidate main/extra slices; Ccty remains the supported derivation path"},
        ],
        "field_validation": {
            "Ccty_named_city_checks": ccty_checks,
            "Ccty_matches": sum(x.get("matched", False) for x in ccty_checks),
            "Csnm_language_checks": short_name_checks,
            "Csnm_matches": sum(x.get("matched", False) for x in short_name_checks),
            "nation_reference_checks": nation_checks,
            "nation_reference_matches": sum(x.get("matched", False) for x in nation_checks),
            "Cyfn_named_year_checks": cyfn_checks,
            "Cyfn_exact_year_matches": sum(x.get("matched", False) for x in cyfn_checks),
            "Cyfn_checked": len(cyfn_checks),
            "literal_color_probe": color_probe,
            "direct_Csti_reference_probe": csti_probe,
            "exact_f32_coordinate_probe": coordinate_probe,
            "reputation_rank_reference_values": reputation_reference,
            "reputation_rank_scan": reputation_rank_scan,
            "public_reputation_value_probe": public_reputation_probe,
            "raw_candidate_slots_checked": len(client_rows) - invalid_city_offsets,
            "invalid_city_offset_slices": invalid_city_offsets,
        },
        "identity_anomalies": [
            {
                "name": "NK Rudar Kamengrad",
                "server_name_payload_offset": 14067901,
                "repeated_u32_identity_offset": 14067862,
                "identity_low_u32": 2000000002,
                "language_key": 2000003341,
                "in_table24_DUNI_set": False,
                "cause": "all-repeated-u32 search finds a nearby candidate, but it fails the independent Team DUNI and language-key checks; retained as a counterexample, not accepted as a row anchor",
            },
        ],
        "unicode_name_recoveries": unicode_name_recoveries,
        "negative_results": [
            "The strict printable-name chain omitted two cross-archive Club anchors: NBSP and zero-width-space names normalize to English language-layer primaries and their key-1 DUNI values fill adjacent monotonic identity gaps; the row slices remain candidate boundaries, not a verified generic serializer.",
            "After adding those two candidates, seven terminal auxiliary ordinals remain without assigned Club identity or main-table byte slice.",
            "The former Cext/PLgn/Cedp/Clri byte-slot guesses are withdrawn where domain or schema evidence contradicts them; fields not serialized client-side remain unlocated instead of guessed.",
            "Club.Csti has one Dalian Yifang direct-reference candidate but no general offset established; Crep rank lanes, colors, and direct coordinates remain unlocated, with Team.Tsti and Ccty kept as separate evidence paths.",
        ],
        "source_payload_sha256": {
            "client": hashlib.sha256(client).hexdigest(),
            "server": hashlib.sha256(server).hexdigest(),
        },
    }


def analyze_table2(db_dir: str | Path | None = None) -> dict[str, Any]:
    raw = payload(db_dir, "client_db.dat", "table_2.dat")
    rows, summary = decode_city_rows(raw)
    duni_values = [struct.unpack_from("<Q", row, 34)[0] for row in rows]
    dbids = [value & 0xFFFFFFFF for value in duni_values]
    nation_values = [row[10] for row in rows]
    return {
        "table_id": 2,
        "entity": "city",
        "evidence_level": "L1 fixed-row/identity; L2 city names, coordinates, and nation references on named anchors; no L4",
        "model": {
            "kind": "fixed_stride",
            "record_count": len(rows),
            "header_bytes": 14,
            "stride_bytes": 43,
            "footer_bytes": 8,
            "payload_size": len(raw),
            "size_equation": f"14 + {len(rows)}*43 + 8 = {len(raw)}",
        },
        "identity_validation": {
            **summary,
            "fixed_stride_framing_probe": fixed_stride_framing_probe(raw, len(rows), identity_offset=30, duni_offset=34),
            "duni_dbid_min": min(dbids),
            "duni_dbid_max": max(dbids),
            "nation_reference_candidate_at_10_min": min(nation_values),
            "nation_reference_candidate_at_10_max": max(nation_values),
            "nation_reference_candidate_at_10_unique": len(set(nation_values)),
        },
        "slot_map": [
            {"offset": 0, "width_bytes": 1, "field": None, "status": "unmapped byte"},
            {"offset": 1, "width_bytes": 4, "field": "Clat", "type": "float32", "confidence": "L2 coordinate anchors; all rows finite and geographic-range"},
            {"offset": 5, "width_bytes": 4, "field": "Clon", "type": "float32", "confidence": "L2 coordinate anchors; all rows finite and geographic-range"},
            {"offset": 9, "width_bytes": 1, "field": None, "status": "unmapped byte"},
            {"offset": 10, "width_bytes": 1, "field": "Cnti", "type": "nation row ordinal/reference", "confidence": "L2 candidate; England=139, Spain=170, Germany=145 on named city anchors, matching English nation row ordinals"},
            {"offset": "11..29", "width_bytes": 19, "field": None, "status": "unmapped bytes; detailed probes included"},
            {"offset": 30, "width_bytes": 4, "field": "rdui", "type": "uint32", "confidence": "high structural; equals row index on every row"},
            {"offset": 34, "width_bytes": 8, "field": "duni", "type": "repeated-u32 uint64", "confidence": "high structural; repeated and unique on every row"},
            {"offset": 42, "width_bytes": 1, "field": None, "status": "trailing byte; unmapped"},
        ],
        "named_anchor_checks": [
            {"city": "Liverpool", "duni_dbid": 100047, "row_index": 1061, "nation_name": "England", "nation_row_ordinal": 139, "coordinates_approx": [53.408371, -2.991573]},
            {"city": "Manchester", "duni_dbid": 100062, "row_index": 1075, "nation_name": "England", "nation_row_ordinal": 139, "coordinates_approx": [53.479324, -2.248485]},
            {"city": "Madrid", "duni_dbid": 341, "row_index": 316, "nation_name": "Spain", "nation_row_ordinal": 170, "coordinates_approx": [40.416775, -3.703790]},
            {"city": "München", "duni_dbid": 592, "row_index": 540, "nation_name": "Germany", "nation_row_ordinal": 145, "coordinates_approx": [48.135124, 11.581981]},
        ],
        "language_join": {
            "base_lang_db_table2_records": 56018,
            "client_table2_records": len(rows),
            "base_records_short_of_client_rows": len(rows) - 56018,
            "interpretation": "The language layer has fewer named city keys; the 275-row count gap is not filled with guessed names.",
            "source": "reports/dbdat_decode/LANG_LAYER.md",
        },
        "client_server_payloads_equal": payload(db_dir, "server_db.dat", "table_2.dat") == raw,
        "row_u32_probes": u32_column_stats(rows, list(range(0, 40, 4))),
        "byte_columns": byte_column_stats(rows),
        "negative_results": [
            "The row slots 0, 9, 11..29 and 42 are not assigned schema names.",
            "The English city-name layer has 56,018 rows versus 56,293 base rows; uncovered names remain null/unknown.",
            "No L4 claim: no game/editor was launched or used to load output.",
        ],
        "source_payload_sha256": hashlib.sha256(raw).hexdigest(),
    }


def analyze_table25(db_dir: str | Path | None = None) -> dict[str, Any]:
    raw = payload(db_dir, "client_db.dat", "table_25.dat")
    rows = fixed_table(raw, 127)
    count = len(rows)
    rdui_matches = sum(struct.unpack_from("<I", row, 114)[0] == index for index, row in enumerate(rows))
    dunis = [struct.unpack_from("<Q", row, 118)[0] for row in rows]
    repeated = sum((value & 0xFFFFFFFF) == (value >> 32) for value in dunis)
    dbids = [value & 0xFFFFFFFF for value in dunis]
    row_by_dbid = {dbid: index for index, dbid in enumerate(dbids)}

    import modding_db_names
    name_index = modding_db_names.DatabaseNameIndex(db_dir)
    base_names = {}
    if name_index.base_layer is not None:
        base_names = {
            item["dbid"]: item.get("primary")
            for item in name_index.base_layer.rows_for(8, 25)
        }
    anchors = [
        {"dbid": 11, "expected_name": "English Premier Division", "continent": "Europe", "ccti": 2, "nation": "England", "cnti": 139},
        {"dbid": 1301426, "expected_name": "English FA Cup", "continent": "Europe", "ccti": 2, "nation": "England", "cnti": 139},
        {"dbid": 1301394, "expected_name": "UEFA Champions League", "continent": "Europe", "ccti": 2, "nation": None, "cnti": 0xFFFFFFFF},
        {"dbid": 131126, "expected_name": "Chinese National First Division", "continent": "Asia", "ccti": 1, "nation": "China PR", "cnti": 55},
        {"dbid": 130932, "expected_name": "Chinese National Second Division", "continent": "Asia", "ccti": 1, "nation": "China PR", "cnti": 55},
        {"dbid": 1301389, "expected_name": "Copa América", "continent": "South America", "ccti": 5, "nation": None, "cnti": 0xFFFFFFFF},
        {"dbid": 127299, "expected_name": "African Champions League", "continent": "Africa", "ccti": 0, "nation": None, "cnti": 0xFFFFFFFF},
        {"dbid": 127285, "expected_name": "Oceania Champions League", "continent": "Oceania", "ccti": 4, "nation": None, "cnti": 0xFFFFFFFF},
        {"dbid": 145510, "expected_name": "N.A. Champions League", "continent": "North America", "ccti": 3, "nation": None, "cnti": 0xFFFFFFFF},
        {"dbid": 1301385, "expected_name": "World Cup", "continent": None, "ccti": 0xFFFFFFFF, "nation": None, "cnti": 0xFFFFFFFF},
    ]
    anchor_results = []
    for item in anchors:
        index = row_by_dbid.get(item["dbid"])
        if index is None:
            anchor_results.append({**item, "found": False})
            continue
        row = rows[index]
        ccti = struct.unpack_from("<I", row, 52)[0]
        cnti = struct.unpack_from("<I", row, 56)[0]
        anchor_results.append({
            **item,
            "found": True,
            "row_index": index,
            "english_language_name": base_names.get(item["dbid"]),
            "name_matches_expected": base_names.get(item["dbid"]) == item["expected_name"],
            "ccti_u32_at_52": ccti,
            "cnti_u32_at_56": cnti,
            "ccti_matches_expected": ccti == item["ccti"],
            "cnti_matches_expected": cnti == item["cnti"],
            "cpcm_u32_at_64": struct.unpack_from("<I", row, 64)[0],
        })

    continent_values = [struct.unpack_from("<I", row, 52)[0] for row in rows]
    nation_values = [struct.unpack_from("<I", row, 56)[0] for row in rows]
    parent_values = [struct.unpack_from("<I", row, 64)[0] for row in rows]
    parent_checks = []
    parent_dbid = 150990
    parent_index = row_by_dbid[parent_dbid]
    for child_dbid in (5123054, 5123055):
        child_index = row_by_dbid[child_dbid]
        parent_value = struct.unpack_from("<I", rows[child_index], 64)[0]
        parent_checks.append({
            "child_dbid": child_dbid,
            "child_name": base_names.get(child_dbid),
            "child_row_index": child_index,
            "parent_dbid": parent_dbid,
            "parent_name": base_names.get(parent_dbid),
            "parent_row_index": parent_index,
            "cpcm_u32_at_64": parent_value,
            "matches_parent_rdui": parent_value == parent_index,
        })

    return {
        "table_id": 25,
        "entity": "competition",
        "evidence_level": "L1 fixed-row/identity; L2 for ccti, cnti, cpcm named anchors; other schema fields remain unmapped",
        "model": {
            "kind": "fixed_stride",
            "record_count": count,
            "header_bytes": 14,
            "stride_bytes": 127,
            "footer_bytes": 8,
            "payload_size": len(raw),
            "size_equation": f"14 + {count}*127 + 8 = {len(raw)}",
        },
        "identity_validation": {
            "rdui_at_114_equals_row_index": rdui_matches,
            "repeated_u32_duni_at_118": repeated,
            "unique_duni": len(set(dunis)),
            "expected_each": count,
            "dbid_min": min(dbids),
            "dbid_max": max(dbids),
        },
        "slot_map": [
            {"offset": "0..51", "width_bytes": 52, "field": None, "status": "unassigned packed/raw region; full byte/u16/u32 variation probes included"},
            {"offset": 52, "width_bytes": 4, "field": "ccti", "type": "continent database-record reference (row ordinal)", "confidence": "L2 candidate; six independent continent anchors: Africa=0, Asia=1, Europe=2, North America=3, Oceania=4, South America=5; international World Cup null"},
            {"offset": 56, "width_bytes": 4, "field": "cnti", "type": "nation database-record reference (row ordinal)", "confidence": "L2 candidate; England=139, China PR=55, and no-nation international comps use 0xffffffff"},
            {"offset": "60..63", "width_bytes": 4, "field": None, "status": "unassigned raw region"},
            {"offset": 64, "width_bytes": 4, "field": "cpcm", "type": "parent competition reference (row ordinal)", "confidence": "L2 candidate; North/South National League rows both point to row 352 (parent DBID 150990)"},
            {"offset": "68..113", "width_bytes": 46, "field": None, "status": "unassigned packed/raw region; full byte/u16/u32 variation probes included"},
            {"offset": 114, "width_bytes": 4, "field": "rdui", "type": "uint32", "confidence": "high structural; equals row index for all 7,047 rows"},
            {"offset": 118, "width_bytes": 8, "field": "duni", "type": "repeated-u32 uint64", "confidence": "high structural; repeated and unique for all rows"},
            {"offset": 126, "width_bytes": 1, "field": None, "status": "trailing byte; unmapped"},
        ],
        "schema_alignment": {
            "l2_fields_named": ["ccti", "cnti", "cpcm"],
            "identity_fields_l1": ["rdui", "duni"],
            "known_competition_type_enum": "master.json enums.cdbt; schema values include Domestic Top Division=0, Domestic Main Cup=2, Club Champions Cup=21, International Finals=6; dbty is not marked is_client_field in the current entity schema and no unique raw slot was established",
            "level_field": "levl is declared client-side (range 1..20) but no offset passed an independent value/name anchor; byte-domain matches are ambiguous in the dense packed region",
            "field_count_limit": "3 L2 schema fields, below 10; report this as a negative result, not as complete schema alignment",
        },
        "named_anchor_checks": anchor_results,
        "parent_reference_checks": parent_checks,
        "reference_domain_statistics": {
            "ccti_values_valid_as_six_continents_or_null": sum(value == 0xFFFFFFFF or value in range(6) for value in continent_values),
            "cnti_values_valid_as_nation_ordinal_or_null": sum(value == 0xFFFFFFFF or value <= 250 for value in nation_values),
            "cpcm_values_valid_as_table25_rdui_or_null": sum(value == 0xFFFFFFFF or value < count for value in parent_values),
            "ccti_values_unique": len(set(continent_values)),
            "ccti_top": [[value, n] for value, n in collections.Counter(continent_values).most_common(10)],
            "cnti_values_unique": len(set(nation_values)),
            "cnti_top": [[value, n] for value, n in collections.Counter(nation_values).most_common(10)],
            "cpcm_nonnull_rows": sum(value != 0xFFFFFFFF for value in parent_values),
            "cpcm_in_table25_row_range": sum(value == 0xFFFFFFFF or value < count for value in parent_values),
        },
        "byte_columns": byte_column_stats(rows),
        "u16_probes_all_offsets": u16_column_stats(rows, list(range(0, 126))),
        "u32_probes_all_offsets": u32_column_stats(rows, list(range(0, 124))),
        "negative_results": [
            "Only ccti/cnti/cpcm received independent semantic anchors; no claim of >=10 schema fields.",
            "The 127-byte rows contain dense repeated/default scalar patterns and multiple plausible byte/word candidates; field width/domain alone does not distinguish PLgn, crep, levl, dbty, booleans, colours, or optional date fields without unique external anchors.",
            "English language table 25 has 7,035 names versus 7,047 data rows; names absent from that layer are not guessed.",
            "No server_db table_25 row decoder is asserted; this analysis is the verified client 127-byte row model only.",
            "No L4 claim: no game/editor was launched or used to load output.",
        ],
        "source_payload_sha256": hashlib.sha256(raw).hexdigest(),
    }


def analyze_table21(db_dir: str | Path | None = None) -> dict[str, Any]:
    client = payload(db_dir, "client_db.dat", "table_21.dat")
    server = payload(db_dir, "server_db.dat", "table_21.dat")
    city_payload = payload(db_dir, "client_db.dat", "table_2.dat")
    client_rows = fixed_table(client, 38)
    server_rows = fixed_table(server, 181)
    city_rows, city_summary = decode_city_rows(city_payload)
    count = len(client_rows)
    if count != len(server_rows):
        raise ValueError("client/server table_21 counts differ")

    rdui_client = repeated_client = rdui_server = repeated_server = 0
    suffix_equal = 0
    coordinate_equal = 0
    identities: dict[int, int] = {}
    valid_city_references = 0
    for index, (crow, srow) in enumerate(zip(client_rows, server_rows)):
        crdui = struct.unpack_from("<I", crow, 25)[0]
        cduni = struct.unpack_from("<Q", crow, 29)[0]
        srdui = struct.unpack_from("<I", srow, 168)[0]
        sduni = struct.unpack_from("<Q", srow, 172)[0]
        rdui_client += crdui == index
        repeated_client += (cduni & 0xFFFFFFFF) == (cduni >> 32)
        rdui_server += srdui == index
        repeated_server += (sduni & 0xFFFFFFFF) == (sduni >> 32)
        suffix_equal += srow[143:181] == crow
        coordinate_equal += (
            struct.unpack_from("<II", crow, 17) == struct.unpack_from("<II", srow, 160)
        )
        identities[sduni & 0xFFFFFFFF] = index
        city_ref = struct.unpack_from("<I", srow, 146)[0]
        valid_city_references += city_ref < len(city_rows)

    landmarks = [
        {"dbid": 680, "name": "Old Trafford", "city_name": "Manchester", "city_duni": 100062,
         "nation_name": "England", "city_nation_row_ordinal": 139,
         "public_capacity": 74140, "public_seating_capacity": 74140,
         "known_coordinates_approx": [53.4631, -2.2913]},
        {"dbid": 1056, "name": "Santiago Bernabéu", "city_name": "Madrid", "city_duni": 341,
         "nation_name": "Spain", "city_nation_row_ordinal": 170,
         "public_capacity": 81044, "public_seating_capacity": 81044,
         "known_coordinates_approx": [40.4531, -3.6883]},
        {"dbid": 8700726, "name": "Allianz Arena (database localized name: Munich Stadium)", "city_name": "München", "city_duni": 592,
         "nation_name": "Germany", "city_nation_row_ordinal": 145,
         "public_capacity": 75000, "public_seating_capacity": 54511,
         "known_coordinates_approx": [48.2188, 11.6247]},
        {"dbid": 676, "name": "Anfield", "city_name": "Liverpool", "city_duni": 100047,
         "nation_name": "England", "city_nation_row_ordinal": 139,
         "public_capacity": None, "public_seating_capacity": None,
         "known_coordinates_approx": [53.4308, -2.9608]},
    ]
    club_rows = varlen.candidate_club_rows(db_dir)["rows"]
    club_order_by_name = {item["name"]: item["candidate_order_index"] for item in club_rows}
    owner_anchors = [
        (676, "Liverpool"),
        (5114336, "Arsenal"),
        (8700726, "FC Bayern München"),
        (630, "Chelsea"),
        (688, "Newcastle United"),
        (1293, "Borussia Dortmund"),
    ]
    owner_cross_checks = []
    for stadium_dbid, club_name in owner_anchors:
        row_index = identities.get(stadium_dbid)
        owner_candidate = club_order_by_name.get(club_name)
        if row_index is None or owner_candidate is None:
            owner_cross_checks.append({"stadium_dbid": stadium_dbid, "club": club_name, "matched": False})
            continue
        raw_value = struct.unpack_from("<I", server_rows[row_index], 16)[0]
        owner_cross_checks.append({
            "stadium_dbid": stadium_dbid,
            "stadium_row_index": row_index,
            "known_owner_club": club_name,
            "candidate_table3_order_index": owner_candidate,
            "server_row_u32_at_16": raw_value,
            "matched": raw_value == owner_candidate,
        })

    landmark_rows = []
    for item in landmarks:
        row_index = identities.get(item["dbid"])
        if row_index is None:
            landmark_rows.append({**item, "found": False})
            continue
        row = server_rows[row_index]
        city_ref = struct.unpack_from("<I", row, 146)[0]
        city_row = city_rows[city_ref] if city_ref < len(city_rows) else None
        city_duni = (struct.unpack_from("<Q", city_row, 34)[0] & 0xFFFFFFFF) if city_row else None
        city_latlon = list(struct.unpack_from("<ff", city_row, 1)) if city_row else None
        city_nation_ordinal = city_row[10] if city_row else None
        values = {
            **item,
            "found": True,
            "row_index": row_index,
            "server_row_capacity_candidate_u32_at_0": struct.unpack_from("<I", row, 0)[0],
            "server_row_seating_capacity_candidate_u32_at_4": struct.unpack_from("<I", row, 4)[0],
            "server_row_u32_at_8": struct.unpack_from("<I", row, 8)[0],
            "server_row_u32_at_12": struct.unpack_from("<I", row, 12)[0],
            "coordinates_f32_at_160_164": list(struct.unpack_from("<ff", row, 160)),
            "city_reference_candidate_rdui_at_146": city_ref,
            "city_reference_duni_at_table2_row_34": city_duni,
            "city_name_from_lang_db_2400_english": item["city_name"] if city_duni == item["city_duni"] else None,
            "city_coordinates_f32_from_table2": city_latlon,
            "city_nation_row_ordinal_candidate_at_table2_plus_10": city_nation_ordinal,
            "city_nation_matches_known_geography": city_nation_ordinal == item["city_nation_row_ordinal"],
        }
        values["capacity_exact_match"] = (
            values["server_row_capacity_candidate_u32_at_0"] == item["public_capacity"]
            if item["public_capacity"] is not None else None
        )
        values["seating_capacity_exact_match"] = (
            values["server_row_seating_capacity_candidate_u32_at_4"] == item["public_seating_capacity"]
            if item["public_seating_capacity"] is not None else None
        )
        lat, lon = values["coordinates_f32_at_160_164"]
        known_lat, known_lon = item["known_coordinates_approx"]
        values["coordinates_within_0_002_degrees"] = (
            abs(lat - known_lat) <= 0.002 and abs(lon - known_lon) <= 0.002
        )
        landmark_rows.append(values)

    return {
        "table_id": 21,
        "entity": "stadium",
        "evidence_level": "L1 structural; L2 only for independently matched capacities/coordinates; L3 for Ssds accessor offsets cited from DBDAT_FORMAT.md",
        "model": {
            "client": {"kind": "fixed_stride", "record_count": count, "header_bytes": 14,
                       "stride_bytes": 38, "footer_bytes": 8, "size_equation": "14 + 48413*38 + 8"},
            "server": {"kind": "fixed_stride", "record_count": count, "header_bytes": 14,
                       "stride_bytes": 181, "footer_bytes": 8, "size_equation": "14 + 48413*181 + 8"},
        },
        "identity_validation": {
            "client_rdui_equals_row_index": rdui_client,
            "client_repeated_u32_duni": repeated_client,
            "server_rdui_equals_row_index": rdui_server,
            "server_repeated_u32_duni": repeated_server,
            "server_row_tail_equals_client_row": suffix_equal,
            "client_server_coordinate_bytes_equal": coordinate_equal,
            "expected_each": count,
        },
        "slot_map": {
            "client": [
                {"offset": "0..2", "width_bytes": 3, "field": None, "status": "unmapped raw prefix; byte probes included"},
                {"offset": 3, "width_bytes": 4, "field": "Scti", "type": "database_record_unique_id reference encoded as city rdui", "confidence": "L2 candidate; four named stadium/city pairs and map coordinates agree; city table identity validated"},
                {"offset": "7..16", "width_bytes": 10, "field": None, "status": "unmapped raw prefix; byte probes included"},
                {"offset": 17, "width_bytes": 4, "field": "Slat", "type": "float32", "confidence": "candidate; L2 coordinate samples"},
                {"offset": 21, "width_bytes": 4, "field": "Slon", "type": "float32", "confidence": "candidate; L2 coordinate samples"},
                {"offset": 25, "width_bytes": 4, "field": "rdui", "type": "uint32", "confidence": "high structural; rdui=row_index all rows"},
                {"offset": 29, "width_bytes": 8, "field": "duni", "type": "repeated-u32 uint64", "confidence": "high structural; unique identity all rows"},
                {"offset": 37, "width_bytes": 1, "field": None, "status": "trailing byte; currently unmapped"},
            ],
            "server": [
                {"offset": 0, "width_bytes": 4, "field": "Scpy", "type": "uint32", "confidence": "L2 candidate; 2 exact public-capacity anchors, one mismatch retained"},
                {"offset": 4, "width_bytes": 4, "field": "Sscy", "type": "uint32", "confidence": "L2 candidate; exact seating-capacity anchors for Bernabéu and Allianz Arena, Old Trafford mismatch retained"},
                {"offset": "8..15", "width_bytes": 8, "field": None, "status": "unmapped raw prefix; byte/u32 probes included"},
                {"offset": 16, "width_bytes": 4, "field": "Sowi", "type": "owner club reference encoded as candidate table_3 row ordinal", "confidence": "L2 candidate; six named club/stadium owner pairs match; table_3 ordinal remains candidate until its nine missing boundaries are settled"},
                {"offset": "20..63", "width_bytes": 44, "field": None, "status": "unmapped raw prefix; byte/u32 probes included"},
                {"offset": 64, "width_bytes": 64, "field": "Ssds[0..7]", "type": "8 x packed 8-byte slot", "confidence": "L3 offsets/bits from sub_1449A06C0; per-field layout in DBDAT_FORMAT.md"},
                {"offset": "128..142", "width_bytes": 15, "field": None, "status": "unmapped server-only bytes"},
                {"offset": "143..145", "width_bytes": 3, "field": None, "status": "same bytes as client row 0..2; unmapped"},
                {"offset": 146, "width_bytes": 4, "field": "Scti", "type": "database_record_unique_id reference encoded as city rdui", "confidence": "L2 candidate; four named stadium/city pairs and map coordinates agree; city table identity validated"},
                {"offset": "150..159", "width_bytes": 10, "field": None, "status": "same bytes as client row 7..16; unmapped"},
                {"offset": 160, "width_bytes": 4, "field": "Slat", "type": "float32", "confidence": "L2 coordinate samples"},
                {"offset": 164, "width_bytes": 4, "field": "Slon", "type": "float32", "confidence": "L2 coordinate samples"},
                {"offset": 168, "width_bytes": 4, "field": "rdui", "type": "uint32", "confidence": "high structural; rdui=row_index all rows"},
                {"offset": 172, "width_bytes": 8, "field": "duni", "type": "repeated-u32 uint64", "confidence": "high structural; unique identity all rows"},
                {"offset": 180, "width_bytes": 1, "field": None, "status": "trailing byte; same as client row+37; currently unmapped"},
            ],
            "derived_fields": [
                {"field": "Snti", "source_path": "table_21.Scti -> client table_2 city rdui -> city.Cnti (table_2 row+10) -> nation language row", "confidence": "L2 candidate; four city/nation pairs agree (Liverpool/Manchester=England, Madrid=Spain, München=Germany); not a separate direct table_21 slot"}
            ],
            "names": {"field": "Snam", "storage": "localized lang_db/lang_update_db table 21, not inline in fixed rows", "coverage_source": "LANG_LAYER.md", "confidence": "L2 structural/language-layer cross-reference"},
        },
        "landmark_cross_checks": landmark_rows,
        "owner_cross_checks": owner_cross_checks,
        "city_reference_validation": {
            "referenced_city_rdui_values_below_table2_count": valid_city_references,
            "expected_rows": count,
            "table2_city_identity_and_coordinate_checks": city_summary,
            "Scti_relative_offset_in_client_row": 3,
            "Scti_relative_offset_in_server_row": 146,
            "city_Cnti_candidate_offset": 10,
            "city_Cnti_to_nation_rows_checked": 4,
        },
        "server_u32_probes_offsets_0_4_step": u32_column_stats(server_rows, list(range(0, 180, 4))),
        "client_u32_probes_offsets_0_4_step": u32_column_stats(client_rows, list(range(0, 36, 4))),
        "server_byte_columns": byte_column_stats(server_rows),
        "client_byte_columns": byte_column_stats(client_rows),
        "negative_results": [
            "The byte-coverage probes do not establish schema names for server offsets 8..15, 20..63, 128..145, 150..159 or trailing +180, nor client offsets 0..2, 7..16, or trailing +37.",
            "The Old Trafford row has 74031 at server row+0 and +4, not the supplied 74140 fact; it is retained as a mismatch and does not count as a capacity/seating-capacity match.",
            "No L4 claim: no game/editor was launched or used to load output.",
        ],
        "source_payload_sha256": {
            "client": hashlib.sha256(client).hexdigest(),
            "server": hashlib.sha256(server).hexdigest(),
        },
    }


def selftest() -> dict[str, bool]:
    sample = bytearray(DAT_MAGIC + struct.pack("<HI", 3569, 2) + b"\0\0")
    sample.extend(bytes(range(3)) + bytes(range(3)))
    sample.extend(b"12345678")
    good_fixed = len(fixed_table(bytes(sample), 3)) == 2
    try:
        fixed_table(bytes(sample[:-1]), 3)
        bad_size_rejected = False
    except ValueError:
        bad_size_rejected = True
    stats = byte_column_stats([b"\x00\x01", b"\x00\x02"])
    stats_ok = len(stats) == 2 and stats[0]["zero_rows"] == 2 and stats[1]["unique_values"] == 2
    word_stats = u16_column_stats([b"\x01\x00", b"\x02\x00"], [0])
    word_stats_ok = word_stats[0]["unique_values"] == 2 and word_stats[0]["max_u16"] == 2
    city_payload = bytearray(DAT_MAGIC + struct.pack("<HI", 3569, 1) + b"\0\0")
    city_row = bytearray(43)
    struct.pack_into("<ff", city_row, 1, 51.5, -0.1)
    struct.pack_into("<I", city_row, 30, 0)
    struct.pack_into("<II", city_row, 34, 5, 5)
    city_payload.extend(city_row)
    city_payload.extend(b"12345678")
    city_rows, city_summary = decode_city_rows(bytes(city_payload))
    city_ok = len(city_rows) == 1 and city_summary["rdui_at_30_equals_row_index"] == 1 and city_summary["repeated_u32_duni_at_34"] == 1
    ordinal_probe = bytearray(DAT_MAGIC + struct.pack("<HI", 3569, 2))
    ordinal_probe.extend(struct.pack("<IH", 0, 1900))
    ordinal_probe.extend(struct.pack("<IH", 1, 257))  # row-internal false ordinal
    ordinal_probe.extend(struct.pack("<IH", 1, 1880))
    ordinal_starts, rejected = _ordinal_starts(bytes(ordinal_probe), 2, client_year_signature=True)
    ordinal_ok = ordinal_starts == [12, 24] and len(rejected) == 1
    hidden_name = "NK\u00a0Željezničar Bosanska Krupa"
    hidden_bytes = hidden_name.encode("utf-8")
    identity_offset = 48
    name_offset = identity_offset + 39
    hidden_probe = bytearray(192)
    duni = (2_000_003_343 << 32) | 2_000_003_343
    struct.pack_into("<Q", hidden_probe, identity_offset, duni)
    struct.pack_into("<I", hidden_probe, name_offset - 4, len(hidden_bytes))
    hidden_probe[name_offset:name_offset + len(hidden_bytes)] = hidden_bytes
    hidden_candidates = _unicode_name_candidates_for_payload(
        bytes(hidden_probe), {duni}, {_normalize_club_name("NK Željezničar Bosanska Krupa"): {2_000_003_344}}
    )
    unicode_name_ok = (
        len(hidden_candidates) == 1
        and hidden_candidates[0]["identity_offset"] == identity_offset
        and hidden_candidates[0]["dbid_candidate"] == 2_000_003_343
    )
    gap_name = "Hidden Club"
    gap_name_bytes = gap_name.encode("utf-8")
    gap_probe_raw = bytearray(320)
    gap_duni = (101 << 32) | 101
    gap_identity_offset = 100
    gap_name_offset = gap_identity_offset + 39
    struct.pack_into("<Q", gap_probe_raw, gap_identity_offset, gap_duni)
    struct.pack_into("<I", gap_probe_raw, gap_name_offset - 4, len(gap_name_bytes))
    gap_probe_raw[gap_name_offset:gap_name_offset + len(gap_name_bytes)] = gap_name_bytes
    gap_anchors = [
        {"selected_identity": {"identity_offset": 50, "dbid_candidate": 100}, "name": "Before"},
        {"selected_identity": {"identity_offset": 250, "dbid_candidate": 102}, "name": "After"},
    ]
    gap_probe = _all_language_name_gap_probe(
        bytes(gap_probe_raw), {gap_duni}, {_normalize_club_name(gap_name): {102}}, gap_anchors
    )
    gap_sweep_ok = (
        gap_probe["unselected_candidates_filling_local_monotonic_DUNI_gap"] == 1
        and gap_probe["gap_matches"][0]["dbid_candidate"] == 101
    )
    return {"fixed_stride_walk": good_fixed, "rejects_wrong_size": bad_size_rejected, "byte_stats": stats_ok, "u16_stats": word_stats_ok, "city_identity_probe": city_ok, "ordinal_year_signature_rejects_stray": ordinal_ok, "unicode_language_identity_anchor": unicode_name_ok, "all_language_name_DUNI_gap_sweep": gap_sweep_ok}


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only large-table FM24 database probes (b47).")
    parser.add_argument("--db-dir", type=Path, help="installed database directory; defaults to modding_read_dbdat's 2430 path")
    parser.add_argument("--table", choices=("2", "3", "21", "25", "extra_3"), help="run one target table analysis")
    parser.add_argument("--all", action="store_true", help="run every implemented target analyzer")
    parser.add_argument("--selftest", action="store_true", help="run synthetic checks without reading game data")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a short text summary")
    parser.add_argument("--output", type=Path, help="write JSON only inside this worktree")
    args = parser.parse_args()
    if args.selftest:
        checks = selftest()
        result = {"selftest": checks, "all_true": all(checks.values())}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["all_true"] else 1
    if args.all and args.table:
        parser.error("--all and --table are mutually exclusive")
    if not args.all and args.table not in ("2", "3", "21", "25", "extra_3"):
        parser.error("select a supported target with --table or --all")
    try:
        if args.all:
            result = {"schema_version": 1, "tables": {
                "2": analyze_table2(args.db_dir),
                "3": analyze_table3(args.db_dir),
                "21": analyze_table21(args.db_dir),
                "25": analyze_table25(args.db_dir),
                "extra_3": analyze_extra3(args.db_dir),
            }}
        else:
            if args.table == "2":
                result = analyze_table2(args.db_dir)
            elif args.table == "3":
                result = analyze_table3(args.db_dir)
            elif args.table == "21":
                result = analyze_table21(args.db_dir)
            elif args.table == "25":
                result = analyze_table25(args.db_dir)
            else:
                result = analyze_extra3(args.db_dir)
    except (ValueError, OSError, KeyError, NotImplementedError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        destination = args.output.resolve()
        if not destination.is_relative_to(ROOT.resolve()):
            print("error: --output must stay inside the worktree", file=sys.stderr)
            return 2
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote {destination}")
    elif args.json:
        print(text)
    else:
        if args.all:
            print("Analyzed tables: " + ", ".join(result["tables"]))
        elif args.table == "25":
            checks = result["identity_validation"]
            print(f"table_25: {checks['expected_each']} rows; stride=127; rdui={checks['rdui_at_114_equals_row_index']}; repeated/unique duni={checks['repeated_u32_duni_at_118']}/{checks['unique_duni']}; L2 fields=ccti/cnti/cpcm")
        elif args.table == "2":
            checks = result["identity_validation"]
            print(f"table_2: {result['model']['record_count']} rows; stride=43; rdui={checks['rdui_at_30_equals_row_index']}; repeated/unique duni={checks['repeated_u32_duni_at_34']}/{checks['unique_duni']}; geographic coords={checks['valid_lat_lon_at_1_5']}")
        elif args.table == "3":
            checks = result["boundary_diagnostic"]
            print(f"table_3: {checks['header_count']} header rows; named DUNI/name candidate rows={checks['server_candidate_rows']}; residual={checks['header_rows_not_accounted_for']} terminal extra_3 ordinals; new L2 fields=Csnm/Cnti/Cbni/Cccn/Ccty/Cyfn")
        elif args.table == "extra_3":
            checks = result["boundary_validation"]
            client = checks["client_ordinal_year_signature"]
            server = checks["server_ordinal_sequence"]
            print(f"table_extra_3: client ordinal+Cyfn rows={client['rows']}; server ordinal rows={server['rows']}; server Cyfn cross-check={server['client_Cyfn_value_found_in_same_ordinal_server_row']}/{server['nonzero_client_Cyfn_rows_checked']}")
        else:
            checks = result["identity_validation"]
            print(f"table_21: {result['model']['client']['record_count']} rows; client 38 B, server 181 B")
            print(f"identity: rdui {checks['server_rdui_equals_row_index']}/{checks['expected_each']}; repeated duni {checks['server_repeated_u32_duni']}/{checks['expected_each']}; suffix equality {checks['server_row_tail_equals_client_row']}/{checks['expected_each']}")
            for item in result["landmark_cross_checks"]:
                print(f"{item['name']}: row={item.get('row_index')} Scpy?={item.get('server_row_capacity_candidate_u32_at_0')}/{item.get('public_capacity')} Sscy?={item.get('server_row_seating_capacity_candidate_u32_at_4')}/{item.get('public_seating_capacity')} Scti?={item.get('city_reference_candidate_rdui_at_146')} city={item.get('city_name_from_lang_db_2400_english')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
