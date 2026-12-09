#!/usr/bin/env python3
"""Audit FM24 non-player history index/id/dt alignment (read-only).

The analysis tests the same offset-range model used for player history while
allowing the observed non-player differences: duplicate history IDs and
0xffffffff sentinels in the sorted index. All source files are read-only;
optional output must remain inside this worktree.

Exit codes: 0 = all data invariants pass, 1 = analyzed data fails an invariant,
2 = usage, missing input, or fatal error.
"""
from __future__ import annotations

import argparse
import collections
import io
import json
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_ROOT = Path(
    "<steam-lib>/steamapps/common/Football Manager 2024/data/database/db"
)
INDEX_HEADER = bytes.fromhex("03017461642ef10d")
ID_HEADER = bytes.fromhex("03017461642e0100")
DT_HEADER = bytes.fromhex("0301746164630300")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
ROW_SIZE = 24
SENTINEL = 0xFFFFFFFF


def _zstd_module():
    vendor = ROOT / "tools" / "python"
    if str(vendor) not in sys.path:
        sys.path.insert(0, str(vendor))
    try:
        import zstandard as zstd
    except ImportError as exc:
        raise RuntimeError(f"zstandard unavailable at {vendor}") from exc
    return zstd


def _decompress_payload(raw: bytes) -> bytes:
    if len(raw) < 12 or raw[8:12] != ZSTD_MAGIC:
        raise ValueError("missing Zstandard frame at outer offset 8")
    zstd = _zstd_module()
    return zstd.ZstdDecompressor().stream_reader(
        io.BytesIO(raw[8:]), read_across_frames=True
    ).read(1 << 31)


def load_index(path: Path) -> tuple[list[tuple[int, int]], dict[str, Any]]:
    raw = path.read_bytes()
    if raw[:8] != INDEX_HEADER:
        raise ValueError(f"unexpected non_pl_hist_index header: {raw[:8].hex()}")
    decoded = _decompress_payload(raw)
    if len(decoded) < 4:
        raise ValueError("decompressed index is shorter than count header")
    count = struct.unpack_from("<I", decoded)[0]
    if len(decoded) != 4 + count * 8:
        raise ValueError(f"index count/size mismatch: count={count}, bytes={len(decoded)}")
    pairs = list(struct.iter_unpack("<II", decoded[4:]))
    return pairs, {"outer_version": 3569, "compressed_bytes": len(raw),
                   "decompressed_bytes": len(decoded), "header_count": count}


def load_ranges(path: Path) -> tuple[list[tuple[int, int]], dict[str, Any]]:
    raw = path.read_bytes()
    if raw[:8] != ID_HEADER:
        raise ValueError(f"unexpected non_pl_hist_id header: {raw[:8].hex()}")
    payload_size = len(raw) - 8
    if payload_size < 0 or payload_size % 8:
        raise ValueError(f"non_pl_hist_id payload is not u32 pairs: {payload_size} bytes")
    pairs = list(struct.iter_unpack("<II", raw[8:]))
    return pairs, {"outer_version": 1, "file_bytes": len(raw),
                   "payload_bytes": payload_size, "pair_count": len(pairs)}


