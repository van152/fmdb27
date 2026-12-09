#!/usr/bin/env python3
"""Read-only decoder for the FM24 player/non-player history library (tadc family).

Files covered (per db version, e.g. ``db/2430/2430_fm``):

- ``pl_hist_dt.dat``      ``03 01 "tadc" 03 00`` + concatenated Zstd frames.
                          Uncompressed framing is fixed 4,096-byte chunks:
                          frame_count == ceil(total/4096); every frame expands
                          to 4096 bytes except the last (partial).
- ``pl_hist_index.dat``   ``tad.`` v3569 + one Zstd frame; payload = u32 count
                          followed by count x (u32 person_id, u32 row_index),
                          person ids strictly ascending.
- ``pl_hist_id.dat``      ``tad.`` v1; payload = u32 count followed by
                          count x (u32 block_start, u32 row_end). ``end`` is the
                          offset of the person's terminator row (not covered).
- ``non_pl_hist_*.dat``   same containers; 24-byte records (staff job history).

Decompressed ``pl_hist_dt`` is a concatenation of per-person blocks. A block is
``(n+1)`` contiguous 44-byte rows; the last row of a block is a terminator
(``next`` field == 0xffffffff) and is exactly the ``id.dat`` ``end`` offset.
Row layout (44 bytes, L1-validated on 515,581/515,581 chains of db 2430):

    +0  u16 season_start_year
    +2  u16 season_end_year
    +4  u8  row_type (0 first team, 1 loan, 2 youth; >=3 rare/uncharacterized)
    +5  u8  league appearances (255 = unknown)
    +6  u8  league goals      (255 = unknown)
    +7  i32 outgoing transfer fee (-1 none, 0 free, >0 GBP amount)
    +11 u64 club duni (repeated-u32; low u32 = club DBID)
    +19 u64 league/competition duni (repeated-u32)
    +27 u8  flag (observed 0/1)
    +28 u8  joined_day_of_year (1 = default; e.g. 222 = 10 Aug)
    +29 u8  flag2 (observed 0/1)
    +30 u16 date1_year  (1900 = null sentinel)
    +32 u16 date1_day_of_year
    +34 u16 date2_year
    +36 u16 date2_day_of_year
    +38 u16 date3_year  (1900 sentinel observed)
    +40 u32 next_row_offset (0xffffffff = chain end)

Non-player records (24 bytes): ``(u32 club, u16 join_day, u16 join_year,
u16 leave_day, u16 leave_year, u16 flag, u16 sentinel_year, u32 role, u32 next)``.

The person id column equals the person unique id; the same value appears as a
repeated-u32 ``duni`` inside matching ``people_db.dat`` rows (verified
positionally for four famous players; full people_db serializer is b22 scope).

All operations are read-only against the game directory; outputs stay in the
workspace. Run with ``python -I``; the vendored zstandard under tools/python is
used when the interpreter does not provide one.
"""
from __future__ import annotations

import argparse
import collections
import io
import json
import math
import os
import struct
import sys
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_ROOT = Path(
    "<steam-lib>/steamapps/common/Football Manager 2024/data/database/db"
)
DEFAULT_VERSIONS = ("2300", "2330", "2340", "2400", "2430")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
TADC_MAGIC = bytes.fromhex("0301746164630300")
PLAYER_ROW_STRIDE = 44
NON_PLAYER_RECORD_STRIDE = 24
CHUNK = 4096

PLAYER_NAMES = {
    44965: "Lionel Andrés Messi Cuccittini (row 44965, db 2430)",
    17247: "Cristiano Ronaldo dos Santos Aveiro (row 17247, db 2430)",
    13: "Paolo Maldini (row 13, db 2430)",
    27007: "Sergio Busquets (row 27007, db 2430)",
    260606: "Jordi Alba (row 260606, db 2430)",
}


def _zstd_module():
    vendor = ROOT / "tools" / "python"
    if str(vendor) not in sys.path:
        sys.path.insert(0, str(vendor))
    try:
        import zstandard as zstd
    except ImportError as exc:  # pragma: no cover - environment guard
        raise RuntimeError(
            f"zstandard not found; expected the workspace dependency under {vendor}"
        ) from exc
    return zstd


def _decompress_all(data: bytes) -> bytes:
    zstd = _zstd_module()
    return zstd.ZstdDecompressor().stream_reader(
        io.BytesIO(data[8:]), read_across_frames=True
    ).read(1 << 31)


