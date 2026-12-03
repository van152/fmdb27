#!/usr/bin/env python3
"""T24A side-check: join basic_people CA/PA to person names in people_db.plain.

Read-only. Purpose: prove that bytes +48/+50 of the 84 B BASIC_PERSON record
really are Current/Potential Ability, by binding the high-CA rows to the
world-famous names that physically sit next to their person record.

Method
 1. read the T24A full CSV, keep ptype in (1,2,3) and CA >= --min-ca
 2. in people_db.plain locate the byte pattern  u32(dbid) || u32(uid)
 3. from that hit, scan backwards up to --span bytes for the last
    "Capitalised multi-word" ASCII run -> that is the person's name
 4. emit the join so a human can eyeball CA/PA vs. real-world reputation

Output: tracks/t24a_basic_people/out/ca_pa_name_spotcheck.json
"""
import argparse
import csv
import json
import os
import re
import struct
import sys

CSV = os.path.join("tracks", "t24a_basic_people", "out", "basic_people_full.csv")
PEOPLE = os.path.join("runtime", "db", "people_db.plain")
OUT = os.path.join("tracks", "t24a_basic_people", "out")

NAME_RE = re.compile(rb"[A-Z][a-zA-Z'\-.]{1,24}(?:[ ][A-Z][a-zA-Z'\-.]{1,24}){1,3}")
# characters that must not directly follow a candidate name
BAD_TAIL = set(b"abcdefghijklmnopqrstuvwxyz0123456789_/")


def load_rows(min_ca, limit):
    rows = []
    with open(CSV) as f:
        for x in csv.DictReader(f):
            if x["ca"] in ("", "None"):
                continue
            ca = int(x["ca"])
            if ca < min_ca:
                continue
            rows.append(dict(uid=int(x["uid"]), dbid=int(x["dbid"]), ca=ca,
                             pa=int(x["pa"]), ptype=int(x["ptype"]),
                             ordinal=int(x["ordinal"]), off=int(x["off"])))
    rows.sort(key=lambda r: (-r["ca"], -r["pa"]))
    return rows[:limit] if limit else rows


def find_name_before(data, pos, span):
    lo = max(0, pos - span)
    seg = data[lo:pos]
    best = None
    for m in NAME_RE.finditer(seg):
        end = m.end()
        if end < len(seg) and seg[end] in BAD_TAIL:
            continue
        s = m.group().decode("latin1", "replace")
        if len(s) < 6:
            continue
        # prefer the closest good-looking name before the record
        best = (lo + m.start(), s, pos - (lo + m.start()))
    return best


def run(min_ca=160, limit=None, span=0x600):
    data = open(PEOPLE, "rb").read()
    rows = load_rows(min_ca, limit)
    joined = []
    for r in rows:
        pat = struct.pack("<II", r["dbid"], r["uid"])
        pos = data.find(pat)
        rec = dict(r)
        rec["pair_pos"] = pos if pos >= 0 else None
        rec["name"] = None
        rec["name_off"] = None
        rec["name_gap"] = None
        if pos >= 0:
            hit = find_name_before(data, pos, span)
            if hit:
                rec["name_off"], rec["name"], rec["name_gap"] = hit
        joined.append(rec)
    named = [r for r in joined if r["name"]]
    return {
        "method": ("CA/PA read from BASIC_PERSON +48/+50 (T24A parse); person record located in "
                   "people_db.plain by the u32(dbid)||u32(uid) tail pair; the preceding "
                   "capitalised ASCII run within 0x600 bytes is taken as the name"),
        "evidence": {
            "people_db": PEOPLE,
            "csv": CSV,
            "sample_positions": [{"uid": r["uid"], "pair_pos": r["pair_pos"],
                                  "name": r["name"], "name_gap": r["name_gap"]}
                                 for r in named[:6]],
        },
        "min_ca": min_ca,
        "queried": len(joined),
        "named": len(named),
        "records": joined,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--min-ca", type=int, default=160)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--span", type=int, default=0x600)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    if a.selftest:
        res = run(min_ca=185, limit=12, span=0x600)
        path = os.path.join(OUT, "ca_pa_name_spotcheck_selftest.json")
        ok = res["named"] >= 8 and any(
            r["name"] and "Mbapp" in r["name"] for r in res["records"])
        res["selftest_ok"] = ok
        with open(path, "w") as f:
            json.dump(res, f, indent=2)
        for r in res["records"]:
            print(f"CA={r['ca']:3d} PA={r['pa']:3d} uid={r['uid']:>12d} {r['name']}")
        print("named=%d/%d" % (res["named"], res["queried"]))
        print("rc=%d" % (0 if ok else 1))
        return 0 if ok else 1

    res = run(min_ca=a.min_ca, limit=a.limit, span=a.span)
    with open(os.path.join(OUT, "ca_pa_name_spotcheck.json"), "w") as f:
        json.dump(res, f, indent=2)
    for r in res["records"][:40]:
        print(f"CA={r['ca']:3d} PA={r['pa']:3d} uid={r['uid']:>12d} pt={r['ptype']} "
              f"{r['name']}  gap={r['name_gap']}")
    print("named=%d/%d" % (res["named"], res["queried"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
