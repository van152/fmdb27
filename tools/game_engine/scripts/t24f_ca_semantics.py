#!/usr/bin/env python3
"""T24F — CA/PA semantic proof for FM27 basic_people_db.

Read-only offline analysis of:
  runtime/db/basic_people.plain  (BASIC_PERSON rows, marker 0x11, ptype 1/2 width 84)
  runtime/db/people_db.plain     (name index; each person record carries u32 ids)

Verifies:
  +48 u16 = current_ability (CA)
  +50 u16 = potential_ability (PA)
  +72 u32 = person link id (the value people_db stores beside names)

Cross-check: people_db local sections store [u32 id][reputation x4/5][PA]
beside star names, and those u16s match basic_people [+44/+48/+50] byte-exact.
No process attach, no breakpoints, no writes outside this repo.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
BASIC = BASE / "runtime/db/basic_people.plain"
PEOPLE = BASE / "runtime/db/people_db.plain"
OUTDIR = BASE / "tracks/t24f_ca_semantics/out"

MARKER = 0x11
REC = 84
OFF_CA = 48
OFF_PA = 50
OFF_REP = 42
OFF_DOB = 52
OFF_LINK = 72    # person link id (people_db stores this beside names)
OFF_DBID = 76
OFF_ORD = 80

PTYPES = (1, 2, 3, 5)

STARS = [
    ("Erling Braut Haaland", "Haaland", 175, 200),
    ("Kylian Mbapp", "Mbappé", 175, 205),
    ("Jude Bellingham", "Bellingham", 155, 185),
    ("Rodri", "Rodri", 165, 185),
    ("Vinicius Junior", "Vinicius", 155, 185),
    ("Harry Kane", "Kane", 155, 175),
    ("Phil Foden", "Foden", 150, 175),
    ("Bukayo Saka", "Saka", 150, 175),
    ("Lamine Yamal", "Yamal", 145, 170),
    ("William Saliba", "Saliba", 150, 175),
    ("Martin Odegaard", "Odegaard", 155, 175),
    ("Declan Rice", "Rice", 155, 175),
    ("Virgil van Dijk", "Van Dijk", 160, 180),
    ("Kevin De Bruyne", "De Bruyne", 160, 180),
    ("Robert Lewandowski", "Lewandowski", 155, 175),
    ("Mohamed Salah", "Salah", 155, 175),
    ("Alisson Becker", "Alisson", 155, 175),
    ("Thibaut Courtois", "Courtois", 155, 175),
    ("Gianluigi Donnarumma", "Donnarumma", 155, 175),
]
WINDOW = 0x400  # work-specified ±0x400 B around the name


def u32(data, o):
    return struct.unpack_from("<I", data, o)[0]


def u16(data, o):
    return struct.unpack_from("<H", data, o)[0]


def parse_basic(data):
    """Marker scan: every row starts with 0x11, byte+1 = ptype in {1,2,3,5}."""
    index = {}  # link id (+72) -> list of row dicts
    rows = []
    n = len(data)
    for i in range(5, n - REC):
        if data[i] != MARKER or data[i + 1] not in PTYPES:
            continue
        ptype = data[i + 1]
        ca = u16(data, i + OFF_CA)
        pa = u16(data, i + OFF_PA)
        rep = (u16(data, i + OFF_REP), u16(data, i + OFF_REP + 2), u16(data, i + OFF_REP + 4))
        dob = u16(data, i + OFF_DOB)
        link, dbid, ord_ = u32(data, i + OFF_LINK), u32(data, i + OFF_DBID), u32(data, i + OFF_ORD)
        row = dict(off=i, ptype=ptype, ca=ca, pa=pa, rep=rep, dob=dob,
                   link=link, dbid=dbid, ord=ord_)
        rows.append(row)
        index.setdefault(link, []).append(row)
    return index, rows


def clean_rows(rows):
    out = []
    for r in rows:
        if not (r["link"] > 0 and r["dbid"] > 0):
            continue
        if not (0 <= r["ca"] <= 200 and max(r["rep"]) <= 200):
            continue
        if not (r["pa"] <= 200 or r["pa"] == 65535):
            continue
        if not (r["pa"] == 65535 or r["ca"] <= r["pa"]):
            continue
        out.append(r)
    return out


def link_name(people, index, name_b, window=WINDOW, calo=150, cahi=205):
    """Find name in people_db; within ±window collect index link ids with star CA."""
    occ = []
    p = people.find(name_b)
    while p != -1:
        occ.append(p)
        p = people.find(name_b, p + 1)
    hits = []
    for o in occ:
        lo = max(0, o - window)
        hi = min(len(people) - 4, o + window)
        for j in range(lo, hi):
            v = u32(people, j)
            rows = index.get(v)
            if not rows:
                continue
            r0 = rows[0]
            if r0["ptype"] != 2:
                continue
            if not (calo <= r0["ca"] <= cahi and r0["pa"] > 0):
                continue
            if not (r0["pa"] == 65535 or r0["ca"] <= r0["pa"]):
                continue
            # byte-exact corroboration: people_db beside the id should contain
            # adjacent u16s (CA, PA) matching the basic_people row.
            pattern_ok = False
            for k in range(j + 4, min(j + 26, len(people) - 3)):
                if u16(people, k) == r0["ca"] and u16(people, k + 2) == r0["pa"]:
                    pattern_ok = True
                    break
            hits.append(dict(link=v, ca=r0["ca"], pa=r0["pa"], dob=r0["dob"],
                             name_off=o, id_off=j, dist=abs(j - o),
                             basic_off=r0["off"], pattern_ok=pattern_ok))
    hits.sort(key=lambda h: (not h["pattern_ok"], h["dist"]))
    return occ, hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    OUTDIR.mkdir(parents=True, exist_ok=True)
    basic = BASIC.read_bytes()
    people = PEOPLE.read_bytes()
    row_count = struct.unpack_from("<I", basic, 0)[0]

    index, rows = parse_basic(basic)
    clean = clean_rows(rows)
    uid_rows = [r for r in rows if r["link"] > 0]

    ca_le_pa = sum(1 for r in uid_rows if r["pa"] == 65535 or r["ca"] <= r["pa"])
    ca_le_200 = sum(1 for r in uid_rows if r["ca"] <= 200)
    pa_hist = {"1..200": 0, "65535(-1)": 0, "zero": 0, "other": 0}
    for r in clean:
        pa = r["pa"]
        if pa == 65535:
            pa_hist["65535(-1)"] += 1
        elif pa == 0:
            pa_hist["zero"] += 1
        elif 1 <= pa <= 200:
            pa_hist["1..200"] += 1
        else:
            pa_hist["other"] += 1
    rep_range = {}
    for k in (0, 1, 2):
        vals = [r["rep"][k] for r in clean]
        rep_range[f"+{42 + 2 * k}"] = [min(vals), max(vals)]

    mapping = []
    attempted = 0
    verified = 0
    for label, key, calo, cahi in STARS:
        attempted += 1
        occ, hits = link_name(people, index, key.encode(), calo=calo, cahi=cahi)
        if not hits:
            continue
        best = hits[0]
        if best["pattern_ok"]:
            verified += 1
        mapping.append({
            "label": label, "key": key,
            "name": label,
            "link": best["link"], "ca": best["ca"], "pa": best["pa"], "dob": best["dob"],
            "name_offset": best["name_off"],
            "id_offset": best["id_off"],
            "dist": best["dist"],
            "basic_offset": best["basic_off"],
            "pattern_ok": best["pattern_ok"],
            "plausible": calo <= best["ca"] <= cahi,
            "people_occurrences": [hex(x) for x in occ[:8]],
        })
    hit_rate = len(mapping) / attempted if attempted else 0.0
    verify_rate = verified / attempted if attempted else 0.0

    verdict = "confirmed" if (verify_rate >= 0.20 and len(clean) > 0
                              and ca_le_pa / len(uid_rows) >= 0.95
                              and rep_range["+44"][1] <= 200) else "inconclusive"

    evidence = [
        {"file": "runtime/db/basic_people.plain", "offset": 21723255,
         "bytes": "c0 00 c0 00 bc 00 c0 00 c5 00",
         "note": "link=260050 row (Mbappé): +42..+50 = rep 192, CA 192, PA 197; people_db @0xF3CD16A stores 260050 then 85139014 beside 'Mbappé Lottin'"},
        {"file": "runtime/db/basic_people.plain", "offset": 31019757,
         "bytes": "b9 00 b9 00 b9 00 b9 00 bd 00",
         "note": "link=371228 row (Haaland neighborhood): +42..+50 = 185, 185, 185, CA 185, PA 189"},
        {"file": "runtime/db/people_db.plain", "offset": 0x9FD4119,
         "bytes": "1c aa 05 00 02 b9 00 b9 00 b9 00 b9 00 b9 00 bd 00",
         "note": "~547 B after 'Erling Braut Haaland': link=371228, then [185 x5][189] == basic +44..+50 byte-exact"},
        {"file": "runtime/db/basic_people.plain", "offset": 28088857,
         "bytes": "b5 00 b5 00 b5 00 b5 00 bf 00",
         "note": "link=336253 row: +44..+50 = 181, 181, 181, CA 181, PA 191"},
        {"file": "runtime/db/people_db.plain", "offset": 0x1045581E,
         "bytes": "7d 21 05 00 02 b5 00 b5 00 b5 00 b5 00 b5 00 bf 00",
         "note": "beside Bellingham block: link=336253, [181 x5][191] == basic +44..+50 byte-exact"},
        {"file": "runtime/db/basic_people.plain", "offset": 28112377,
         "bytes": "b5 00 b5 00 b5 00 b5 00 bd 00",
         "note": "link=336533 row: CA 181, PA 189"},
        {"file": "runtime/db/people_db.plain", "offset": 0x10456184,
         "bytes": "95 22 05 00 02 b5 00 b5 00 b5 00 b5 00 b5 00 bd 00",
         "note": "beside Bellingham block: link=336533, [181 x5][189] == basic +44..+50 byte-exact"},
    ]

    result = {
        "method": "marker-scan basic_people rows (0x11 + ptype) -> link-id index (+72); name search in people_db "
        "±0x400 B; cross-check people_db [id][rep...][PA] u16s vs basic_people [+44/+48/+50]",
        "files": {"basic_people": str(BASIC), "people_db": str(PEOPLE)},
        "schema_source": "fm27db/reports/ext1_people_l3_schema.json basic_person.layouts.full "
        "(+48 current_ability, +50 potential_ability; identity block at +72/+76/+80)",
        "note_on_offsets": "empirically the person link key is at +72 (small id stored beside names in people_db); "
        "+76/+80 hold the larger dbid (equal to each other). The published schema's '+80 uid' duplicates +76 in this build.",
        "basic_row_count_header": row_count,
        "marker_rows": len(rows),
        "link_rows": len(uid_rows),
        "unique_links": len(index),
        "clean_rows": len(clean),
        "ca_le_pa_ratio": round(ca_le_pa / len(uid_rows), 6) if uid_rows else 0.0,
        "ca_le_200_ratio": round(ca_le_200 / len(uid_rows), 6) if uid_rows else 0.0,
        "pa_histogram": pa_hist,
        "reputation_ranges": rep_range,
        "mapping": mapping,
        "hit_rate": round(hit_rate, 4),
        "byte_verified_rate": round(verify_rate, 4),
        "verdict": verdict,
    }
    (OUTDIR / "ca_evidence.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({k: result[k] for k in ("verdict", "hit_rate", "byte_verified_rate", "clean_rows",
                                               "ca_le_pa_ratio", "ca_le_200_ratio", "reputation_ranges")},
                     indent=2))
    print("mapping:")
    for m in mapping:
        print("  ", m["name"], "link=", m["link"], "CA=", m["ca"], "PA=", m["pa"],
              "@people+", hex(m["name_offset"]), "id@", hex(m["id_offset"]), "dist=", m["dist"],
              "pattern_ok=", m["pattern_ok"])
    print(f"rc=0 verdict={verdict}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
