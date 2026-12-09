#!/usr/bin/env python3
"""Generate first-pass FM27 XML for the Global Nations Challenge League (GNCL).

Read-only inputs: verified sample XML in scratch/w4_05_world_rebuild/out.
Output: scratch/gncl/out/GNCL_v1.xml only.
"""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path

from lxml import etree as ET

SAMPLE = Path(r"<fm27-db>/scratch/w4_05_world_rebuild/out/世界_FM27_已验证可开档.xml")
OUT = Path(r"<fm27-db>/scratch/gncl/out/GNCL_v1.xml")

COMP_ID = 2003100001
U64 = (COMP_ID << 32) | COMP_ID
VERSION = 3754

# 32 teams: (name, nation_uid, seeding pot 0..3)
TEAMS = [
    ("China PR", 110, 0), ("Vietnam", 5626565, 0), ("North Korea", 129, 0),
    ("Myanmar", 127, 0), ("Turkmenistan", 142, 0), ("Russia", 791, 0),
    ("Ukraine", 800, 0), ("South Korea U23", 135, 0),  # placeholder: senior Korea
    ("Belize", 362, 1), ("Barbados", 361, 1), ("Bahamas", 388, 1),
    ("Aruba", 360, 1), ("Cayman Islands", 365, 1), ("Saint Lucia", 384, 1),
    ("Dominica", 368, 1), ("British Virgin Islands", 129517, 1),
    ("Fiji", 1437, 2), ("Solomon Islands", 1440, 2), ("Vanuatu", 1443, 2),
    ("Samoa", 129504, 2), ("Yemen", 208996, 2), ("Afghanistan", 106, 2),
    ("Pakistan", 131, 2), ("Syria", 137, 2),
    ("Somalia", 44, 3), ("South Sudan", 13113220, 3), ("Sudan", 46, 3),
    ("Central African Republic", 13, 3), ("Chad", 14, 3), ("Niger", 37, 3),
    ("Ethiopia", 18, 3), ("Libya", 28, 3),
]


def det(seed: str, lo: int, hi: int) -> int:
    h = hashlib.sha256(seed.encode("utf-8")).digest()
    return lo + int.from_bytes(h[:4], "little") % (hi - lo + 1)


def prop_u32(code: str) -> int:
    return struct.unpack(">I", code.encode("latin1"))[0]


def base_record(tag: str = "record") -> ET._Element:
    r = ET.Element(tag)
    ET.SubElement(r, "integer", id="version", value=str(VERSION))
    ET.SubElement(r, "integer", id="db_random_id", value=str(det(r"db_random_id" + str(len(r)), 100000000, 999999999)))
    ET.SubElement(r, "boolean", id="is_client_field", value="true")
    ET.SubElement(r, "integer", id="DBCI", value=str(det(r"DBCI" + str(len(r)), 100000, 99999999)))
    return r


def db_add_comp() -> ET._Element:
    r = ET.Element("record")
    ET.SubElement(r, "integer", id="database_table_type", value="55")
    ET.SubElement(r, "large", id="db_unique_id", value="4294967297")
    ET.SubElement(r, "unsigned", id="property", value=str(prop_u32("ADDR")))
    nv = ET.SubElement(r, "record", id="new_value")
    ET.SubElement(nv, "unsigned", id="id", value="1853322860")
    ET.SubElement(nv, "integer", id="database_table_type", value="25")
    ET.SubElement(nv, "integer", id="dcty", value="0")
    ET.SubElement(nv, "large", id="db_unique_id", value=str(U64))
    ET.SubElement(r, "integer", id="version", value=str(VERSION))
    ET.SubElement(r, "integer", id="db_random_id", value="4203100001")
    ET.SubElement(r, "boolean", id="is_client_field", value="true")
    ET.SubElement(r, "integer", id="DBCI", value="42031001")
    return r


