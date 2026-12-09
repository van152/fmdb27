#!/usr/bin/env python3
"""Verify recovered GRM predicates and corroborate target state through read-only broker."""
from __future__ import annotations
import argparse, json, random, struct, subprocess, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
BROKER=ROOT/"scripts"/"t25_live_broker.py"
sys.path.insert(0,str(HERE))
import reimpl_competition_rules as r


def model_checks():
    checks=[]
    def add(name, ok, detail): checks.append({"name":name,"pass":bool(ok),"detail":detail,"source":"model"})
    add("registration_window_exact_boundary",[r.registration_window_open(x) for x in (0,1,2,3)]==[False,False,True,False],"vfunc[17] RVA 0xE64600")
    add("foreign_rule_new_path_exhaustive_low_byte",[r.foreign_rule_class(0x604,x) for x in range(256)]==[4-int(((x&0xfe)==2) or x==1) for x in range(256)],"vfunc[20] new version path formula; all 256 byte values")
    add("foreign_rule_version_boundary",r.foreign_rule_class(0x603,0) is None and r.foreign_rule_class(0x604,0)==4,"threshold 0x604; legacy behavior intentionally unresolved")
    add("eu_gate_truth_table",[r.eu_quota_gate(a,b) for a in (False,True) for b in (0,1)]==[True,False,False,True],"vfunc[21] Boolean resolver summary")
    add("context_gate_truth_table",[r.registration_context_gate(a,b) for a in (0,1,2) for b in (0,1)]==[False,False,False,True,False,False],"vfunc[20] RVA 0xE648A0")
    add("flag_equals_two",[r.flag_equals_two(x) for x in range(4)]==[False,False,True,False],"vfunc[26] RVA 0xE648E0")
    rng=random.Random(0x35C0); ok=True
    for _ in range(5000):
        state,flag,version=rng.randrange(256),rng.randrange(256),rng.randrange(0x600,0x610)
        if r.registration_window_open(state)!=(state==2) or r.foreign_rule_class(version,flag)!=(None if version<0x604 else 4-int(((flag&0xfe)==2) or flag==1)):
            ok=False; break
    add("seeded_5000_model_cases",ok,"5,000 deterministic synthetic cases, explicitly not represented as live samples")
    return checks


def broker_read(pid:int, kind:str, address:int, size:int):
    cmd=[sys.executable,str(BROKER),"--pid",str(pid),kind,hex(address),str(size)]
    p=subprocess.run(cmd,text=True,capture_output=True,timeout=45)
    if p.returncode: raise RuntimeError(f"broker exit {p.returncode}: {p.stderr.strip()}")
    obj=json.loads(p.stdout)
    if "hex" not in obj: raise RuntimeError(obj.get("error","read failed"))
    return obj


