#!/usr/bin/env python3
"""Census and sample rare player-history row_type values (read-only).

Scans pl_hist_dt blocks using the already validated player range/index model.
Counts include terminators, matching HIST_DT.md; samples contain only career
rows (the terminal row is never presented as a season). Names are deliberately
not inferred by this tool: IDs remain numeric unless independently joined.

Exit codes: 0 = all structural checks pass, 1 = data invariant failure,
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
ROW = 44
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


def _decompress(path: Path, expected_header: bytes) -> tuple[bytes, int]:
    raw = path.read_bytes()
    if raw[:8] != expected_header or raw[8:12] != ZSTD_MAGIC:
        raise ValueError(f"unexpected header/frame: {path}")
    zstd = _zstd_module()
    data = zstd.ZstdDecompressor().stream_reader(
        io.BytesIO(raw[8:]), read_across_frames=True
    ).read(1 << 31)
    return data, len(raw)


def _load_ranges(path: Path) -> tuple[list[tuple[int, int]], int]:
    raw = path.read_bytes()
    if raw[:8] != ID_HEADER or (len(raw) - 8) % 8:
        raise ValueError(f"invalid pl_hist_id header or pair payload: {path}")
    return list(struct.iter_unpack("<II", raw[8:])), len(raw)


def _parse_row(data: bytes, off: int) -> dict[str, Any]:
    y0, y1 = struct.unpack_from("<HH", data, off)
    return {
        "offset": off,
        "season_start": y0,
        "season_end": y1,
        "row_type": data[off + 4],
        "apps": data[off + 5],
        "goals": data[off + 6],
        "fee": struct.unpack_from("<i", data, off + 7)[0],
        "club_id": struct.unpack_from("<I", data, off + 11)[0],
        "league_id": struct.unpack_from("<I", data, off + 19)[0],
        "flag1": data[off + 27],
        "joined_day": data[off + 28],
        "flag2": data[off + 29],
        "date1": list(struct.unpack_from("<HH", data, off + 30)),
        "date2": list(struct.unpack_from("<HH", data, off + 34)),
        "date3_year": struct.unpack_from("<H", data, off + 38)[0],
        "next": struct.unpack_from("<I", data, off + 40)[0],
    }


def census(data: bytes, ranges: list[tuple[int, int]], row_to_pid: list[int],
           sample_limit: int = 3) -> dict[str, Any]:
    career_types: collections.Counter[int] = collections.Counter()
    terminal_types: collections.Counter[int] = collections.Counter()
    fee_by_type: dict[int, collections.Counter[int]] = collections.defaultdict(collections.Counter)
    apps_unknown: collections.Counter[int] = collections.Counter()
    goals_unknown: collections.Counter[int] = collections.Counter()
    rare_offsets: dict[int, list[tuple[int, int, int, int]]] = collections.defaultdict(list)
    total_career = 0
    total_terminal = 0
    bad_ranges = 0
    bad_links = 0

    for row_index, (start, end) in enumerate(ranges):
        if end < start or start % ROW or end % ROW or end + ROW > len(data):
            bad_ranges += 1
            continue
        off = start
        while off < end:
            record = _parse_row(data, off)
            kind = record["row_type"]
            career_types[kind] += 1
            total_career += 1
            fee_by_type[kind][record["fee"]] += 1
            apps_unknown[kind] += record["apps"] == 255
            goals_unknown[kind] += record["goals"] == 255
            if kind >= 3 and len(rare_offsets[kind]) < sample_limit:
                rare_offsets[kind].append((row_index, row_to_pid[row_index], off, start))
            if record["next"] != off + ROW:
                bad_links += 1
            off += ROW
        terminal = _parse_row(data, end)
        terminal_types[terminal["row_type"]] += 1
        total_terminal += 1
        if terminal["next"] != SENTINEL:
            bad_links += 1

    totals = career_types + terminal_types
    contexts: dict[str, list[dict[str, Any]]] = {}
    for kind, samples in sorted(rare_offsets.items()):
        entries = []
        for row_index, pid, off, start in samples:
            _, end = ranges[row_index]
            context_offsets = [p for p in (off - ROW, off, off + ROW)
                               if start <= p <= end]
            entries.append({
                "row_index": row_index,
                "history_id": pid,
                "career_row": _parse_row(data, off),
                "neighbor_context": [_parse_row(data, p) for p in context_offsets],
            })
        contexts[str(kind)] = entries

    rare = []
    for kind in sorted(k for k in totals if k >= 3):
        rare.append({
            "row_type": kind,
            "total_including_terminators": totals[kind],
            "career_rows": career_types[kind],
            "terminal_rows": terminal_types[kind],
            "unknown_apps_career_rows": apps_unknown[kind],
            "unknown_goals_career_rows": goals_unknown[kind],
            "fee_values_top": [[value, count] for value, count in fee_by_type[kind].most_common(8)],
            "samples": contexts.get(str(kind), []),
        })

    checks = {
        "all_ranges_valid": bad_ranges == 0,
        "all_row_links_valid": bad_links == 0,
        "career_plus_terminal_equals_ranges_and_physical_rows": (
            total_terminal == len(ranges)
            and total_career + total_terminal == len(data) // ROW
            and len(data) % ROW == 0
        ),
        "history_id_index_is_complete_ordinal_map": len(row_to_pid) == len(ranges)
        and all(pid != 0 for pid in row_to_pid),
    }
    return {
        "checks": checks,
        "passed": all(checks.values()),
        "decompressed_bytes": len(data),
        "row_stride": ROW,
        "persons_ranges": len(ranges),
        "career_rows": total_career,
        "terminal_rows": total_terminal,
        "physical_rows": len(data) // ROW,
        "row_type_totals_including_terminators": {str(k): totals[k] for k in sorted(totals)},
        "row_type_totals_career_only": {str(k): career_types[k] for k in sorted(career_types)},
        "terminator_type_totals": {str(k): terminal_types[k] for k in sorted(terminal_types)},
        "rare_types_ge_3": rare,
        "note": "Counts include per-person terminal rows to match HIST_DT.md/hist_dt_validation.json; sample records exclude terminals. history_id is the index key and is not joined to a personal name here.",
    }


def analyze(db_root: Path, version: str, sample_limit: int) -> dict[str, Any]:
    vdir = db_root / version / f"{version}_fm"
    dt, compressed = _decompress(vdir / "pl_hist_dt.dat", DT_HEADER)
    ranges, id_size = _load_ranges(vdir / "pl_hist_id.dat")
    index, index_size = _decompress(vdir / "pl_hist_index.dat", INDEX_HEADER)
    if len(index) < 4:
        raise ValueError("pl_hist_index payload shorter than count")
    count = struct.unpack_from("<I", index)[0]
    if len(index) != 4 + count * 8 or count != len(ranges):
        raise ValueError("pl_hist_index count/size does not align with pl_hist_id ranges")
    row_to_pid = [0] * count
    for pid, row in struct.iter_unpack("<II", index[4:]):
        if row >= count or row_to_pid[row] != 0:
            raise ValueError("pl_hist_index row ordinal is out of range or duplicated")
        row_to_pid[row] = pid
    if any(pid == 0 for pid in row_to_pid):
        raise ValueError("pl_hist_index does not cover every range ordinal")
    result = census(dt, ranges, row_to_pid, sample_limit)
    result.update({
        "generated_by": "scripts/b51_rare_hist.py",
        "version": version,
        "source_directory": str(vdir),
        "source_files": {
            "pl_hist_dt.dat": {"compressed_bytes": compressed, "decompressed_bytes": len(dt)},
            "pl_hist_id.dat": {"file_bytes": id_size, "range_count": len(ranges)},
            "pl_hist_index.dat": {"compressed_bytes": index_size, "decompressed_bytes": len(index), "count": count},
        },
        "evidence_levels": {
            "L1": "row-type census and block/link consistency against installed bytes",
            "L2": "no rare row_type semantics are independently named by this automated census",
            "L3": "not used by this script",
            "L4": "not attempted",
        },
    })
    return result


def selftest() -> dict[str, bool]:
    data = bytearray(2 * ROW)
    data[4] = 4
    data[ROW + 4] = 0
    struct.pack_into("<I", data, 40, ROW)
    struct.pack_into("<I", data, ROW + 40, SENTINEL)
    result = census(bytes(data), [(0, ROW)], [987], sample_limit=1)
    return {
        "range_and_chain_pass": result["passed"],
        "career_and_terminal_counts_separate": result["career_rows"] == 1 and result["terminal_rows"] == 1,
        "rare_career_row_sampled": result["rare_types_ge_3"][0]["samples"][0]["career_row"]["row_type"] == 4,
        "terminator_count_included_in_total": result["row_type_totals_including_terminators"] == {"0": 1, "4": 1},
    }


def _write_output(path: Path, obj: dict[str, Any]) -> None:
    dst = path.expanduser().resolve()
    if not dst.is_relative_to(ROOT.resolve()):
        raise ValueError(f"--output must remain inside the workspace: {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--selftest", action="store_true", help="run synthetic history-row tests")
    actions.add_argument("--census", action="store_true", help="scan all db-version player history rows (default)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument("--output", type=Path, help="write JSON inside this worktree")
    parser.add_argument("--db-root", type=Path, default=DEFAULT_DB_ROOT, help="installed db root")
    parser.add_argument("--version", default="2430", help="database version, e.g. 2430")
    parser.add_argument("--sample-limit", type=int, default=3, help="career-row samples per row_type")
    args = parser.parse_args()
    if args.sample_limit < 0:
        parser.error("--sample-limit must be nonnegative")
    try:
        if args.selftest:
            checks = selftest()
            obj = {"selftest": checks, "passed": all(checks.values())}
            print(json.dumps(obj, indent=1, ensure_ascii=False) if args.json else
                  "\n".join(f"{'PASS' if ok else 'FAIL'} {k}" for k, ok in checks.items()))
            return 0 if obj["passed"] else 1
        result = analyze(args.db_root, args.version, args.sample_limit)
        if args.output:
            _write_output(args.output, result)
        if args.json:
            print(json.dumps(result, indent=1, ensure_ascii=False))
        else:
            print(f"pl_hist {args.version}: {result['physical_rows']:,} physical rows; "
                  f"rare codes={len(result['rare_types_ge_3'])}; checks={'PASS' if result['passed'] else 'FAIL'}")
            for entry in result["rare_types_ge_3"]:
                print(f"type {entry['row_type']}: total={entry['total_including_terminators']}, "
                      f"career={entry['career_rows']}, terminal={entry['terminal_rows']}")
            for k, ok in result["checks"].items():
                print(f"{'PASS' if ok else 'FAIL'} {k}")
            if args.output:
                print(f"wrote {args.output}")
        return 0 if result["passed"] else 1
    except (OSError, ValueError, RuntimeError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