def db_prop(code: str, value, lang: bool = False) -> ET._Element:
    r = ET.Element("record")
    ET.SubElement(r, "integer", id="database_table_type", value="25")
    ET.SubElement(r, "large", id="db_unique_id", value=str(U64))
    ET.SubElement(r, "unsigned", id="property", value=str(prop_u32(code)))
    if isinstance(value, str):
        ET.SubElement(r, "string", id="new_value", value=value)
    else:
        ET.SubElement(r, "integer", id="new_value", value=str(value))
    ET.SubElement(r, "integer", id="version", value=str(VERSION))
    ET.SubElement(r, "integer", id="db_random_id", value=str(det(code + str(value), 100000000, 999999999)))
    ET.SubElement(r, "boolean", id="is_client_field", value="true")
    if lang:
        ET.SubElement(r, "boolean", id="is_language_field", value="true")
    ET.SubElement(r, "integer", id="DBCI", value=str(det("DBCI" + code, 100000, 99999999)))
    return r


def comp_ref() -> ET._Element:
    r = ET.Element("record", id="competition")
    ET.SubElement(r, "unsigned", id="id", value="1668246896")
    ET.SubElement(r, "large", id="competition", value=str(U64))
    ET.SubElement(r, "integer", id="DBID", value=str(COMP_ID))
    return r


def stage_name(dbid: int, large: int | None = None) -> ET._Element:
    r = ET.Element("record", id="stage_name")
    ET.SubElement(r, "unsigned", id="id", value="1937010285")
    if large is not None:
        ET.SubElement(r, "large", id="stgn", value=str(large))
    ET.SubElement(r, "integer", id="DBID", value=str(dbid))
    return r


def date_node(day: int, month: str, time_value: str = "1500") -> ET._Element:
    r = ET.Element("date", id="date")
    ET.SubElement(r, "unsigned", id="id", value="1684108389")
    ET.SubElement(r, "integer", id="time", value=time_value)
    ET.SubElement(r, "string", id="match_rules", value="extra_time, pen")
    ET.SubElement(r, "integer", id="day_of_month", value=str(day))
    ET.SubElement(r, "string", id="month", value=month)
    ET.SubElement(r, "integer", id="year", value="2000")
    return r


def group_stage() -> ET._Element:
    s = ET.Element("record")
    ET.SubElement(s, "integer", id="index", value="0")
    ET.SubElement(s, "string", id="type", value="group")
    ET.SubElement(s, "string", id="subs_rules", value="ten_from_eleven")
    ET.SubElement(s, "string", id="group_rules", value="use_seedings")
    ET.SubElement(s, "string", id="group_name_type", value="letters")
    ET.SubElement(s, "integer", id="number_groups", value="8")
    ET.SubElement(s, "integer", id="number_teams", value="32")
    ET.SubElement(s, "integer", id="number_group_teams", value="4")
    ET.SubElement(s, "integer", id="number_rounds", value="1")
    ET.SubElement(s, "string", id="priority", value="league_low")

    teams = ET.SubElement(s, "list", id="teams")
    for name, uid, seed in TEAMS:
        t = ET.SubElement(teams, "record")
        ET.SubElement(t, "string", id="id", value="get_specific_team")
        team = ET.SubElement(t, "record", id="team")
        ET.SubElement(team, "integer", id="DBID", value=str(uid))
        ET.SubElement(t, "integer", id="seeding", value=str(seed))
        ET.SubElement(t, "string", id="sort_teams", value="random")

    sched = ET.SubElement(s, "list", id="schedule")
    rec = ET.SubElement(sched, "record")
    ET.SubElement(rec, "string", id="check_clashes", value="none")
    mdays = ET.SubElement(rec, "list", id="match_days")
    md = ET.SubElement(mdays, "record")
    ET.SubElement(md, "string", id="day_of_week", value="thu")
    ET.SubElement(md, "string", id="time", value="1500")
    dates = ET.SubElement(rec, "list", id="dates")
    for day in (10, 14, 18):
        d = ET.SubElement(dates, "record")
        ET.SubElement(d, "string", id="day_of_week", value="thu")
        ET.SubElement(d, "integer", id="day_of_month", value=str(day))
        ET.SubElement(d, "string", id="month", value="jun")
        ET.SubElement(d, "integer", id="year", value="2000")
        ET.SubElement(d, "string", id="time", value="1500")

    sort_rules = ET.SubElement(s, "list", id="sort_rules")
    for v in ("goal_difference", "goals_for"):
        ET.SubElement(sort_rules, "string", value=v)

    qual = ET.SubElement(s, "list", id="qualification")
    q = ET.SubElement(qual, "record")
    ET.SubElement(q, "record", id="next_stage_main_stage_name")
    q[-1].append(stage_name(6, 25769803782))
    ET.SubElement(q, "integer", id="number_places", value="1")
    ET.SubElement(q, "integer", id="stage", value="1")

    fate = ET.SubElement(s, "list", id="fate_actions")
    fa = ET.SubElement(fate, "record")
    ET.SubElement(fa, "string", id="type", value="insert_into_cup")
    ET.SubElement(fa, "integer", id="top_position", value="0")
    ET.SubElement(fa, "integer", id="stage", value="1")
    s.append(stage_name(73, 313532612681))
    return s


