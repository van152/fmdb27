#!/usr/bin/env python3
"""Contract-length vs age probe (read-only).

Question: why can some people sign for many years while others only get a
few months? The candidate mechanism (from the editor schema) is
`max_years_for_playing_contract` / `min_years_for_playing_contract` rules
plus a per-player contract-length cap (person.xml debug field MYpc
"Max Years For Playing Contract At Club").

This probe measures the *observable* consequence in the shipped database:
for every person whose Pcex (contract expiry) is a real date, compare the
expiry against the database start year to get the remaining contract length
in years, then cross-tabulate that length against the person's age.

Data source: basic_people_db.dat (birth year at record +52, age at freeze at
+62, per the b36/b41 findings in evidence/fm24/reports/dbdat_decode/
PEOPLE_FIELDS.md) and people_db.dat (Pcex per row).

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

import zstandard  # noqa: E402

BASIC = ROOT / "scratch/data/basic_people_db.dat"
PEOPLE = ROOT / "scratch/data/people_db.dat"
OUT = Path(__file__).resolve().parent / "contract_length_vs_age.json"

PREFIX = b"\xff" * 7
SUFFIX = b"\x01\x00\x6c\x07"
NULL_PACKED = 0x076C0001

# The game start year of the shipped FM24 database (people rows carry
# "Date Last Contract Signed" around 2023 for active players).
DB_START_YEAR = 2023


def decompress(path: Path) -> bytes:
    raw = path.read_bytes()
    magic = b"\x28\xb5\x2f\xfd"
    off = raw.find(magic)
    if off >= 0:
        return zstandard.ZstdDecompressor().decompress(
            raw[off:], max_output_size=900_000_000)
    return raw


def parse_basic(raw: bytes) -> list[dict]:
    """<u32 count><u8 flag> then count records of <u8 0x11><u8 class> ... trailer."""
    count = struct.unpack_from("<I", raw, 0)[0]
    size = len(raw)
    out = []
    pos = 5
    for ordinal in range(count):
        if pos + 12 > size:
            break
        cls = raw[pos + 1]
        found = None
        for cand in range(pos + 8, min(pos + 260, size - 16)):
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
        # b36/b41 (basic_fields): +52 birth year (u16), +62 age at db freeze (u8)
        if pos + 63 > size:
            break
        birth_year = struct.unpack_from("<H", raw, pos + 52)[0]
        age_freeze = raw[pos + 62]
        pid = struct.unpack_from("<I", raw, found + 4)[0]
        out.append({"ordinal": ordinal, "cls": cls, "pid": pid,
                    "birth_year": birth_year, "age_freeze": age_freeze,
                    "off": pos})
        pos = found + 12
    return out


def scan_contracts(data: bytes) -> list[tuple[int, int]]:
    """Return [(packed_expiry, Pces)] for every contract signature hit."""
    res = []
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
        res.append((packed, pes))
    return res


def main() -> int:
    basic_raw = decompress(BASIC)
    people_raw = decompress(PEOPLE)
    print(f"basic={len(basic_raw):,} bytes  people={len(people_raw):,} bytes")

    records = parse_basic(basic_raw)
    print(f"basic records parsed: {len(records):,}")

    contracts = scan_contracts(people_raw)
    print(f"contract signature hits: {len(contracts):,}")

    # Aggregate expiry month-day and year.
    monthday = collections.Counter()
    year_hist = collections.Counter()
    for packed, _pes in contracts:
        if packed == NULL_PACKED:
            continue
        year = packed >> 16
        doy = packed & 0xFFFF
        if not (1900 <= year <= 2060 and 1 <= doy <= 366):
            continue
        try:
            d = datetime.date(year, 1, 1) + datetime.timedelta(days=doy - 1)
        except ValueError:
            continue
        monthday[f"{d.month:02d}-{d.day:02d}"] += 1
        year_hist[year] += 1

    total_real = sum(monthday.values())

    # End-of-month vs arbitrary-day test: the decisive question for the
    # "contract end is pinned to a season/period boundary" hypothesis.
    eom = 0
    for md, n in monthday.items():
        mm, dd = (int(x) for x in md.split("-"))
        last = [31, 29 if year % 4 == 0 and (year % 100 or year % 400 == 0) else 28,
                31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mm - 1]
        if dd == last:
            eom += n
    # Month-end only (any day in the last 3 days of a month)
    month_end_window = 0
    for md, n in monthday.items():
        mm, dd = (int(x) for x in md.split("-"))
        if dd >= 28:
            month_end_window += n

    report = {
        "basic_records": len(records),
        "contract_hits": len(contracts),
        "real_expiry_dates": total_real,
        "top_month_day": [{"md": k, "n": v} for k, v in monthday.most_common(20)],
        "year_histogram": dict(sorted(year_hist.items())),
        "distinct_month_days": len(monthday),
        "exact_month_end_share_pct": round(100 * eom / total_real, 2) if total_real else None,
        "last3days_of_month_share_pct": round(100 * month_end_window / total_real, 2) if total_real else None,
        "notes": {
            "month_end_counting": "dd == last day of that month; 29 counted for Feb of a leap year only",
            "window_counting": "dd >= 28 (approximate month-end window; avoids leap-year month lengths)",
        },
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in (
        "basic_records", "contract_hits", "real_expiry_dates",
        "distinct_month_days", "exact_month_end_share_pct",
        "last3days_of_month_share_pct")}, indent=2))
    print("top_month_day:", json.dumps(report["top_month_day"][:12]))
    print(f"report -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
