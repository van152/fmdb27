#!/usr/bin/env python3
"""Build an FM24 (24.3) editor XML candidate for GNCL, ported from FM27 GNCL_v7.

Semantics come from GNCL_v7_roster_knockout_candidate.fmf (decoded AST):
  * 32 national teams, 8 groups x 4, 1 round robin, 8 group winners -> cup
  * cup: QF(8) -> SF(4) -> third place(2) -> final(2)
  * group 10/14/18 Jun, QF 22 Jun, SF 26 Jun, 3rd 30 Jun, final 1 Jul, 15:00

Shape comes from GNCL_v2.xml (the basic-international form the FM27 editor
accepted and auto-converted to advanced rules).  FM24 and FM27 ship
byte-identical `format/rule group/basic international {rules,cup,stage}.xml`,
so the same element set is valid for FM24; only the envelope is retargeted:
  svvs 2700 -> 2430, version 3754 -> 3569, rule_group_version 1684 -> 1536.

Output is a candidate. It has not been through the FM24 editor.
"""
from __future__ import annotations

import struct
from pathlib import Path

from lxml import etree as ET

OUT_DIR = Path(__file__).resolve().parent / 'out'

COMP_ID = 2003100001
U64 = (COMP_ID << 32) | COMP_ID
FM24_VERSION = 3569
FM24_RULE_GROUP_VERSION = 1536
FM24_SAVE_VERSION = '2430'
EDITOR_BUILD = 'main'

ID_COMP = 1668246896
ID_TEAM = 1952801133
ID_DATE = 1684108389
ID_STAGE_NAME = 1937010285

STGN_GROUP = 106
STGN_QF, STGN_SF, STGN_FINAL = 17, 18, 20

TEAMS = [
    ('China PR', 110), ('Vietnam', 145), ('North Korea', 129),
    ('Myanmar', 127), ('Turkmenistan', 142), ('Russia', 791),
    ('Ukraine', 800), ('South Korea', 135),
    ('Belize', 362), ('Barbados', 361), ('The Bahamas', 388),
    ('Aruba', 360), ('Cayman Islands', 365), ('Saint Lucia', 384),
    ('Dominica', 368), ('British Virgin Islands', 129517),
    ('Fiji', 1437), ('Solomon Islands', 1440), ('Vanuatu', 1443),
    ('Samoa', 1444), ('Yemen', 146), ('Afghanistan', 106),
    ('Pakistan', 131), ('Syria', 137),
    ('Somalia', 44), ('South Sudan', 13113220), ('Sudan', 46),
    ('Central African Republic', 13), ('Chad', 14), ('Niger', 37),
    ('Ethiopia', 18), ('Libya', 28),
]


def prop_u32(code: str) -> int:
    return struct.unpack('>I', code.encode('ascii'))[0]


def el(tag: str, **kw) -> ET._Element:
    return ET.Element(tag, **{k: str(v) for k, v in kw.items()})


def add(parent, tag: str, **kw):
    return ET.SubElement(parent, tag, **{k: str(v) for k, v in kw.items()})


def team_ref(parent, uid: int):
    rec = add(parent, 'record')
    add(rec, 'string', id='id', value='get_specific_team')
    t = add(rec, 'record', id='team')
    add(t, 'unsigned', id='id', value=ID_TEAM)
    add(t, 'large', id='Ttea', value=uid * 4294967297)
    add(t, 'integer', id='DBID', value=uid)
    return rec


def date_record(parent, day: int, month: str, as_field: bool):
    rec = add(parent, 'record', id='date')
    add(rec, 'unsigned', id='id', value=ID_DATE)
    add(rec, 'integer', id='day_of_month', value=day)
    add(rec, 'string', id='month', value=month)
    add(rec, 'integer', id='year', value=2000)
    return rec


def stage_name_ref(parent, dbid: int):
    rec = add(parent, 'record', id='stage_name')
    add(rec, 'unsigned', id='id', value=ID_STAGE_NAME)
    add(rec, 'large', id='stgn', value=dbid * 4294967297)
    add(rec, 'integer', id='DBID', value=dbid)
    return rec