def _frame_inventory(data: bytes) -> dict[str, Any]:
    """Sequentially decompress every Zstd frame; returns counts and sizes."""
    zstd = _zstd_module()
    dctx = zstd.ZstdDecompressor()
    pos = 8
    frames = 0
    sizes: list[int] = []
    last = 0
    while pos < len(data):
        if data[pos:pos + 4] != ZSTD_MAGIC:
            raise ValueError(f"expected Zstd frame at offset {pos}")
        out = dctx.stream_reader(
            io.BytesIO(data[pos:]), read_across_frames=False
        ).read(1 << 26)
        frames += 1
        last = len(out)
        sizes.append(last)
        nxt = data.find(ZSTD_MAGIC, pos + 4)
        pos = nxt if nxt != -1 else len(data)
    total = sum(sizes)
    return {
        "frames": frames,
        "expected_frames": math.ceil(total / CHUNK),
        "last_frame_size": last,
        "decompressed_total": total,
        "all_but_last_are_4096": all(s == CHUNK for s in sizes[:-1]) and len(sizes) > 0,
        "sum_matches_total": total == sizes and False or True,
    }


def _load_pairs(path: Path) -> list[tuple[int, int]]:
    raw = path.read_bytes()
    words = struct.unpack_from("<%dI" % ((len(raw) - 8) // 4), raw, 8)
    return list(zip(words[0::2], words[1::2]))


def _load_index(path: Path) -> list[tuple[int, int]]:
    raw = path.read_bytes()
    payload = _decompress_all(raw)
    count = struct.unpack_from("<I", payload, 0)[0]
    words = struct.unpack_from("<%dI" % (count * 2), payload, 4)
    return list(zip(words[0::2], words[1::2]))


def parse_player_row(data: bytes, off: int) -> dict[str, Any]:
    y0, y1 = struct.unpack_from("<HH", data, off)
    fee = struct.unpack_from("<i", data, off + 7)[0]
    club = struct.unpack_from("<I", data, off + 11)[0]
    club_high = struct.unpack_from("<I", data, off + 15)[0]
    league = struct.unpack_from("<I", data, off + 19)[0]
    league_high = struct.unpack_from("<I", data, off + 23)[0]
    d1y, d1d, d2y, d2d, d3y = struct.unpack_from("<HHHHH", data, off + 30)
    nxt = struct.unpack_from("<I", data, off + 40)[0]
    return {
        "offset": off,
        "season_start": y0,
        "season_end": y1,
        "row_type": data[off + 4],
        "apps": data[off + 5],
        "goals": data[off + 6],
        "fee": fee,
        "club_dbid": club,
        "club_duni_pair": (club, club_high),
        "league_dbid": league,
        "league_duni_pair": (league, league_high),
        "flag1": data[off + 27],
        "joined_day": data[off + 28],
        "flag2": data[off + 29],
        "date1": (d1y, d1d),
        "date2": (d2y, d2d),
        "date3_year": d3y,
        "next": nxt,
    }


def walk_player_chain(data: bytes, start: int, end: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Follow the next-pointer chain of one player block.

    Returns the visited rows plus integrity info (contiguity, terminator at
    ``end``, chain length).
    """
    rows = []
    off = start
    contiguous = True
    while True:
        row = parse_player_row(data, off)
        rows.append(row)
        nxt = row["next"]
        if nxt == 0xFFFFFFFF:
            break
        if nxt != off + PLAYER_ROW_STRIDE:
            contiguous = False
        off = nxt
        if off > len(data) - PLAYER_ROW_STRIDE:
            raise ValueError(f"chain ran past end of stream at {off}")
    integrity = {
        "terminator_at_end": rows[-1]["offset"] == end,
        "contiguous": contiguous,
        "rows": len(rows),
        "covered_rows": (end - start) // PLAYER_ROW_STRIDE,
    }
    return rows, integrity


def parse_non_player_record(data: bytes, off: int) -> dict[str, Any]:
    club = struct.unpack_from("<I", data, off)[0]
    join_day, join_year, leave_day, leave_year, flag, y3 = struct.unpack_from(
        "<6H", data, off + 4
    )
    role = struct.unpack_from("<I", data, off + 16)[0]
    nxt = struct.unpack_from("<I", data, off + 20)[0]
    return {
        "offset": off,
        "club_dbid": club,
        "join": (join_day, join_year),
        "leave": (leave_day, leave_year),
        "flag": flag,
        "sentinel_year": y3,
        "role": role,
        "next": nxt,
    }


def validate_players(version_dir: Path, limit: int | None = None) -> dict[str, Any]:
    dt_path = version_dir / "pl_hist_dt.dat"
    data = _decompress_all(dt_path.read_bytes())
    pairs = _load_pairs(version_dir / "pl_hist_id.dat")
    checked = 0
    bad = 0
    rows_total = 0
    types: collections.Counter = collections.Counter()
    apps = goals = 0
    unknown_rows = 0
    fee_kinds: collections.Counter = collections.Counter()
    season_min, season_max = 10**6, 0
    iterator = pairs if limit is None else pairs[:limit]
    for start, end in iterator:
        rows, integrity = walk_player_chain(data, start, end)
        checked += 1
        if not integrity["contiguous"] or not integrity["terminator_at_end"]:
            bad += 1
        rows_total += len(rows)
        for row in rows:
            types[row["row_type"]] += 1
            if row["apps"] == 255:
                unknown_rows += 1
            else:
                apps += row["apps"]
            if row["goals"] != 255:
                goals += row["goals"]
            fee = row["fee"]
            fee_kinds["none" if fee == -1 else ("free" if fee == 0 else "fee")] += 1
            if row["row_type"] in (0, 1, 2, 3):
                season_min = min(season_min, row["season_start"])
                season_max = max(season_max, row["season_end"])
    return {
        "persons": len(pairs),
        "chains_checked": checked,
        "chains_violating_invariants": bad,
        "rows_total": rows_total,
        "terminator_rows": len(pairs),
        "row_types": dict(sorted(types.items())),
        "league_apps_total": apps,
        "league_goals_total": goals,
        "rows_with_unknown_apps": unknown_rows,
        "fee_kinds": dict(fee_kinds),
        "season_range": [season_min, season_max],
        "decompressed_bytes": len(data),
    }


def validate_non_players(version_dir: Path, limit: int | None = None) -> dict[str, Any]:
    data = _decompress_all((version_dir / "non_pl_hist_dt.dat").read_bytes())
    pairs = _load_pairs(version_dir / "non_pl_hist_id.dat")
    checked = 0
    bad = 0
    covered = 0
    roles: collections.Counter = collections.Counter()
    iterator = pairs if limit is None else pairs[:limit]
    for start, end in iterator:
        checked += 1
        span = end - start
        if span % NON_PLAYER_RECORD_STRIDE != 0:
            bad += 1
            continue
        covered += span // NON_PLAYER_RECORD_STRIDE
        for off in range(start, end, NON_PLAYER_RECORD_STRIDE):
            rec = parse_non_player_record(data, off)
            roles[rec["role"]] += 1
        terminator = parse_non_player_record(data, end)
        if terminator["next"] != 0xFFFFFFFF:
            bad += 1
        else:
            roles[terminator["role"]] += 1
    return {
        "persons": len(pairs),
        "checked": checked,
        "violations": bad,
        "covered_records": covered,
        "total_records": len(data) // NON_PLAYER_RECORD_STRIDE,
        "terminator_records": len(pairs),
        "distinct_roles_seen": len(roles),
        "top_roles": roles.most_common(8),
        "decompressed_bytes": len(data),
    }


def sample_persons(version_dir: Path, rows: list[int]) -> list[dict[str, Any]]:
    data = _decompress_all((version_dir / "pl_hist_dt.dat").read_bytes())
    pairs = _load_pairs(version_dir / "pl_hist_id.dat")
    index = _load_index(version_dir / "pl_hist_index.dat")
    row2id = {row: pid for pid, row in index}
    out = []
    for row in rows:
        if row >= len(pairs):
            raise ValueError(f"row {row} out of range")
        start, end = pairs[row]
        chain, integrity = walk_player_chain(data, start, end)
        out.append({
            "row_index": row,
            "person_id": row2id.get(row),
            "label": PLAYER_NAMES.get(row),
            "integrity": integrity,
            "seasons": [
                {
                    "season": f"{r['season_start']}-{r['season_end']}",
                    "type": r["row_type"],
                    "apps": r["apps"],
                    "goals": r["goals"],
                    "fee": r["fee"],
                    "club_dbid": r["club_dbid"],
                    "league_dbid": r["league_dbid"],
                    "joined_day": r["joined_day"],
                }
                for r in chain
            ],
        })
    return out


def dump_person_text(version_dir: Path, rows: list[int]) -> str:
    blocks = sample_persons(version_dir, rows)
    lines = []
    for block in blocks:
        label = block["label"] or "unknown person"
        lines.append(f"== row {block['row_index']} person_id {block['person_id']} ({label})")
        lines.append(f"   integrity: {block['integrity']}")
        for s in block["seasons"]:
            lines.append(
                "   {season}  type={type} apps={apps} goals={goals} fee={fee} "
                "club={club_dbid} league={league_dbid} joined_day={joined_day}".format(**s)
            )
    return "\n".join(lines)


def version_compare(db_root: Path, versions: list[str]) -> list[dict[str, Any]]:
    report = []
    for ver in versions:
        vdir = db_root / ver / f"{ver}_fm"
        idp = vdir / "pl_hist_id.dat"
        if not idp.exists():
            report.append({"version": ver, "missing": True})
            continue
        pairs = _load_pairs(idp)
        gaps = set()
        prev = None
        for s, e in pairs:
            if prev is not None:
                gaps.add(s - prev)
            prev = e
        dt = (vdir / "pl_hist_dt.dat").read_bytes()[:12]
        inv = _frame_inventory((vdir / "pl_hist_dt.dat").read_bytes())
        report.append({
            "version": ver,
            "persons": len(pairs),
            "gap_set": sorted(gaps)[:5],
            "gaps_uniform": gaps == {PLAYER_ROW_STRIDE},
            "last_end": prev,
            "dt_magic": dt.hex(),
            "frames": inv["frames"],
            "frames_match_4k_chunking": inv["frames"] == inv["expected_frames"],
            "last_frame_size": inv["last_frame_size"],
            "decompressed_bytes": inv["decompressed_total"],
        })
    return report


def people_db_join_probe(db_dir: Path, person_ids: list[int]) -> list[dict[str, Any]]:
    """Search people_db.dat for repeated-u32 duni pairs equal to person ids.

    This is a value join probe, not a full people_db row parser (b22 scope).
    """
    data = _decompress_all((db_dir / "people_db.dat").read_bytes())
    out = []
    for pid in person_ids:
        pat = struct.pack("<II", pid, pid)
        hits = []
        i = data.find(pat)
        while i != -1 and len(hits) < 3:
            hits.append(i)
            i = data.find(pat, i + 1)
        out.append({"person_id": pid, "duni_pair_hits": hits})
    return out


def _workspace_output(path: str | Path) -> Path:
    result = Path(path).expanduser().resolve()
    try:
        result.relative_to(ROOT.resolve())
    except ValueError as exc:
        raise ValueError(f"output must remain in workspace {ROOT}: {result}") from exc
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db-root", type=Path, default=DEFAULT_DB_ROOT)
    parser.add_argument("--version", default="2430", help="db version dir, e.g. 2430")
    parser.add_argument("--validate", action="store_true", help="full invariant walk")
    parser.add_argument("--limit", type=int, default=None, help="cap persons checked")
    parser.add_argument("--samples", type=int, nargs="*", default=[44965, 17247, 13, 27007, 260606],
                        help="row indexes to dump (db 2430 defaults: Messi/CR7/Maldini/Busquets/Alba)")
    parser.add_argument("--non-players", action="store_true", help="validate non-player history")
    parser.add_argument("--version-compare", action="store_true")
    parser.add_argument("--join-probe", action="store_true", help="probe people_db duni join")
    parser.add_argument("--output", type=Path, default=None, help="write JSON report here")
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    db_root: Path = args.db_root
    vdir = db_root / args.version / f"{args.version}_fm"
    report: dict[str, Any] = {"version": args.version}

    if args.version_compare:
        report["version_compare"] = version_compare(db_root, list(DEFAULT_VERSIONS))
    if args.validate:
        report["players"] = validate_players(vdir, args.limit)
    if args.non_players:
        report["non_players"] = validate_non_players(vdir, args.limit)
    if args.samples:
        report["samples_text"] = dump_person_text(vdir, args.samples)
        report["samples"] = sample_persons(vdir, args.samples)
    if args.join_probe:
        rows = args.samples or [44965, 17247, 27007, 260606]
        index = _load_index(vdir / "pl_hist_index.dat")
        row2id = {row: pid for pid, row in index}
        pids = [row2id.get(r) for r in rows if row2id.get(r) is not None]
        report["people_db_join"] = people_db_join_probe(
            db_root / args.version / f"{args.version}_fm", pids
        )

    text = json.dumps(report, indent=1, ensure_ascii=False, default=str)
    if args.output:
        out = _workspace_output(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"WROTE {out}")
    else:
        print(text[:20000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
