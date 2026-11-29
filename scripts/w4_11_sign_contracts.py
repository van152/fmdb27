#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Append person contracts and an optional stadium-city change to world XML.

All club, city, stadium and person identifiers come from a caller-supplied JSON
spec.  No real database identifiers or names are embedded in this tool.
"""
import argparse
import json
import random
import xml.etree.ElementTree as ET
from pathlib import Path

VERSION = 3569
IND = "\t\t"


def c2i(text: str) -> int:
    return int.from_bytes(text.encode("ascii"), "big")


P_FNA = c2i("Pfna")
P_CTI, P_CWG, P_PLOY = c2i("Pcti"), c2i("Pcwg"), c2i("Ploy")
P_CEX, P_CSD, S_SCTI = c2i("Pcex"), c2i("Pcsd"), c2i("Scti")


def collect_names(path: Path) -> dict[str, int]:
    root = ET.parse(path).getroot()
    names = {}
    for rec in root.iter("record"):
        fields = {child.get("id"): child for child in rec}
        if any(fields.get(key) is None for key in
               ("database_table_type", "db_unique_id", "property", "new_value")):
            continue
        if (fields["database_table_type"].get("value") == "1"
                and fields["property"].get("value") == str(P_FNA)):
            value = fields["new_value"].get("value")
            if value:
                names[value] = int(fields["db_unique_id"].get("value"))
    return names


def record(uid: int, table_type: int, prop: int, value_xml: str, rng: random.Random) -> str:
    return (f"{IND}<record>\n"
            f"{IND}\t<integer id=\"database_table_type\" value=\"{table_type}\" />\n"
            f"{IND}\t<large id=\"db_unique_id\" value=\"{uid}\" />\n"
            f"{IND}\t<unsigned id=\"property\" value=\"{prop}\" />\n"
            f"{IND}\t{value_xml}\n"
            f"{IND}\t<integer id=\"version\" value=\"{VERSION}\" />\n"
            f"{IND}\t<integer id=\"db_random_id\" value=\"{rng.randrange(1, 2**31)}\" />\n"
            f"{IND}</record>\n")


def rec_int(uid, prop, value, rng):
    return record(uid, 1, prop, f'<integer id="new_value" value="{value}" />', rng)


def rec_date(uid, prop, date, rng):
    value = f'<date id="new_value" day="{date["day"]}" month="{date["month"]}" year="{date["year"]}" time="0" />'
    return record(uid, 1, prop, value, rng)


def rec_club(uid, club, rng):
    value = (f'<record id="new_value"><unsigned id="id" value="1853322860" />'
             f'<large id="Ttea" value="{club["uid"]}" />'
             f'<integer id="DBID" value="{club["dbid"]}" /></record>')
    return record(uid, 1, P_CTI, value, rng)


def rec_stadium_city(stadium, rng):
    value = (f'<record id="new_value"><unsigned id="id" value="1853322860" />'
             f'<large id="city" value="{stadium["city_uid"]}" />'
             f'<integer id="DBID" value="{stadium["city_dbid"]}" /></record>')
    return record(stadium["uid"], 21, S_SCTI, value, rng)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in", dest="inp", type=Path, required=True)
    parser.add_argument("--out", dest="out", type=Path, required=True)
    parser.add_argument("--spec", type=Path, required=True,
                        help="JSON with people, club and optional stadium identifiers")
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    names = collect_names(args.inp)
    people = spec.get("people", [])
    missing = [person for person in people if person not in names]
    if missing:
        raise SystemExit(f"People not found in input: {missing}")
    rng = random.Random(0)
    additions = []
    for name in people:
        uid = names[name]
        additions.append(rec_club(uid, spec["club"], rng))
        additions.append(rec_int(uid, P_CWG, spec.get("weekly_wage", 0), rng))
        additions.append(rec_int(uid, P_PLOY, spec.get("loyalty_bonus", 0), rng))
        additions.append(rec_date(uid, P_CSD, spec["signed"], rng))
        additions.append(rec_date(uid, P_CEX, spec["expires"], rng))
    if spec.get("stadium"):
        additions.append(rec_stadium_city(spec["stadium"], rng))
    text = args.inp.read_text(encoding="utf-8")
    close = text.rfind("\t</list>\n</record>")
    if close < 0:
        raise SystemExit("Cannot find the closing list/record tags")
    output = text[:close] + "".join(additions) + text[close:]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(output, encoding="utf-8")
    print(f"Output: {args.out}; appended {len(additions)} records for {len(people)} people")


if __name__ == "__main__":
    main()