def _audit(index: list[tuple[int, int]], ranges: list[tuple[int, int]],
           dt: bytes) -> dict[str, Any]:
    n_ranges = len(ranges)
    refs = [0] * n_ranges
    sentinel_count = 0
    valid_ref_count = 0
    invalid_ref_count = 0
    keys_sorted = True
    duplicate_rows = 0
    unique_keys = set()
    prev_key: int | None = None
    for key, ref in index:
        if prev_key is not None:
            if key < prev_key:
                keys_sorted = False
            if key == prev_key:
                duplicate_rows += 1
        prev_key = key
        unique_keys.add(key)
        if ref == SENTINEL:
            sentinel_count += 1
        elif ref < n_ranges:
            refs[ref] += 1
            valid_ref_count += 1
        else:
            invalid_ref_count += 1

    starts_ends_valid = all(start <= end for start, end in ranges)
    offsets_aligned = all(start % ROW_SIZE == 0 and end % ROW_SIZE == 0
                          for start, end in ranges)
    starts_sorted = all(ranges[i][0] <= ranges[i + 1][0]
                        for i in range(n_ranges - 1))
    exact_gap_count = sum(
        ranges[i + 1][0] == ranges[i][1] + ROW_SIZE
        for i in range(n_ranges - 1)
    )
    exact_gaps = exact_gap_count == max(0, n_ranges - 1)
    inclusive_rows = sum((end - start) // ROW_SIZE + 1
                         for start, end in ranges if end >= start)
    covered_rows = sum((end - start) // ROW_SIZE
                       for start, end in ranges if end >= start)
    dt_aligned = len(dt) % ROW_SIZE == 0
    bounds_ok = all(end + ROW_SIZE <= len(dt) for _, end in ranges)

    link_checks = 0
    link_errors = 0
    terminators = 0
    if starts_ends_valid and offsets_aligned and bounds_ok:
        for start, end in ranges:
            off = start
            while off <= end:
                nxt = struct.unpack_from("<I", dt, off + 20)[0]
                link_checks += 1
                if off == end:
                    terminators += nxt == SENTINEL
                    link_errors += nxt != SENTINEL
                else:
                    link_errors += nxt != off + ROW_SIZE
                off += ROW_SIZE

    reference_permutation = (
        invalid_ref_count == 0
        and sentinel_count == len(index) - n_ranges
        and valid_ref_count == n_ranges
        and all(count == 1 for count in refs)
    )
    checks = {
        "index_keys_nondecreasing": keys_sorted,
        "ranges_start_le_end": starts_ends_valid,
        "range_offsets_aligned_24": offsets_aligned,
        "ranges_sorted_by_start": starts_sorted,
        "every_adjacent_range_gap_is_24": exact_gaps,
        "valid_index_references_are_a_permutation_of_range_ordinals": reference_permutation,
        "dt_size_multiple_of_24": dt_aligned,
        "all_ranges_within_dt": bounds_ok,
        "inclusive_range_rows_equal_dt_rows": inclusive_rows == len(dt) // ROW_SIZE,
        "all_next_links_and_terminators_valid": link_errors == 0 and link_checks == len(dt) // ROW_SIZE,
    }
    return {
        "checks": checks,
        "passed": all(checks.values()),
        "index": {
            "entry_count": len(index),
            "unique_key_count": len(unique_keys),
            "duplicate_entries_beyond_first_per_key": duplicate_rows,
            "sentinel_entries_ffffffff": sentinel_count,
            "valid_range_references": valid_ref_count,
            "invalid_range_references": invalid_ref_count,
            "first_pairs": [list(x) for x in index[:8]],
            "last_pairs": [list(x) for x in index[-8:]],
        },
        "id_ranges": {
            "range_count": n_ranges,
            "first_pairs": [list(x) for x in ranges[:8]],
            "last_pairs": [list(x) for x in ranges[-8:]],
            "start_end_pairs_equal": sum(start == end for start, end in ranges),
            "max_end_offset": max((end for _, end in ranges), default=None),
            "adjacent_gap_bytes_histogram_top": [
                [gap, count] for gap, count in collections.Counter(
                    ranges[i + 1][0] - ranges[i][1]
                    for i in range(n_ranges - 1)
                ).most_common(8)
            ],
        },
        "dt": {
            "decompressed_bytes": len(dt),
            "row_stride": ROW_SIZE,
            "physical_rows": len(dt) // ROW_SIZE,
            "covered_nonterminator_rows": covered_rows,
            "terminator_rows": terminators,
            "next_link_slots_checked": link_checks,
            "invalid_next_links": link_errors,
            "trailing_bytes_after_last_range": (
                len(dt) - (max((end for _, end in ranges), default=-ROW_SIZE) + ROW_SIZE)
            ),
        },
        "interpretation": {
            "id_pair": "(inclusive_start_byte_offset, terminal_row_byte_offset); both offsets are 24-byte aligned",
            "index_pair": "(nondecreasing_history_id, range_ordinal); repeated IDs are retained and 0xffffffff means no range",
            "ordinal_rule": "each range ordinal 0..range_count-1 is referenced exactly once, excluding sentinel index entries",
            "terminator_rule": "each range includes its terminal 24-byte record; next@+20 is 0xffffffff there, otherwise points to the next row (+24)",
            "player_model_comparison": "same offset-range/terminal-link model as pl_hist, with 24-byte rows; unlike pl_hist, the non-player sorted key column is not unique and sentinel rows occur",
        },
    }