def cup_stage(index: int, matches: int, day: int, month: str, dbid: int) -> ET._Element:
    s = ET.Element("record")
    ET.SubElement(s, "integer", id="index", value=str(index))
    ET.SubElement(s, "string", id="id", value="cup")
    ET.SubElement(s, "string", id="type", value="cup")
    teams = ET.SubElement(s, "list", id="teams")
    ET.SubElement(ET.SubElement(teams, "record"), "string", id="id", value="get_qualified_teams")
    rounds = ET.SubElement(s, "list", id="rounds")
    r = ET.SubElement(rounds, "record")
    r.append(stage_name(dbid))
    ET.SubElement(r, "integer", id="number_matches", value=str(matches))
    ET.SubElement(r, "integer", id="number_legs", value="1")
    r.append(date_node(day, month))
    ET.SubElement(r, "string", id="stadium_rules", value="neutral")
    ET.SubElement(r, "string", id="draw_rules", value="random_draw")
    s.append(stage_name(73, 313532612681))
    return s


def comp_file() -> ET._Element:
    f = ET.Element("record")
    ET.SubElement(f, "string", id="file_type", value="comp")
    f.append(comp_ref())
    ET.SubElement(f, "string", id="type", value="cup")
    ET.SubElement(f, "integer", id="version", value="1")
    ET.SubElement(f, "integer", id="branch", value="0")
    ET.SubElement(f, "integer", id="year", value="2000")
    ET.SubElement(f, "integer", id="base_year", value="2000")
    ET.SubElement(f, "integer", id="year_interval", value="1")
    ET.SubElement(f, "boolean", id="comp_inactive", value="false")
    ET.SubElement(f, "integer", id="level", value="0")
    dr = ET.SubElement(f, "record", id="date_range")
    ET.SubElement(dr, "unsigned", id="id", value="1685353070")
    ET.SubElement(dr, "integer", id="start_year_offset", value="0")
    ET.SubElement(dr, "integer", id="end_year_offset", value="0")
    ET.SubElement(dr, "string", id="start_month", value="jun")
    ET.SubElement(dr, "string", id="end_month", value="jul")

    stages = ET.SubElement(f, "list", id="stages")
    stages.append(group_stage())
    stages.append(cup_stage(1, 4, 22, "jun", 6))
    stages.append(cup_stage(2, 2, 26, "jun", 17))
    stages.append(cup_stage(3, 1, 30, "jun", 18))
    stages.append(cup_stage(4, 1, 1, "jul", 20))
    return f


def main() -> None:
    sample = ET.parse(str(SAMPLE)).getroot()
    root = ET.Element("record")

    # Copy envelope metadata from verified sample.
    for child in list(sample):
        if child.tag == "list" and child.get("id") == "files":
            continue
        if child.tag == "list" and child.get("id") == "db_changes":
            continue
        if child.tag == "list" and child.get("id") == "verf":
            continue
        root.append(ET.fromstring(ET.tostring(child, encoding="unicode")))

    # Never inherit a verification marker from the sample.
    ET.SubElement(root, "list", id="verf")

    files = ET.SubElement(root, "list", id="files")
    files.append(comp_file())

    dbc = ET.SubElement(root, "list", id="db_changes")
    dbc.append(db_add_comp())
    dbc.append(db_prop("cnam", "Global Nations Challenge League", lang=True))
    dbc.append(db_prop("csnm", "GNCL", lang=True))
    dbc.append(db_prop("c3ln", "GNCL", lang=True))
    dbc.append(db_prop("crep", 20))
    dbc.append(db_prop("dbty", "0"))
    dbc.append(db_prop("dbty", 4))

    ET.indent(root, space="\t")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=False))
    print(f"wrote {OUT} ({OUT.stat().st_size:,} bytes, db_changes={len(dbc)})")


if __name__ == "__main__":
    main()
