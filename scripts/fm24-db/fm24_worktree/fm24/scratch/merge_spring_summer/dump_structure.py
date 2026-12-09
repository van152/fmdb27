import io
import sys
import xml.etree.ElementTree as ET

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"

tree = ET.parse(PATH)
root = tree.getroot()

def val(e, tag="value"):
    return e.get(tag)

def child(e, tag):
    return e.find(tag)

def text_of(e):
    if e is None:
        return None
    return e.get("value")

def rec_id(e):
    return e.get("id")

def get_field(rec, fid, t=None):
    if rec is None:
        return None
    for c in rec:
        if c.tag in ("string", "integer", "boolean", "large", "unsigned", "record", "list", "null") and c.get("id") == fid:
            return c
    return None

def get_scalar(rec, fid):
    c = get_field(rec, fid)
    if c is None:
        return None
    return c.get("value")

def date_summary(rec):
    if rec is None:
        return None
    return {
        "day": get_scalar(rec, "day_of_month"),
        "month": get_scalar(rec, "month"),
        "year": get_scalar(rec, "year"),
        "time": get_scalar(rec, "time"),
    }

def stage_summary(st):
    sched = []
    for sr in st.findall("./list[@id='schedule']/record"):
        bps = []
        for bp in sr.findall("./list[@id='break_periods']/record"):
            bps.append({
                "start": date_summary(bp.find("record[@id='start_date']")),
                "end": date_summary(bp.find("record[@id='end_date']")),
                "start_fd": bp.find("record[@id='start_date_fixture_date']") is not None,
                "end_fd": bp.find("record[@id='end_date_fixture_date']") is not None,
                "allow_specified_date": get_scalar(bp, "allow_specified_date"),
                "block_postponed_matches": get_scalar(bp, "block_postponed_matches"),
            })
        sched.append({
            "check_clashes": get_scalar(sr, "check_clashes"),
            "number_dates": get_scalar(sr, "number_dates"),
            "start": date_summary(sr.find("record[@id='start_date']")),
            "end": date_summary(sr.find("record[@id='end_date']")),
            "match_days": [
                {"dow": get_scalar(md, "day_of_week"), "time": get_scalar(md, "time")}
                for md in sr.findall("./list[@id='match_days']/record")
            ],
            "break_periods": bps,
        })
    comp = st.find("record[@id='competition']")
    comp_dbid = None
    if comp is not None:
        comp_dbid = comp.find("integer[@id='DBID']")
        comp_dbid = comp_dbid.get("value") if comp_dbid is not None else None
    teams = st.find("list[@id='teams']")
    team_sources = []
    if teams is not None:
        for tr in teams.findall("record"):
            team_sources.append({
                "id": get_scalar(tr, "id"),
                "competition_dbid": (tr.find("record[@id='competition']/integer[@id='DBID']").get("value")
                                      if tr.find("record[@id='competition']/integer[@id='DBID']") is not None else None),
            })
    req = []
    for rr in st.findall("./list[@id='requirements']/record"):
        req.append({c.get("id"): c.get("value") for c in rr if c.get("id")})
    fate = []
    for fr in st.findall("./list[@id='fate_actions']/record"):
        fate.append({c.get("id"): (c.get("value") if c.get("value") is not None else "record") for c in fr if c.get("id")})
    return {
        "id": get_scalar(st, "id"),
        "index": get_scalar(st, "index"),
        "type": get_scalar(st, "type"),
        "description": get_scalar(st, "description"),
        "number_rounds": get_scalar(st, "number_rounds"),
        "number_teams": get_scalar(st, "number_teams"),
        "competition_dbid": comp_dbid,
        "teams": team_sources,
        "schedule": sched,
        "requirements": req,
        "fate_actions": fate,
    }

comps = []
for rec in root.iter("record"):
    ft = get_scalar(rec, "file_type")
    if ft not in ("comp", "nation"):
        continue
    dbid_el = rec.find("./record[@id='competition']/integer[@id='DBID']")
    if dbid_el is None:
        dbid_el = rec.find("integer[@id='DBID']")
    dbid = dbid_el.get("value") if dbid_el is not None else None
    stages = []
    for st in rec.findall("./list[@id='stages']/record"):
        stages.append(stage_summary(st))
    comps.append({
        "file_type": ft,
        "type": get_scalar(rec, "type"),
        "level": get_scalar(rec, "level"),
        "dbid": dbid,
        "date_range": {
            "start_month": get_scalar(rec.find("record[@id='date_range']"), "start_month"),
            "end_month": get_scalar(rec.find("record[@id='date_range']"), "end_month"),
            "start_offset": get_scalar(rec.find("record[@id='date_range']"), "start_year_offset"),
            "end_offset": get_scalar(rec.find("record[@id='date_range']"), "end_year_offset"),
        },
        "child_competitions": [x.get("value") for x in rec.findall("./list[@id='child_competitions']/integer")],
        "stages": stages,
        "description": get_scalar(rec, "description"),
    })

print("ROOT CHILDREN:", [(c.tag, c.get("id")) for c in root])
print("COMP RECORDS:", len(comps))
for i, c in enumerate(comps):
    if c["file_type"] == "comp":
        print("\n=== comp", i, "DBID", c["dbid"], "type", c["type"], "level", c["level"], "desc", c["description"])
        print("  date_range", c["date_range"], "children", c["child_competitions"])
        for st in c["stages"]:
            print("  STAGE", st["id"], "index", st["index"], "type", st["type"], "rounds", st["number_rounds"],
                  "teams", st["number_teams"], "compDBID", st["competition_dbid"], "desc", repr(st["description"]))
            for s in st["schedule"]:
                print("    sched dates", s["number_dates"], s["start"], "->", s["end"], "dow", s["match_days"],
                      "breaks", s["break_periods"])
            if st["requirements"]:
                print("    req", st["requirements"])
            if st["fate_actions"]:
                print("    fate", st["fate_actions"])

print("\n=== stage id occurrences ===")
for tag in root.iter():
    if tag.get("id") == "stage" or (tag.tag == "string" and tag.get("id") == "stage"):
        pass
