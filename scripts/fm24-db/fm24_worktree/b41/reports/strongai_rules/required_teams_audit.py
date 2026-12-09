#!/usr/bin/env python3
"""Corpus audit for required_teams/fallback semantics; read-only."""
from __future__ import annotations
from collections import Counter
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(r"D:\tmp\fm24\resources_modding\comp editor\comp editor\basic comps")
OUT = Path(__file__).resolve().parent / "reports"

def parse_record(rec):
    d={}
    for e in rec:
        if not e.get("id"): continue
        v=e.get("value")
        if e.tag=="boolean" and v in ("true","false"): v=(v=="true")
        elif v is not None:
            try: v=int(v,10)
            except ValueError: pass
        d[e.get("id")]=v
    return d

def iv(row,key):
    try:return int(row.get(key))
    except (TypeError,ValueError):return None

def main():
    rows=[]; files=[]
    for path in sorted(ROOT.glob("*.xml")):
        if path.name.lower()=="config.xml": continue
        root=ET.parse(path).getroot()
        rg=root.find("./record[@id='rule_group']")
        if rg is None: continue
        nation=next((int(e.get("value")) for e in rg.findall("./integer[@id='nation']")),None)
        req=rg.find("./list[@id='required_teams']")
        leagues={}
        for name in ("league_comps","secondary_league_comps"):
            for item in rg.findall(f"./list[@id='{name}']/record"):
                d=parse_record(item); cid=d.get("competition")
                if cid is not None: leagues.setdefault(cid,[]).append({"section":name,**d})
        n=0
        if req is not None:
            for rec in req.findall("./record"):
                d=parse_record(rec); d.update({"country_file":path.name,"country_nation":nation})
                d["league_matches"]=leagues.get(d.get("competition"),[])
                mn,mx,bk=iv(d,"minimum_number_teams"),iv(d,"maximum_number_teams"),iv(d,"backup_teams")
                if mn is None or mx is None: cls="missing"
                elif mx<0: cls="minimum_only_or_sentinel"
                elif mn==mx: cls="fixed"
                elif mn<mx: cls="range"
                else: cls="inverted_nonnegative"
                d["shape_class"]=cls; d["backup_positive"]=bk is not None and bk>0
                d["range_dynamic"]=cls in {"range","minimum_only_or_sentinel"}
                d["use_min_or_max_bool"]=d.get("use_min_or_max") is True
                d["league_comp_count"]=len(d["league_matches"])
                if len(d["league_matches"])==1:
                    d["league_min"]=iv(d["league_matches"][0],"minimum_number_teams")
                    d["league_max"]=iv(d["league_matches"][0],"maximum_number_teams")
                else:d["league_min"]=d["league_max"]=None
                rows.append(d);n+=1
        files.append({"file":path.name,"nation":nation,"required_teams":n,
                      "league_comps":sum(len(rg.findall(f"./list[@id='{x}']/record"))
                                         for x in ("league_comps","secondary_league_comps")),
                      "cup_comps":len(rg.findall("./list[@id='cup_comps']/record"))})
    shapes=Counter(r["shape_class"] for r in rows)
    maxima=Counter(str(r.get("maximum_number_teams","<missing>")) for r in rows)
    backup=Counter(str(r.get("backup_teams","<missing>")) for r in rows)
    flags=Counter()
    for r in rows:
        if r["range_dynamic"]:
            flags["dynamic_total"]+=1
            flags["dynamic_backup_positive" if r["backup_positive"] else "dynamic_backup_not_positive"]+=1
        if r["shape_class"]=="minimum_only_or_sentinel":
            flags["max_negative"]+=1
            flags["max_negative_backup_positive" if r["backup_positive"] else "max_negative_backup_not_positive"]+=1
        if r["shape_class"]=="range":
            flags["range"]+=1
            flags["range_backup_positive" if r["backup_positive"] else "range_backup_not_positive"]+=1
        if r["use_min_or_max_bool"]: flags["use_min_or_max_true"]+=1
        if r["league_comp_count"]==1:
            mn,mx,a,b=iv(r,"minimum_number_teams"),iv(r,"maximum_number_teams"),r["league_min"],r["league_max"]
            if mn is not None and mx is not None and a is not None and b is not None:
                if mn==a and mx==b: flags["required_equals_league_range"]+=1
                elif mx<0: flags["required_max_negative_league_comp_has_range"]+=1
                else: flags["required_league_range_differs"]+=1
                if mn==0 and mx==0:
                    flags["required_zero_zero_semantics_unknown"]+=1
                elif mx<0:
                    if a>=mn: flags["min_only_league_meets_min"]+=1
                    else: flags["min_only_league_below_min"]+=1
                elif r["use_min_or_max_bool"]:
                    if a==b and a in (mn,mx): flags["endpoint_constraint_ok"]+=1
                    else: flags["endpoint_constraint_review"]+=1
                else:
                    if a>=mn and b<=mx: flags["league_range_contained_in_required_range"]+=1
                    else: flags["league_range_outside_required_range"]+=1
    def sample(pred,limit=25):
        keys=("country_file","competition","minimum_number_teams","maximum_number_teams",
              "backup_teams","use_min_or_max","next_season","ignore_minor_teams",
              "league_comp_count","league_min","league_max")
        return [{k:r.get(k) for k in keys} for r in rows if pred(r)][:limit]
    examples={}
    for cls in ("minimum_only_or_sentinel","range","fixed","inverted_nonnegative"):
        examples[cls]=sample(lambda r:r["shape_class"]==cls,12)
    examples["dynamic_backup_positive"]=sample(lambda r:r["range_dynamic"] and r["backup_positive"])
    examples["dynamic_backup_not_positive"]=sample(lambda r:r["range_dynamic"] and not r["backup_positive"])
    interpretation={
        "range_differences_within_allowed_bounds": max(0, flags["league_range_contained_in_required_range"]-flags["required_equals_league_range"]),
        "endpoint_only_cases_accepted": flags["endpoint_constraint_ok"],
        "ordinary_range_cases_outside": flags["league_range_outside_required_range"],
        "minimum_only_cases_meeting_minimum": flags["min_only_league_meets_min"],
        "minimum_only_cases_below_minimum": flags["min_only_league_below_min"],
    }
    summary={
        "title":"required_teams and fallback_teams evidence audit",
        "source_files":len(files),"required_teams_rows":len(rows),
        "shape_counts":dict(shapes),"maximum_number_teams_values":dict(maxima.most_common()),
        "backup_teams_values":dict(backup.most_common()),"cross_flags":dict(flags),
        "interpretation":interpretation,
        "per_file":files,"examples":examples,
        "notes":[
            "Read-only observations of official basic-comps XML.",
            "Advanced required-teams schema: if maximum exceeds minimum, any value in range is acceptable; if only minimum is set, it must meet the minimum.",
            "The executable explicitly emits an error for changing-size divisions lacking a backup-team count.",
            "The raw -1 value is not treated as an ordinary maximum; its exact engine semantics remain unproven by this audit.",
            "A populated backup count does not alone prove the next-season roster outcome."
        ],
        "rows":rows}
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"required_teams_audit.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    md=["# required_teams / Fallback Teams 证据审计","",
        f"- 国家样本：{len(files)}",f"- required_teams 记录：{len(rows)}","",
        "## 结构分布","","| 结构 | 条数 |","| --- | ---: |"]
    md.extend(f"| {k} | {v} |" for k,v in shapes.most_common())
    md += ["","## 交叉统计","","| 指标 | 条数 |","| --- | ---: |"]
    md.extend(f"| {k} | {v} |" for k,v in flags.items())
    md += ["","## 规则交叉解读","",
           "国家级 required_teams 与具体 league_comps 的 min/max 不要求逐字段完全相等：",
           f"- {interpretation['range_differences_within_allowed_bounds']} 条人数范围虽然不相等，但仍落在国家允许范围内。",
           f"- {interpretation['endpoint_only_cases_accepted']} 条 use_min_or_max 端点约束符合最小/最大端点。",
           f"- 仅 {interpretation['ordinary_range_cases_outside']} 条普通范围超出国家范围；另有 {interpretation['minimum_only_cases_below_minimum']} 条 min-only 候选低于最小人数。",
           f"- {interpretation['minimum_only_cases_meeting_minimum']} 条 min-only 候选满足最小人数。",
           "以上超界只作为静态 review，不等于已经证明游戏文件无效。",
           "","## maximum_number_teams 分布",""]
    md.extend(f"- {k}: {v}" for k,v in maxima.most_common(20))
    md += ["","## backup_teams 分布",""]
    md.extend(f"- {k}: {v}" for k,v in backup.most_common(20))
    md += ["","## 动态范围且有备用球队的样本","","| 国家 | competition | min | max | backup | use_min_or_max |",
           "| --- | ---: | ---: | ---: | ---: | --- |"]
    for r in examples["dynamic_backup_positive"]:
        md.append(f"| {r['country_file']} | {r['competition']} | {r['minimum_number_teams']} | {r['maximum_number_teams']} | {r['backup_teams']} | {r['use_min_or_max']} |")
    md += ["","## 解释边界",""]
    md.extend("- "+x for x in summary["notes"])
    (OUT/"REQUIRED_TEAMS_AUDIT.md").write_text("\n".join(md)+"\n",encoding="utf-8")
    print(json.dumps({k:summary[k] for k in ("source_files","required_teams_rows","shape_counts","cross_flags")},ensure_ascii=False,indent=2))

if __name__=="__main__": main()
