#!/usr/bin/env python3
"""Conservative T30 artifact audit. Uses archived read-only results, no memory writes."""
from __future__ import annotations
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
checks=[]
def add(name, ok, detail): checks.append({"name":name,"status":"PASS" if ok else "FAIL","detail":detail})
role=json.loads((ROOT/"tracks/t28_live_role_registry_539_dump/out/verify_result.json").read_text(encoding="utf-8"))
atlas=json.loads((ROOT/"tracks/t29_kits_cities_names_history_pools_atlas/out/verify_result.json").read_text(encoding="utf-8"))
single=json.loads((ROOT/"tracks/t25_live_singletons_pools/out/verify_result.json").read_text(encoding="utf-8"))
qme_done=(ROOT/"tracks/t28_qme_quick_match_engine_decomp/out/DONE.md").is_file()
for f in ("REPORT.md","audit_fix_summary.json","verify_t30_audit_live.py","DONE.md"):
    add("deliverable:"+f,(OUT/f).is_file(),str(OUT/f))
role_live=[c for c in role.get("checks",[]) if c.get("live")]
role_bad=[c for c in role_live if c.get("status") in ("FAIL","WARN")]
add("role_registry_live_pid_29412",role.get("target_pid")==29412 and bool(role_live),f"pid={role.get('target_pid')}; live bad checks={[c.get('name') for c in role_bad]}")
atlas_failed=[p.get("name") for p in atlas.get("pools",[]) if p.get("pass") is False]
add("atlas_live_pid_29412",atlas.get("meta",{}).get("pid")==29412 and not atlas_failed,f"pid={atlas.get('meta',{}).get('pid')}; failed pools={atlas_failed}")
add("t25_singletons_read_only",single.get("all_pass") is True and single.get("summary",{}).get("failed")==0,f"{single.get('summary')}")
add("qme_done",qme_done,"DONE.md present" if qme_done else "DONE.md missing")
result={"all_pass":all(c["status"]=="PASS" for c in checks),"checks":checks,"summary":{"total":len(checks),"passed":sum(c["status"]=="PASS" for c in checks),"failed":sum(c["status"]!="PASS" for c in checks)}}
(OUT/"verify_result.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
print(json.dumps(result["summary"],indent=2))
