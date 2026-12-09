#!/usr/bin/env python3
"""Generate FM27 XML for the Global Nations Challenge League (GNCL) - v2.

Key changes vs v1:
  * file_type = international + root international_rule_group (binr/cup_comps)
  * every cup round is its own stage (Knockout Round), not one big stage
  * team references carry the full record shape (id 'team' + Ttea + DBID)
  * stage_name records added so the editor shows real round names
  * comp DB row gets cmty = 6 (international_finals)

Read-only inputs, output goes to scratch/gncl/out only.
"""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path

from lxml import etree as ET

SAMPLE = Path(r"Y:/oak_/Documents/Sports Interactive/Football Manager 27/editor data/世界v1.2(原版).xml")
OUT_DIR = Path(r"<fm27-db>/scratch/gncl/out")

COMP_ID = 2003100001
U64 = (COMP_ID << 32) | COMP_ID
VERSION = 3754

ID_COMP = 1668246896      # 'comp'
ID_TEAM = 1952801133      # 'team'
ID_STGN = 1937010285      # 'stgn'
ID_DATE = 1684108389      # 'date'
ID_MNAT = 1853322860      # nation-ish record tag used by editor for refs

STAGE_GROUP = 106         # group stage
STAGE_QF = 17             # quarter final
STAGE_SF = 18             # semi final
STAGE_FINAL = 20          # final

TEAMS = [
    ("China PR", 110), ("Vietnam", 145), ("North Korea", 129),
    ("Myanmar", 127), ("Turkmenistan", 142), ("Russia", 791),
    ("Ukraine", 800), ("South Korea U23", 135),
    ("Belize", 362), ("Barbados", 361), ("Bahamas", 388),
    ("Aruba", 360), ("Cayman Islands", 365), ("Saint Lucia", 384),
    ("Dominica", 368), ("British Virgin Islands", 129517),
    ("Fiji", 1437), ("Solomon Islands", 1440), ("Vanuatu", 1443),
    ("Samoa", 1444), ("Yemen", 146), ("Afghanistan", 106),
    ("Pakistan", 131), ("Syria", 137),
    ("Somalia", 44), ("South Sudan", 13113220), ("Sudan", 46),
    ("Central African Republic", 13), ("Chad", 14), ("Niger", 37),
    ("Ethiopia", 18), ("Libya", 28),
]


def det(seed: str, lo: int, hi: int) -> int:
    h = hashlib.sha256(seed.encode("utf-8")).digest()
    return lo + int.from_bytes(h[:4], "little") % (hi - lo + 1)


def prop_u32(code: str) -> int:
    return struct.unpack(">I", code.encode("latin1"))[0]


def comp_ref() -> ET._Element:
    r = ET.Element("record", id="competition")
    ET.SubElement(r, "unsigned", id="id", value=str(ID_COMP))
    ET.SubElement(r, "large", id="competition", value=str(U64))
    ET.SubElement(r, "integer", id="DBID", value=str(COMP_ID))
    return r


def team_ref(uid: int) -> ET._Element:
    r = ET.Element("record", id="team")
    ET.SubElement(r, "unsigned", id="id", value=str(ID_TEAM))
    ET.SubElement(r, "large", id="Ttea", value=str(uid * 4294967297))
    ET.SubElement(r, "integer", id="DBID", value=str(uid))
    return r


def stage_name_ref(dbid: int) -> ET._Element:
    r = ET.Element("record", id="stage_name")
    ET.SubElement(r, "unsigned", id="id", value=str(ID_STGN))
    ET.SubElement(r, "large", id="stgn", value=str(dbid * 4294967297))
    ET.SubElement(r, "integer", id="DBID", value=str(dbid))
    return r


def date_ref(day: int, month: str) -> ET._Element:
    r = ET.Element("record", id="date")
    ET.SubElement(r, "unsigned", id="id", value=str(ID_DATE))
    ET.SubElement(r, "integer", id="day_of_month", value=str(day))
    ET.SubElement(r, "string", id="month", value=month)
    ET.SubElement(r, "integer", id="year", value="2000")
    return r


def stage_base(index: int, stage_type: str) -> ET._Element:
    s = ET.Element("record")
    ET.SubElement(s, "integer", id="index", value=str(index))
    ET.SubElement(s, "string", id="type", value=stage_type)
    return s


def group_stage() -> ET._Element:
    s = stage_base(0, "group")
    s.append(stage_name_ref(STAGE_GROUP))
    ET.SubElement(s, "integer", id="number_groups", value="8")
    ET.SubElement(s, "integer", id="number_rounds", value="1")
    ET.SubElement(s, "integer", id="number_qualifying_teams", value="8")
    ET.SubElement(s, "string", id="priority", value="international")

    sort_rules = ET.SubElement(s, "list", id="sort_rules")
    for v in ("points", "goal_difference", "goals_for"):
        ET.SubElement(sort_rules, "string", value=v)

    dates = ET.SubElement(s, "list", id="dates")
    for day in (10, 14, 18):
        rec = ET.SubElement(dates, "record")
        rec.append(date_ref(day, "jun"))
        ET.SubElement(rec, "integer", id="time", value="1500")
    return s


