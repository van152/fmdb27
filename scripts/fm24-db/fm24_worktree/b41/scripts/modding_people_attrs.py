#!/usr/bin/env python3
"""Read-only FM24 people_db position/attribute probe.

The variant-2/3 position vector shape is confirmed; a candidate code order is
reported, but only a subset has independent position anchors. The 54-byte
attribute-looking window remains a range candidate: no PDxx byte order is
asserted without an independent raw-value source. See PEOPLE_ATTRS.md.

Exit codes: 0 requested checks pass; 1 data check/person lookup fails;
2 usage or fatal input/output error. All generated output stays in this worktree.
"""
from __future__ import annotations

import argparse
import bisect
import collections
import json
import struct
import sys
from dataclasses import dataclass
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

import numpy as np  # noqa: E402
import modding_people_fields as people_fields  # noqa: E402

PEOPLE_BIN = ROOT / "archive" / "people_bins" / "people_db_streamed_b22.bin"
BASIC_BIN = ROOT / "archive" / "people_bins" / "basic_people_db.uncompressed.bin"
ANCHOR_JSONL = ROOT / "archive" / "people_bins" / "people_candidate_rows.jsonl"
SCHEMA_JSON = ROOT / "reports" / "editor_schema" / "master.json"
REPORT_DIR = ROOT / "reports" / "dbdat_decode"
EXPECTED_ROWS = 658011
EXPECTED_PEOPLE_SIZE = 400443970
EXPECTED_PEOPLE_END = 400443942
EXPECTED_VARIANTS = {1: 166064, 2: 476158, 3: 4757, 4: 9839, 5: 1193}

# Variant-2/3 raw layout hypothesis. The byte at +35 is outside the 14 slots
# and is a constant 1; its exact purpose is not known.
# Candidate field-to-offset order; do not treat unanchored entries as decoded.
POSITION_FIELD_ORDER = (
    ("Pgoa", 34), ("Pdls", 36), ("Pdce", 37), ("Pdrs", 38),
    ("Pdmc", 39), ("Pmls", 40), ("Pmce", 41), ("Pmrs", 42),
    ("Paml", 43), ("Pamc", 44), ("Pamr", 45), ("Pace", 46),
    ("Pwbl", 47), ("Pwbr", 48),
)
POSITION_OFFSETS = tuple(offset for _, offset in POSITION_FIELD_ORDER)
POSITION_MARKER_OFFSET = 35
FIELD_BY_OFFSET = {offset: code for code, offset in POSITION_FIELD_ORDER}
ROLE_OFFSETS = {
    "GK": 34, "DL": 36, "DC": 37, "DR": 38, "DM": 39,
    "ML": 40, "MC": 41, "MR": 42, "AML": 43, "AMC": 44,
    "AMR": 45, "ST": 46, "WBL": 47, "WBR": 48,
}
POSITION_EVIDENCE = {
    "Pgoa": "medium: public goalkeeper roles and high row values; exact numeric page not reverified",
    "Pdce": "medium: Sergio Ramos public central-defender role and row value 20; no exact page label asserted",
    "Pdmc": "FM Scout rev=24.0 Natural 20 | DM (Busquets, Kimmich)",
    "Pmce": "FM Scout rev=24.0 Natural 20 | MC (Bellingham, Valverde)",
    "Pamr": "FM Scout rev=24.0 Natural 20 | AMR (Messi)",
    "Pace": "FM Scout rev=24.0 Natural 20 | ST (Mbappé, Haaland, Kane)",
}

# player.xml's 54 player_attribute fields = core 40 (17 mental + 9 physical +
# 14 technical) and 14 others (PDvt, 11 goalkeeper fields, two foot fields).
CORE_MENTAL = [
    "PDag", "PDan", "PDbr", "PDcp", "PDcc", "PDcy", "PDvs", "PDdc",
    "PDde", "PDdt", "PDfl", "PDim", "PDld", "PDmv", "PDpt", "PDtm", "PDwr",
]
CORE_PHYSICAL = ["PDac", "PDal", "PDbl", "PDij", "PDjm", "PDnf", "PDpc", "PDsm", "PDst"]
CORE_TECHNICAL = [
    "PDcs", "PDcr", "PDdr", "PDfn", "PDft", "PDfk", "PDhd", "PDls",
    "PDlt", "PDmr", "PDps", "PDpn", "PDtk", "PDtc",
]
GOALKEEPER_ATTRS = ["PDae", "PDca", "PDcm", "PDec", "PDhn", "PDkc", "PDoo", "PDrf", "PDro", "PDtp", "PDth"]
FOOT_ATTRS = ["PDlf", "PDri"]
OTHER_ATTRS = ["PDvt"]

