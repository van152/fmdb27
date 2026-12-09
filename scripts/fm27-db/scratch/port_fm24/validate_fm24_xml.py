#!/usr/bin/env python3
"""Schema-level validator for an FM24 editor XML, built from the FM24 editor's own format files.

Checks, in order of strength:
  1. every element `id` is a field the FM24 editor defines for comp/stage/team records
  2. enum-valued fields match either the inline enum in the format XML, or the values
     actually observed in FM24 XMLs that load (世界0.3.8.xml / 中国入欧洲.xml)
  3. database references resolve: team UIDs exist in the FM24 warehouse, comp UID is free
  4. structural sanity: stage indexes, team counts, match counts vs entrants

Exit codes: 0 = no blocking finding, 1 = blocking finding, 2 = argument/IO error.
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

from lxml import etree as ET

FORMAT = Path(r"<fm24-db>/fm24_worktree/fm24/resources_modding/comp editor/comp editor/format")
SCHEMA_FILES = [
    "rule group/basic international rules.xml",
    "rule group/basic international cup.xml",
    "rule group/basic international stage.xml",
    "rule group/advanced/stage.xml",
    "rule group/advanced/stage teams.xml",
    "rule group/advanced/advanced rules.xml",
    "rule group/advanced/comp.xml",
    "rule group/advanced/competitions.xml",
    "database/comp.xml",
    "database/team.xml",
]
REFERENCE_XMLS = [
    Path(r"Y:/oak_/Documents/Sports Interactive/Football Manager 2024/editor data/世界0.3.8.xml"),
    Path(r"Y:/oak_/Documents/Sports Interactive/Football Manager 2024/editor data/中国入欧洲.xml"),
]
WAREHOUSE = Path(r"<fm24-db>/scratch/t152/out/fm24_warehouse_v2.sqlite")

RECORD_IDS = {"competition", "team", "date", "stage_name", "new_value"}
LIST_IDS = {"files", "verf", "cup_comps", "teams", "stages", "sort_rules", "dates", "db_changes",
            "competitions", "requirements", "rounds"}
# envelope + database-change vocabulary, defined outside the rule-group files
OVERLOADED = {"id", "competition", "team", "stage", "type", "index", "description", "month",
              "info_1", "info_2", "seeding_method", "priority", "stadium_rules",
              "match_rules", "subs_rules", "group_rules", "reserve_type_1", "use_higher_team_type"}
ENVELOPE = {"XSvC", "EdBr", "EdDt", "EDvb", "EDfb", "orvs", "svvs", "beta",
            "rule_group_version", "description", "author", "version", "verf",
            "database_table_type", "db_unique_id", "property", "new_value", "db_random_id",
            "is_client_field", "is_language_field", "odvl", "dcty", "DBID", "Ttea", "Nnat", "stgn"}


def load_vocabulary():
    fields, enums = set(), {}
    for rel in SCHEMA_FILES:
        p = FORMAT / rel
        if not p.exists():
            continue
        for rec in ET.parse(p).iter("record"):
            name = None
            for f in rec.findall("flags"):
                if f.get("id") == "field":
                    name = f.get("value")
                    break
            if not name:
                continue
            fields.add(name)
            vals = set()
            for lst in rec.findall("list"):
                if lst.get("id") != "enum_values":
                    continue
                for ev in lst.findall("record"):
                    if ev.get("enum"):
                        vals.add(ev.get("enum"))
            if vals:
                bucket = enums.setdefault(name, [])
                if vals not in bucket:
                    bucket.append(vals)
    return fields, enums


def load_observed():
    seen = defaultdict(set)
    seen["__ids__"] = set()
    for p in REFERENCE_XMLS:
        if not p.exists():
            continue
        for e in ET.parse(p).getroot().iter():
            i, v = e.get("id"), e.get("value")
            if i:
                seen["__ids__"].add(i)
                if v is not None:
                    seen[i].add(v)
    return seen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("xml")
    ap.add_argument("--warehouse", default=str(WAREHOUSE))
    args = ap.parse_args()

    path = Path(args.xml)
    if not path.is_file():
        print(f"error: {path} not found", file=sys.stderr)
        return 2

    fields, enums = load_vocabulary()
    observed = load_observed()
    root = ET.parse(str(path)).getroot()

    blocking, warn, unchecked = [], [], []

    # 1. field names
    for e in root.iter():
        i = e.get("id")
        if not i or i in RECORD_IDS or i in LIST_IDS:
            continue
        if i not in fields and i not in ENVELOPE and i not in observed["__ids__"]:
            blocking.append(f"unknown field id <{e.tag} id=\"{i}\"> at {e.getparent().tag if hasattr(e,'getparent') else '?'}")

    # 2. enum values
    for e in root.iter():
        i, v = e.get("id"), e.get("value")
        if not i or v is None:
            continue
        if i in enums and i not in OVERLOADED and len(enums[i]) == 1:
            allowed = enums[i][0]
            if v and v not in allowed:
                blocking.append(f"enum {i}=\"{v}\" not in schema enum {sorted(allowed)[:6]}")
        elif i in ("file_type", "match_rules", "priority", "stadium_rules",
                   "subs_rules", "group_name_type", "group_rules", "reserve_type_1",
                   "use_higher_team_type", "month", "day_of_week"):
            if i in observed and v not in observed[i]:
                blocking.append(f"value {i}=\"{v}\" never seen in working FM24 XMLs {sorted(observed[i])[:5]}")
            elif i not in observed:
                unchecked.append(f"{i}=\"{v}\" (no FM24 reference sample)")

    # 2b. context-aware `type` (comp file type vs stage type)
    cmty = {"division","main_cup","league_cup","cup","super_cup","international_finals",
            "international_qualifiers","main_continental_international_finals",
            "main_continental_international_qualifiers","club_finals","other_division",
            "u23_international_finals","u22_international_finals","u21_international_finals",
            "u20_international_finals","u19_international_finals","u23_international_qualifiers",
            "u22_international_qualifiers","u21_international_qualifiers","u20_international_qualifiers",
            "u19_international_qualifiers","u18_international_qualifiers","club_champions_cup",
            "cup_winners_cup","all_stars_cup","reserve_division","u23_division","u22_division",
            "u21_division","u20_division","u19_division","u18_division","reserve_cup","u23_cup",
            "u22_cup","u21_cup","u20_cup","u19_cup","u18_cup","rivalry_cup","other_international_comp",
            "other_international_finals","friendly_comp","international_friendly",
            "international_friendly_finals","u18_club_finals","u19_club_finals","u20_club_finals",
            "u21_club_finals","u22_club_finals","u23_club_finals"}
    stage_types = {"league", "cup", "group", "third_place_playoff", "empty"}
    for rec in root.iter("record"):
        ft = rec.find('string[@id="file_type"]')
        if ft is not None and ft.get("value") == "comp":
            t = rec.find('string[@id="type"]')
            if t is not None and t.get("value") not in cmty:
                blocking.append(f"comp type \"{t.get('value')}\" not a valid FM24 competition type")
    for lst in root.iter("list"):
        if lst.get("id") != "stages":
            continue
        for st in lst.findall("record"):
            t = st.find('string[@id="type"]')
            if t is not None and t.get("value") not in stage_types:
                blocking.append(f"stage type \"{t.get('value')}\" not in {sorted(stage_types)}")

    # 3. references
    comp_dbid = root.find('.//list[@id="cup_comps"]/record/record[@id="competition"]/integer[@id="DBID"]')
    team_uids = [int(x.get("value")) for x in root.findall('.//list[@id="teams"]/record/record[@id="team"]/integer[@id="DBID"]')]
    if Path(args.warehouse).exists():
        con = sqlite3.connect(f"file:{args.warehouse}?immutable=1", uri=True)
        cur = con.cursor()
        missing = [u for u in team_uids if not cur.execute("select 1 from teams where uid=?", (u,)).fetchone()]
        if missing:
            blocking.append(f"team UIDs missing from FM24 database: {missing}")
        if comp_dbid is not None:
            cid = int(comp_dbid.get("value"))
            if cur.execute("select 1 from competitions where dbid=? or uid=?", (cid, cid)).fetchone():
                blocking.append(f"competition DBID {cid} already taken in FM24 database")
        con.close()
    else:
        warn.append("warehouse not found, reference checks skipped")

    # 4. structure
    stages = root.findall('.//list[@id="cup_comps"]/record/list[@id="stages"]/record')
    idx = [int(s.find('integer[@id="index"]').get("value")) for s in stages if s.find('integer[@id="index"]') is not None]
    if idx != sorted(idx) or len(set(idx)) != len(idx):
        blocking.append(f"stage indexes not unique/ascending: {idx}")
    nteams = root.find('.//list[@id="cup_comps"]/record/integer[@id="number_teams"]')
    if nteams is not None and len(team_uids) != int(nteams.get("value")):
        blocking.append(f"number_teams={nteams.get('value')} but {len(team_uids)} team records")
    for s in stages:
        ty = s.find('string[@id="type"]')
        nm = s.find('integer[@id="number_matches"]')
        ql = s.find('integer[@id="number_qualifying_teams"]')
        if ty is not None and ty.get("value") == "cup" and nm is not None and ql is not None:
            if int(ql.get("value")) != int(nm.get("value")):
                warn.append(f"cup stage matches={nm.get('value')} qualify={ql.get('value')} (expect qualify==matches)")
    group = [s for s in stages if s.find('string[@id="type"]') is not None and s.find('string[@id="type"]').get("value") == "group"]
    if group:
        g = group[0]
        ng = g.find('integer[@id="number_groups"]')
        nq = g.find('integer[@id="number_qualifying_teams"]')
        if ng is not None and nq is not None and int(nq.get("value")) != int(ng.get("value")):
            warn.append(f"group qualify={nq.get('value')} groups={ng.get('value')} (expect 1 per group)")

    print(f"{path.name}  {path.stat().st_size:,} B")
    print(f"fields={len(fields)}  inline-enums={len(enums)}  observed-fields={len(observed)}")
    print(f"teams={len(team_uids)}  stages={len(stages)}  comp_dbid={comp_dbid.get('value') if comp_dbid is not None else '-'}")
    print()
    for label, items in (("BLOCKING", blocking), ("WARN", warn), ("UNCHECKED", unchecked)):
        print(f"{label} ({len(items)})")
        for it in items:
            print("  -", it)
    return 1 if blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
