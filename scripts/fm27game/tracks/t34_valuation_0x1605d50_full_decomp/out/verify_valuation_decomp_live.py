#!/usr/bin/env python3
"""Read-only live audit of the partial 0x1605D50 reconstruction.

Connects only through t25_live_broker (PROCESS_VM_READ); no writes, debugger,
thread suspension, or full-process dump. The formula candidate intentionally
reuses the previously disclosed calibrated heuristic; it is NOT an exact
replica. Reports R² and MAE against stored transfer value and separates that
failed/incomplete check from static and live-read checks.
"""
from __future__ import annotations
import json, math, struct, sys, time, statistics
from pathlib import Path
from collections import Counter
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import t25_live_broker as broker
OUT = Path(__file__).resolve().with_name("verify_result.json")
PID = 29412
N = 32881
NOT_FOR_SALE = 300_000_000
THRESHOLD, WINDOW = 250001, 25000

def age_of(dob, date):
    if not dob: return None
    y, d = (dob >> 16) & 0xffff, dob & 0x1ff
    cy, cd = (date >> 16) & 0xffff, date & 0x1ff
    a = cy-y-(cd < d)
    return a if 0 < a < 60 else None

def candidate(ca, age, pos, rep, wage):
    # Explicitly exploratory: calibrated scale / inferred multipliers from T27.
    if ca <= 0: return 0.0
    rm = 1.55 if rep >= 150 else (1.25 if rep >= 80 else 1.05)
    am = 1.0
    if age is not None:
        am = min(1.35,max(.75,1+(30-age)*.025)) if age <= 34 else max(.5,1-(age-34)*.03)
    pf = 1.1 if pos in (10,20) else 1.05 if pos in (30,40) else 1.15 if pos == 50 else 1.0
    return ca * 22000.0 * rm * am * pf * (1.0 + min(max(wage,0),40000)*.00004)

def signed_i32(v):
    v &= 0xffffffff
    return v if v < 0x80000000 else v-0x100000000

def clamp(calc,current):
    calc=signed_i32(calc); current=signed_i32(current)
    edx=current
    small = edx < THRESHOLD
    if edx >= THRESHOLD: edx=calc
    r8=signed_i32(calc+WINDOW)
    if small and edx <= r8: return current
    if edx <= r8: calc=edx
    return calc

def hysteresis_self_test():
    cases=[(100000,110000,110000),(100000,125000,125000),(100000,125001,100000),(100000,250000,100000),(100000,250001,100000),(100000,-1,-1),(-100000,0,-100000)]
    return all(clamp(calc,current)==expected for calc,current,expected in cases),len(cases)

def metric(pairs):
    if not pairs: return {"n":0,"r2":None,"mae":None,"pearson_r":None}
    xs=[x for x,y in pairs]; ys=[y for x,y in pairs]
    mx,my=statistics.mean(xs),statistics.mean(ys)
    ss_tot=sum((y-my)**2 for y in ys)
    ss_res=sum((y-x)**2 for x,y in pairs)
    den=math.sqrt(sum((x-mx)**2 for x in xs)*sum((y-my)**2 for y in ys))
    r=sum((x-mx)*(y-my) for x,y in pairs)/den if den else None
    return {"n":len(pairs),"r2":round(1-ss_res/ss_tot,6) if ss_tot else None,"mae":round(sum(abs(x-y) for x,y in pairs)/len(pairs),2),"pearson_r":round(r,6) if r is not None else None}