def analyze(db_root: Path, version: str) -> dict[str, Any]:
    version_dir = db_root / version / f"{version}_fm"
    index_path = version_dir / "non_pl_hist_index.dat"
    id_path = version_dir / "non_pl_hist_id.dat"
    dt_path = version_dir / "non_pl_hist_dt.dat"
    for path in (index_path, id_path, dt_path):
        if not path.is_file():
            raise FileNotFoundError(path)
    dt_raw = dt_path.read_bytes()
    if dt_raw[:8] != DT_HEADER:
        raise ValueError(f"unexpected non_pl_hist_dt header: {dt_raw[:8].hex()}")
    dt = _decompress_payload(dt_raw)
    index, index_meta = load_index(index_path)
    ranges, id_meta = load_ranges(id_path)
    result = _audit(index, ranges, dt)
    result.update({
        "generated_by": "scripts/b51_nonpl_hist_index.py",
        "version": version,
        "source_directory": str(version_dir),
        "evidence_levels": {
            "L1": "container, byte-range, count, and next-pointer invariants checked against installed bytes",
            "L2": "no independent named-person/staff-count oracle asserted in this report",
            "L3": "not used for the range-layout conclusion",
            "L4": "not attempted",
        },
        "source_files": {
            "non_pl_hist_index.dat": index_meta,
            "non_pl_hist_id.dat": id_meta,
            "non_pl_hist_dt.dat": {"outer": "tadc v3", "compressed_bytes": len(dt_raw),
                                    "decompressed_bytes": len(dt)},
        },
        "population_note": "746,543 is the number of indexed ranges in db 2430, not an independent count of currently employed staff; 754,688 sorted-index entries include 8,145 sentinel entries and repeated keys.",
    })
    return result


def selftest() -> dict[str, bool]:
    rows = bytearray(3 * ROW_SIZE)
    struct.pack_into("<I", rows, 20, ROW_SIZE)
    struct.pack_into("<I", rows, ROW_SIZE + 20, SENTINEL)
    struct.pack_into("<I", rows, 2 * ROW_SIZE + 20, SENTINEL)
    index = [(7, 0), (7, 1), (8, SENTINEL)]
    ranges = [(0, ROW_SIZE), (2 * ROW_SIZE, 2 * ROW_SIZE)]
    report = _audit(index, ranges, bytes(rows))
    return {
        "valid_model_passes": report["passed"],
        "duplicate_key_and_sentinel_supported": report["index"]["duplicate_entries_beyond_first_per_key"] == 1
        and report["index"]["sentinel_entries_ffffffff"] == 1,
        "range_reference_permutation": report["checks"]["valid_index_references_are_a_permutation_of_range_ordinals"],
        "next_pointer_chain_checked": report["dt"]["next_link_slots_checked"] == 3
        and report["dt"]["invalid_next_links"] == 0,
        "bad_link_rejected": not _audit(index, ranges, bytes(rows[:ROW_SIZE] + b"\0" * (2 * ROW_SIZE)))['passed'],
    }


def _write_output(path: Path, obj: dict[str, Any]) -> None:
    destination = path.expanduser().resolve()
    if not destination.is_relative_to(ROOT.resolve()):
        raise ValueError(f"--output must remain inside the workspace: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--selftest", action="store_true", help="run synthetic parser/invariant tests without game data")
    actions.add_argument("--analyze", action="store_true", help="audit non-player index/id/dt files (default action)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument("--output", type=Path, help="write JSON inside this worktree")
    parser.add_argument("--db-root", type=Path, default=DEFAULT_DB_ROOT, help="installed db root")
    parser.add_argument("--version", default="2430", help="database version, e.g. 2430")
    args = parser.parse_args()
    try:
        if args.selftest:
            checks = selftest()
            obj = {"selftest": checks, "passed": all(checks.values())}
            print(json.dumps(obj, indent=1, ensure_ascii=False) if args.json else
                  "\n".join(f"{'PASS' if ok else 'FAIL'} {name}" for name, ok in checks.items()))
            return 0 if obj["passed"] else 1
        result = analyze(args.db_root, args.version)
        if args.output:
            _write_output(args.output, result)
        if args.json:
            print(json.dumps(result, indent=1, ensure_ascii=False))
        else:
            print(f"non-player history {args.version}: ranges={result['id_ranges']['range_count']:,}, "
                  f"index entries={result['index']['entry_count']:,}, rows={result['dt']['physical_rows']:,}, "
                  f"checks={'PASS' if result['passed'] else 'FAIL'}")
            for name, ok in result["checks"].items():
                print(f"{'PASS' if ok else 'FAIL'} {name}")
            if args.output:
                print(f"wrote {args.output}")
        return 0 if result["passed"] else 1
    except (OSError, ValueError, RuntimeError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