# FM Scout FM24 rev=24.0 labels. Rows are independent facts; a profile with
# Natural 20 in two positions contributes two checks. The page revision is not
# claimed to be the same update as the local people_db (24.3.0).
NATURAL20 = [
    {"name": "Lionel Messi", "pid": 7458500, "field": "Pamr", "offset": 45, "fact": "Natural 20 | AMR", "url": "https://www.fmscout.com/player/7458500/lionel-messi.html?rev=24.0"},
    {"name": "Kylian Mbappé", "pid": 85139014, "field": "Pace", "offset": 46, "fact": "Natural 20 | ST", "url": "https://www.fmscout.com/player/85139014/kylian-mbapp%C3%A9.html?rev=24.0"},
    {"name": "Erling Haaland", "pid": 29179241, "field": "Pace", "offset": 46, "fact": "Natural 20 | ST", "url": "https://www.fmscout.com/player/29179241/erling-haaland.html?rev=24.0"},
    {"name": "Sergio Busquets", "pid": 1510566, "field": "Pdmc", "offset": 39, "fact": "Natural 20 | DM", "url": "https://www.fmscout.com/player/1510566/sergio-busquets.html?rev=24.0"},
    {"name": "Joshua Kimmich", "pid": 92039023, "field": "Pdmc", "offset": 39, "fact": "Natural 20 | DM", "url": "https://www.fmscout.com/player/92039023/joshua-kimmich.html?rev=24.0"},
    {"name": "Jude Bellingham", "pid": 29232937, "field": "Pmce", "offset": 41, "fact": "Natural 20 | MC", "url": "https://www.fmscout.com/player/29232937/jude-bellingham.html?rev=24.0"},
    {"name": "Federico Valverde", "pid": 78074594, "field": "Pmce", "offset": 41, "fact": "Natural 20 | MC", "url": "https://www.fmscout.com/player/78074594/federico-valverde.html?rev=24.0"},
    {"name": "Harry Kane", "pid": 28049320, "field": "Pace", "offset": 46, "fact": "Natural 20 | ST", "url": "https://www.fmscout.com/player/28049320/harry-kane.html?rev=24.0"},
]

# Twenty named current v2/v3 rows for broad candidate-role consistency. These
# are not exact numeric references; the UID-pinned Natural-20 checks above are the L2 set.
SAMPLE_PEOPLE = [
    {"name": "Lionel Andrés Messi Cuccittini", "pid": 7458500, "roles": ["AMR", "AMC", "ST"]},
    {"name": "Kylian Mbappé Lottin", "pid": 85139014, "roles": ["AML", "AMR", "ST"]},
    {"name": "Sergio Busquets Burgos", "pid": 1510566, "roles": ["DM", "MC"]},
    {"name": "David de Gea Quintana", "pid": 67030171, "roles": ["GK"]},
    {"name": "Erling Braut Haaland", "pid": 29179241, "roles": ["ST"]},
    {"name": "Jude Victor William Bellingham", "pid": 29232937, "roles": ["MC", "AMC"]},
    {"name": "Thibaut Nicolas Marc Courtois", "pid": 18026122, "roles": ["GK"]},
    {"name": "Manuel Peter Neuer", "pid": 8718372, "roles": ["GK"]},
    {"name": "Joshua Walter Kimmich", "pid": 92039023, "roles": ["DM", "MC", "DR", "WBR"]},
    {"name": "Mohamed Salah Ghaly", "pid": 98028755, "roles": ["AMR", "ST"]},
    {"name": "Andrés Iniesta Luján", "pid": 824041, "roles": ["MC", "AMC"]},
    {"name": "Sergio Ramos García", "pid": 7458272, "roles": ["DC"]},
    {"name": "Cristiano Ronaldo dos Santos Aveiro", "pid": 735216, "roles": ["AML", "AMR", "ST"]},
    {"name": "Phillip Walter Foden", "pid": 28108494, "roles": ["AMC", "AML", "AMR"]},
    {"name": "Federico Santiago Valverde Dipetta", "pid": 78074594, "roles": ["MC", "DM", "AMR"]},
    {"name": "Adam Alassane Ousmane Dembélé", "pid": 2000237368, "roles": ["AML", "AMR"]},
    {"name": "Jobe Samuel Patrick Bellingham", "pid": 2000205927, "roles": ["MC", "DM"]},
    {"name": "Harry Edward Kane", "pid": 28049320, "roles": ["AMC", "ST"]},
    {"name": "Rafael Alexandre da Conceição Leão", "pid": 83111483, "roles": ["AML", "ST"]},
    {"name": "João Félix Sequeira", "pid": 83169822, "roles": ["AMC", "ST"]},
]

EXPECTED_CORE = CORE_MENTAL + CORE_PHYSICAL + CORE_TECHNICAL
EXPECTED_ATTRS = EXPECTED_CORE + GOALKEEPER_ATTRS + FOOT_ATTRS + OTHER_ATTRS


@dataclass
class Dataset:
    raw: bytes
    starts: np.ndarray
    ends: np.ndarray
    ordinals: np.ndarray
    pids: np.ndarray
    variants: np.ndarray
    pid_to_row: dict[int, int]
    basic_count: int
    trailer_candidates: int
    extra_candidates: int

    @property
    def variant_counts(self) -> dict[int, int]:
        count = collections.Counter(int(v) for v in self.variants)
        return {v: count.get(v, 0) for v in range(1, 6)}


