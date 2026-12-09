#!/usr/bin/env python3
"""Read-only live checks for T34-07. Target PID is explicitly 29412.
Uses only t25_live_broker's read-only process API and emits verify_result.json.
No debugger, writes, thread control or process dump are used.
"""
from __future__ import annotations
import json, math, struct, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID = 29412
OUT = Path(__file__).resolve().with_name("verify_result.json")
TABLE_RVA = 0x04FC9400
EXPECTED = ((.470,.150,.080,.040,.030,.020,.010),(.500,.160,.089,.048,.037,.026,.015),
            (.510,.170,.098,.056,.044,.032,.020),(.520,.180,.107,.064,.051,.038,.025),
            (.525,.190,.116,.072,.058,.044,.030),(.530,.200,.125,.080,.065,.050,.035))

def main() -> int:
    checks=[]
    def add(name, passed, detail):
        checks.append({"name":name,"passed":bool(passed),"detail":detail})
    data={"timestamp":time.strftime("%Y-%m-%d %H:%M:%S"),"pid":PID,
          "module":"game_plugin.dll","safety":"read-only broker ReadProcessMemory; no debugger/write/dump",
          "anchors_rva":{"men_containers":"0x587B960","women_containers":"0x587B978",
              "rank_weight_table":"0x04FC9400","fifa_update":"0x02BE9990",
              "weight_helper":"0x02BEAA50"}}
    try:
        with FileLock(LOCK_PATH):
            pid,mod,prof,mem=connect_fm(PID); base=mod.base
            def read(addr,n):
                b=mem.read_bytes(addr,n)
                if not b or len(b)!=n: raise RuntimeError(f"read failed at {addr:#x} len={n}")
                return b
            def q(addr): return struct.unpack("<Q",read(addr,8))[0]
            sets={}; stats={}
            for label, ptr_rva, wanted_gid in (("men",0x587B960,0),("women",0x587B978,1)):
                begin=q(base+ptr_rva); end=q(base+ptr_rva+8)
                if not begin or end<begin or (end-begin)%8: raise RuntimeError(f"invalid {label} vector bounds")
                count=(end-begin)//8; ids=set(); valid=0; active=0; positives=0; bad=0; vals=[]
                for i in range(count):
                    team=q(begin+8*i)
                    raw=read(team,0x1c0)
                    # Global men/women vectors contain the container objects;
                    # native rank routine chooses internal array then +0xb9 gid.
                    state=raw
                    gid=state[0xb9]
                    ids.add(gid)
                    arr=q(team+0x170)
                    if not arr: arr=q(team+0xD8)
                    if not arr: bad+=1; continue
                    rec=q(arr+0x108+8*gid)
                    if not rec: bad+=1; continue
                    rb=read(rec,0x880)
                    pts=struct.unpack_from("<f",rb,0x274)[0]
                    flag=rb[0x87f]
                    if not math.isfinite(pts) or pts<0: bad+=1; continue
                    valid+=1; active+=flag==1; positives+=pts>0; vals.append(pts)
                sets[label]=ids
                stats[label]={"container_count":count,"records_read":valid,"active_flag_1":active,
                    "positive_points":positives,"bad_or_unavailable":bad,"gender_index_values":sorted(ids),
                    "points_min":min(vals) if vals else None,"points_max":max(vals) if vals else None}
                add(label+"_container_count_251",count==251,f"count={count}")
                add(label+"_gender_index",ids=={wanted_gid},f"observed={sorted(ids)} expected={[wanted_gid]}")
                add(label+"_record_sanity",valid>=200 and active>=180 and bad==0,
                    f"records={valid}, active={active}, bad={bad}")
            add("men_women_gender_split",sets.get("men")=={0} and sets.get("women")=={1},
                f"men={sorted(sets.get('men',set()))}, women={sorted(sets.get('women',set()))}")
            raw=read(base+TABLE_RVA,6*28)
            observed=[]
            for row in range(6):
                vals=struct.unpack_from("<7f",raw,row*28)
                observed.append(vals)
            table_ok=all(abs(observed[r][c]-EXPECTED[r][c])<1e-6 for r in range(6) for c in range(7))
            add("fifa_weight_table_6x7",table_ok,"live table matches decoded 6x7 float values" if table_ok else "live values differ")
            data["live_stats"]=stats
            data["weight_table_first_7_columns"]=[list(r) for r in observed]
            data["module_base"]=hex(base)
            mem.close()
    except Exception as exc:
        add("live_read_completed",False,f"{type(exc).__name__}: {exc}")
    passed=sum(c["passed"] for c in checks); total=len(checks)
    data.update({"all_pass":passed==total and total>0,"checks":checks,
                 "summary":{"total":total,"passed":passed,"failed":total-passed}})
    OUT.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps(data["summary"],ensure_ascii=False))
    return 0 if data["all_pass"] else 1
if __name__=="__main__": raise SystemExit(main())
