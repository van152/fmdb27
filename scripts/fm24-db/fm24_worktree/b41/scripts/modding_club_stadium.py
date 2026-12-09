#!/usr/bin/env python3
"""Resolve a club's stadium through the raw table_3/table_24/table_21 records.

Read-only helper. Base mode uses server_db.dat; save mode only reads a sample and
its already-extracted game_db.dat under reports/save_decode/.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import modding_read_dbdat as dbdat  # noqa: E402

SAVE_ROOT = ROOT / "reports" / "save_decode"
SAMPLES_ROOT = SAVE_ROOT / "samples"
U32_MAX = 0xFFFFFFFF


def _u32(raw: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(raw):
        raise ValueError(f"u32 offset outside data: {offset}")
    return struct.unpack_from("<I", raw, offset)[0]


def _u64(raw: bytes, offset: int) -> int:
    if offset < 0 or offset + 8 > len(raw):
        raise ValueError(f"u64 offset outside data: {offset}")
    return struct.unpack_from("<Q", raw, offset)[0]


def _repeat_u32_duni(dbid: int) -> int:
    if dbid < 0 or dbid > U32_MAX:
        raise ValueError("32-bit DBID must be in the range 0..4294967295")
    return (dbid << 32) | dbid


def _payload(db_path: str | Path | None, archive: str, table_id: int) -> bytes:
    _, container, layout = dbdat._entries(db_path, archive)
    entry = dbdat._resolve_table(table_id, layout["entries"], archive)
    return dbdat._decompress_entry(container, layout["data_base"], entry)


def _validate_fixed_stadium_table(raw: bytes) -> int:
    if len(raw) < 22 or raw[:6] != dbdat.DAT_MAGIC:
        raise ValueError("server table_21 has no expected tad. header")
    count = _u32(raw, 8)
    expected = 14 + count * 181 + 8
    if len(raw) != expected:
        raise ValueError(f"server table_21 size mismatch: {len(raw)} != {expected}")
    return count


def _stadium_from_base_row(raw: bytes, row_index: int) -> dict[str, Any]:
    count = _validate_fixed_stadium_table(raw)
    if not 0 <= row_index < count:
        raise ValueError(f"stadium row index outside table_21: {row_index}")
    row_offset = 14 + row_index * 181
    row = raw[row_offset : row_offset + 181]
    rdui = _u32(row, 168)
    duni = _u64(row, 172)
    low, high = duni & U32_MAX, duni >> 32
    if rdui != row_index or low != high:
        raise ValueError(
            f"table_21 identity mismatch at row {row_index}: rdui={rdui}, duni=0x{duni:016x}"
        )
    latitude, longitude = struct.unpack_from("<ff", row, 160)
    side_caps = [struct.unpack_from("<i", row, 64 + slot * 8)[0] for slot in range(8)]
    # server row+0 is a capacity candidate, corroborated against the stadium
    # schema and independent well-known-stadium coordinates/capacities.
    capacity_candidate = _u32(row, 0)
    return {
        "table_id": 21,
        "row_index": row_index,
        "rdui": rdui,
        "dbid": low,
        "db_unique_id": duni,
        "db_unique_id_hex": f"0x{duni:016x}",
        "capacity_candidate": capacity_candidate,
        "capacity_candidate_field": "Scpy (server-row +0; evidence-weighted mapping)",
        "latitude": latitude,
        "longitude": longitude,
        "coordinates_field_offsets": {"Slat": 160, "Slon": 164},
        "ssds_capc_by_slot": side_caps,
        "ssds_capc_sum": sum(max(0, value) for value in side_caps),
        "ssds_nonzero_capc_slots": sum(value != 0 for value in side_caps),
        "ssds_payload_offset_in_row": 64,
    }


def _name_offsets(raw: bytes, name: str) -> list[int]:
    encoded = name.encode("utf-8")
    offsets: list[int] = []
    cursor = 0
    while True:
        offset = raw.find(encoded, cursor)
        if offset < 0:
            break
        cursor = offset + 1
        if offset >= 4 and _u32(raw, offset - 4) == len(encoded):
            offsets.append(offset)
    return offsets


def _duni_candidates_near_name(
    raw: bytes, name_offset: int, *, minimum_delta: int = -40, maximum_delta: int = -39
) -> list[tuple[int, int]]:
    """Return (DUNI, relative offset) candidates immediately before a row name."""
    found: list[tuple[int, int]] = []
    for delta in range(minimum_delta, maximum_delta + 1):
        offset = name_offset + delta
        if offset < 0 or offset + 8 > len(raw):
            continue
        value = _u64(raw, offset)
        low, high = value & U32_MAX, value >> 32
        if low == high and low not in (0, U32_MAX):
            found.append((value, delta))
    return found


def _find_all(raw: bytes, needle: bytes, limit: int = 10000) -> list[int]:
    positions: list[int] = []
    cursor = 0
    while len(positions) < limit:
        offset = raw.find(needle, cursor)
        if offset < 0:
            break
        positions.append(offset)
        cursor = offset + 1
    return positions


def _name_after_identity(raw: bytes, identity_offset: int) -> tuple[str, int] | None:
    """Read the adjacent full-name string used by the observed club rows."""
    for relative in (39, 40):
        name_offset = identity_offset + relative
        length_offset = name_offset - 4
        if length_offset < 0 or name_offset >= len(raw):
            continue
        length = _u32(raw, length_offset)
        if not 2 <= length <= 256 or name_offset + length > len(raw):
            continue
        try:
            value = raw[name_offset : name_offset + length].decode("utf-8")
        except UnicodeDecodeError:
            continue
        if any(character.isalpha() for character in value):
            return value, name_offset
    return None


def _team_link_from_table24(
    club_duni: int, table24_raw: bytes, stadium_table_raw: bytes
) -> tuple[int, int, int, dict[str, Any]]:
    """Find the matching team row and its Tsti row-index reference.

    Empirically, team records reuse the club DUNI. The Tsti reference is at
    DUNI+26 for the inspected rows; a small +25 variant occurs in the Dalian
    records. The value is accepted only if it resolves to a verified table_21
    rdui/duni identity.
    """
    count = _validate_fixed_stadium_table(stadium_table_raw)
    duni_bytes = struct.pack("<Q", club_duni)
    positions = _find_all(table24_raw, duni_bytes, limit=100)
    if not positions:
        raise LookupError(f"club DUNI 0x{club_duni:016x} not found in server table_24")

    valid: list[tuple[int, int, int, dict[str, Any]]] = []
    for team_offset in positions:
        for relative_offset in (26, 25):
            if team_offset + relative_offset + 4 > len(table24_raw):
                continue
            stadium_rdui = _u32(table24_raw, team_offset + relative_offset)
            if stadium_rdui >= count:
                continue
            try:
                stadium = _stadium_from_base_row(stadium_table_raw, stadium_rdui)
            except ValueError:
                continue
            valid.append((team_offset, relative_offset, stadium_rdui, stadium))
    # The schema-position +26 interpretation has priority when valid; +25 is
    # retained for rows whose record preamble is one byte shorter.
    valid.sort(key=lambda item: (item[1] != 26, item[0]))
    if not valid:
        raise LookupError(
            f"no verified Team.Tsti row-index reference for club DUNI 0x{club_duni:016x}"
        )
    chosen = valid[0]
    return chosen[0], chosen[1], chosen[2], chosen[3]


def _candidate_club_dunis(
    table3_raw: bytes, table24_raw: bytes, name_offsets: list[int]
) -> list[dict[str, int]]:
    candidates: dict[int, dict[str, int]] = {}
    for name_offset in name_offsets:
        nearby = _duni_candidates_near_name(table3_raw, name_offset)
        # A repeated-u32 DUNI can also look repeated when scanned one byte into
        # its first u32. Prefer the observed -40 start; use -39 only when -40
        # is not itself a repeated-u32 value (the Dalian rows are that variant).
        preferred_delta = -40 if any(delta == -40 for _, delta in nearby) else -39
        for duni, delta in nearby:
            if delta != preferred_delta:
                continue
            packed = struct.pack("<Q", duni)
            if table24_raw.find(packed) < 0:
                continue
            candidates.setdefault(
                duni,
                {"duni": duni, "name_offset": name_offset, "identity_delta": delta},
            )
    return list(candidates.values())


def _resolve_base_club(
    query: str, db_path: str | Path | None
) -> dict[str, Any]:
    table3 = _payload(db_path, "server_db.dat", 3)
    table24 = _payload(db_path, "server_db.dat", 24)
    stadium_table = _payload(db_path, "server_db.dat", 21)
    stadium_count = _validate_fixed_stadium_table(stadium_table)

    numeric: int | None = None
    try:
        numeric = int(query, 0)
    except ValueError:
        pass

    if numeric is not None:
        if numeric <= U32_MAX:
            duni = _repeat_u32_duni(numeric)
        else:
            duni = numeric
        pattern = struct.pack("<Q", duni)
        positions = _find_all(table3, pattern, limit=10000)
        if not positions:
            raise LookupError(f"club DBID/DUNI not found in server table_3: {query}")
        # Keep only identities shared with the team table; table-local raw hits
        # elsewhere in a variable-length table are not enough.
        if table24.find(pattern) < 0:
            raise LookupError(f"DUNI not shared with server table_24: 0x{duni:016x}")
        named_positions = [
            (offset, _name_after_identity(table3, offset)) for offset in positions
        ]
        named_positions = [(offset, result) for offset, result in named_positions if result]
        if len(named_positions) != 1:
            raise LookupError(
                f"DBID/DUNI has {len(named_positions)} club identity/name matches in table_3: {query}"
            )
        identity_offset, name_result = named_positions[0]
        matched_name, name_offset = name_result
        name_offsets = [name_offset]
        chosen_duni = duni
    else:
        name_offsets = _name_offsets(table3, query)
        if not name_offsets:
            # Case-insensitive lookup is a convenience only; match the exact
            # stored UTF-8 string once found.
            folded = query.casefold()
            for candidate in _all_length_prefixed_strings(table3):
                if candidate[0].casefold() == folded:
                    name_offsets.append(candidate[1])
            if not name_offsets:
                raise LookupError(f"exact club name not found in server table_3: {query}")
        candidate_dunis = _candidate_club_dunis(table3, table24, name_offsets)
        if not candidate_dunis:
            raise LookupError(
                f"club name found but no nearby repeated-u32 DUNI shared with table_24: {query}"
            )
        if len(candidate_dunis) > 1:
            # Prefer the identity marker at the observed -40/-39 position and
            # the longest exact name occurrence; otherwise refuse ambiguity.
            candidate_dunis.sort(
                key=lambda item: (
                    item["identity_delta"] not in (-40, -39),
                    -len(query.encode("utf-8")),
                    item["name_offset"],
                )
            )
            top = candidate_dunis[0]
            if len(candidate_dunis) > 1 and candidate_dunis[1]["identity_delta"] in (-40, -39) and top["identity_delta"] in (-40, -39):
                # Repeated full/short name strings can refer to one entity;
                # only ambiguity in DUNI, not duplicate string offsets, matters.
                raise LookupError(
                    f"multiple club DUNI candidates for {query}: "
                    + ", ".join(f"0x{x['duni']:016x}" for x in candidate_dunis)
                )
        top = candidate_dunis[0]
        chosen_duni = top["duni"]
        identity_offset = top["name_offset"] + top["identity_delta"]
        matched_name = query

    team_offset, rel_offset, stadium_rdui, stadium = _team_link_from_table24(
        chosen_duni, table24, stadium_table
    )
    dbid = chosen_duni & U32_MAX
    return {
        "schema_version": 1,
        "source": "installed server_db.dat",
        "club": {
            "query": query,
            "matched_name": matched_name,
            "dbid_candidate": dbid,
            "db_unique_id": chosen_duni,
            "db_unique_id_hex": f"0x{chosen_duni:016x}",
            "table_id": 3,
            "identity_payload_offset": identity_offset,
            "name_payload_offsets": name_offsets,
        },
        "team": {
            "table_id": 24,
            "same_duni_as_club": True,
            "identity_payload_offset": team_offset,
            "stadium_reference_field": "Tsti",
            "stadium_reference_storage": "table_21 rdui (row index), not DBID",
            "stadium_reference_relative_offset_from_team_duni": rel_offset,
            "stadium_rdui": stadium_rdui,
            "reference_validated_against_table_21": True,
        },
        "stadium": stadium,
        "evidence": {
            "table_3_name_and_repeated_u32_identity_match": True,
            "club_duni_occurs_in_table_24": True,
            "team_reference_resolves_to_table_21_identity": True,
            "table_21_record_count": stadium_count,
            "confidence": "high for this empirically cross-validated Team.Tsti path",
        },
    }


def _all_length_prefixed_strings(raw: bytes, limit: int = 200000) -> list[tuple[str, int]]:
    """Best-effort UTF-8 name candidates, used only for case-insensitive lookup."""
    result: list[tuple[str, int]] = []
    for offset in range(0, max(0, len(raw) - 4)):
        length = _u32(raw, offset)
        if not 2 <= length <= 256 or offset + 4 + length > len(raw):
            continue
        chunk = raw[offset + 4 : offset + 4 + length]
        if b"\x00" in chunk:
            continue
        try:
            value = chunk.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if any(char.isalpha() for char in value):
            result.append((value, offset + 4))
            if len(result) >= limit:
                break
    return result


def _load_save_context(sample_arg: str | None) -> tuple[Path, bytes, dict[str, Any]]:
    if sample_arg:
        sample = Path(sample_arg)
        if not sample.is_absolute():
            sample = ROOT / sample
        sample = sample.resolve(strict=True)
    else:
        sample = SAMPLES_ROOT / "1 1-大连人.fm"
    try:
        sample.relative_to(SAMPLES_ROOT.resolve())
    except ValueError as exc:
        raise ValueError("save sample must be a read-only copy under reports/save_decode/samples/") from exc
    stem = sample.stem
    game_db_path = SAVE_ROOT / "extracted" / stem / stem / "game_db.dat"
    if not game_db_path.is_file():
        raise FileNotFoundError(
            f"missing extracted game_db.dat: {game_db_path}; extract it first with modding_read_save.py"
        )
    alignment_path = SAVE_ROOT / "game_db_alignment.json"
    if not alignment_path.is_file():
        raise FileNotFoundError(f"missing save alignment evidence: {alignment_path}")
    alignment = json.loads(alignment_path.read_text(encoding="utf-8"))
    if Path(alignment.get("save_sample", "")).name != sample.name:
        raise ValueError(
            "game_db_alignment.json does not describe this save sample; no generic save table_21 layout is assumed"
        )
    return sample, game_db_path.read_bytes(), alignment


def _save_stadium_from_row(
    game_db: bytes, alignment: dict[str, Any], row_index: int
) -> dict[str, Any]:
    section = alignment["save_table21_alignment"]
    start = int(section["inferred_start"])
    stride = int(section["stride"])
    count = int(section["row_count"])
    if not 0 <= row_index < count:
        raise ValueError(f"save table_21 row index outside verified block: {row_index}")
    offset = start + row_index * stride
    row = game_db[offset : offset + stride]
    if len(row) != 181:
        raise ValueError("truncated save-side table_21 row")
    rdui = _u32(row, 168)
    duni = _u64(row, 172)
    if rdui != row_index or (duni & U32_MAX) != (duni >> 32):
        raise ValueError(f"save table_21 identity validation failed at row {row_index}")
    latitude, longitude = struct.unpack_from("<ff", row, 160)
    side_caps = [struct.unpack_from("<i", row, 64 + slot * 8)[0] for slot in range(8)]
    return {
        "table_id": 21,
        "row_index": row_index,
        "rdui": rdui,
        "dbid": duni & U32_MAX,
        "db_unique_id": duni,
        "db_unique_id_hex": f"0x{duni:016x}",
        "capacity_candidate": _u32(row, 0),
        "capacity_candidate_field": "Scpy (row+0; evidence-weighted mapping)",
        "latitude": latitude,
        "longitude": longitude,
        "coordinates_field_offsets": {"Slat": 160, "Slon": 164},
        "ssds_capc_by_slot": side_caps,
        "ssds_capc_sum": sum(max(0, value) for value in side_caps),
        "ssds_nonzero_capc_slots": sum(value != 0 for value in side_caps),
        "ssds_payload_offset_in_row": 64,
    }


def _resolve_save_club(query: str, sample_arg: str | None) -> dict[str, Any]:
    sample, game_db, alignment = _load_save_context(sample_arg)
    numeric: int | None = None
    try:
        numeric = int(query, 0)
    except ValueError:
        pass

    name_offsets: list[int] = []
    matched_name: str | None = None
    if numeric is not None:
        if numeric <= U32_MAX:
            club_duni = _repeat_u32_duni(numeric)
        else:
            club_duni = numeric
        identity_positions = _find_all(game_db, struct.pack("<Q", club_duni), limit=1000)
        if not identity_positions:
            raise LookupError(f"club DUNI not found in selected save game_db.dat: {query}")
        named_positions = [
            (offset, _name_after_identity(game_db, offset)) for offset in identity_positions
        ]
        named_positions = [(offset, result) for offset, result in named_positions if result]
        if named_positions:
            name_offsets = [result[1] for _, result in named_positions]
            matched_name = named_positions[0][1][0]
    else:
        encoded = query.encode("utf-8")
        name_offsets = _find_all(game_db, encoded, limit=1000)
        name_offsets = [
            pos for pos in name_offsets
            if pos >= 4 and _u32(game_db, pos - 4) == len(encoded)
        ]
        if not name_offsets:
            raise LookupError(f"exact club name not found in selected save game_db.dat: {query}")
        identity_candidates: list[tuple[int, int, int]] = []
        for name_offset in name_offsets:
            nearby = _duni_candidates_near_name(
                game_db, name_offset, minimum_delta=-40, maximum_delta=-39
            )
            preferred_delta = -40 if any(delta == -40 for _, delta in nearby) else -39
            for duni, delta in nearby:
                if delta != preferred_delta:
                    continue
                occurrences = _find_all(game_db, struct.pack("<Q", duni), limit=100)
                if len(occurrences) >= 2:
                    identity_candidates.append((duni, name_offset, delta))
        dedup = {(duni, name_offset, delta) for duni, name_offset, delta in identity_candidates}
        if not dedup:
            raise LookupError(
                f"club name found but no repeated-u32 identity corroborated elsewhere in game_db.dat: {query}"
            )
        identity_candidates = sorted(dedup, key=lambda item: (item[2] not in (-40, -39), item[2] * -1))
        club_duni, chosen_name_offset, _ = identity_candidates[0]
        if len({item[0] for item in identity_candidates}) > 1:
            raise LookupError(
                f"ambiguous save club name {query}; DUNI candidates: "
                + ", ".join(f"0x{item[0]:016x}" for item in identity_candidates)
            )
        identity_positions = _find_all(game_db, struct.pack("<Q", club_duni), limit=1000)
        matched_name = query

    # The linked live stadium row is selected only when its row index matches
    # the save table_21 rdui sequence established by game_db_alignment.json.
    table21_section = alignment["save_table21_alignment"]
    stadium_count = int(table21_section["row_count"])
    links: list[tuple[int, int, int, dict[str, Any]]] = []
    for identity_pos in identity_positions:
        for relative_offset in (26, 25):
            value_pos = identity_pos + relative_offset
            if value_pos + 4 > len(game_db):
                continue
            stadium_rdui = _u32(game_db, value_pos)
            if stadium_rdui >= stadium_count:
                continue
            try:
                stadium = _save_stadium_from_row(game_db, alignment, stadium_rdui)
            except ValueError:
                continue
            links.append((identity_pos, relative_offset, stadium_rdui, stadium))
    if not links:
        raise LookupError(
            f"club identity found but no Tsti row-index reference resolved to the verified save table_21 block: {query}"
        )
    # Prefer the repeated-record form observed for Team rows (0x0a,0x00
    # immediately after DUNI), then the usual +26 reference position. This
    # prevents a coincidental valid row index in the club-name record from
    # winning for numeric queries.
    name_identity_positions = {n - 40 for n in name_offsets} | {n - 39 for n in name_offsets}
    links.sort(
        key=lambda link: (
            game_db[link[0] + 8 : link[0] + 10] != b"\x0a\x00",
            link[0] in name_identity_positions,
            link[1] != 26,
        )
    )
    identity_pos, rel_offset, stadium_rdui, stadium = links[0]
    return {
        "schema_version": 1,
        "source": "save game_db.dat",
        "save_sample": str(sample.relative_to(ROOT)),
        "club": {
            "query": query,
            "matched_name": matched_name,
            "dbid_candidate": club_duni & U32_MAX,
            "db_unique_id": club_duni,
            "db_unique_id_hex": f"0x{club_duni:016x}",
            "identity_payload_offsets": identity_positions,
            "name_payload_offsets": name_offsets,
        },
        "team": {
            "table_id": 24,
            "same_duni_as_club": True,
            "identity_payload_offset": identity_pos,
            "stadium_reference_field": "Tsti (candidate, based on repeated team-row layout)",
            "stadium_reference_storage": "save table_21 rdui (row index), not DBID",
            "stadium_reference_relative_offset_from_team_duni": rel_offset,
            "stadium_rdui": stadium_rdui,
            "reference_validated_against_verified_save_table_21": True,
        },
        "stadium": stadium,
        "evidence": {
            "club_name_to_repeated_u32_duni": bool(name_offsets),
            "same_club_duni_repeats_in_game_db": len(identity_positions) >= 2,
            "team_reference_resolves_to_verified_save_table_21_block": True,
            "save_table21_record_count": stadium_count,
            "confidence": "high for the selected save sample; block and identity checks passed",
            "game_db_full_table_directory_recovered": False,
        },
    }


def resolve_club_stadium(
    query: str,
    *,
    source: str = "base",
    db_path: str | Path | None = None,
    save_sample: str | None = None,
) -> dict[str, Any]:
    if source == "base":
        return _resolve_base_club(query, db_path)
    if source == "save":
        return _resolve_save_club(query, save_sample)
    raise ValueError("source must be 'base' or 'save'")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Resolve a club's stadium DBID from FM24 table_3/table_24/table_21 data."
    )
    parser.add_argument("--club", required=True, help="club DBID/DUNI or exact stored name")
    parser.add_argument("--source", choices=("base", "save"), default="base")
    parser.add_argument("--db-path", help="base database directory or a client/server .dat path")
    parser.add_argument(
        "--fields", action="store_true",
        help="also emit evidence-weighted Club table_3 field/row-boundary candidates (base source only)",
    )
    parser.add_argument(
        "--save-sample",
        help="read-only .fm copy under reports/save_decode/samples/ (save source only)",
    )
    args = parser.parse_args(argv)
    try:
        result = resolve_club_stadium(
            args.club,
            source=args.source,
            db_path=args.db_path,
            save_sample=args.save_sample,
        )
        if args.fields:
            if args.source != "base":
                raise ValueError("--fields currently supports installed base database only")
            import modding_varlen_rows

            result["club_row_candidate"] = modding_varlen_rows.decode_club_fields(
                args.club, args.db_path
            )
    except (ValueError, LookupError, FileNotFoundError, KeyError, struct.error) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
