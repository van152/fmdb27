#!/usr/bin/env python3
"""Generate GNCL v3 from the basic-rules candidate.

What v3 fixes vs v2 / basic_candidate:
  * v2 dropped the entire group-stage definition (teams, number_teams,
    number_group_teams, schedule) -> editor reports "at least 2 teams must
    start from stage 1 group stage". v3 restores it from the v1 layout.
  * Keeps the good parts of basic_candidate: competition registered in
    international_rule_group.cup_comps, dbty=6 (international finals) written
    once, season_update_day = 15 jul.

Read-only input: editor data/GNCL_v2_basic_candidate.xml
Output: scratch/gncl/out/GNCL_v3.xml only.
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from lxml import etree as ET

SRC = Path(
    r"Y:/oak_/Documents/Sports Interactive/Football Manager 27/editor data/"
    r"GNCL_v2_basic_candidate.xml"
)
OUT = Path(r"<fm27-db>/scratch/gncl/out/GNCL_v3.xml")


def sub(parent: ET._Element, tag: str, **attrs) -> ET._Element:
    return ET.SubElement(parent, tag, **{k: str(v) for k, v in attrs.items()})


def build_group_stage(old_stage: ET._Element, team_records: list[ET._Element]) -> ET._Element:
    """Rebuild stage 0 with the full group-stage vocabulary from v1."""
    s = ET.Element("record")
    sub(s, "integer", id="index", value="0")
    sub(s, "string", id="type", value="group")
    sub(s, "string", id="subs_rules", value="ten_from_eleven")
    sub(s, "string", id="group_rules", value="use_seedings")
    sub(s, "string", id="group_name_type", value="letters")

    old_name = old_stage.find("record[@id='stage_name']")
    if old_name is not None:
        s.append(deepcopy(old_name))

    sub(s, "integer", id="number_groups", value="8")
    sub(s, "integer", id="number_teams", value="32")
    sub(s, "integer", id="number_group_teams", value="4")
    sub(s, "integer", id="number_rounds", value="1")
    sub(s, "string", id="priority", value="international")

    teams = sub(s, "list", id="teams")
    for i, team_ref in enumerate(team_records):
        rec = sub(teams, "record")
        sub(rec, "string", id="id", value="get_specific_team")
        rec.append(deepcopy(team_ref))
        sub(rec, "integer", id="seeding", value=str(i // 8))
        sub(rec, "string", id="sort_teams", value="random")

    sched = sub(s, "list", id="schedule")
    sch = sub(sched, "record")
    sub(sch, "string", id="check_clashes", value="none")
    sub(sch, "integer", id="number_dates", value="3")
    start = sub(sch, "record", id="start_date")
    sub(start, "unsigned", id="id", value="1937007732")
    sub(start, "integer", id="day_of_month", value="10")
    sub(start, "string", id="month", value="jun")
    sub(start, "integer", id="year", value="2000")
    sub(start, "integer", id="time", value="1500")
    end = sub(sch, "record", id="end_date")
    sub(end, "unsigned", id="id", value="1701733492")
    sub(end, "string", id="day_of_week", value="thu")
    sub(end, "integer", id="day_of_month", value="18")
    sub(end, "string", id="month", value="jun")
    sub(end, "integer", id="year", value="2000")
    match_days = sub(sch, "list", id="match_days")
    md = sub(match_days, "record")
    sub(md, "string", id="day_of_week", value="thu")
    sub(md, "integer", id="time", value="1500")

    sort_rules = sub(s, "list", id="sort_rules")
    for value in ("points", "goal_difference", "goals_for"):
        sub(sort_rules, "string", value=value)

    return s


def main() -> None:
    root = ET.parse(str(SRC)).getroot()
    cups = root.xpath(
        "./record[@id='international_rule_group']/list[@id='cup_comps']/record"
    )
    assert len(cups) == 1, f"expected 1 cup_comp, got {len(cups)}"
    cup = cups[0]

    team_refs = cup.xpath("./list[@id='teams']/record/record[@id='team']")
    assert len(team_refs) == 32, f"expected 32 teams, got {len(team_refs)}"

    stage_lists = cup.xpath("./list[@id='stages']")
    assert len(stage_lists) == 1, f"expected 1 stages list, got {len(stage_lists)}"
    stage_list = stage_lists[0]
    stages = stage_list.findall("record")
    assert len(stages) == 5, f"expected 5 stages, got {len(stages)}"

    new_group = build_group_stage(stages[0], team_refs)
    stage_list.replace(stages[0], new_group)

    ET.indent(root, space="\t")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=False))
    print(
        f"wrote {OUT} ({OUT.stat().st_size:,} bytes, "
        f"db_changes={len(root.xpath('./list[@id=\"db_changes\"]/record'))})"
    )


if __name__ == "__main__":
    main()