def _load_dataset() -> Dataset:
    """Rebuild the strict row chain from current sources; never use stale caches."""
    if not PEOPLE_BIN.is_file() or not BASIC_BIN.is_file():
        raise FileNotFoundError("people_db or current basic_people_db source missing")
    raw = PEOPLE_BIN.read_bytes()
    if len(raw) != EXPECTED_PEOPLE_SIZE:
        raise ValueError(f"people_db size {len(raw)} != expected {EXPECTED_PEOPLE_SIZE}")
    basic_raw = BASIC_BIN.read_bytes()
    records = people_fields._walk_basic(basic_raw)
    del basic_raw
    n = len(records)
    if n != EXPECTED_ROWS:
        raise ValueError(f"basic record count {n} != expected {EXPECTED_ROWS}")
    pid_by_ordinal = np.zeros(n, dtype=np.uint32)
    seen = np.zeros(n, dtype=np.bool_)
    for record in records:
        ordinal, pid = int(record[3]), int(record[4])
        if ordinal < 0 or ordinal >= n or seen[ordinal]:
            raise ValueError(f"invalid or repeated basic ordinal {ordinal}")
        seen[ordinal] = True
        pid_by_ordinal[ordinal] = pid
    if not bool(seen.all()) or len(np.unique(pid_by_ordinal)) != n:
        raise ValueError("basic ordinals or PIDs are not unique/complete")
    del records, seen

    # Strict trailer candidates are <ordinal><pid><pid>, with PID matched to
    # the current basic ordinal. Embedded extra candidates are filtered by the
    # subsequent sequential row-header/trailer chain.
    candidates: list[list[int]] = [[] for _ in range(n)]
    hits = 0
    for shift in range(4):
        count = (len(raw) - shift) // 4
        words = np.frombuffer(raw, dtype="<u4", offset=shift, count=count)
        m = count - 2
        mask = (words[1:m + 1] == words[2:m + 2]) & (words[:m] < n)
        indexes = np.flatnonzero(mask)
        ords = words[indexes]
        valid = words[indexes + 1] == pid_by_ordinal[ords]
        hits += int(valid.sum())
        for word_index, ordinal in zip(indexes[valid], ords[valid]):
            candidates[int(ordinal)].append(int(word_index) * 4 + shift)
    for offsets in candidates:
        offsets.sort()

    starts = np.empty(n, dtype=np.int64)
    ends = np.empty(n, dtype=np.int64)
    ordinals = np.empty(n, dtype=np.uint32)
    pids = np.empty(n, dtype=np.uint32)
    variants = np.empty(n, dtype=np.uint8)
    row_start = 6
    for i in range(n):
        if row_start + 5 > len(raw):
            raise ValueError(f"truncated row header at {row_start}")
        ordinal = struct.unpack_from("<I", raw, row_start)[0]
        variant = raw[row_start + 4]
        if ordinal >= n or variant not in (1, 2, 3, 4, 5):
            raise ValueError(f"invalid row header at {row_start}: ordinal={ordinal}, variant={variant}")
        positions = candidates[ordinal]
        j = bisect.bisect_left(positions, row_start + 8)
        if j == len(positions):
            raise ValueError(f"strict trailer absent for row {i} at {row_start}")
        trailer = positions[j]
        pid = int(pid_by_ordinal[ordinal])
        if struct.unpack_from("<II", raw, trailer + 4) != (pid, pid):
            raise ValueError(f"strict trailer PID mismatch at {trailer}")
        row_end = trailer + 12
        if row_end <= row_start or row_end - row_start > 8192:
            raise ValueError(f"implausible row length {row_end-row_start} at {row_start}")
        starts[i], ends[i] = row_start, row_end
        ordinals[i], pids[i], variants[i] = ordinal, pid, variant
        row_start = row_end
    if row_start != EXPECTED_PEOPLE_END or len(raw) - row_start != 28:
        raise ValueError(f"row chain end/tail mismatch: end={row_start}, tail={len(raw)-row_start}")
    if len(set(int(pid) for pid in pids)) != n:
        raise ValueError("strict people rows contain duplicate PIDs")
    pid_to_row = {int(pid): i for i, pid in enumerate(pids)}
    return Dataset(raw, starts, ends, ordinals, pids, variants, pid_to_row, n, hits, hits - n)


def _schema() -> dict[str, Any]:
    master = json.loads(SCHEMA_JSON.read_text(encoding="utf-8"))
    fields = master["entities"]["player.xml"][0]["fields"]
    by_code = {f["field"]: f for f in fields if f.get("field")}
    positions = ["Pgoa", "Pdls", "Pdce", "Pdrs", "Pdmc", "Pwbl", "Pwbr", "Pmls", "Pmce", "Pmrs", "Paml", "Pamc", "Pamr", "Pace"]
    attrs = [f["field"] for f in fields if f.get("type") == "player_attribute"]
    return {"by_code": by_code, "position_codes": positions, "attribute_codes": attrs}


