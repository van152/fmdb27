#!/usr/bin/env python3
"""Contract-term probe (read-only).

Goal: recompute the Pcex (contract expiry) population from people_db.dat and
test the hypothesis that contract expiry dates are aligned to a fixed
month/day boundary (which would explain why the game's contract-length
picker only ever offers terms ending in the same month).

Method: the repo already established (evidence/fm24/reports/dbdat_decode/
PEOPLE_FIELDS.md, b36/b41) the in-row signature

    ff ff ff ff ff ff ff | u32 packed_date | 01 00 6c 07 | u16 Pces

where packed_date = (year << 16) | 1-based day_of_year and 0x076c0001 is the
1900-01-01 null sentinel. This probe scans for that exact signature and
recomputes the population, then reports the day-of-year histogram.

Validation: the script asserts it reproduces the three population figures
already recorded in the evidence report (448,255 signature hits / 249,701
real dates / 198,554 nulls out of 658,011 rows). Reproducing them is the
self-check that the scan is the same population, not a lookalike.

Read-only: decompresses scratch/data/people_db.dat into memory, writes only
its own JSON report next to this file.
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

import zstandard  # noqa: E402  (vendored)

PEOPLE = ROOT / "scratch/data/people_db.dat"
OUT = Path(__file__).resolve().parent / "pcex_distribution.json"

# The real date is a variable u32 packed value, so it cannot be part of a
# fixed byte signature. The searchable part is the 7-byte 0xff run; the four
# bytes at +11 are the constant 0x076c0001 sentinel and are used to reject
# stray 0xff runs.
PREFIX = b"\xff" * 7
SUFFIX = b"\x01\x00\x6c\x07"
NULL_PACKED = 0x076C0001


def decompress(path: Path) -> bytes:
    raw = path.read_bytes()
    magic = b"\x28\xb5\x2f\xfd"
    off = raw.find(magic)
    if off >= 0:
        dctx = zstandard.ZstdDecompressor()
        return dctx.decompress(raw[off:], max_output_size=900_000_000)
    return raw


def main() -> int:
    if not PEOPLE.exists():
        print(f"missing input: {PEOPLE}", file=sys.stderr)
        return 2
    data = decompress(PEOPLE)
    print(f"decompressed people_db.dat: {len(data):,} bytes")

    hits = 0
    real = 0
    nulls = 0
    year_hist: collections.Counter[int] = collections.Counter()
    monthday_hist: collections.Counter[str] = collections.Counter()
    dayofyear_hist: collections.Counter[int] = collections.Counter()
    pes_hist: collections.Counter[int] = collections.Counter()
    bad = 0

    start = 0
    while True:
        i = data.find(PREFIX, start)
        if i < 0:
            break
        start = i + 1
        if i + 17 > len(data):
            break
        if data[i + 11:i + 15] != SUFFIX:
            continue
        packed = struct.unpack_from("<I", data, i + 7)[0]
        pes = struct.unpack_from("<H", data, i + 15)[0]
        hits += 1
        if packed == NULL_PACKED:
            nulls += 1
            continue
        year = packed >> 16
        doy = packed & 0xFFFF
        if year < 1900 or year > 2100 or doy < 1 or doy > 366:
            bad += 1
            continue
        try:
            d = datetime.date(year, 1, 1) + datetime.timedelta(days=doy - 1)
        except ValueError:
            bad += 1
            continue
        real += 1
        year_hist[year] += 1
        monthday_hist[f"{d.month:02d}-{d.day:02d}"] += 1
        dayofyear_hist[doy] += 1
        pes_hist[pes] += 1

    total_rows = struct.unpack_from("<I", data, 2)[0] if len(data) > 6 else 0

    # --- self-check against the recorded evidence population ---------------
    expected = {"hits": 448255, "real": 249701, "nulls": 198554, "rows": 658011}
    checks = {
        "rows": {"expected": expected["rows"], "got": total_rows,
                 "ok": total_rows == expected["rows"]},
        "hits": {"expected": expected["hits"], "got": hits,
                 "ok": hits == expected["hits"]},
        "real_dates": {"expected": expected["real"], "got": real,
                       "ok": real == expected["real"]},
        "nulls": {"expected": expected["nulls"], "got": nulls,
                  "ok": nulls == expected["nulls"]},
    }

    top_md = monthday_hist.most_common(25)
    top_doy = dayofyear_hist.most_common(15)
    jan_share = sum(c for md, c in monthday_hist.items() if md.startswith("01-"))
    jun_share = sum(c for md, c in monthday_hist.items() if md.startswith("06-"))

    report = {
        "input": str(PEOPLE),
        "decompressed_bytes": len(data),
        "person_rows_header": total_rows,
        "signature_hits": hits,
        "real_dates": real,
        "null_sentinel": nulls,
        "out_of_range": bad,
        "self_check": checks,
        "all_checks_ok": all(c["ok"] for c in checks.values()),
        "year_histogram": dict(sorted(year_hist.items())),
        "month_day_top25": [{"md": k, "n": v} for k, v in top_md],
        "day_of_year_top15": [{"doy": k, "n": v} for k, v in top_doy],
        "distinct_month_days": len(monthday_hist),
        "january_share_of_real_dates": jan_share,
        "january_share_pct": round(100 * jan_share / real, 3) if real else None,
        "june_share_of_real_dates": jun_share,
        "june_share_pct": round(100 * jun_share / real, 3) if real else None,
        "Pces_histogram_top10": [{"value": k, "n": v} for k, v in pes_hist.most_common(10)],
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps({k: report[k] for k in (
        "person_rows_header", "signature_hits", "real_dates", "null_sentinel",
        "all_checks_ok", "distinct_month_days", "january_share_pct",
        "june_share_pct")}, indent=2))
    print("month_day_top25:", json.dumps(report["month_day_top25"][:15]))
    print("day_of_year_top15:", json.dumps(report["day_of_year_top15"]))
    print(f"report -> {OUT}")
    return 0 if report["all_checks_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