def cup_stage(index: int, name_dbid: int, matches: int, day: int, month: str) -> ET._Element:
    s = stage_base(index, "cup")
    s.append(stage_name_ref(name_dbid))
    ET.SubElement(s, "integer", id="number_matches", value=str(matches))
    ET.SubElement(s, "integer", id="number_extra_teams", value="0")
    ET.SubElement(s, "integer", id="number_qualifying_teams", value=str(matches))
    ET.SubElement(s, "integer", id="number_legs", value="1")
    ET.SubElement(s, "integer", id="number_replays", value="0")
    ET.SubElement(s, "string", id="seeding_method", value="1")
    ET.SubElement(s, "string", id="match_rules", value="extra_time, pen")
    ET.SubElement(s, "string", id="stadium_rules", value="neutral")
    ET.SubElement(s, "string", id="priority", value="international")
    s.append(date_ref(day, month))
    ET.SubElement(s, "integer", id="time", value="1500")
    return s


def third_place_stage() -> ET._Element:
    s = stage_base(3, "third_place_playoff")
    ET.SubElement(s, "integer", id="number_matches", value="1")
    ET.SubElement(s, "integer", id="number_legs", value="1")
    ET.SubElement(s, "string", id="match_rules", value="extra_time, pen")
    ET.SubElement(s, "string", id="stadium_rules", value="neutral")
    s.append(date_ref(30, "jun"))
    ET.SubElement(s, "integer", id="time", value="1500")
    return s


def intl_cup() -> ET._Element:
    c = ET.Element("record")
    c.append(comp_ref())
    ET.SubElement(c, "string", id="type", value="international_finals")
    ET.SubElement(c, "integer", id="year_interval", value="1")
    ET.SubElement(c, "integer", id="number_teams", value="32")

    teams = ET.SubElement(c, "list", id="teams")
    for name, uid in TEAMS:
        t = ET.SubElement(teams, "record")
        ET.SubElement(t, "string", id="id", value="get_specific_team")
        t.append(team_ref(uid))

    ET.SubElement(c, "string", id="subs_rules", value="ten_from_eleven")

    stages = ET.SubElement(c, "list", id="stages")
    stages.append(group_stage())
    stages.append(cup_stage(1, STAGE_QF, 4, 22, "jun"))
    stages.append(cup_stage(2, STAGE_SF, 2, 26, "jun"))
    stages.append(third_place_stage())
    stages.append(cup_stage(4, STAGE_FINAL, 1, 1, "jul"))
    return c


def intl_file() -> ET._Element:
    f = ET.Element("record")
    ET.SubElement(f, "string", id="file_type", value="international")
    sud = ET.SubElement(f, "record", id="season_update_day")
    ET.SubElement(sud, "integer", id="day_of_month", value="1")
    ET.SubElement(sud, "string", id="month", value="jul")
    comps = ET.SubElement(f, "list", id="cup_comps")
    comps.append(intl_cup())
    return f


def db_add_comp() -> ET._Element:
    r = ET.Element("record")
    ET.SubElement(r, "integer", id="database_table_type", value="55")
    ET.SubElement(r, "large", id="db_unique_id", value="4294967297")
    ET.SubElement(r, "unsigned", id="property", value=str(prop_u32("ADDR")))
    nv = ET.SubElement(r, "record", id="new_value")
    ET.SubElement(nv, "unsigned", id="id", value=str(ID_MNAT))
    ET.SubElement(nv, "integer", id="database_table_type", value="25")
    ET.SubElement(nv, "integer", id="dcty", value="0")
    ET.SubElement(nv, "large", id="db_unique_id", value=str(U64))
    ET.SubElement(r, "integer", id="version", value=str(VERSION))
    ET.SubElement(r, "integer", id="db_random_id", value=str(det("ADDR", 100000000, 999999999)))
    ET.SubElement(r, "boolean", id="is_client_field", value="true")
    ET.SubElement(r, "integer", id="DBCI", value=str(det("ADDR_DBCI", 100000, 99999999)))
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


def build(out: Path) -> None:
    sample = ET.parse(str(SAMPLE)).getroot()
    root = ET.Element("record")

    for child in list(sample):
        cid = child.get("id")
        if child.tag == "list" and cid in ("files", "db_changes", "verf"):
            continue
        if cid in ("rule_group", "continent_rule_group", "international_rule_group", "versus_rules"):
            continue
        root.append(ET.fromstring(ET.tostring(child, encoding="unicode")))

    ET.SubElement(root, "list", id="verf")

    files = ET.SubElement(root, "list", id="files")
    files.append(intl_file())

    ET.SubElement(root, "null", id="rule_group")
    ET.SubElement(root, "null", id="continent_rule_group")
    rg = ET.SubElement(root, "record", id="international_rule_group")
    sud = ET.SubElement(rg, "record", id="season_update_day")
    ET.SubElement(sud, "integer", id="day_of_month", value="1")
    ET.SubElement(sud, "string", id="month", value="jul")
    ET.SubElement(rg, "list", id="cup_comps")
    ET.SubElement(root, "null", id="versus_rules")

    dbc = ET.SubElement(root, "list", id="db_changes")
    dbc.append(db_add_comp())
    dbc.append(db_prop("cnam", "Global Nations Challenge League", lang=True))
    dbc.append(db_prop("csnm", "GNCL", lang=True))
    dbc.append(db_prop("c3ln", "GNCL", lang=True))
    dbc.append(db_prop("cmty", 6))
    dbc.append(db_prop("crep", 20))
    dbc.append(db_prop("dbty", "0"))
    dbc.append(db_prop("dbty", 4))

    ET.indent(root, space="\t")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=False))
    print(f"wrote {out} ({out.stat().st_size:,} bytes, db_changes={len(dbc)})")


if __name__ == "__main__":
    build(OUT_DIR / "GNCL_v2.xml")