def _attribute_summary(ds: Dataset, indexes: np.ndarray, raw: np.ndarray) -> dict[str, Any]:
    eligible = indexes[ds.ends[indexes] - ds.starts[indexes] >= 103]
    block = np.column_stack([raw[ds.starts[eligible] + 49 + j] for j in range(54)])
    valid = (block <= 20).all(axis=1)
    outliers = collections.Counter(int(x) for x in block[block > 20])
    return {
        "offset": 49, "length": 54, "eligible_rows": len(eligible),
        "all_values_0_20_rows": int(valid.sum()),
        "all_values_0_20_rate": float(valid.mean()) if len(valid) else 0.0,
        "zero_cells": int((block == 0).sum()), "total_cells": int(block.size),
        "zero_cell_rate": float((block == 0).mean()) if block.size else 0.0,
        "outlier_byte_counts": {str(k): v for k, v in sorted(outliers.items())},
    }


def _position_summary(ds: Dataset, indexes: np.ndarray, raw: np.ndarray) -> dict[str, Any]:
    matrix = np.column_stack([raw[ds.starts[indexes] + off] for off in POSITION_OFFSETS])
    marker = raw[ds.starts[indexes] + POSITION_MARKER_OFFSET]
    histograms = {}
    for col, offset in enumerate(POSITION_OFFSETS):
        counts = collections.Counter(int(x) for x in matrix[:, col])
        histograms[str(offset)] = {str(x): counts.get(x, 0) for x in range(21)}
    return {
        "rows": len(indexes),
        "marker_value_1_rows": int((marker == 1).sum()),
        "all_14_values_0_20_rows": int((matrix <= 20).all(axis=1).sum()),
        "slot_histograms": histograms,
    }


def _scan_v1(ds: Dataset, indexes: np.ndarray, raw: np.ndarray) -> dict[str, Any]:
    windows = []
    for offset in range(5, 121):
        eligible = indexes[ds.ends[indexes] - ds.starts[indexes] >= offset + 54]
        if not len(eligible):
            continue
        block = np.column_stack([raw[ds.starts[eligible] + offset + j] for j in range(54)])
        valid = (block <= 20).all(axis=1)
        windows.append({
            "offset": offset, "eligible_rows": len(eligible),
            "all_values_0_20_rows": int(valid.sum()),
            "all_values_0_20_rate": float(valid.mean()),
            "zero_cell_rate": float((block == 0).mean()),
        })
    best = max(windows, key=lambda x: (x["all_values_0_20_rate"], x["eligible_rows"])) if windows else None
    eligible16 = indexes[ds.ends[indexes] - ds.starts[indexes] >= 50]
    words = np.column_stack([
        raw[ds.starts[eligible16] + 22 + 2 * j].astype(np.uint16)
        | (raw[ds.starts[eligible16] + 23 + 2 * j].astype(np.uint16) << 8)
        for j in range(14)
    ])
    valid16 = (words <= 20).all(axis=1)
    return {
        "rows": len(indexes), "best_u8_54_candidate": best,
        "u16_14_at_22_candidate": {
            "offset": 22, "u16_count": 14, "eligible_rows": len(eligible16),
            "all_values_0_20_rows": int(valid16.sum()),
            "all_values_0_20_rate": float(valid16.mean()) if len(valid16) else 0.0,
            "zero_cell_rate": float((words == 0).mean()) if words.size else 0.0,
        },
        "u8_search_offsets": [5, 120],
    }


def _stats(ds: Dataset) -> dict[str, Any]:
    raw = np.frombuffer(ds.raw, dtype=np.uint8)
    by_variant: dict[str, Any] = {}
    for variant in (2, 3):
        indexes = np.flatnonzero(ds.variants == variant)
        by_variant[str(variant)] = {
            "position_vector": _position_summary(ds, indexes, raw),
            "attribute_window_candidate": _attribute_summary(ds, indexes, raw),
        }
    indexes23 = np.flatnonzero(np.isin(ds.variants, (2, 3)))
    position = _position_summary(ds, indexes23, raw)
    position.update({"offsets": list(POSITION_OFFSETS), "marker_offset": POSITION_MARKER_OFFSET})
    variant1 = np.flatnonzero(ds.variants == 1)
    return {
        "rows": len(ds.starts),
        "row_span": [int(ds.starts[0]), int(ds.ends[-1])],
        "trailing_bytes": len(ds.raw) - int(ds.ends[-1]),
        "strict_trailer_candidates": ds.trailer_candidates,
        "non_chain_strict_candidates": ds.extra_candidates,
        "variant_counts": {str(k): v for k, v in ds.variant_counts.items()},
        "variant_2_3_by_variant": by_variant,
        "variant_2_3_position_vector": position,
        "variant_2_3_attribute_window_candidate": _attribute_summary(ds, indexes23, raw),
        "variant_1_unresolved_windows": _scan_v1(ds, variant1, raw),
    }


