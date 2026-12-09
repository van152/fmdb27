#!/usr/bin/env python3
"""Contract length vs age — decisive cross-tab (read-only), via t138 walk().

Reuses the repo's verified pure-Python row walker
(scripts/t138_people_pure_py.py :: walk) to get every person row with its
ordinal, and joins each row's Pcex (contract expiry) against the same
person's birth year / age from basic_people_db.dat.

What it measures
----------------
* the distribution of remaining contract length (years from the 2023 season
  start to Pcex) overall, and
* the same distribution split by the player's age at the database freeze.

That split is the observable footprint of the editor schema's
"Max Years For Playing Contract At Club" (person.xml MYpc, comment:
"get max years for player contract test") and of the age-scoped contract
rules (contract rules.xml: max/min years for playing contract, applied to
players_under_specified_age / youth / non_eec / foreign).

Read-only: writes only its own JSON report beside this file.
"""
from __future__ import annotations

import collections
import datetime
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(r"<work-root>/fm24/tools/python")))

import fm24_config as _cfg  # noqa: E402

import t138_people_pure_py as t138  # noqa: E402

BASIC = ROOT / "scratch/data/basic_people_db.dat"
OUT = Path(__file__).resolve().parent / "contract_length_by_age.json"

PREFIX = b"\xff" * 7
SUFFIX = b"\x01\x00\x6c\x07"
NULL_PACKED = 0x076C0001

SEASON_START = datetime.date(2023, 7, 1)


def parse_basic(raw: bytes) -> list[tuple[int, int]]:
    """Return [(birth_year, age_at_freeze)] indexed by record ordinal."""
    count = struct.unpack_from("<I", raw, 0)[0]
    size = len(raw)
    out: list[tuple[int, int]] = []
    pos = 5
    for ordinal in range(count):
        if pos + 63 > size:
            break
        found = None
        for cand in range(pos + 8, min(pos + 260, size - 16)):
            if cand + 12 > size:
                break
            if struct.unpack_from("<I", raw, cand)[0] != ordinal:
                continue
            if struct.unpack_from("<I", raw, cand + 4)[0] != struct.unpack_from("<I", raw, cand + 8)[0]:
                continue
            nxt = cand + 12
            if nxt > size - 16 or (raw[nxt] == 0x11 and 1 <= raw[nxt + 1] <= 5):
                found = cand
                break
        if found is None:
            break
        birth_year = struct.unpack_from("<H", raw, pos + 52)[0]
        age_freeze = raw[pos + 62]
        out.append((birth_year, age_freeze))
        pos = found + 12
    return out


def main() -> int:
    basic_raw = t138_zstd(BASIC)
    people_raw = t138.decompress_people_db()
    print(f"basic={len(basic_raw):,}B  people={len(people_raw):,}B")

    basic = parse_basic(basic_raw)
    print(f"basic records: {len(basic):,}")

    stats = t138.WalkStats()
    decoded, end_pos, count, row_end, footer = t138.walk(people_raw, None, stats)
    print(f"walk: decoded={decoded:,} count={count:,} row_end={row_end:,} end={end_pos:,}")

    # stats.body_off[i] / stats.ptype_of[i] give each row's body start;
    # the body length is not stored, so re-walk to capture (start, end).
    bodies: list[tuple[int, int, int]] = []  # (ordinal, start, end)
    p = 6
    for i in range(decoded):
        ordinal = struct.unpack_from("<I", people_raw, p)[0]
        pt = people_raw[p + 4]
        body_start = p + 5
        r = t138.Wire(people_raw, body_start)
        t138.decode_row(r, pt)
        bodies.append((ordinal, body_start, r.p))
        p = r.p
    print(f"bodies captured: {len(bodies):,}")

    overall: collections.Counter = collections.Counter()
    by_age: dict[int, collections.Counter] = collections.defaultdict(collections.Counter)
    expiry_year_by_age: dict[int, collections.Counter] = collections.defaultdict(collections.Counter)
    pes_by_age: dict[int, collections.Counter] = collections.defaultdict(collections.Counter)
    matched = 0
    no_contract = 0

    for ordinal, start, end in bodies:
        if ordinal >= len(basic):
            continue
        birth_year, age_freeze = basic[ordinal]
        body = people_raw[start:end]
        j = body.find(PREFIX)
        packed = None
        pes = None
        while j >= 0:
            if j + 17 <= len(body) and body[j + 11:j + 15] == SUFFIX:
                packed = struct.unpack_from("<I", body, j + 7)[0]
                pes = struct.unpack_from("<H", body, j + 15)[0]
                break
            j = body.find(PREFIX, j + 1)
        if packed is None or packed == NULL_PACKED:
            no_contract += 1
            continue
        year = packed >> 16
        doy = packed & 0xFFFF
        if not (1900 <= year <= 2060 and 1 <= doy <= 366):
            continue
        try:
            d = datetime.date(year, 1, 1) + datetime.timedelta(days=doy - 1)
        except ValueError:
            continue
        matched += 1
        years_left = int(round((d - SEASON_START).days / 365.25))
        age = min(age_freeze, 45)
        overall[years_left] += 1
        by_age[age][years_left] += 1
        expiry_year_by_age[age][year] += 1
        pes_by_age[age][pes] += 1

    def dist(counter: collections.Counter) -> dict:
        total = sum(counter.values())
        return {str(k): {"n": v, "pct": round(100 * v / total, 1) if total else 0}
                for k, v in sorted(counter.items())}

    report = {
        "people_rows_decoded": decoded,
        "basic_records": len(basic),
        "rows_with_real_contract_expiry": matched,
        "rows_without_contract_or_null": no_contract,
        "remaining_years_histogram": dist(overall),
        "by_age_at_db_freeze": {
            str(age): dist(c) for age, c in sorted(by_age.items()) if sum(c.values()) >= 100
        },
        "expiry_year_by_age": {
            str(age): dist(c) for age, c in sorted(expiry_year_by_age.items()) if sum(c.values()) >= 100
        },
        "contract_type_Pces_by_age": {
            str(age): dist(c) for age, c in sorted(pes_by_age.items()) if sum(c.values()) >= 100
        },
        "note": ("remaining_years = integer years from 2023-07-01 (DB season start) to Pcex; "
                 "Pces: 0=PartTime 1=FullTime 2=Amateur 3=Youth 4=NonContract"),
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in (
        "people_rows_decoded", "basic_records",
        "rows_with_real_contract_expiry", "rows_without_contract_or_null")}, indent=2))
    print("remaining_years_histogram:", json.dumps(report["remaining_years_histogram"]))
    for age in ("16", "18", "20", "22", "24", "26", "28", "30", "32", "34"):
        if age in report["by_age_at_db_freeze"]:
            print(f"age {age}:", json.dumps(report["by_age_at_db_freeze"][age]))
    print(f"report -> {OUT}")
    return 0


def t138_zstd(path: Path) -> bytes:
    import zstandard
    raw = path.read_bytes()
    magic = b"\x28\xb5\x2f\xfd"
    off = raw.find(magic)
    if off >= 0:
        return zstandard.ZstdDecompressor().decompress(raw[off:], max_output_size=900_000_000)
    return raw


if __name__ == "__main__":
    raise SystemExit(main())