def group_stage() -> ET._Element:
    s = el('record')
    add(s, 'integer', id='index', value=0)
    add(s, 'string', id='type', value='group')
    stage_name_ref(s, STGN_GROUP)
    add(s, 'integer', id='number_groups', value=8)
    add(s, 'integer', id='number_rounds', value=1)
    add(s, 'integer', id='number_qualifying_teams', value=8)
    add(s, 'string', id='priority', value='international')
    sort = add(s, 'list', id='sort_rules')
    for v in ('points', 'goal_difference', 'goals_for'):
        add(sort, 'string', value=v)
    dates = add(s, 'list', id='dates')
    for day in (10, 14, 18):
        rec = add(dates, 'record')
        date_record(rec, day, 'jun', as_field=True)
        add(rec, 'integer', id='time', value=1500)
    return s


def cup_stage(index: int, dbid: int, matches: int, qualify: int, day: int, month: str) -> ET._Element:
    s = el('record')
    add(s, 'integer', id='index', value=index)
    add(s, 'string', id='type', value='cup')
    stage_name_ref(s, dbid)
    add(s, 'integer', id='number_matches', value=matches)
    add(s, 'integer', id='number_extra_teams', value=0)
    add(s, 'integer', id='number_qualifying_teams', value=qualify)
    add(s, 'integer', id='number_legs', value=1)
    add(s, 'integer', id='number_replays', value=0)
    add(s, 'string', id='match_rules', value='extra_time, pen')
    add(s, 'string', id='stadium_rules', value='neutral')
    add(s, 'string', id='priority', value='international')
    date_record(s, day, month, as_field=True)
    add(s, 'integer', id='time', value=1500)
    return s


def third_place_stage() -> ET._Element:
    s = el('record')
    add(s, 'integer', id='index', value=3)
    add(s, 'string', id='type', value='third_place_playoff')
    add(s, 'integer', id='number_matches', value=1)
    add(s, 'integer', id='number_legs', value=1)
    add(s, 'string', id='match_rules', value='extra_time, pen')
    add(s, 'string', id='stadium_rules', value='neutral')
    date_record(s, 30, 'jun', as_field=True)
    add(s, 'integer', id='time', value=1500)
    return s


def gncl_competition() -> ET._Element:
    c = el('record')
    comp = add(c, 'record', id='competition')
    add(comp, 'unsigned', id='id', value=ID_COMP)
    add(comp, 'large', id='competition', value=U64)
    add(comp, 'integer', id='DBID', value=COMP_ID)
    add(c, 'string', id='type', value='international_finals')
    add(c, 'integer', id='year_interval', value=1)
    add(c, 'integer', id='number_teams', value=32)
    teams = add(c, 'list', id='teams')
    for _, uid in TEAMS:
        team_ref(teams, uid)
    add(c, 'string', id='subs_rules', value='ten_from_eleven')
    stages = add(c, 'list', id='stages')
    stages.append(group_stage())
    stages.append(cup_stage(1, STGN_QF, 4, 4, 22, 'jun'))
    stages.append(cup_stage(2, STGN_SF, 2, 2, 26, 'jun'))
    stages.append(third_place_stage())
    stages.append(cup_stage(4, STGN_FINAL, 1, 1, 1, 'jul'))
    return c


def intl_file() -> ET._Element:
    # field set mirrors what the FM27 editor itself emitted for this exact definition
    # (GNCL_FM27_oracle.已验证.xml), so the file is already in canonical form.
    f = el('record')
    add(f, 'string', id='file_type', value='international')
    sud = add(f, 'record', id='season_update_day')
    add(sud, 'unsigned', id='id', value=1970300025)
    add(sud, 'integer', id='day_of_month', value=15)
    add(sud, 'string', id='month', value='jul')
    comps = add(f, 'list', id='cup_comps')
    comps.append(gncl_competition())
    add(f, 'integer', id='branch', value=0)
    add(f, 'string', id='version', value='1')
    add(f, 'string', id='PLgn', value='male')
    add(f, 'list', id='fixture_rules')
    add(f, 'list', id='discipline_rules')
    return f


