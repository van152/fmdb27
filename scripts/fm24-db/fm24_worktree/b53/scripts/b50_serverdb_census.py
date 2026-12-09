#!/usr/bin/env python3
"""Read-only census of FM24 server_db.dat table and auxiliary payloads.

The utility records payload boundaries, fixed-stride arithmetic, ordinal and
repeated-u32 identity probes, byte-slot variation, and conservative schema
hints. It never writes outside the current workspace and never touches the
installed database except for reads.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import math
import re
import struct
import sys
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "reports" / "dbdat_decode" / "server_tables_census.json"
DEFAULT_MD = ROOT / "reports" / "dbdat_decode" / "DB_SERVER_TABLES.md"
EXCLUDED = {
    "table_21": "b47 claim (stadium)",
    "people_db.dat": "b41 claim",
    "basic_people_db.dat": "b41 claim",
    "pl_hist_dt.dat": "b30/b51 claim",
    "non_pl_hist_dt.dat": "b30/b51 claim",
    "pl_hist_index.dat": "b30/b51 claim",
    "pl_hist_id.dat": "b30/b51 claim",
    "non_pl_hist_id.dat": "b30/b51 claim",
    "lang_update_db.dat": "b12/b29 claim",
    "lang_db_*": "b12/b29 claim",
    "summary.dat": "b51 claim",
}

# Table number -> entity mapping is deliberately sparse. These are evidence
# labels, not a presumed universal numbering rule.
ENTITY_MAP: dict[int, dict[str, Any]] = {
    2: {"entity": "city", "tier": "confirmed", "basis": "56,293 fixed 43-byte rows; repeated-u32 unique identity at +34, plausible coordinate floats at +1/+5 for every row, and DUNI 5 coordinates match Ghent; schema Clat/Clon"},
    3: {"entity": "club", "tier": "confirmed", "basis": "club-name/DUNI anchors in table_3 cross-match table_24 and named club examples; full row serializer remains unresolved"},
    7: {"entity": "media_source", "tier": "candidate", "basis": "208 records contain identifiable publication names and URLs; table-to-schema row serializer not complete"},
    8: {"entity": "language", "tier": "candidate", "basis": "126 readable language labels; dbnm name field matches language schema, row serializer incomplete"},
    10: {"entity": "nation", "tier": "candidate", "basis": "DBC database_table_type 10 property Nntp maps to nation.xml#nati; repeated-u32 DBID 110 occurs in payload, but row boundary is unresolved"},
    21: {"entity": "stadium", "tier": "confirmed", "basis": "excluded b47 table; fixed 181-byte rows, rdui=row index and repeated-u32 DUNI all rows"},
    24: {"entity": "team", "tier": "confirmed", "basis": "Team.Tsti schema path and 14 named-club stadium cross-checks; main row serializer is partial"},
    25: {"entity": "competition", "tier": "confirmed", "basis": "DBC type 25 properties map to comp.xml#comp; client 7,047 rows have repeated-u32 DUNI at fixed offset; server payload is separately surveyed"},
    41: {"entity": "currency", "tier": "candidate", "basis": "173 records with currency-name/rate-like decoded slots and currency schema; field-level independent matching incomplete"},
}
ENTITY_NAMES = {
    "agreement": "agreement.xml#agrm", "award": "award.xml#awar", "city": "city.xml#city",
    "club": "club.xml#club", "competition": "comp.xml#comp", "continent": "continent.xml#cont",
    "currency": "currency.xml#curr", "derby": "derby.xml#drbr", "description": "description.xml#dscr",
    "injury": "injury.xml#inju", "language": "language.xml#lang", "local_region": "local region.xml#lcrg",
    "media_source": "media source.xml#mdso", "nation": "nation.xml#nati", "non_player": "non player.xml#nnpl",
    "official": "official.xml#offc", "person": "person.xml#pers", "region": "region.xml#regi",
    "stadium": "stadium.xml#stad", "stage_name": "stage name.xml#stgn", "team": "team.xml#team",
    "weather": "weather.xml#weat", "agent": "agent.xml#agen", "journalist": "journalist.xml#jour",
    "team_kit": "team kit.xml#ktfl", "contract": "contract.xml#CntF", "person_name": "person name.xml#prnm",
    "club_b_team": "club b team.xml#c2tm", "club_c_team": "club c team.xml#c3tm", "club_d_team": "club d team.xml#c4tm",
}


def _db_module():
    script = ROOT / "scripts" / "modding_read_dbdat.py"
    spec = importlib.util.spec_from_file_location("b50_modding_read_dbdat", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixed_stride(count: int, size: int) -> int | None:
    # Standard tad table layout used by fixed-row table_21/table_25: 14B head +
    # N rows + 8B footer. Empty tables are not assigned an inferred stride.
    if count <= 0 or size < 22:
        return None
    body = size - 22
    if body >= 0 and body % count == 0:
        return body // count
    return None


def _profile_fixed(raw: bytes, count: int, stride: int) -> dict[str, Any]:
    head = 14
    rows_end = head + count * stride
    if rows_end + 8 != len(raw):
        return {"profile_error": "fixed-stride arithmetic did not cover payload"}
    varied: list[dict[str, Any]] = []
    for off in range(stride):
        values = collections.Counter(raw[head + i * stride + off] for i in range(count))
        if len(values) > 1:
            record: dict[str, Any] = {"offset": off, "distinct": len(values)}
            if len(values) <= 16:
                record["values"] = sorted(values)
            record["top_frequency"] = [[v, n] for v, n in values.most_common(3)]
            varied.append(record)
    ordinal = False
    if stride >= 4:
        ordinal = all(struct.unpack_from("<I", raw, head + i * stride)[0] == i for i in range(count))
    duni_candidates: list[dict[str, Any]] = []
    if stride >= 8 and count:
        # Probe every possible row-relative byte offset; retain only strong
        # repeated-u32 candidates and require uniqueness on the row set.
        for off in range(stride - 7):
            repeated = 0
            unique: set[int] = set()
            for i in range(count):
                value = struct.unpack_from("<Q", raw, head + i * stride + off)[0]
                lo, hi = value & 0xFFFFFFFF, value >> 32
                if lo == hi:
                    repeated += 1
                    unique.add(lo)
            if repeated >= max(8, math.ceil(count * 0.95)) and len(unique) >= max(8, math.ceil(count * 0.80)):
                if not duni_candidates or off - duni_candidates[-1]["offset"] >= 4:
                    duni_candidates.append({"offset": off, "repeated_rows": repeated, "unique_low_u32": len(unique)})
    return {
        "rows_region": {"start": 14, "end_exclusive": rows_end, "footer_bytes": 8},
        "stride": stride,
        "ordinal_u32_at_row_start": ordinal,
        "varying_byte_slots": varied,
        "repeated_u32_identity_candidates": duni_candidates[:16],
    }


def _string_samples(raw: bytes, limit: int = 8) -> list[dict[str, Any]]:
    samples = []
    for match in re.finditer(rb"[\x20-\x7e]{5,}", raw):
        text = match.group(0)
        if any(byte in text for byte in (b"table_", b"server_db")):
            continue
        samples.append({"offset": match.start(), "text": text[:96].decode("ascii", "replace")})
        if len(samples) >= limit:
            break
    return samples


def _extra3_deep_analysis(extra: bytes, main: bytes) -> dict[str, Any]:
    count = struct.unpack_from("<I", extra, 8)[0]
    main_count = struct.unpack_from("<I", main, 8)[0]
    positions = []
    cursor = 12
    for ordinal in range(count):
        found = extra.find(struct.pack("<I", ordinal), cursor)
        if found < 0:
            break
        positions.append(found)
        cursor = found + 1
    gaps = [b - a for a, b in zip(positions, positions[1:])]
    template = bytes.fromhex("006c0701")
    template_gaps = collections.Counter()
    template_anchor_rows = [(ordinal, pos) for ordinal, pos in enumerate(positions) if extra[pos + 20:pos + 24] == template]
    template_anchor_gaps = [b[1] - a[1] for a, b in zip(template_anchor_rows, template_anchor_rows[1:])]
    template_anchor_missing_ordinals = [ordinal for ordinal, pos in enumerate(positions) if extra[pos + 20:pos + 24] != template]
    template_selected_positions = []
    template_fallback_searches = collections.Counter()
    template_anchor_failures = []
    previous = 11
    for ordinal, initial_pos in enumerate(positions):
        candidate_pos = initial_pos if initial_pos > previous and extra[initial_pos + 20:initial_pos + 24] == template else -1
        search_from = max(initial_pos + 1, previous + 1)
        while candidate_pos < 0:
            candidate_pos = extra.find(struct.pack("<I", ordinal), search_from)
            if candidate_pos < 0:
                template_anchor_failures.append(ordinal)
                break
            template_fallback_searches[ordinal] += 1
            if candidate_pos > previous and extra[candidate_pos + 20:candidate_pos + 24] == template:
                break
            search_from = candidate_pos + 1
            candidate_pos = -1
        if candidate_pos >= 0:
            template_selected_positions.append(candidate_pos)
            previous = candidate_pos
    template_selected_gaps = [b - a for a, b in zip(template_selected_positions, template_selected_positions[1:])]
    template_anchored_all = len(template_selected_positions) == count and not template_anchor_failures
    record_lengths = template_selected_gaps + ([len(extra) - template_selected_positions[-1]] if template_selected_positions else [])
    anchored_ordinals_valid = all(struct.unpack_from("<I", extra, pos)[0] == ordinal and extra[pos + 20:pos + 24] == template for ordinal, pos in enumerate(template_selected_positions))
    template_boundary_model_supported = template_anchored_all and anchored_ordinals_valid and bool(record_lengths) and min(record_lengths) >= 24 and template_selected_positions[0] == 12 and template_selected_positions[-1] + record_lengths[-1] == len(extra)
    row_byte_slots = {offset: collections.Counter() for offset in range(4, 65)}
    row_samples = []
    for index, start in enumerate(template_selected_positions):
        end = template_selected_positions[index + 1] if index + 1 < len(template_selected_positions) else len(extra)
        row = extra[start:end]
        for offset, counter in row_byte_slots.items():
            if offset < len(row):
                counter[row[offset]] += 1
        if index < 8:
            strings = [{"relative_offset": match.start(), "text": match.group(0).decode("ascii", "replace")} for match in re.finditer(rb"[A-Za-z][A-Za-z .'-]{3,}", row)][:8]
            row_samples.append({"ordinal": index, "start": start, "length": len(row), "prefix_hex_64": row[:64].hex(), "ascii_runs": strings})
    row_slot_profile = [{"offset": offset, "rows_present": sum(row_byte_slots[offset].values()), "distinct": len(row_byte_slots[offset]), "top_values": [[value, frequency] for value, frequency in row_byte_slots[offset].most_common(8)]} for offset in row_byte_slots if row_byte_slots[offset]]
    prefix_slots = [collections.Counter() for _ in range(8)]
    year_offsets = collections.Counter()
    year_template_collisions = collections.Counter()
    year_hits = 0
    for pos in positions:
        for rel in range(4, 36):
            if pos + rel + 2 > len(extra):
                break
            value = struct.unpack_from("<H", extra, pos + rel)[0]
            if 1800 <= value <= 2100:
                year_offsets[rel] += 1
                year_hits += 1
                if rel >= 1 and extra[pos + rel - 1:pos + rel + 3] == template:
                    year_template_collisions[rel] += 1
        for index in range(8):
            start = pos + 4 + index * 4
            if start + 4 <= len(extra):
                prefix_slots[index][extra[start:start + 4].hex()] += 1
        marker_pos = extra.find(template, pos + 4, min(len(extra), pos + 68))
        if marker_pos >= 0:
            template_gaps[marker_pos - pos] += 1
    # Re-run the established b37 falsification suite specifically for server extra_3.
    scripts = str(ROOT / "scripts")
    vendor = str(ROOT / "tools" / "python")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    if vendor not in sys.path:
        sys.path.insert(0, vendor)
    spec = importlib.util.spec_from_file_location("b50_extra_tables_verdict", ROOT / "scripts" / "extra_tables_verdict.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load existing extra_tables_verdict.py")
    verdict_module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = verdict_module
    spec.loader.exec_module(verdict_module)
    established = verdict_module.verdict_for(extra, main)
    return {
        "evidence_level": "L1",
        "existing_falsification_routes_rechecked": {
            "model": established.get("model"),
            "model_evidence": established.get("model_evidence"),
            "row_boundaries_recovered": established.get("row_boundaries_recovered", False),
            "ordinal_scan": established.get("models", {}).get("ordinal_sequence_scan"),
            "offset_array_counterexample": established.get("models", {}).get("row_offset_at_candidate_offsets"),
            "offset_length_model_tests": {key: established.get("models", {}).get(key) for key in ("row_offset_u32", "row_offset_u64", "row_length_u16", "row_length_u32", "index_string_rows", "ordinal_slot_stride", "periodic_u32_runs")},
        },
        "template_anchor_probe": {
            "signature_hex": template.hex(),
            "ordinal_candidates_with_signature_within_4_to_67_bytes": sum(template_gaps.values()),
            "ordinal_candidate_count": len(positions),
            "exact_plus20_template_matches": len(template_anchor_rows),
            "exact_plus20_template_match_share": len(template_anchor_rows) / len(positions) if positions else None,
            "anchor_position_gap_min": min(template_anchor_gaps) if template_anchor_gaps else None,
            "anchor_position_gap_max": max(template_anchor_gaps) if template_anchor_gaps else None,
            "anchor_rows_missing_signature_count": len(template_anchor_missing_ordinals),
            "anchor_rows_missing_signature_first_ordinals": template_anchor_missing_ordinals[:64],
            "fallback_search_rows": len(template_fallback_searches),
            "fallback_occurrences_tested": sum(template_fallback_searches.values()),
            "template_anchored_sequence_rows": len(template_selected_positions),
            "template_anchor_sequence_all_rows": template_anchored_all,
            "template_anchor_sequence_failed_ordinals": template_anchor_failures[:64],
            "template_anchor_sequence_gap_min": min(template_selected_gaps) if template_selected_gaps else None,
            "template_anchor_sequence_gap_max": max(template_selected_gaps) if template_selected_gaps else None,
            "template_anchor_sequence_tail_bytes": len(extra) - template_selected_positions[-1] if template_selected_positions else None,
            "boundary_model": "u32 ordinal at row+0, followed by 00 6c 07 01 template at row+20; starts selected in ordinal order; last row extends to EOF",
            "boundary_model_status": "supported_L1_candidate" if template_boundary_model_supported else "unresolved",
            "rows_with_ordinal_and_template": len(template_selected_positions) if anchored_ordinals_valid else None,
            "record_length_min": min(record_lengths) if record_lengths else None,
            "record_length_max": max(record_lengths) if record_lengths else None,
            "record_length_mean": sum(record_lengths) / len(record_lengths) if record_lengths else None,
            "record_length_median": sorted(record_lengths)[len(record_lengths) // 2] if record_lengths else None,
            "all_records_partition_payload_to_eof": template_boundary_model_supported,
            "first_8_records_start_length": [[template_selected_positions[i], record_lengths[i]] for i in range(min(8, len(template_selected_positions)))],
            "row_relative_byte_slot_profile_4_to_64": row_slot_profile,
            "first_8_boundary_anchored_rows": row_samples,
            "relative_distances_top": [[distance, amount] for distance, amount in template_gaps.most_common(12)],
            "first_8_post_ordinal_u32_hex_modes": [counter.most_common(5) for counter in prefix_slots],
            "interpretation": "84,199 direct ordinal matches carry this template exactly at +20; 60 ordinals required fallback search and also form one full ordinal/template sequence. This supports an L1 boundary candidate, not an external or runtime validation.",
        },
        "year_sliding_window_probe": {
            "encoding": "u16 little-endian years 1800..2100 in sliding windows at candidate ordinal position +4..+35",
            "candidate_positions": len(positions), "year_like_hits": year_hits,
            "relative_offsets_top": [[offset, amount] for offset, amount in year_offsets.most_common(12)],
            "template_collision_offsets": [[offset, amount] for offset, amount in year_template_collisions.most_common(8)],
            "non_template_year_offsets_top": [[offset, amount - year_template_collisions.get(offset, 0)] for offset, amount in year_offsets.most_common(12) if amount > year_template_collisions.get(offset, 0)],
            "stable_year_field_offset": any(amount - year_template_collisions.get(offset, 0) >= max(32, int(len(positions) * 0.5)) for offset, amount in year_offsets.items()),
            "interpretation": "range-only hits at +21/+25/+29/+33 collide with repeated 0x00076c00 (1900) template bytes; no year field inferred",
        },
        "row_count_conservation": {
            "extra_header_count": count, "main_table_3_header_count": main_count,
            "header_counts_equal": count == main_count,
            "ordinal_sequence_positions_found": len(positions), "ordinal_count_conserved": len(positions) == count,
            "ordinal_position_min_gap": min(gaps) if gaps else None,
            "ordinal_position_max_gap": max(gaps) if gaps else None,
            "ordinal_position_mean_gap": (sum(gaps) / len(gaps)) if gaps else None,
            "payload_bytes_after_header": len(extra) - 12,
            "mean_bytes_per_header_row": (len(extra) - 12) / count if count else None,
            "boundary_conservation": template_boundary_model_supported,
            "reason": ("template-anchored ordinal candidates form a full 84,259-row partition through EOF" if template_boundary_model_supported else "ordinal count matches the header but no full payload partition is conserved; retain the short-gap counterexample"),
        },
    }


def _entry_analysis(entry: dict[str, Any], raw: bytes) -> dict[str, Any]:
    name = PurePosixPath(entry["path"]).name
    is_table = re.fullmatch(r"table_(\d+)\.dat", name) is not None
    table_id = int(re.fullmatch(r"table_(\d+)\.dat", name).group(1)) if is_table else None
    header_ok = len(raw) >= 14 and raw[:6] == b"\x03\x01tad."
    version = struct.unpack_from("<H", raw, 6)[0] if header_ok else None
    count = struct.unpack_from("<I", raw, 8)[0] if header_ok else None
    stride = _fixed_stride(count, len(raw)) if count is not None else None
    if not header_ok:
        model = "non_tad_or_header_unrecognized"
        boundary: dict[str, Any] = {"status": "unresolved", "reason": "payload lacks expected tad. v3569 header"}
    elif is_table and count == 0:
        model = "empty_table_payload"
        boundary = {"status": "empty", "count": 0, "payload_bytes": len(raw), "tail_hex": raw[14:].hex()[:64]}
    elif stride is not None:
        model = "fixed_stride"
        boundary = {"status": "arithmetic_candidate", "count": count, "stride": stride, "formula": f"14 + {count} * {stride} + 8 = {len(raw)}", "evidence_level": "L1"}
    else:
        model = "variable_or_nonstandard"
        boundary = {"status": "unresolved", "count": count, "payload_bytes": len(raw), "standard_14_plus_Nxstride_plus_8": False}
    analysis: dict[str, Any] = {
        "path": entry["path"], "entry_type": "table" if is_table else "auxiliary",
        "table_id": table_id, "packed_size": entry["packed_size"], "payload_size": len(raw),
        "payload_sha256": hashlib.sha256(raw).hexdigest(), "header_valid": header_ok,
        "payload_version": version, "record_count_header": count,
        "header_extra_hex": raw[12:14].hex() if header_ok else None,
        "row_boundary": boundary, "row_model": model,
        "entity_mapping": ENTITY_MAP.get(table_id, {"entity": None, "tier": "unknown", "basis": "no table-number-to-entity evidence established"}) if is_table else None,
        "schema_alignment": None,
        "business_field_result": {"status": "no_named_field", "note": "No independent L2 field anchor assigned by this generic census; see table-specific report notes."},
        "raw_samples": {"prefix_hex": raw[:min(48, len(raw))].hex(), "printable_ascii_runs": _string_samples(raw)},
    }
    if table_id in ENTITY_MAP and ENTITY_MAP[table_id].get("entity"):
        entity = ENTITY_MAP[table_id]["entity"]
        analysis["schema_alignment"] = {"entity": ENTITY_NAMES.get(entity), "confidence_tier": ENTITY_MAP[table_id]["tier"], "sequence_alignment": "not established from binary row bytes"}
    if table_id == 3:
        analysis["business_field_result"] = {"status": "L2_sample", "field": "club.dbnm (name)", "note": "Named club strings at DUNI/name anchors cross-match known club names; see VARLEN_ROWS.md. Full row boundaries remain incomplete."}
    elif table_id == 24:
        analysis["business_field_result"] = {"status": "L2_sample", "field": "team.Tsti (stadium reference)", "note": "14 named clubs' Team.Tsti candidates resolve through table_21 rdui to expected stadium DBIDs/coordinates; offset is empirical, not a full row serializer."}
    elif table_id == 8:
        analysis["business_field_result"] = {"status": "L2_entity_value", "field": "language name string (slot; dbnm/Lnam candidates)", "note": "Readable Albanian/English language labels are independent semantic anchors; mapping the first string slot to a specific schema code is not established."}
    elif table_id == 7:
        analysis["business_field_result"] = {"status": "L2_sample", "field": "media_source.dbnm (name) candidate", "note": "Readable publication names and URLs (e.g. Daily Mirror, Liverpool Echo) are identifiable; table-to-entity and row serializer remain candidates."}
    if stride is not None and count is not None:
        analysis["slot_profile"] = _profile_fixed(raw, count, stride)
    # Conservative content signatures useful in the human review. These do
    # not, on their own, establish rows or business names.
    if header_ok and count is not None and count > 0:
        # Variable-row tables have no row-relative offset to validate yet.
        # Keep a bounded byte-window probe as exploratory evidence; fixed-row
        # candidates are tested exhaustively by _profile_fixed above.
        repeated = []
        needle_set: set[int] = set()
        probe_end = min(len(raw), 14 + 256 * 1024)
        pos = 14
        while pos + 8 <= probe_end:
            lo, hi = struct.unpack_from("<II", raw, pos)
            if lo == hi and lo not in needle_set:
                needle_set.add(lo)
                if len(repeated) < 8 and lo not in (0, 0xFFFFFFFF):
                    repeated.append({"offset": pos, "repeated_u32_value_candidate": lo})
            pos += 1
        analysis["repeated_u32_probe_samples"] = repeated
        analysis["repeated_u32_probe_scope"] = {"start": 14, "end_exclusive": probe_end, "full_payload_scanned": probe_end == len(raw)}
    return analysis


def _classify_auxiliary(name: str) -> dict[str, Any]:
    if name == "table_extra_24.dat":
        return {"model": "ordinal_keyed_fixed_stride", "basis": "12-byte header + 82-byte rows; business semantics unresolved"}
    if name in ("table_extra_3.dat", "table_extra_9.dat"):
        return {"model": "ordinal_tagged_variable_payload", "basis": "ordinal markers found; generic row boundaries unresolved"}
    if re.fullmatch(r"name_table_\d\.dat", name):
        return {"model": "12-byte_metadata_rows", "basis": "metadata rows described in DBDAT_FORMAT.md; some slots unresolved"}
    if re.fullmatch(r"name_table_extra_\d\.dat", name):
        return {"model": "length_prefixed_string_pool", "basis": "repeated string_id/UTF-8 byte length/string records"}
    return {"model": "unresolved_auxiliary", "basis": "non-numeric archive member; retained in full directory census"}


def _schema_inventory(entity: str) -> dict[str, Any] | None:
    schema_ref = ENTITY_NAMES.get(entity)
    if not schema_ref:
        return None
    filename, record_id = schema_ref.split("#", 1)
    schema_path = ROOT / "reports" / "editor_schema" / "master.json"
    master = json.loads(schema_path.read_text(encoding="utf-8"))
    records = master.get("entities", {}).get(filename, [])
    for record in records:
        if record.get("id") == record_id:
            fields = record.get("fields", [])
            return {
                "field_count": len(fields),
                "field_sequence": [{"code": field.get("field"), "name": field.get("name"), "type": field.get("type")} for field in fields],
                "width_alignment": "not established; schema field order/type is an alignment target, not a disk-width claim",
            }
    return None


def _analyze_auxiliary(name: str, raw: bytes) -> dict[str, Any]:
    model = _classify_auxiliary(name)
    result: dict[str, Any] = {"model": model["model"], "basis": model["basis"], "row_boundary": {"status": "unresolved"}}
    if len(raw) < 12 or raw[:6] != b"\x03\x01tad.":
        result["row_boundary"] = {"status": "not_applicable_or_unrecognized", "prefix_hex": raw[:24].hex()}
        return result
    count = struct.unpack_from("<I", raw, 8)[0]
    result["count_header"] = count
    if re.fullmatch(r"name_table_\d\.dat", name):
        exact = len(raw) == 12 + count * 12
        result.update({"model": "12-byte_metadata_rows", "row_boundary": {"status": "exact_fixed_stride" if exact else "unresolved", "formula": f"12 + {count}×12 = {len(raw)}", "stride": 12 if exact else None}, "semantic_slots": "u16 metadata columns at +0/+6/+8/+10 and u32 ordinal at +2; most semantics unresolved"})
    elif re.fullmatch(r"name_table_extra_\d\.dat", name):
        pos = 12
        valid = 0
        sequential = True
        samples = []
        try:
            for expected in range(count):
                if pos + 8 > len(raw):
                    raise ValueError("truncated id/length pair")
                string_id, length = struct.unpack_from("<II", raw, pos)
                pos += 8
                if length > len(raw) - pos:
                    raise ValueError("string length exceeds payload")
                text = raw[pos:pos + length].decode("utf-8")
                if string_id != expected:
                    sequential = False
                if len(samples) < 5:
                    samples.append({"string_id": string_id, "text": text[:80]})
                pos += length
                valid += 1
        except (ValueError, UnicodeDecodeError) as exc:
            result["parse_error"] = str(exc)
        exact = valid == count and pos == len(raw)
        result.update({"model": "length_prefixed_string_pool", "row_boundary": {"status": "full_stream_consumed" if exact else "unresolved", "records_parsed": valid, "payload_consumed": pos, "payload_size": len(raw), "ids_sequential_0_to_count_minus_1": sequential}, "samples": samples})
    elif name == "table_extra_24.dat":
        body = raw[12:]
        exact = len(body) == count * 82
        ordinals_ok = exact and all(struct.unpack_from("<I", body, i * 82)[0] == i for i in range(count))
        varying = []
        if exact:
            for off in range(4, 82):
                values = {body[i * 82 + off] for i in range(count)}
                if len(values) > 1:
                    varying.append({"offset": off, "values": sorted(values) if len(values) <= 16 else None, "distinct": len(values)})
        byte81_counts = collections.Counter(body[i * 82 + 81] for i in range(count)) if exact else collections.Counter()
        u16_at_10 = collections.Counter(struct.unpack_from("<H", body, i * 82 + 10)[0] for i in range(count)) if exact else collections.Counter()
        result.update({"model": "ordinal_keyed_fixed_stride", "row_boundary": {"status": "exact_fixed_stride" if exact else "unresolved", "formula": f"12 + {count}×82 = {len(raw)}", "stride": 82 if exact else None}, "ordinal_equals_0_to_count_minus_1": ordinals_ok, "variable_byte_offsets": varying, "u16_at_offset_10_distinct": len(u16_at_10), "u16_at_offset_10_range": [min(u16_at_10), max(u16_at_10)] if u16_at_10 else None, "u16_at_offset_10_values": sorted(u16_at_10), "byte81_histogram": {str(k): v for k, v in sorted(byte81_counts.items())}, "semantic_field_names": None})
    elif name in ("table_extra_3.dat", "table_extra_9.dat"):
        result.update({"model": "ordinal_tagged_variable_payload", "row_boundary": {"status": "unresolved", "header_count": count, "fixed_stride_after_12": (len(raw) - 12) / count if count else None}, "known_negative": "offset/length arrays and simple contiguous ordinal+length+UTF-8 row model are refuted; see EXTRA_TABLES.md"})
    return result


def _attach_schema_inventory(record: dict[str, Any]) -> None:
    mapping = record.get("entity_mapping") or {}
    entity = mapping.get("entity")
    if entity:
        record["schema_alignment"]["field_inventory"] = _schema_inventory(entity)


def _enrich_table(record: dict[str, Any], raw: bytes, db: Any) -> None:
    _attach_schema_inventory(record)
    if record.get("table_id") == 2:
        count = record["record_count_header"]
        stride = record.get("row_boundary", {}).get("stride")
        if stride == 43:
            latitudes = [struct.unpack_from("<f", raw, 14 + i * stride + 1)[0] for i in range(count)]
            longitudes = [struct.unpack_from("<f", raw, 14 + i * stride + 5)[0] for i in range(count)]
            identities = [struct.unpack_from("<II", raw, 14 + i * stride + 34) for i in range(count)]
            row0 = {"row_index": 0, "duni_candidate": identities[0][0] if identities[0][0] == identities[0][1] else None, "latitude_f32_candidate": latitudes[0], "longitude_f32_candidate": longitudes[0]}
            record["coordinate_probe"] = {"latitude_offset": 1, "longitude_offset": 5, "latitude_valid_rows": sum(math.isfinite(x) and -90 <= x <= 90 for x in latitudes), "longitude_valid_rows": sum(math.isfinite(x) and -180 <= x <= 180 for x in longitudes), "latitude_min_max": [min(latitudes), max(latitudes)], "longitude_min_max": [min(longitudes), max(longitudes)], "repeated_u32_identity_rows": sum(a == b for a, b in identities), "unique_repeated_u32_ids": len({a for a, b in identities if a == b}), "sample": row0}
            record["business_field_result"] = {"status": "L2_sample", "field": "city.Clat/Clon (coordinate candidates, row+1/+5)", "note": "All 56,293 rows have plausible latitude/longitude float32 values; row DUNI candidate 5 gives (51.05434, 3.71742), matching Ghent city-centre coordinates. Schema names Clat/Clon are aligned by meaning; no city-name serializer is claimed."}
    if record.get("table_id") == 41:
        decoded = db._decode_currency_table(raw)
        first = decoded["records"][0] if decoded["records"] else None
        record["row_boundary"] = {
            "status": "all_rows_fully_consumed" if decoded["bytes_consumed"] == len(raw) else "unresolved",
            "count": decoded["record_count"], "rows_decoded": len(decoded["records"]),
            "bytes_consumed": decoded["bytes_consumed"], "payload_size": len(raw),
            "record_shape": "4 UTF-8 strings + f32 + u32 history_count + count×7-byte history items + 13-byte trailer",
            "evidence_level": "L1",
        }
        record["row_model"] = "variable_length_rows_fully_consumed"
        record["currency_sample"] = {"first_record_strings": first["strings"] if first else [], "first_record_current_rate_f32": first["current_rate_f32"] if first else None, "history_items": len(first["history"]) if first else 0}
        record["business_field_result"] = {"status": "L2_entity_value", "field": "currency name string (slot 0; dbnm/Cnam candidates)", "note": "Recognizable currency names such as 'Albanian Lek' support currency semantics at L2; assigning string slot 0 to dbnm versus Cnam is not proven. Historical rate values are structurally decoded at L1, not independently audited."}


def census(db_dir: Path) -> dict[str, Any]:
    db = _db_module()
    archive_path = db._archive_path(db_dir, "server_db.dat")
    if not archive_path.is_file():
        raise FileNotFoundError(archive_path)
    container, layout = db._read_archive(archive_path)
    results = []
    for entry in layout["entries"]:
        if PurePosixPath(entry["path"]).name == "table_21.dat":
            # b47 owns the stadium payload. Preserve the directory slot, but do
            # not decompress or inspect its bytes in this task.
            record = {
                "path": entry["path"], "entry_type": "table", "table_id": 21,
                "packed_size": entry["packed_size"], "payload_size": entry["size"],
                "payload_sha256": None, "header_valid": None, "payload_version": None,
                "record_count_header": None, "header_extra_hex": None,
                "row_boundary": {"status": "excluded", "reason": "b47 claim; payload not opened by b50"},
                "row_model": "excluded_by_scope", "entity_mapping": {"entity": "stadium", "tier": "confirmed", "basis": "pre-existing DBDAT_FORMAT.md evidence; payload excluded from b50"},
                "schema_alignment": {"entity": "stadium.xml#stad", "confidence_tier": "confirmed", "sequence_alignment": "not examined in b50"},
                "business_field_result": {"status": "excluded", "note": "table_21 payload delegated to b47; no b50 inspection"},
                "raw_samples": {"prefix_hex": "", "printable_ascii_runs": []},
                "excluded_from_b50": EXCLUDED["table_21"],
            }
            results.append(record)
            continue
        raw = db._decompress_entry(container, layout["data_base"], entry)
        record = _entry_analysis(entry, raw)
        if record["entry_type"] == "table":
            _enrich_table(record, raw, db)
        else:
            aux_name = PurePosixPath(entry["path"]).name
            aux = _analyze_auxiliary(aux_name, raw)
            if aux_name == "simple_vars.dat":
                record["header_u32_at_8"] = record["record_count_header"]
                record["record_count_header"] = None
                aux["record_count_semantics"] = "not established; header u32 is not asserted to be a row count"
            record["auxiliary_model"] = aux
            record["row_boundary"] = aux.get("row_boundary", record["row_boundary"])
            record["row_model"] = aux.get("model", record["row_model"])
            aux_name = PurePosixPath(entry["path"]).name
            aux_entity = {"table_extra_3.dat": ("club", "candidate"), "table_extra_9.dat": ("nation", "candidate"), "table_extra_24.dat": ("team", "candidate")}.get(aux_name)
            if aux_entity:
                record["entity_mapping"] = {"entity": aux_entity[0], "tier": aux_entity[1], "basis": "paired row count/ordinal or known payload relation; auxiliary schema fields unresolved"}
                record["schema_alignment"] = {"entity": ENTITY_NAMES.get(aux_entity[0]), "confidence_tier": aux_entity[1], "sequence_alignment": "auxiliary slots not aligned to schema"}
            if aux_name == "table_extra_24.dat":
                record["extra_24_verification"] = aux
                record["business_field_result"] = {"status": "no_named_field", "note": "All 84,507×82 row bytes were profiled after separating the ordinal key; only +10/+11/+81 vary. +10 as u16 has 45 values (0..1799), +81 is {0:79890,2:4616,99:1}. No schema code or independent L2 anchor maps them; table_24 row identity remains unparsed. Exhaustive observable-slot negative, semantics remain unknown."}
        results.append(record)
    results.sort(key=lambda item: (item.get("record_count_header") is None, item.get("record_count_header") or 0, item["path"]))
    tables = [x for x in results if x["entry_type"] == "table"]
    aux = [x for x in results if x["entry_type"] == "auxiliary"]
    table_counts = {x["path"].rsplit("/", 1)[-1]: x.get("record_count_header") for x in tables}
    by_digest: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for item in results:
        if item.get("payload_sha256"):
            by_digest[item["payload_sha256"]].append(item)
    for peers in by_digest.values():
        if len(peers) > 1:
            names = sorted(PurePosixPath(peer["path"]).name for peer in peers)
            for peer in peers:
                peer["identical_payload_members"] = names
                if peer["entry_type"] == "auxiliary":
                    table_peer = next((candidate for candidate in peers if candidate["entry_type"] == "table"), None)
                    if table_peer:
                        peer["row_boundary"] = {**table_peer["row_boundary"], "status": "byte_identical_alias", "identical_to": PurePosixPath(table_peer["path"]).name, "evidence_level": "L1"}
                        peer["row_model"] = f"byte_identical_alias_of_{PurePosixPath(table_peer['path']).name}"
    for item in aux:
        match = re.fullmatch(r"table_extra_(\d+)\.dat", PurePosixPath(item["path"]).name)
        if match:
            main_name = f"table_{match.group(1)}.dat"
            item["auxiliary_model"]["paired_main_table_count"] = table_counts.get(main_name)
            item["auxiliary_model"]["count_matches_main_table"] = table_counts.get(main_name) == item.get("record_count_header")
    by_name = {PurePosixPath(entry["path"]).name: entry for entry in layout["entries"]}
    extra3 = db._decompress_entry(container, layout["data_base"], by_name["table_extra_3.dat"])
    main3 = db._decompress_entry(container, layout["data_base"], by_name["table_3.dat"])
    special_attacks = {"server_table_extra_3": _extra3_deep_analysis(extra3, main3)}
    extra3_item = next((item for item in aux if PurePosixPath(item["path"]).name == "table_extra_3.dat"), None)
    extra3_boundary = special_attacks["server_table_extra_3"]["template_anchor_probe"]
    if extra3_item and extra3_boundary["boundary_model_status"] == "supported_L1_candidate":
        extra3_item["row_boundary"] = {"status": "supported_L1_candidate", "count": extra3_item["record_count_header"], "method": extra3_boundary["boundary_model"], "rows_with_ordinal_and_template": extra3_boundary["rows_with_ordinal_and_template"], "record_length_min": extra3_boundary["record_length_min"], "record_length_max": extra3_boundary["record_length_max"], "record_length_mean": extra3_boundary["record_length_mean"], "payload_partition_to_eof": extra3_boundary["all_records_partition_payload_to_eof"], "evidence_level": "L1"}
        extra3_item["row_model"] = "template_anchored_variable_rows"
    return {
        "meta": {
            "source_archive": str(archive_path), "evidence_level": "L1 (installed archive bytes read-only; workspace decoder; no game/editor launch)",
            "container_format": "tad. v3569 + embedded FMF + Zstandard entries", "directory_entries": len(results),
            "numeric_tables": len(tables), "auxiliary_entries": len(aux),
            "excluded_scope": EXCLUDED,
            "boundary_rule": "For numeric TAD payloads test 14 + N×stride + 8; divisibility is an L1 candidate, not schema proof.",
        },
        "entity_mapping_tiers": {
            "confirmed": [x["table_id"] for x in tables if x["entity_mapping"] and x["entity_mapping"].get("tier") == "confirmed"],
            "candidate": [x["table_id"] for x in tables if x["entity_mapping"] and x["entity_mapping"].get("tier") == "candidate"],
            "unknown": [x["table_id"] for x in tables if not x["entity_mapping"] or x["entity_mapping"].get("tier") == "unknown"],
            "warning": "Only explicit evidence-backed mappings are listed; no assumption that server and client table numbers align.",
        },
        "entries": results,
        "special_attacks": special_attacks,
        "limits": [
            "A fixed-stride arithmetic fit alone does not identify schema fields or entity.",
            "Repeated-u32 hits in variable payloads are candidate identities unless a row boundary and external/schema link are separately established.",
            "This census is L1. It contains no L4 game/editor load tests; project-wide L4 remains 0.",
        ],
    }


def markdown(data: dict[str, Any]) -> str:
    meta = data["meta"]
    lines = [
        "# server_db.dat 77 项普查（b50）", "",
        f"- 来源：`{meta['source_archive']}`（只读）", f"- 目录项：{meta['directory_entries']}（数值主表 {meta['numeric_tables']}；辅助项 {meta['auxiliary_entries']}）",
        f"- 证据等级：{meta['evidence_level']}", "- **L4=0**；行长度算式、重复身份模式、自家脚本统计均为 L1，不能表述为游戏加载验证。", "",
        "## 范围与判读", "", "排除：table_21（b47）、people_db/basic_people_db（b41）、历史五项（b30/b51）、lang_update/lang_db（b12/b29）、summary（b51）。",
        "目录中 77 项包括数值 `table_N` 与辅助成员；辅助成员也保留模型或明确未解结论。固定步长仅在 `14 + N×stride + 8` 精确整除时列为算术候选，不能单独证明业务 schema。",
        "表号→entity 映射分档见机读 JSON。确认/候选仅列证据充分项；其他一律未知，不猜 client/server 编号对应。", "",
        "## 总览", "", "| 成员 | 类型 | count | payload B | 边界/模型 | entity → schema | 业务字段 / 结论 |", "|---|---|---:|---:|---|---|---|"
    ]
    for item in data["entries"]:
        count = item.get("record_count_header")
        count_s = "—" if count is None else f"{count:,}"
        boundary = item["row_model"]
        if item["row_boundary"].get("status") == "arithmetic_candidate":
            boundary += f" ({item['row_boundary']['stride']} B)"
        elif item["row_boundary"].get("status") == "unresolved":
            boundary += "（未解）"
        entity = item.get("entity_mapping")
        entity_s = "—" if not entity else (f"{entity.get('entity')} / {entity.get('tier')}" if entity.get("entity") else "unknown")
        if item.get("schema_alignment") and item["schema_alignment"].get("entity"):
            entity_s += f" `{item['schema_alignment']['entity']}`"
        business = item.get("business_field_result", {}).get("status", "未标注")
        if item.get("table_id") in (2, 3, 24, 25, 41, 10):
            business = {2: "Clat/Clon 坐标候选：L2 Ghent 坐标锚点", 3: "club.dbnm 名称锚点：L2 样例；行边界未闭合", 24: "Team.Tsti→stadium rdui：L2 多俱乐部交叉", 25: "competition entity 映射成立；二进制字段无可命名 L2 项", 41: "currency 名称值：L2 样例；dbnm/Cnam 槽归属未证", 10: "无可命名字段（边界未解）"}[item["table_id"]]
        if item.get("table_id") == 7:
            business = "Daily Mirror/Liverpool Echo 等 publication name + URL：L2 语义锚点；media_source.dbnm 为候选，边界未解"
        elif item.get("table_id") == 8:
            business = "Albanian/English 等 language name：L2 语义锚点；dbnm/Lnam 字段槽位未对齐"
        if item.get("path", "").endswith("table_extra_24.dat"):
            business = "+10/+11/+81 三处变化已穷尽，语义无可命名字段"
        lines.append(f"| `{item['path']}` | {item['entry_type']} | {count_s} | {item['payload_size']:,} | {boundary} | {entity_s} | {business} |")
    lines.extend(["", "## 每项详表", ""])
    for item in data["entries"]:
        name = item["path"]
        lines.extend([f"### `{name}`", ""])
        if item["entry_type"] == "table":
            lines.append(f"- 计数头：{item.get('record_count_header')}；payload：{item['payload_size']:,} B；SHA-256：`{item['payload_sha256']}`。")
            lines.append(f"- 行边界：**{item['row_model']}**；{json.dumps(item['row_boundary'], ensure_ascii=False, separators=(',', ':'))}。")
            if item.get("currency_sample"):
                lines.append(f"- currency 样例：`{json.dumps(item['currency_sample'], ensure_ascii=False)}`。")
            if item.get("coordinate_probe"):
                lines.append(f"- city 坐标槽探针：`{json.dumps(item['coordinate_probe'], ensure_ascii=False)}`。")
            em = item.get("entity_mapping") or {}
            lines.append(f"- entity/schema：{em.get('entity') or '未知'}（{em.get('tier', 'unknown')}）；依据：{em.get('basis', '无可用映射证据')}。")
            profile = item.get("slot_profile")
            if profile:
                lines.append(f"- 槽位：{profile.get('stride')} B；首 u32 ordinal={profile.get('ordinal_u32_at_row_start')}；变化字节数={len(profile.get('varying_byte_slots', []))}；重复-u32 identity 候选={profile.get('repeated_u32_identity_candidates', [])}。")
                if profile.get("varying_byte_slots"):
                    lines.append(f"- 变化槽明细：`{json.dumps(profile['varying_byte_slots'], ensure_ascii=False, separators=(',', ':'))}`")
            lines.append(f"- 业务字段：{item['business_field_result']['note']}")
            if item.get("repeated_u32_probe_samples"):
                lines.append(f"- 变长流重复-u32 样例（仅定位线索，不作 row/DBID 断言）：`{json.dumps(item['repeated_u32_probe_samples'], ensure_ascii=False)}`")
        else:
            model = item.get("auxiliary_model", {})
            lines.append(f"- payload：{item['payload_size']:,} B；模型：**{item.get('row_model', model.get('model'))}**；依据：{model.get('basis')}。")
            lines.append(f"- 边界结论：`{json.dumps(item['row_boundary'], ensure_ascii=False, separators=(',', ':'))}`。")
            if item.get("identical_payload_members"):
                lines.append(f"- 解压 payload 逐字节 SHA-256 相同的成员：`{item['identical_payload_members']}`；按主表边界模型继承只作为 L1 结构别名。")
            if name.endswith("table_extra_3.dat"):
                deep = data.get("special_attacks", {}).get("server_table_extra_3", {})
                anchor = deep.get("template_anchor_probe", {})
                lines.append(f"- 变长行锚定：{json.dumps({key: anchor.get(key) for key in ('boundary_model_status','rows_with_ordinal_and_template','record_length_min','record_length_max','record_length_mean','all_records_partition_payload_to_eof')}, ensure_ascii=False)}。")
                lines.append(f"- row-relative 4..64 byte-slot profile：`{json.dumps(anchor.get('row_relative_byte_slot_profile_4_to_64', []), ensure_ascii=False)}`；样本行：`{json.dumps(anchor.get('first_8_boundary_anchored_rows', []), ensure_ascii=False)}`。")
            if item.get("extra_24_verification"):
                v = item["extra_24_verification"]
                lines.append(f"- 82 B 模型复核：边界={v['row_boundary']['status']}；ordinal 全量相等={v['ordinal_equals_0_to_count_minus_1']}；变化偏移：`{json.dumps(v['variable_byte_offsets'], ensure_ascii=False)}`；+10/+11 组合 u16 唯一值：`{v['u16_at_offset_10_values']}`；+81 频数：`{v['byte81_histogram']}`。遍历 84,507 行所有槽位后，三处变化都无 schema/L2 对齐，字段命名数 0；这是当前可观察数据下的穷尽负结论，非宣称字段无语义。")
            lines.append("- 对应字段语义：未确认；不将 ordinal 键或辅助结构误称为业务字段。")
        lines.append(f"- 前缀样本：`{item['raw_samples']['prefix_hex']}`；ASCII 线索：`{json.dumps(item['raw_samples']['printable_ascii_runs'], ensure_ascii=False)}`。")
        lines.append("")
    lines.extend([
        "## 验收边界与未解", "",
        "- table_extra_24：82 B/行与 ordinal=0..84,506 为全量 L1 结构事实；仅 +10、+11、+81 变化，业务语义穷尽但没有可信命名。",
        "- table_extra_3：b37 偏移/长度/连续字符串/定长 ordinal/slot-stride/periodic-u32 路线已由本轮重跑。新增 `+20 == 00 6c 07 01` 模板锚定经 60 个 fallback 补齐 84,259 个 ordinal，连续覆盖至 EOF，形成 L1 行边界候选；原始 9 B/5 B 贪心短跳反例仍保留，说明不带模板的序列扫描不可靠。字段语义仍无可命名项。详细数字见机读 `special_attacks.server_table_extra_3`。",
        "- table_24：行边界仍未闭合；Team.Tsti 的多俱乐部交叉只证明业务关联字段候选，不代表全行反序列化完成。",
        "- 对未命名表，结论为“当前材料无可命名字段”，而非语义不存在。schema width alignment 未通过原始序列化器或 L2 数据验证时不做字段猜测。",
        "- 证据等级：本 census 的字节与自家统计均为 L1；另行标注的俱乐部真实名称/球场关系为既有 L2 参照；L3 未新增；L4=0。", "",
        "## 重跑", "", "```powershell", "py -V:3.12 -I scripts/b50_serverdb_census.py --help", "py -V:3.12 -I scripts/b50_serverdb_census.py --selftest", "py -V:3.12 -I scripts/b50_serverdb_census.py --table 24", "py -V:3.12 -I scripts/b50_serverdb_census.py --json", "```", ""
    ])
    return "\n".join(lines)


def _inside_workspace(path: Path) -> Path:
    full = path.resolve()
    if not full.is_relative_to(ROOT.resolve()):
        raise ValueError(f"output must stay inside worktree: {path}")
    full.parent.mkdir(parents=True, exist_ok=True)
    return full


def one_entry(db_dir: Path, selector: str) -> dict[str, Any] | None:
    db = _db_module()
    archive_path = db._archive_path(db_dir, "server_db.dat")
    container, layout = db._read_archive(archive_path)
    wanted = PurePosixPath(selector).name
    for entry in layout["entries"]:
        if PurePosixPath(entry["path"]).name == wanted:
            if wanted == "table_21.dat":
                return {"path": entry["path"], "entry_type": "table", "table_id": 21, "packed_size": entry["packed_size"], "payload_size": entry["size"], "row_model": "excluded_by_scope", "row_boundary": {"status": "excluded", "reason": "b47 claim; payload not opened by b50"}, "excluded_from_b50": EXCLUDED["table_21"]}
            raw = db._decompress_entry(container, layout["data_base"], entry)
            result = _entry_analysis(entry, raw)
            if result["entry_type"] == "table":
                _enrich_table(result, raw, db)
            else:
                aux = _analyze_auxiliary(wanted, raw)
                result["auxiliary_model"] = aux
                result["row_boundary"] = aux.get("row_boundary", result["row_boundary"])
                result["row_model"] = aux.get("model", result["row_model"])
                aux_entity = {"table_extra_3.dat": ("club", "candidate"), "table_extra_9.dat": ("nation", "candidate"), "table_extra_24.dat": ("team", "candidate")}.get(wanted)
                if aux_entity:
                    result["entity_mapping"] = {"entity": aux_entity[0], "tier": aux_entity[1], "basis": "paired row count/ordinal or known payload relation; auxiliary schema fields unresolved"}
                    result["schema_alignment"] = {"entity": ENTITY_NAMES.get(aux_entity[0]), "confidence_tier": aux_entity[1], "sequence_alignment": "auxiliary slots not aligned to schema"}
                if wanted == "table_extra_24.dat":
                    result["extra_24_verification"] = aux
                    result["business_field_result"] = {"status": "no_named_field", "note": "Only +10/+11/+81 vary beyond ordinal; no schema code or independent L2 anchor maps them, so the observable-slot semantic result remains unnamed."}
                if wanted == "table_extra_3.dat":
                    main_entry = next((candidate for candidate in layout["entries"] if PurePosixPath(candidate["path"]).name == "table_3.dat"), None)
                    if main_entry is not None:
                        main_raw = db._decompress_entry(container, layout["data_base"], main_entry)
                        deep = _extra3_deep_analysis(raw, main_raw)
                        result["extra_3_deep_analysis"] = deep
                        boundary = deep["template_anchor_probe"]
                        if boundary["boundary_model_status"] == "supported_L1_candidate":
                            result["row_boundary"] = {"status": "supported_L1_candidate", "count": result["record_count_header"], "method": boundary["boundary_model"], "rows_with_ordinal_and_template": boundary["rows_with_ordinal_and_template"], "record_length_min": boundary["record_length_min"], "record_length_max": boundary["record_length_max"], "record_length_mean": boundary["record_length_mean"], "payload_partition_to_eof": boundary["all_records_partition_payload_to_eof"], "evidence_level": "L1"}
                            result["row_model"] = "template_anchored_variable_rows"
            return result
    return None


def selftest(db_dir: Path) -> dict[str, Any]:
    data = census(db_dir)
    entries = data["entries"]
    by_name = {PurePosixPath(x["path"]).name: x for x in entries}
    checks = {
        "directory_77": data["meta"]["directory_entries"] == 77,
        "numeric_table_count_59": data["meta"]["numeric_tables"] == 59,
        "excluded_stadium_not_omitted_from_directory": "table_21.dat" in by_name,
        "table24_team_mapping": by_name["table_24.dat"]["entity_mapping"].get("entity") == "team",
        "old_save_23_exact_payload_alias": by_name["table_for_old_save_23.dat"].get("row_boundary", {}).get("status") == "byte_identical_alias",
        "table2_city_coordinate_l2_anchor": by_name["table_2.dat"].get("coordinate_probe", {}).get("latitude_valid_rows") == 56293 and by_name["table_2.dat"].get("coordinate_probe", {}).get("longitude_valid_rows") == 56293 and abs(by_name["table_2.dat"].get("coordinate_probe", {}).get("sample", {}).get("latitude_f32_candidate", 0) - 51.05434) < 0.001,
        "extra24_exact_82_stride": by_name["table_extra_24.dat"].get("extra_24_verification", {}).get("row_boundary", {}).get("status") == "exact_fixed_stride" and by_name["table_extra_24.dat"].get("extra_24_verification", {}).get("row_boundary", {}).get("stride") == 82,
        "extra24_ordinals_all_rows": by_name["table_extra_24.dat"].get("extra_24_verification", {}).get("ordinal_equals_0_to_count_minus_1") is True,
        "extra24_three_variable_business_offsets": [x["offset"] for x in by_name["table_extra_24.dat"].get("extra_24_verification", {}).get("variable_byte_offsets", [])] == [10, 11, 81],
        "extra3_deep_routes_present": "server_table_extra_3" in data.get("special_attacks", {}),
        "extra3_full_template_anchor_sequence": data.get("special_attacks", {}).get("server_table_extra_3", {}).get("template_anchor_probe", {}).get("template_anchor_sequence_all_rows") is True and data.get("special_attacks", {}).get("server_table_extra_3", {}).get("template_anchor_probe", {}).get("boundary_model_status") == "supported_L1_candidate",
        "all_payload_headers_v3569": all(x["payload_version"] == 3569 for x in entries if x["header_valid"]),
        "all_numeric_tables_have_boundary_outcome": all(x["row_boundary"].get("status") in {"arithmetic_candidate", "unresolved", "empty", "excluded", "all_rows_fully_consumed"} for x in entries if x["entry_type"] == "table"),
        "no_l4_claim": "L4" not in data["meta"]["evidence_level"],
    }
    return {"checks": checks, "all_true": all(checks.values()), "tables": len([x for x in entries if x["entry_type"] == "table"]), "entries": len(entries)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only 77-entry server_db.dat census; writes only inside the worktree.")
    parser.add_argument("--db-dir", type=Path, help="installed database directory (default: modding_read_dbdat.py default)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--selftest", action="store_true", help="run full census integrity checks; exit 0 if all checks are true")
    group.add_argument("--table", metavar="N", help="print one numeric table's census JSON (auxiliary names are accepted too)")
    group.add_argument("--json", nargs="?", const=str(DEFAULT_JSON), metavar="PATH", help="write full machine-readable census JSON and DB_SERVER_TABLES.md inside the worktree")
    args = parser.parse_args()
    try:
        db_dir = args.db_dir
        if db_dir is None:
            db = _db_module()
            db_dir = db.DEFAULT_DB_DIR
        if args.selftest:
            test = selftest(db_dir)
            print(json.dumps(test, ensure_ascii=False, indent=2))
            return 0 if test["all_true"] else 1
        if args.table is not None:
            selector = str(args.table)
            if selector.isdecimal():
                selector = f"table_{int(selector)}.dat"
            item = one_entry(db_dir, selector)
            if item is None:
                print(f"table/member not found: {args.table}", file=sys.stderr)
                return 1
            print(json.dumps(item, ensure_ascii=False, indent=2))
            return 0
        result = census(db_dir)
        if args.json:
            destination = _inside_workspace(Path(args.json))
            md_path = _inside_workspace(DEFAULT_MD)
            destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            md_path.write_text(markdown(result), encoding="utf-8")
            print(f"Wrote {destination}")
            print(f"Wrote {md_path}")
            return 0
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, KeyError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
