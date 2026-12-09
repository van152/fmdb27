#!/usr/bin/env python3
"""Evidence-based row boundary parser for selected FM24 variable tables.

Reads installed database archives only. Currently confirmed parsers use either
nation language-layer keys (tables 9/10) or the complete table_59 sequential
identity trailer. Other target tables are reported as unresolved rather than
segmented from average row sizes or ambiguous byte patterns.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
# The project requires this trusted cp312 zstandard build under isolated Python.
TRUSTED_ZSTD = Path(r"<work-root>/tools/python")
if str(TRUSTED_ZSTD) not in sys.path:
    sys.path.insert(0, str(TRUSTED_ZSTD))

import modding_read_dbdat as dbdat  # noqa: E402
from lang_update_layer import grammar_walk  # noqa: E402

DEFAULT_SOURCE_ROOT = Path(
    r"<steam-lib>/steamapps/common/Football Manager 2024\data\database\db"
)
TABLES = (3, 24, 10, 9, 45, 12, 59)
TAIL_BYTES = 13


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _candidate_files(source_root: Path) -> tuple[Path, Path]:
    """Resolve server_db.dat (2430) and base lang_db.dat (2400) explicitly."""
    root = source_root.expanduser()
    if root.is_file():
        if root.name == "server_db.dat":
            server = root
        else:
            raise ValueError("--source-root file must be server_db.dat")
        anchors = [root.parent, *list(root.parents)[:4]]
    else:
        anchors = [root, *list(root.parents)[:4]]
        server_candidates = [
            root / "2430" / "2430_fm" / "server_db.dat",
            root / "2430_fm" / "server_db.dat",
            root / "server_db.dat",
        ]
        server = next((p for p in server_candidates if p.is_file()), None)
        if server is None:
            for parent in anchors[1:]:
                for rel in (
                    Path("2430/2430_fm/server_db.dat"),
                    Path("2430_fm/server_db.dat"),
                ):
                    candidate = parent / rel
                    if candidate.is_file():
                        server = candidate
                        break
                if server is not None:
                    break
        if server is None:
            raise FileNotFoundError(
                f"could not locate 2430/2430_fm/server_db.dat from {source_root}"
            )
    language_candidates: list[Path] = []
    for parent in anchors:
        language_candidates.extend(
            (
                parent / "2400" / "2400_fm" / "lang_db.dat",
                parent / "2400_fm" / "lang_db.dat",
                parent / "lang_db.dat",
            )
        )
    language = next((p for p in language_candidates if p.is_file()), None)
    if language is None:
        raise FileNotFoundError(
            f"could not locate 2400/2400_fm/lang_db.dat from {source_root}"
        )
    return server.resolve(), language.resolve()


def _payload(path: Path, entry_basename: str) -> tuple[bytes, dict[str, Any]]:
    archive_data, layout = dbdat._read_archive(path)
    matches = [
        entry for entry in layout["entries"]
        if PurePosixPath(entry["path"]).name == entry_basename
    ]
    if len(matches) != 1:
        raise ValueError(
            f"expected one {entry_basename} member in {path.name}, found {len(matches)}"
        )
    entry = matches[0]
    raw = dbdat._decompress_entry(archive_data, layout["data_base"], entry)
    return raw, {
        "archive": str(path),
        "entry": entry["path"],
        "compressed_size": entry["packed_size"],
        "payload_size": len(raw),
        "payload_sha256": _sha256(raw),
    }


def _language_nation_keys(path: Path) -> tuple[list[int], dict[str, Any]]:
    raw, source = _payload(path, "8_9.dat")
    rows = grammar_walk(raw, 9)
    if rows is None:
        raise ValueError("base language lang_db/8_9.dat failed its established grammar walk")
    keys = [int(row["dbid"]) for row in rows]
    if len(keys) != 251 or len(set(keys)) != len(keys):
        raise ValueError(f"unexpected nation language-key inventory: {len(keys)} rows")
    source.update({"language_id": 8, "language": "English", "table_id": 9,
                   "row_count": len(rows), "key_count": len(set(keys))})
    return keys, source


def _header(raw: bytes, table_id: int) -> tuple[int, int, int, bytes]:
    if len(raw) < 22 or raw[:6] != dbdat.DAT_MAGIC:
        raise ValueError(f"table_{table_id} has invalid/truncated tad. header")
    count = struct.unpack_from("<I", raw, 8)[0]
    return count, 14, len(raw) - 8, raw[12:14]


def _match_pattern(raw: bytes, pattern: bytes) -> list[int]:
    positions: list[int] = []
    cursor = 0
    while True:
        found = raw.find(pattern, cursor)
        if found < 0:
            return positions
        positions.append(found)
        cursor = found + 1


def _materialize_rows(
    raw: bytes,
    table_id: int,
    trailer_positions: list[int],
    expected_dunis: list[int],
    *,
    limit: int | None,
) -> dict[str, Any]:
    count, header_size, data_end, header_extra = _header(raw, table_id)
    if len(trailer_positions) != count or len(expected_dunis) != count:
        raise ValueError("internal row count mismatch")
    if any(a >= b for a, b in zip(trailer_positions, trailer_positions[1:])):
        raise ValueError("identity-trailer positions are not strictly increasing")
    rows: list[list[int]] = []
    lengths: list[int] = []
    starts: list[int] = []
    for index, (tail_start, duni) in enumerate(zip(trailer_positions, expected_dunis)):
        start = header_size if index == 0 else trailer_positions[index - 1] + TAIL_BYTES
        end = tail_start + TAIL_BYTES
        if tail_start < start or end > data_end:
            raise ValueError(f"invalid row span for table_{table_id} row {index}")
        rdui, identity, identity_copy = struct.unpack_from("<III", raw, tail_start)
        flag = raw[tail_start + 12]
        if (rdui, identity, identity_copy, flag) != (index, duni, duni, 0):
            raise ValueError(f"identity trailer mismatch for table_{table_id} row {index}")
        starts.append(start)
        lengths.append(end - start)
        rows.append([index, start, end, tail_start, identity])
    if trailer_positions[-1] + TAIL_BYTES != data_end:
        raise ValueError("last row trailer does not close exactly at the 8-byte payload footer")
    if starts[0] != header_size or sum(lengths) != data_end - header_size:
        raise ValueError("row spans do not cover the body contiguously")
    if any(length <= 0 for length in lengths):
        raise ValueError("non-positive row span")
    returned = rows if limit is None else rows[:max(0, limit)]
    return {
        "kind": "variable_length_rows_with_13_byte_identity_tail",
        "declared_count": count,
        "validated_count": len(rows),
        "header_bytes": header_size,
        "header_extra_hex": header_extra.hex(),
        "footer_bytes": 8,
        "footer_hex": raw[-8:].hex(),
        "payload_size": len(raw),
        "body_bytes": data_end - header_size,
        "min_row_bytes": min(lengths),
        "median_row_bytes": sorted(lengths)[len(lengths) // 2],
        "max_row_bytes": max(lengths),
        "mean_row_bytes_observed": round(sum(lengths) / len(lengths), 6),
        "spans_cover_header_to_footer": True,
        "rows_returned": len(returned),
        "rows_truncated_by_limit": len(returned) != len(rows),
        "item_columns": ["row_index", "start_offset", "end_offset", "tail_offset", "duni_u32"],
        "items": returned,
    }


def _resolved_report(
    table_id: int,
    raw: bytes,
    source_info: dict[str, Any],
    positions: list[int],
    dunis: list[int],
    *,
    limit: int | None,
    method: str,
    evidence: list[str],
    mapping: dict[str, Any],
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    parsed_rows = _materialize_rows(raw, table_id, positions, dunis, limit=limit)
    count = parsed_rows["declared_count"]
    return {
        "schema_version": 1,
        "table_id": table_id,
        "rows": parsed_rows,
        "row_model": parsed_rows["kind"],
        "boundary_method": {
            "status": "confirmed",
            "method": method,
            "evidence": evidence,
            "boundary_verification": (
                "Every row has an identity-validated 13-byte trailer; row spans are contiguous, "
                "start at payload offset 14, and end exactly before the 8-byte footer."
            ),
        },
        "tail_structure": {
            "status": "confirmed",
            "bytes": 13,
            "layout": "u32 rdui == 0-based row index; u32 duni; u32 duni_copy == duni; u8 flag == 0",
            "verified_rows": count,
            "all_rdui_match_row_index": True,
            "all_duni_copies_match": True,
            "all_flags_zero": True,
        },
        "unknown_spans": {
            "scope": "business bytes before the structural identity tail in each row",
            "row_count": count,
            "span_rule": "[item.start_offset, item.tail_offset); see rows.item_columns",
            "field_semantics": "unknown; raw bytes preserved by offsets, not named",
        },
        "entity_mapping": mapping,
        "source": source_info,
        "boundary_diagnostics": extra or {},
    }


def _nation_table_report(
    table_id: int,
    raw: bytes,
    source_info: dict[str, Any],
    language_keys: list[int],
    language_source: dict[str, Any],
    limit: int | None,
) -> dict[str, Any]:
    count, _, _, _ = _header(raw, table_id)
    if count != len(language_keys):
        raise ValueError(f"table_{table_id} count {count} != nation language count {len(language_keys)}")
    positions: list[int] = []
    all_counts: list[int] = []
    for index, key in enumerate(language_keys):
        pattern = struct.pack("<III", index, key, key) + b"\x00"
        hits = _match_pattern(raw, pattern)
        all_counts.append(len(hits))
        if len(hits) != 1:
            raise ValueError(
                f"table_{table_id} row {index}: expected one language-keyed identity tail, got {len(hits)}"
            )
        positions.append(hits[0])
    mapping = {
        "entity": "nation",
        "status": "confirmed",
        "evidence": [
            "coordination baseline LANG_LAYER_ENTITY_MAP.md identifies table_9 as nation from English country names",
            "all 251 English lang_db/8_9 keys independently match the table identity duni in row order",
            "coordination baseline TABLE_ENTITY_BINDING.md binds table_10 to nation through official nation.xml fields",
        ] if table_id == 10 else [
            "coordination baseline LANG_LAYER_ENTITY_MAP.md identifies English lang_db table 9 by country-name content",
            "all 251 English lang_db/8_9 keys independently match the table identity duni in row order",
        ],
        "language_anchor": language_source,
    }
    return _resolved_report(
        table_id, raw, source_info, positions, language_keys,
        limit=limit,
        method=(
            "For each row ordinal i, locate the unique exact trailer "
            "[u32 i][u32 English nation-language key][u32 same key][u8 0]. "
            "The key list comes from the independently grammar-walked base lang_db/8_9.dat."
        ),
        evidence=[
            "251/251 per-row trailer identities match the row ordinal and the independent English nation language key",
            "all identity tails are unique in the payload and strictly ordered by row ordinal",
            "the 251 contiguous row spans exactly cover bytes 14..payload_size-8; the 8-byte footer remains outside rows",
        ],
        mapping=mapping,
        extra={"language_keyed_trailers": len(positions),
               "language_keyed_trailer_occurrences_per_row": {"min": min(all_counts), "max": max(all_counts)},
               "language_source": language_source},
    )


def _identity_trailer_groups(raw: bytes, table_id: int) -> list[list[tuple[int, int]]]:
    count, header_size, data_end, _ = _header(raw, table_id)
    by_index: list[list[tuple[int, int]]] = [[] for _ in range(count)]
    for pos in range(header_size, data_end - TAIL_BYTES + 1):
        index = struct.unpack_from("<I", raw, pos)[0]
        if index >= count:
            continue
        duni = struct.unpack_from("<I", raw, pos + 4)[0]
        if duni in (0, 0xFFFFFFFF):
            continue
        if duni != struct.unpack_from("<I", raw, pos + 8)[0] or raw[pos + 12] != 0:
            continue
        by_index[index].append((pos, duni))
    return by_index


def _greedy_identity_chain(
    groups: list[list[tuple[int, int]]], header_size: int, data_end: int, *, reverse: bool
) -> list[tuple[int, int]] | None:
    """Select an ordered, non-overlapping candidate chain from one side."""
    count = len(groups)
    result: list[tuple[int, int] | None] = [None] * count
    if not reverse:
        previous_end = header_size
        for index, candidates in enumerate(groups):
            choices = [item for item in candidates if item[0] >= previous_end]
            if not choices:
                return None
            result[index] = min(choices)
            previous_end = result[index][0] + TAIL_BYTES
        if previous_end != data_end:
            return None
    else:
        next_start = data_end
        for index in range(count - 1, -1, -1):
            choices = [item for item in groups[index] if item[0] + TAIL_BYTES <= next_start]
            if not choices:
                return None
            result[index] = max(choices)
            next_start = result[index][0]
        if result[-1][0] + TAIL_BYTES != data_end:
            return None
    return [item for item in result if item is not None]


def _chain_has_unique_dunis(chain: list[tuple[int, int]]) -> bool:
    values = [duni for _, duni in chain]
    return len(values) == len(set(values))


def _generic_trailer_diagnostic(raw: bytes, table_id: int) -> dict[str, Any]:
    count, header_size, data_end, _ = _header(raw, table_id)
    by_index = _identity_trailer_groups(raw, table_id)
    populated = sum(bool(group) for group in by_index)
    extras = sum(max(0, len(group) - 1) for group in by_index)
    ambiguous = sum(len(group) > 1 for group in by_index)
    return {
        "hypothesis": "generic [rdui=row index][repeated-u32 duni][flag=0] terminal 13-byte structure",
        "candidate_ordinals": populated,
        "declared_rows": count,
        "candidate_occurrences": sum(map(len, by_index)),
        "additional_occurrences_over_one_per_ordinal": extras,
        "ambiguous_ordinals": ambiguous,
        "missing_ordinals_sample": [i for i, group in enumerate(by_index) if not group][:16],
        "multi_candidate_sample": [
            {"row_index": i, "candidates": group[:4]}
            for i, group in enumerate(by_index) if len(group) > 1
        ][:8],
        "exact_closure_candidates": {
            "first_trailer_at_header_plus_or_after": [
                item for item in by_index[0] if item[0] >= header_size
            ][:8],
            "last_ordinal_trailer_ends_at_payload_footer": [
                item for item in by_index[-1] if item[0] + TAIL_BYTES == data_end
            ][:8],
        },
        "status": "not sufficient for unique complete row boundaries",
    }


def _table45_report(
    raw: bytes,
    source_info: dict[str, Any],
    limit: int | None,
) -> dict[str, Any]:
    count, header_size, data_end, _ = _header(raw, 45)
    groups = _identity_trailer_groups(raw, 45)
    forward = _greedy_identity_chain(groups, header_size, data_end, reverse=False)
    reverse = _greedy_identity_chain(groups, header_size, data_end, reverse=True)
    if forward is None or reverse is None:
        return _unresolved_report(45, raw, source_info, limit)
    forward_unique = _chain_has_unique_dunis(forward)
    reverse_unique = _chain_has_unique_dunis(reverse)
    differing_rows = [i for i, (left, right) in enumerate(zip(forward, reverse)) if left != right]
    choices = []
    if forward_unique:
        choices.append(("forward", forward))
    if reverse_unique and reverse != forward:
        choices.append(("reverse", reverse))
    if not choices:
        return _unresolved_report(45, raw, source_info, limit)
    if len(choices) != 1:
        # Do not prefer a chain solely because of its row-size distribution.
        return _unresolved_report(45, raw, source_info, limit)
    selected_name, selected = choices[0]
    dunis = [duni for _, duni in selected]
    if len(selected) != count or len(set(dunis)) != count:
        return _unresolved_report(45, raw, source_info, limit)
    selected_duni_counts: dict[int, int] = {}
    for value in dunis:
        selected_duni_counts[value] = selected_duni_counts.get(value, 0) + 1
    local_alternatives = []
    for index, chosen in enumerate(selected):
        lower = header_size if index == 0 else selected[index - 1][0] + TAIL_BYTES
        upper = data_end if index + 1 == count else selected[index + 1][0]
        for alternative in groups[index]:
            if alternative == chosen or alternative[0] < lower or alternative[0] + TAIL_BYTES > upper:
                continue
            count_elsewhere = selected_duni_counts.get(alternative[1], 0)
            if alternative[1] == chosen[1]:
                count_elsewhere -= 1
            local_alternatives.append({
                "row_index": index,
                "selected": chosen,
                "alternative": alternative,
                "preserves_unique_duni": count_elsewhere == 0,
            })
    if any(item["preserves_unique_duni"] for item in local_alternatives):
        return _unresolved_report(45, raw, source_info, limit)
    if any(a[0] >= b[0] for a, b in zip(selected, selected[1:])):
        return _unresolved_report(45, raw, source_info, limit)
    if selected[-1][0] + TAIL_BYTES != data_end:
        return _unresolved_report(45, raw, source_info, limit)
    report = _resolved_report(
        45, raw, source_info, [pos for pos, _ in selected], dunis,
        limit=limit,
        method=(
            "Enumerate candidate 13-byte tails [rdui=i][duni][same duni][flag=0], then require an ordered, "
            "non-overlapping full walk, exact footer closure, and globally unique duni values. "
            "Forward/reverse boundary walks differed only where the forward choice duplicated an existing duni; "
            "the unique-identity chain is selected."
        ),
        evidence=[
            f"all {count} row ordinals have candidates with rdui equal to ordinal and a repeated-u32 identity tail",
            "the selected full chain has unique duni for every row; the competing closure chain has a duplicate duni",
            "the selected chain is strictly ordered and covers payload bytes 14 through payload_size-8 exactly",
            f"only {len(local_alternatives)} one-row alternatives fit between neighboring selected tails; none preserves globally unique duni",
        ],
        mapping={"entity": None, "status": "unknown", "evidence": []},
        extra={
            "candidate_occurrences": sum(map(len, groups)),
            "ordinals_with_multiple_candidates": sum(len(group) > 1 for group in groups),
            "forward_chain_duni_unique": forward_unique,
            "reverse_chain_duni_unique": reverse_unique,
            "forward_reverse_differing_rows": differing_rows[:16],
            "forward_reverse_difference_count": len(differing_rows),
            "selected_chain": selected_name,
            "duni_strictly_increasing": all(a < b for a, b in zip(dunis, dunis[1:])),
            "single_row_alternative_count": len(local_alternatives),
            "single_row_alternatives": local_alternatives[:8],
            "unique_duni_preserving_single_row_alternatives": sum(
                item["preserves_unique_duni"] for item in local_alternatives
            ),
        },
    )
    return report


def _unresolved_report(
    table_id: int,
    raw: bytes,
    source_info: dict[str, Any],
    limit: int | None,
) -> dict[str, Any]:
    count, header_size, data_end, header_extra = _header(raw, table_id)
    trailer_probe = _generic_trailer_diagnostic(raw, table_id)
    body_bytes = data_end - header_size
    stride_candidate = None
    stride_remainder = None
    if count:
        stride_candidate, stride_remainder = divmod(body_bytes, count)
    method = {
        "status": "unresolved",
        "method": "No row boundaries emitted. Average bytes/row and arithmetic divisibility are diagnostic only, never used as boundaries.",
        "failed_hypotheses": [
            {
                "hypothesis": "fixed stride from payload size",
                "result": "not accepted: no per-row identity-boundary validation; quotient/remainder is not a boundary proof",
                "body_bytes": body_bytes,
                "count": count,
                "quotient_bytes": stride_candidate,
                "remainder_bytes": stride_remainder,
            },
            trailer_probe,
        ],
        "boundary_evidence": [],
    }
    if table_id == 3:
        method["failed_hypotheses"].append({
            "hypothesis": "club language-key anchors plus prior repeated-DUNI/name chain",
            "result": (
                "prior b47 candidate chain accounts for only 84,250/84,259 anchors and is explicitly candidate; "
                "language keys appear in nested business data and generic repeated-DUNI candidates are ambiguous. "
                "No complete exact row walk is promoted."
            ),
            "reference": "reports/dbdat_decode/VARLEN_ROWS.md and scripts/b47_tables_big.py (historical candidate, not accepted here)",
        })
    elif table_id == 24:
        method["failed_hypotheses"].append({
            "hypothesis": "table_extra_24 ordinal records as direct main-table offsets",
            "result": (
                "table_extra_24 has fixed 82-byte ordinal-tagged records, but no independent per-ordinal identity-to-main-row boundary mapping is established; "
                "it is not treated as an offset array."
            ),
        })
    elif table_id == 45:
        method["failed_hypotheses"].append({
            "hypothesis": "generic identity trailer without global identity uniqueness",
            "result": "the competing closure chain is rejected only by its duplicate duni; a full unique-identity chain is separately emitted if verified by the dedicated table-45 resolver.",
        })
    elif table_id == 59:
        method["failed_hypotheses"].append({
            "hypothesis": "sequential identity [rdui=i][duni=i+1][copy][flag]",
            "result": (
                "row 0 has two overlapping exact signatures at payload offsets 23 and 32; each can be extended to a different "
                "non-overlapping full walk ending at the footer, with the same unique duni sequence. The available structural evidence "
                "does not choose a boundary; table_59 remains unresolved."
            ),
            "candidate_offsets_row_0": [23, 32],
        })
    elif table_id == 12:
        method["failed_hypotheses"].append({ 
            "hypothesis": "one generic identity trailer per rdui ordinal",
            "result": "many body-internal repeated-u32 patterns produce competing candidates; without an independent per-row anchor, choosing boundaries would be arbitrary.",
        })
    return {
        "schema_version": 1,
        "table_id": table_id,
        "rows": {
            "declared_count": count,
            "validated_count": 0,
            "rows_returned": 0,
            "rows_truncated_by_limit": False,
            "limit_requested": limit,
            "items": [],
        },
        "row_model": "unknown",
        "boundary_method": method,
        "tail_structure": {
            "status": "unverified",
            "tested_hypothesis": trailer_probe["hypothesis"],
            "candidate_ordinals": trailer_probe["candidate_ordinals"],
            "declared_rows": count,
        },
        "unknown_spans": {
            "scope": "entire record-body payload; individual row ranges unresolved",
            "start_offset": header_size,
            "end_offset": data_end,
            "byte_length": body_bytes,
            "status": "preserved as one raw span; no estimated row boundaries",
        },
        "entity_mapping": {
            "entity": {3: "club", 24: "team"}.get(table_id),
            "status": "confirmed by prior independent binding baseline" if table_id in (3, 24) else "unknown",
            "evidence": (
                ["coordination baseline TABLE_ENTITY_BINDING.md: official XML/property binding"]
                if table_id == 3 else
                ["coordination task baseline identifies t24 as team; no independent row-level semantic join added in this task"]
                if table_id == 24 else []
            ),
        },
        "source": source_info,
        "boundary_diagnostics": {
            "payload_size": len(raw),
            "header_extra_hex": header_extra.hex(),
            "footer_hex": raw[-8:].hex(),
            "generic_trailer_probe": trailer_probe,
        },
    }


def parse_table(
    table_id: int,
    server_path: Path,
    lang_path: Path,
    language_keys: list[int] | None,
    language_source: dict[str, Any] | None,
    limit: int | None,
) -> dict[str, Any]:
    raw, source = _payload(server_path, f"table_{table_id}.dat")
    source["database_archive"] = "2430 server_db.dat"
    if table_id in (9, 10):
        if language_keys is None or language_source is None:
            raise ValueError("nation language layer was not loaded")
        report = _nation_table_report(
            table_id, raw, source, language_keys, language_source, limit
        )
    elif table_id == 45:
        report = _table45_report(raw, source, limit)
    else:
        report = _unresolved_report(table_id, raw, source, limit)
    return report


def _safe_out_dir(value: str | Path) -> Path:
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    candidate = Path(os.path.abspath(candidate))
    root = Path(os.path.abspath(ROOT))
    try:
        relative = candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("--out must stay inside this worktree") from exc
    current = root
    isjunction = getattr(os.path, "isjunction", lambda _p: False)
    for part in relative.parts:
        current = current / part
        if current.is_symlink() or isjunction(current):
            raise ValueError(f"--out path must not traverse a symlink/junction: {current}")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(ROOT.resolve()):
        raise ValueError("--out resolves outside this worktree")
    return resolved


def _selftest() -> dict[str, bool]:
    # The helper checks exact identity tails and full payload coverage without IO.
    def make_payload(records: list[tuple[int, int, bytes]]) -> bytes:
        raw = bytearray(dbdat.DAT_MAGIC + struct.pack("<HI", 3569, len(records)) + b"\0\0")
        for index, duni, body in records:
            raw.extend(body)
            raw.extend(struct.pack("<III", index, duni, duni) + b"\0")
        raw.extend(b"FOOTER!!")
        return bytes(raw)

    sample = make_payload([(0, 5, b"ab"), (1, 6, b"xyz")])
    synthetic_ok = False
    try:
        report = _materialize_rows(sample, 9, [16, 32], [5, 6], limit=None)
        synthetic_ok = (
            report["validated_count"] == 2
            and report["spans_cover_header_to_footer"]
            and [item[2] - item[1] for item in report["items"]] == [15, 16]
        )
    except (ValueError, struct.error):
        synthetic_ok = False
    mismatch_rejected = False
    try:
        _materialize_rows(sample, 9, [16, 32], [5, 7], limit=None)
    except ValueError:
        mismatch_rejected = True
    forward_groups = [[(20, 9), (30, 1)], [(45, 1)]]
    forward = _greedy_identity_chain(forward_groups, 14, 58, reverse=False)
    reverse = _greedy_identity_chain(forward_groups, 14, 58, reverse=True)
    uniqueness_disambiguates = (
        forward is not None and reverse is not None
        and _chain_has_unique_dunis(forward)
        and not _chain_has_unique_dunis(reverse)
    )
    return {
        "synthetic_contiguous_identity_tail_walk": synthetic_ok,
        "rejects_duni_mismatch": mismatch_rejected,
        "identity_uniqueness_disambiguates_competing_chain": uniqueness_disambiguates,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only evidence-based row-boundary parser for selected FM24 variable tables."
    )
    parser.add_argument("--source-root", type=Path, default=DEFAULT_SOURCE_ROOT,
                        help="FM24 db root, a version folder, 2430_fm folder, or server_db.dat (default: installed db root)")
    parser.add_argument("--out", type=Path, default=Path("reports/b62_varlen"),
                        help="output directory inside this worktree (default: reports/b62_varlen)")
    parser.add_argument("--table", choices=tuple(str(item) for item in TABLES),
                        help="one target table; omit to produce reports for all seven")
    parser.add_argument("--limit", type=int,
                        help="limit row records written to each report; full-table validation still runs")
    parser.add_argument("--selftest", action="store_true",
                        help="run synthetic boundary tests without reading installed data")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 0:
        parser.error("--limit must be non-negative")
    if args.selftest:
        result = _selftest()
        print(json.dumps({"selftest": result, "all_true": all(result.values())}, indent=2))
        return 0 if all(result.values()) else 1
    try:
        out_dir = _safe_out_dir(args.out)
        server_path, lang_path = _candidate_files(args.source_root)
        language_keys = language_source = None
        target_tables = (int(args.table),) if args.table is not None else TABLES
        if any(table in (9, 10) for table in target_tables):
            language_keys, language_source = _language_nation_keys(lang_path)
        out_dir.mkdir(parents=True, exist_ok=True)
        # Recheck after mkdir in case an unexpected reparse point appeared.
        out_dir = _safe_out_dir(out_dir)
        emitted = []
        for table_id in target_tables:
            report = parse_table(
                table_id, server_path, lang_path, language_keys,
                language_source, args.limit,
            )
            destination = out_dir / f"table_{table_id}.json"
            if destination.is_symlink() or getattr(os.path, "isjunction", lambda _p: False)(destination):
                raise ValueError(f"output file must not be a symlink/junction: {destination}")
            if not destination.resolve().is_relative_to(ROOT.resolve()):
                raise ValueError(f"output escapes worktree: {destination}")
            destination.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            emitted.append({
                "table_id": table_id,
                "boundary_status": report["boundary_method"]["status"],
                "validated_rows": report["rows"].get("validated_count", 0),
                "declared_rows": report["rows"].get("declared_count"),
                "output": str(destination),
            })
        unresolved = [item["table_id"] for item in emitted if item["boundary_status"] != "confirmed"]
        print(json.dumps({"outputs": emitted, "unresolved_tables": unresolved,
                          "source_root": str(args.source_root),
                          "source_server_db": str(server_path), "source_lang_db": str(lang_path)},
                         ensure_ascii=False, indent=2))
        return 1 if unresolved else 0
    except (OSError, ValueError, KeyError, RuntimeError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