def live_checks(pid:int, expected_base:str|None):
    # Each read uses t25_live_broker's serialized PROCESS_VM_READ-only channel.
    g=broker_read(pid,"read-rva",r.GRM_GLOBAL_RVA,8)
    ga=broker_read(pid,"read-rva",0x5883120,8)
    version=broker_read(pid,"read-rva",0x583BAAA,2)
    date=broker_read(pid,"read-rva",0x58268E0,4)
    flags={hex(x):broker_read(pid,"read-rva",x,1) for x in (0x5879198,0x58791D0,0x58791BC)}
    base=int(g["module_base"],16); ptr=struct.unpack("<Q",bytes.fromhex(g["hex"]))[0]
    alt=struct.unpack("<Q",bytes.fromhex(ga["hex"]))[0]
    vt=broker_read(pid,"read-va",ptr,8); vtable=struct.unpack("<Q",bytes.fromhex(vt["hex"]))[0]
    state=broker_read(pid,"read-va",ptr+0x29a,1); state_byte=bytes.fromhex(state["hex"])[0]
    live_version=struct.unpack("<H",bytes.fromhex(version["hex"]))[0]
    date_raw=struct.unpack("<I",bytes.fromhex(date["hex"]))[0]
    flag_values={int(k,16):bytes.fromhex(v["hex"])[0] for k,v in flags.items()}
    checks=[]
    def add(name,ok,detail):checks.append({"name":name,"pass":bool(ok),"detail":detail,"source":"live_read_only","pid":pid})
    add("live_target_pid",g["pid"]==pid,f"broker returned PID {g['pid']}")
    add("live_module_base",expected_base is None or base==int(expected_base,16),f"observed {base:#x}; requested {expected_base or 'any'}")
    add("live_grm_global_readable",ptr>0x10000,f"GRM pointer={ptr:#x}")
    add("live_grm_alias_matches",ptr==alt,f"global RVAs 0x586B6B0 and 0x5883120: {ptr:#x} / {alt:#x}")
    add("live_grm_vtable_matches",vtable==base+r.GRM_VTABLE_RVA,f"observed vtable={vtable:#x}, expected={base+r.GRM_VTABLE_RVA:#x}")
    add("live_registration_state_readable",len(state["hex"])==2,f"GRM+0x29A={state_byte}")
    add("live_rule_version_threshold",live_version>=0x604,f"0x583BAAA={live_version} (0x{live_version:x})")
    add("live_current_date_readable",date_raw!=0,f"0x58268E0={date_raw:#x}")
    add("live_registration_predicate_replay",r.registration_window_open(state_byte)==(state_byte==2),f"state==2 -> {r.registration_window_open(state_byte)} (predicate replay; no function invocation)")
    add("live_foreign_rule_formula_replay",r.foreign_rule_class(live_version,flag_values[0x5879198])==4-int(((flag_values[0x5879198]&0xfe)==2) or flag_values[0x5879198]==1),f"version={live_version}, flag={flag_values[0x5879198]}, replay={r.foreign_rule_class(live_version,flag_values[0x5879198])}; formula replay, not native call")
    add("live_rule_flag_reads",all(len(v["hex"])==2 for v in flags.values()),"read global bytes at 0x5879198/0x58791D0/0x58791BC")
    evidence={"pid":pid,"module_base":hex(base),"manager_ptr":hex(ptr),"alias_ptr":hex(alt),"vtable":hex(vtable),"manager_state_0x29a":state_byte,"rule_version":live_version,"current_date_raw":date_raw,"rule_flags":{hex(k):v for k,v in flag_values.items()},"access":"t25_live_broker.py PROCESS_VM_READ only"}
    return checks,evidence


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--pid",type=int,required=True);ap.add_argument("--live",action="store_true",help="perform read-only live checks");ap.add_argument("--expected-base",default="0x7ff9bede0000");ap.add_argument("--out",type=Path)
    a=ap.parse_args();checks=model_checks();evidence=None
    if a.live:
        try:
            lc,evidence=live_checks(a.pid,a.expected_base);checks.extend(lc)
        except Exception as ex:
            checks.append({"name":"live_pid_validation","pass":False,"detail":f"read-only broker error: {type(ex).__name__}: {ex}","source":"live_read_only","pid":a.pid})
    else:
        checks.append({"name":"live_pid_validation","pass":False,"detail":"--live not specified; no real-process validation performed","source":"live_read_only","pid":a.pid})
    passed=sum(c["pass"] for c in checks)
    result={"track":"t35_deep_competition_scheduler_and_rules_engine","build":26797085,"pid_requested":a.pid,"validation_scope":"recovered predicates + read-only live singleton/config corroboration; not full native engine execution","live_evidence":evidence,"checks":checks,"summary":{"passed":passed,"total":len(checks),"model_cases":5000,"live_checks":sum(c["source"]=="live_read_only" for c in checks)},"all_pass":all(c["pass"] for c in checks)}
    out=json.dumps(result,indent=2,ensure_ascii=False)+"\n"
    if a.out:a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(out,encoding="utf-8")
    print(out);return 0 if result["all_pass"] else 2
if __name__=="__main__":raise SystemExit(main())