def _natural_audit(ds: Dataset) -> list[dict[str, Any]]:
    field_offsets = dict(POSITION_FIELD_ORDER)
    out = []
    for ref in NATURAL20:
        index = ds.pid_to_row.get(int(ref["pid"]))
        if index is None:
            out.append({**ref, "actual": None, "expected": 20, "mapping_offset_matches_field": False, "match": False, "variant": None})
            continue
        actual = int(ds.raw[int(ds.starts[index]) + int(ref["offset"])])
        mapping_ok = field_offsets.get(ref["field"]) == int(ref["offset"])
        out.append({
            **ref, "actual": actual, "expected": 20,
            "mapping_offset_matches_field": mapping_ok,
            "match": actual == 20 and mapping_ok,
            "variant": int(ds.variants[index]), "row_index_current": index,
        })
    return out


def _position_sample_audit(ds: Dataset) -> list[dict[str, Any]]:
    out = []
    for person in SAMPLE_PEOPLE:
        index = ds.pid_to_row.get(int(person["pid"]))
        if index is None:
            out.append({**person, "found": False, "candidate_role_values": {}, "candidate_role_presence": False})
            continue
        start = int(ds.starts[index])
        values = {role: int(ds.raw[start + ROLE_OFFSETS[role]]) for role in person["roles"]}
        out.append({
            **person, "found": True, "variant": int(ds.variants[index]),
            "row_index_current": index, "role_values": values,
            "role_presence": bool(values) and max(values.values()) >= 10,
        })
    return out