def main():
    start=time.time(); rows=[]; unread=0; ids=[]; lock=broker.FileLock(broker.LOCK_PATH)
    with lock:
        pid,mod,profile,mem=broker.connect_fm(PID)
        try:
            base=mod.base
            date=broker.read_u32(mem,base+int(profile["current_date"])) or 0
            pair=mem.read_bytes(base+int(profile["arrays"]["players"]),16)
            begin,end=struct.unpack('<QQ',pair); count=(end-begin)//8
            ptrbytes=mem.read_bytes(begin,count*8)
            ptrs=struct.unpack(f'<{count}Q',ptrbytes)
            step=max(1,count//N); indices=list(range(0,count,step))[:N]
            for i in indices:
                p=ptrs[i]
                if not broker.valid_ptr(p): unread+=1; continue
                raw=mem.read_bytes(p,0x438)
                if not raw or len(raw)<0x438: unread+=1; continue
                vt=struct.unpack_from('<Q',raw,0)[0]
                ca=struct.unpack_from('<H',raw,0x264)[0]
                pa=struct.unpack_from('<h',raw,0x266)[0]
                dob=struct.unpack_from('<I',raw,0x310)[0]
                pos=raw[0x150]
                work=struct.unpack_from('<i',raw,0x1f4)[0]
                actual=struct.unpack_from('<i',raw,0x234)[0]
                rep=struct.unpack_from('<I',raw,0x1c8)[0]
                if rep>10000: rep=0
                shift=0x160 if vt==base+0x50EAAF8 else 0
                cp=struct.unpack_from('<Q',raw,0x330+shift)[0] if 0x330+shift+8<=len(raw) else 0
                wage=0
                if broker.valid_ptr(cp):
                    cr=mem.read_bytes(cp,0xC8)
                    if cr and len(cr)>=0x24: wage=struct.unpack_from('<i',cr,0x20)[0]
                age=age_of(dob,date)
                pred=candidate(ca,age,pos,rep,wage)
                rows.append({"array_index":i,"ca":ca,"pa":pa,"age":age,"position":pos,"reputation_raw":rep,"wage":wage,"working_value":work,"transfer_value":actual,"prediction_candidate":round(pred,2)})
        finally: mem.close()
    usable=[r for r in rows if 0<r['transfer_value']<NOT_FOR_SALE and 1<=r['ca']<=200 and r['age'] is not None]
    pairs=[(r['prediction_candidate'],r['transfer_value']) for r in usable]
    working_usable=[r for r in rows if 0<r['working_value']<NOT_FOR_SALE and 0<r['transfer_value']<NOT_FOR_SALE]
    working_metric=metric([(r['working_value'],r['transfer_value']) for r in working_usable])
    clamp_rows=[r for r in rows if 0<=r['working_value']<NOT_FOR_SALE and 0<=r['transfer_value']<NOT_FOR_SALE]
    top30=sorted((dict(r,absolute_error=round(abs(r['prediction_candidate']-r['transfer_value']),2),relative_error=round(abs(r['prediction_candidate']-r['transfer_value'])/r['transfer_value'],6)) for r in usable if r['transfer_value']>0),key=lambda x:x['absolute_error'],reverse=True)[:30]
    clamp_consistent=sum(clamp(r['working_value'],r['transfer_value'])==r['transfer_value'] for r in clamp_rows)
    hysteresis_ok,hysteresis_n=hysteresis_self_test()
    checks=[
      {"id":"live_pid_build_date","passed":pid==PID and mod.base>0 and date==0x07eb0131,"observed":{"pid":pid,"module_base":hex(mod.base),"date_raw":hex(date)}},
      {"id":"sample_2000_plus","passed":len(rows)>=2000 and unread==0,"observed":{"requested":N,"read":len(rows),"unreadable":unread,"population":count}},
      {"id":"hysteresis_primitive_self_test","passed":hysteresis_ok,"observed":{"cases":hysteresis_n,"status":"passed against assembly-derived signed-i32 semantics"},"note":"A single live snapshot is not a valid oracle for a stateful hysteresis update; snapshot consistency is reported separately, not treated as correctness."},
      {"id":"full_formula_decomp","passed":False,"observed":"Main function has 39,210 instructions/2,184 calls; age/contract/reputation/nationality/form stages are not symbolically closed."},
      {"id":"prediction_accuracy_r2","passed":False,"observed":metric(pairs),"acceptance":"R² >= 0.80 on >= 5000 valid non-sentinel samples; candidate remains a disclosed calibrated heuristic."}
    ]
    result={"all_pass":all(c['passed'] for c in checks),"checks":checks,"summary":{"total":len(checks),"passed":sum(c['passed'] for c in checks),"failed":sum(not c['passed'] for c in checks)},"meta":{"timestamp_utc":time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),"pid":pid,"build":"Steam 26797085","module_base":hex(mod.base),"permissions":"read-only via t25_live_broker","sample_requested":N,"sample_read":len(rows),"unreadable":unread,"population":count,"elapsed_seconds":round(time.time()-start,2)},"accuracy":metric(pairs),"working_field_diagnostic":working_metric,"sample_counts":{"eligible_for_accuracy":len(usable),"positive_working_and_stored":len(working_usable),"not_for_sale":sum(r['transfer_value']==NOT_FOR_SALE for r in rows),"clamp_snapshot_n":len(clamp_rows),"clamp_snapshot_consistent":clamp_consistent,"clamp_snapshot_rate":round(clamp_consistent/len(clamp_rows),6) if clamp_rows else None},"formula_candidate":{"kind":"exploratory heuristic; not an exact replica","scale":22000,"scale_status":"previously disclosed as calibrated, not derived from binary","features":"CA, inferred reputation band, invented piecewise age heuristic, position heuristic, wage heuristic","limitation":"This candidate is retained only to quantify the gap and must not be treated as recovered game logic."},"records_preview":rows[:10],"top30_absolute_error_samples":top30}
    OUT.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