def random_id(seed: str) -> int:
    h = 0
    for ch in seed:
        h = (h * 131 + ord(ch)) & 0x7FFFFFFF
    return 100000000 + h % 899999999


def db_row(prop: int, value, lang=False) -> ET._Element:
    r = el('record')
    add(r, 'integer', id='database_table_type', value=25)
    add(r, 'large', id='db_unique_id', value=U64)
    add(r, 'unsigned', id='property', value=prop)
    if isinstance(value, str):
        add(r, 'string', id='new_value', value=value)
    else:
        add(r, 'integer', id='new_value', value=value)
    add(r, 'integer', id='version', value=FM24_VERSION)
    add(r, 'integer', id='db_random_id', value=random_id(f'{prop}:{value}'))
    add(r, 'null', id='odvl')
    add(r, 'boolean', id='is_client_field', value='true')
    if lang:
        add(r, 'boolean', id='is_language_field', value='true')
    return r


def db_changes() -> ET._Element:
    lst = el('list', id='db_changes')
    addr = el('record')
    add(addr, 'integer', id='database_table_type', value=55)
    add(addr, 'large', id='db_unique_id', value=4294967297)
    add(addr, 'unsigned', id='property', value=prop_u32('ADDR'))
    rec = add(addr, 'record', id='new_value')
    add(rec, 'unsigned', id='id', value=1853322860)
    add(rec, 'integer', id='database_table_type', value=25)
    add(rec, 'integer', id='dcty', value=0)
    add(rec, 'large', id='db_unique_id', value=U64)
    add(addr, 'integer', id='version', value=FM24_VERSION)
    add(addr, 'integer', id='db_random_id', value=random_id('ADDR'))
    add(addr, 'boolean', id='is_client_field', value='true')
    lst.append(addr)

    lst.append(db_row(prop_u32('cnam'), 'Global Nations Challenge League', lang=True))
    lst.append(db_row(prop_u32('csnm'), 'GNCL', lang=True))
    lst.append(db_row(prop_u32('c3ln'), 'GNCL', lang=True))
    lst.append(db_row(prop_u32('crep'), 20))
    lst.append(db_row(prop_u32('dbty'), 6))
    return lst


def build(out: Path) -> None:
    root = el('record')
    add(root, 'list', id='verf')
    files = add(root, 'list', id='files')
    files.append(intl_file())
    add(root, 'string', id='description', value='GNCL for FM24: 32 national teams, 8 groups, QF/SF/3rd/Final (ported from FM27 GNCL_v7)')
    add(root, 'string', id='author', value='')
    add(root, 'string', id='orvs', value='')
    add(root, 'string', id='svvs', value=FM24_SAVE_VERSION)
    add(root, 'integer', id='version', value=FM24_VERSION)
    add(root, 'integer', id='rule_group_version', value=FM24_RULE_GROUP_VERSION)
    add(root, 'boolean', id='beta', value='false')
    add(root, 'integer', id='EDvb', value=1)
    add(root, 'string', id='EDfb', value='')
    add(root, 'integer', id='XSvC', value=38)
    add(root, 'string', id='EdBr', value=EDITOR_BUILD)
    dt = add(root, 'date', id='EdDt')
    dt.set('day', '7'); dt.set('month', '12'); dt.set('year', '2026'); dt.set('time', '1600')
    root.append(db_changes())

    ET.indent(root, space='\t')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(ET.tostring(root, encoding='utf-8', xml_declaration=False))
    print(f'wrote {out} ({out.stat().st_size:,} bytes)')


if __name__ == '__main__':
    build(OUT_DIR / 'GNCL_FM24_v1.xml')