def _checks(ds: Dataset, stats: dict[str, Any], schema: dict[str, Any], natural: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts = ds.variant_counts
    attrs_partition = (
        len(EXPECTED_CORE) == 40 and len(set(EXPECTED_ATTRS)) == 54
        and set(EXPECTED_ATTRS) == set(schema["attribute_codes"])
    )
    field_offsets = dict(POSITION_FIELD_ORDER)
    position_map_complete = (
        len(POSITION_FIELD_ORDER) == 14
        and set(field_offsets) == set(schema["position_codes"])
        and set(field_offsets.values()) == set(POSITION_OFFSETS)
        and len(set(field_offsets.values())) == 14
    )
    position_stats = stats["variant_2_3_position_vector"]
    attr_stats = stats["variant_2_3_attribute_window_candidate"]
    by_variant = stats["variant_2_3_by_variant"]
    sample = _position_sample_audit(ds)
    natural_all_match = (
        len(natural) == 8 and all(item["match"] and item["variant"] in (2, 3) for item in natural)
        and len({item["pid"] for item in natural}) == 8
    )
    supported_natural_fields = {"Pamr", "Pace", "Pdmc", "Pmce"}
    fields_covered = {item["field"] for item in natural} == supported_natural_fields
    variant_positions_ok = all(
        by_variant[str(v)]["position_vector"]["rows"] == EXPECTED_VARIANTS[v]
        and by_variant[str(v)]["position_vector"]["marker_value_1_rows"] == EXPECTED_VARIANTS[v]
        and by_variant[str(v)]["position_vector"]["all_14_values_0_20_rows"] == EXPECTED_VARIANTS[v]
        for v in (2, 3)
    )
    variant_attrs_ok = all(by_variant[str(v)]["attribute_window_candidate"]["all_values_0_20_rate"] >= 0.99 for v in (2, 3))
    sample_ok = len(sample) == 20 and all(
        item.get("found") and item.get("variant") in (2, 3) and item["role_presence"] for item in sample
    )
    return [
        {"name": "basic_records_658011", "ok": ds.basic_count == EXPECTED_ROWS, "actual": ds.basic_count},
        {"name": "current_row_chain_tiling", "ok": len(ds.raw) == EXPECTED_PEOPLE_SIZE and int(ds.starts[0]) == 6 and int(ds.ends[-1]) == EXPECTED_PEOPLE_END and stats["trailing_bytes"] == 28 and len(ds.starts) == EXPECTED_ROWS,
         "actual": {"rows": len(ds.starts), "start": int(ds.starts[0]), "end": int(ds.ends[-1]), "tail": stats["trailing_bytes"]}},
        {"name": "row_ordinals_complete_and_unique_pids", "ok": len(np.unique(ds.ordinals)) == ds.basic_count and int(ds.ordinals.min()) == 0 and int(ds.ordinals.max()) == ds.basic_count - 1 and len(ds.pid_to_row) == ds.basic_count,
         "actual": {"unique_ordinals": len(np.unique(ds.ordinals)), "ordinal_min": int(ds.ordinals.min()), "ordinal_max": int(ds.ordinals.max()), "unique_pids": len(ds.pid_to_row)}},
        {"name": "variant_distribution", "ok": counts == EXPECTED_VARIANTS, "actual": {str(k): v for k, v in counts.items()}},
        {"name": "schema_position_count_14", "ok": len(schema["position_codes"]) == 14, "actual": len(schema["position_codes"])},
        {"name": "schema_attribute_partition_40_plus_14", "ok": attrs_partition, "actual": {"core40": len(EXPECTED_CORE), "schema_attributes": len(schema["attribute_codes"])}},
        {"name": "candidate_position_layout_shape", "ok": position_map_complete, "actual": {"candidate_order": [{"field": field, "offset": offset} for field, offset in POSITION_FIELD_ORDER], "directly_supported_fields": POSITION_EVIDENCE}}, 
        {"name": "variant23_position_shape_and_domain_by_variant", "ok": position_stats["rows"] == 480915 and position_stats["marker_value_1_rows"] == position_stats["rows"] and position_stats["all_14_values_0_20_rows"] == position_stats["rows"] and variant_positions_ok,
         "actual": {"rows": position_stats["rows"], "marker_1": position_stats["marker_value_1_rows"], "domain_rows": position_stats["all_14_values_0_20_rows"], "by_variant": {v: {"rows": d["position_vector"]["rows"], "marker_1": d["position_vector"]["marker_value_1_rows"], "domain": d["position_vector"]["all_14_values_0_20_rows"]} for v, d in by_variant.items()}}},
        {"name": "candidate_role_presence_20_sample", "ok": sample_ok, "actual": {"samples_with_role_value_ge_10": sum(bool(x.get("role_presence")) for x in sample), "total": len(sample), "status": "broad candidate fit; not exact slot verification"}}, 
        {"name": "variant23_attribute_window_range_census_by_variant", "ok": attr_stats["all_values_0_20_rate"] >= 0.99 and variant_attrs_ok,
         "actual": {"eligible": attr_stats["eligible_rows"], "all_0_20": attr_stats["all_values_0_20_rows"], "rate": attr_stats["all_values_0_20_rate"], "by_variant": {v: {"eligible": d["attribute_window_candidate"]["eligible_rows"], "all_0_20": d["attribute_window_candidate"]["all_values_0_20_rows"], "rate": d["attribute_window_candidate"]["all_values_0_20_rate"]} for v, d in by_variant.items()}}},
        {"name": "natural20_anchors_cover_four_supported_fields", "ok": fields_covered, "actual": {"covered_fields": sorted({x["field"] for x in natural}), "expected_fields": sorted(supported_natural_fields)}}, 
        {"name": "independent_natural20_position_anchors", "ok": natural_all_match, "actual": {"matches": sum(bool(x["match"]) for x in natural), "total": len(natural), "distinct_profiles": len({x["pid"] for x in natural})}},
    ]


def _row_report(ds: Dataset, row_index: int, name: str | None = None) -> dict[str, Any]:
    start, end = int(ds.starts[row_index]), int(ds.ends[row_index])
    variant = int(ds.variants[row_index])
    item: dict[str, Any] = {
        "name": name, "pid": int(ds.pids[row_index]), "row_index_current": row_index,
        "variant": variant, "row_offset": start, "row_length": end - start,
    }
    if variant in (2, 3):
        item["position_vector_candidate"] = [
            {"candidate_field": code, "offset": offset, "value": int(ds.raw[start + offset]),
             "direct_support": POSITION_EVIDENCE.get(code)}
            for code, offset in POSITION_FIELD_ORDER
        ]
        item["marker"] = {"offset": POSITION_MARKER_OFFSET, "value": int(ds.raw[start + POSITION_MARKER_OFFSET])}
        if end - start >= 103:
            item["attribute_window_candidate"] = {
                "offset": 49, "length": 54,
                "raw_values": list(ds.raw[start + 49:start + 103]),
                "semantic_field_order": None,
            }
        else:
            item["attribute_window_candidate"] = None
    else:
        item["position_vector_candidate"] = None
        item["attribute_window_candidate"] = None
        item["variant_raw_preview_hex"] = ds.raw[start:min(end, start + 112)].hex()
        if variant == 1 and end - start >= 75:
            item["variant_1_u8_54_candidate_at_21"] = list(ds.raw[start + 21:start + 75])
    return item


def _anchor_names(ds: Dataset) -> dict[str, list[int]]:
    names: dict[str, list[int]] = collections.defaultdict(list)
    if not ANCHOR_JSONL.is_file():
        return names
    for line in ANCHOR_JSONL.read_text(encoding="utf-8").splitlines():
        anchor = json.loads(line)
        index = bisect.bisect_right(ds.starts, int(anchor["start_offset"])) - 1
        if index >= 0 and int(anchor["start_offset"]) < int(ds.ends[index]):
            names[anchor["name"]].append(index)
    return names


def _person_query(ds: Dataset, query: str) -> dict[str, Any] | None:
    if query.isdecimal():
        index = ds.pid_to_row.get(int(query))
        return _row_report(ds, index) if index is not None else None
    anchors = _anchor_names(ds)
    matches = anchors.get(query)
    if matches is None:
        folded = query.casefold()
        matches = next((rows for name, rows in anchors.items() if name.casefold() == folded), None)
    return _row_report(ds, min(matches), query) if matches else None


def _map_object(ds: Dataset, stats: dict[str, Any], schema: dict[str, Any], natural: list[dict[str, Any]]) -> dict[str, Any]:
    by_code = schema["by_code"]
    attribute_fields = []
    core_groups = {
        "mental": CORE_MENTAL, "physical": CORE_PHYSICAL, "technical": CORE_TECHNICAL,
    }
    for group, codes in core_groups.items():
        attribute_fields.extend({"field": c, "name": by_code.get(c, {}).get("name"), "group": group, "byte_index": None} for c in codes)
    for code in GOALKEEPER_ATTRS + FOOT_ATTRS + OTHER_ATTRS:
        attribute_fields.append({
            "field": code, "name": by_code.get(code, {}).get("name"),
            "group": "goalkeeping" if code in GOALKEEPER_ATTRS else "foot" if code in FOOT_ATTRS else "versatility",
            "byte_index": None,
        })
    return {
        "generated_by": "scripts/modding_people_attrs.py --map",
        "status": "partial position-slot anchors; candidate order not fully confirmed; PDxx field order unresolved",
        "evidence_levels": {
            "L1": "current-source row chain and byte-range census; selftest does not elevate L1 to L2",
            "L2": "8 UID-pinned Natural-20 checks support four field codes from FM Scout rev=24.0; local 24.3.0 patch caveat applies; unverified pages are excluded",
            "L3": "not used; no IDA database read",
            "L4": "not attempted; workspace total remains 0",
        },
        "source_files": {"people_db": "archive/people_bins/people_db_streamed_b22.bin", "basic_people_db": "archive/people_bins/basic_people_db.uncompressed.bin", "schema": "reports/editor_schema/master.json"},
        "current_row_model": {
            "rows": len(ds.starts), "span": [int(ds.starts[0]), int(ds.ends[-1])], "trailing_bytes": stats["trailing_bytes"],
            "variant_counts": stats["variant_counts"], "strict_trailer_candidates": ds.trailer_candidates,
            "extra_non_chain_candidates": ds.extra_candidates,
            "stale_cache_warning": "tmp_b36 rows.pkl/basic_walk.npy are incompatible with current basic ordinal 0; current chain is rebuilt, caches are read-only.",
        },
        "schema_inventory": {
            "position_fields": [{"field": c, "name": by_code.get(c, {}).get("name"), "candidate_row_offset": dict(POSITION_FIELD_ORDER)[c], "confirmed_row_offset": dict(POSITION_FIELD_ORDER)[c] if c in POSITION_EVIDENCE else None} for c in schema["position_codes"]],
            "position_field_count": len(schema["position_codes"]),
            "player_attribute_field_count": len(schema["attribute_codes"]),
            "core_attribute_counts": {k: len(v) for k, v in core_groups.items()},
            "attribute_fields_all_byte_index_null": attribute_fields,
        },
        "variant_2_3_position_vector": {
            "status": "14-slot shape confirmed; full code order remains a candidate; six offsets have independent support",
            "candidate_field_order": [{"field": c, "offset": o} for c, o in POSITION_FIELD_ORDER],
            "supported_field_offsets": POSITION_EVIDENCE,
            "marker": {"offset": POSITION_MARKER_OFFSET, "constant_value": 1, "meaning": "marker/delimiter candidate; exact purpose unresolved"},
            "coverage": stats["variant_2_3_position_vector"],
            "by_variant": stats["variant_2_3_by_variant"],
            "field_evidence": POSITION_EVIDENCE,
            "unresolved_zero_semantics": "no positional competence vs missing/default is unknown",
            "natural20_checks": natural,
        },
        "variant_2_3_attribute_window_candidate": {
            "status": "candidate only; no per-PDxx byte index assigned",
            "offset": 49, "length": 54,
            "mapping": "all 54 attribute byte_index values are null; schema count/range match does not prove the field order or block boundary",
            "coverage_and_distribution": stats["variant_2_3_attribute_window_candidate"],
        },
        "variant_1_unresolved": {
            "status": "no equivalent fixed position/attribute layout accepted",
            "range_only_scan": stats["variant_1_unresolved_windows"],
        },
        "ca_pa": {"status": "retain existing medium/weak status", "third_independent_exact_source": None},
        "full_census": stats,
        "full_task_acceptance": False,
        "unresolved": [
            "PDxx 54-field byte order and the 40-core boundary; zero attribute L2 players",
            "variant-1 position/attribute encoding",
            "full 14-code position order and zero-value semantics",
            "row+35 constant marker purpose",
            "third independent exact CA/PA source",
        ],
    }


def _verify_object(ds: Dataset, stats: dict[str, Any], schema: dict[str, Any], natural: list[dict[str, Any]]) -> dict[str, Any]:
    sample_audit = _position_sample_audit(ds)
    sample = []
    for person, audit in zip(SAMPLE_PEOPLE, sample_audit):
        index = ds.pid_to_row.get(int(person["pid"]))
        if index is None:
            sample.append({**person, "found": False})
            continue
        row = _row_report(ds, index, person["name"])
        sample.append({
            **person, "found": True, "variant": row["variant"],
            "row_index_current": row["row_index_current"],
            "position_vector_candidate": row["position_vector_candidate"],
            "attribute_window_candidate": row["attribute_window_candidate"],
            "candidate_role_values": audit["role_values"], "candidate_role_presence": audit["role_presence"],
        })
    checks = _checks(ds, stats, schema, natural)
    return {
        "generated_by": "scripts/modding_people_attrs.py --verify",
        "status": "partial position-slot anchors; PDxx field semantics unresolved",
        "full_task_acceptance": False,
        "evidence_levels": {
            "L1": "current-source row chain, per-variant position census and candidate attribute-window histogram",
            "L2": "8/8 UID-pinned Natural-20 checks support four field codes from FM Scout rev=24.0; local 24.3.0 patch caveat applies. Twenty named rows are broad candidate-role samples, not exact field anchors.",
            "L3": "not used", "L4": "not attempted",
        },
        "checks": checks,
        "all_requested_checks_pass": all(x["ok"] for x in checks),
        "position_field_offsets": [{"field": c, "offset": o} for c, o in POSITION_FIELD_ORDER],
        "position_marker": {"offset": POSITION_MARKER_OFFSET, "constant": 1, "meaning": "marker/delimiter candidate; purpose unresolved"},
        "sample_people": sample,
        "natural20_position_references": natural,
        "summary": {
            "named_position_vectors_sampled": sum(bool(x.get("found") and x.get("variant") in (2, 3)) for x in sample),
            "named_position_vector_total": len(SAMPLE_PEOPLE),
            "natural20_exact_field_matches": sum(bool(x["match"]) for x in natural),
            "natural20_field_checks": len(natural),
            "natural20_distinct_profiles": len({x["pid"] for x in natural}),
            "position_codes_directly_supported": len(POSITION_EVIDENCE),
            "attribute_fields_semantically_decoded": 0,
            "attribute_l2_players": 0,
        },
        "acceptance_boundary": "Only six of 14 position code offsets have independent support (four exact Natural-20 codes plus GK/DC role candidates); the other candidate offsets are not accepted as fully decoded. The 54-byte attribute window has no verified PDxx byte order or raw 1..20 L2 source; variant 1 remains unresolved. Full task acceptance is NOT met; this is the explicit negative-result path.",
    }


def _write_json(path_arg: str | None, default: Path, payload: dict[str, Any]) -> Path:
    path = Path(path_arg) if path_arg else default
    if not path.is_absolute():
        path = ROOT / path
    resolved = path.resolve()
    if not resolved.is_relative_to(ROOT.resolve()):
        raise ValueError(f"output must remain inside worktree: {resolved}")
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return resolved


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Inspect current people_db position slots and unresolved PDxx candidate windows (read-only).",
        epilog="L1 structure and Natural-20 position checks do not imply PDxx decoding. The game/editor is never launched.",
    )
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--selftest", action="store_true", help="check current row chain, variant stats, position mappings and references")
    g.add_argument("--verify", action="store_true", help="write full census and 20 named v2/v3 position/raw-window samples")
    g.add_argument("--person", metavar="NAME_OR_PID", help="query by numeric PID or exact candidate name anchor")
    g.add_argument("--map", action="store_true", help="write machine-readable people_attr_map.json")
    p.add_argument("--out", help="workspace-relative/absolute JSON output path for --verify or --map")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        ds = _load_dataset()
        if args.person:
            result = _person_query(ds, args.person)
            if result is None:
                print(f"person not found: {args.person}", file=sys.stderr)
                return 1
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        schema = _schema()
        stats = _stats(ds)
        natural = _natural_audit(ds)
        checks = _checks(ds, stats, schema, natural)
        if args.selftest:
            for check in checks:
                print(f"[{ 'PASS' if check['ok'] else 'FAIL' }] {check['name']}: {check['actual']}")
            passed = sum(bool(x["ok"]) for x in checks)
            print(f"selftest: {passed}/{len(checks)} structural/reference checks true")
            print("scope: PDxx semantics and the full attribute L2 line remain unresolved")
            return 0 if passed == len(checks) else 1
        if args.verify:
            payload = _verify_object(ds, stats, schema, natural)
            path = _write_json(args.out, REPORT_DIR / "people_attr_verify.json", payload)
            print(f"verification census written: {path.relative_to(ROOT)}")
            for check in payload["checks"]:
                print(f"[{ 'PASS' if check['ok'] else 'FAIL' }] {check['name']}")
            summary = payload["summary"]
            print(f"sample vectors: {summary['named_position_vectors_sampled']}/{summary['named_position_vector_total']}; Natural-20 field checks: {summary['natural20_exact_field_matches']}/{summary['natural20_field_checks']}")
            print("partial only: PDxx field semantics unresolved; full-task acceptance is NOT met")
            return 0 if payload["all_requested_checks_pass"] else 1
        payload = _map_object(ds, stats, schema, natural)
        path = _write_json(args.out, REPORT_DIR / "people_attr_map.json", payload)
        print(f"machine-readable map written: {path.relative_to(ROOT)}")
        print("position vector partially anchored; candidate order, PDxx field order, and v1 layout remain unresolved")
        return 0
    except (OSError, ValueError, KeyError, IndexError, struct.error) as exc:
        print(f"fatal/data error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
