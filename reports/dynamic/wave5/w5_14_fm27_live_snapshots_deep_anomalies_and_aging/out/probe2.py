#!/usr/bin/env python3
import json, struct
from pathlib import Path
import numpy as np
from collections import Counter
import os
ROOT = Path(os.environ.get("FM_DYNAMIC_ROOT", ".")); L,W = 1216,0x3C8
def load(cap,name):
    d=ROOT/"captures"/cap/name
    lst=json.loads((d/"players_sample.json").read_text()); raw=(d/"players_sample.bin").read_bytes()
    rows=[r for r in lst if r.get("shift",0)==0]
    M=np.empty((len(rows),L),dtype=np.uint8)
    for i,r in enumerate(rows): M[i]=np.frombuffer(raw[r["bin_offset"]:r["bin_offset"]+L],dtype=np.uint8)
    return {"M":M,"ptrs":[r["ptr"] for r in rows],"idx":{r["ptr"]:i for i,r in enumerate(rows)},"rows":rows}
def u16(M,o): return M[:,o].astype(int)|(M[:,o+1].astype(int)<<8)
def i16(M,o):
    v=u16(M,o); return np.where(v>=32768,v-65536,v)
def u64(M,o):
    v=np.zeros(len(M),dtype=np.uint64)
    for k in range(8): v|=M[:,o+k].astype(np.uint64)<<(8*k)
    return v
def u32(M,o): return (M[:,o].astype(np.int64)|(M[:,o+1].astype(np.int64)<<8)|(M[:,o+2].astype(np.int64)<<16)|(M[:,o+3].astype(np.int64)<<24))
def i32(M,o):
    v=u32(M,o); return np.where(v>=2**31,v-2**32,v)
pert={e["ptr"] for e in json.loads((ROOT/"captures/wave2_dynamic/perturbations_clean_results.json").read_text())}
w2=[load("wave2_dynamic",n) for n in ["clean_snap_t0","clean_snap_t1","clean_snap_t30"]]
w4=[load("wave4_fm27",n) for n in ["snap_t0","snap_t_hook10","snap_t_d243"]]
def com3(snaps,exc=()):
    com=[p for p in snaps[0]["ptrs"] if all(p in s["idx"] for s in snaps[1:]) and p not in exc]
    return [np.stack([s["M"][s["idx"][p]] for p in com]) for s in snaps],com
W2,_=com3(w2,pert); W4,_=com3(w4)

def show(Ms,label,fn,fmt="{}"):
    print(f"-- {label}")
    for i,M in enumerate(Ms):
        v=fn(M); print(f"  leg{i} {fmt.format(v) if not isinstance(v,(np.ndarray,list)) else ''} ", end="")
        if isinstance(v,np.ndarray):
            print(f"min={v.min()} max={v.max()} mean={v.mean():.2f} top={Counter(v.tolist()).most_common(4)}")
        else: print(v)

for Ms,lab in [(W2,"W2"),(W4,"W4")]:
    print(f"\n##### {lab}")
    show(Ms,"+0x118 u64 ptr",lambda M: u64(M,0x118))
    a,b,c=[u64(M,0x118) for M in Ms]
    print(f"  ptr 0->non0 leg0->1: {int(((a==0)&(b!=0)).sum())} nonzero->same leg1->2: {int(((b!=0)&(b==c)).sum())}/{int((b!=0).sum())} changed leg1->2: {int(((b!=0)&(b!=c)).sum())} zero->non0 leg1->2: {int(((b==0)&(c!=0)).sum())} non0->0: {int(((b!=0)&(c==0)).sum())}")
    nz=a[a!=0]; print(f"  t0 nonzero ptrs align16: {int((nz%16==0).sum())}/{len(nz)} range {hex(int(nz.min())) if len(nz) else '-'}..{hex(int(nz.max())) if len(nz) else '-'}")
    for o in (0x1FF,0x200,0x201):
        show(Ms,f"+0x{o:X} u16",lambda M,o=o: u16(M,o))
        show(Ms,f"+0x{o:X} u8",lambda M,o=o: M[:,o].astype(int))
    show(Ms,"+0x1C8 u8",lambda M: M[:,0x1C8].astype(int)); show(Ms,"+0x1C8 i8",lambda M: M[:,0x1C8].astype(np.int8).astype(int))
    show(Ms,"+0x220 u8",lambda M: M[:,0x220].astype(int))
    show(Ms,"+0x1D8 u8",lambda M: M[:,0x1D8].astype(int)); show(Ms,"+0x1D8 u16",lambda M: u16(M,0x1D8))
    show(Ms,"+0x1DA u8",lambda M: M[:,0x1DA].astype(int)); show(Ms,"+0x1DA u16",lambda M: u16(M,0x1DA))
    for o in (0x258,0x25A,0x25C):
        show(Ms,f"+0x{o:X} u16",lambda M,o=o: u16(M,o))
    show(Ms,"+0x028 u8",lambda M: M[:,0x28].astype(int))
    show(Ms,"+0x060 u64",lambda M: u64(M,0x60))
    show(Ms,"+0x068 u64",lambda M: u64(M,0x68))
    show(Ms,"+0x24C u32",lambda M: i32(M,0x24C))
    show(Ms,"+0x067 u8",lambda M: M[:,0x67].astype(int))
    # delta summaries for candidate counters (signed u8 wrap-aware via int8)
    for o,nm in [(0x200,"200u8"),(0x1C8,"1C8u8"),(0x220,"220u8")]:
        d01=Ms[1][:,o].astype(int)-Ms[0][:,o].astype(int); d12=Ms[2][:,o].astype(int)-Ms[1][:,o].astype(int); d02=Ms[2][:,o].astype(int)-Ms[0][:,o].astype(int)
        print(f"  delta {nm}: 01 mean={d01.mean():+.3f} top={Counter(d01.tolist()).most_common(4)} | 12 mean={d12.mean():+.3f} top={Counter(d12.tolist()).most_common(4)} | 02 mean={d02.mean():+.3f} top={Counter(d02.tolist()).most_common(4)}")

# correlation: +0x200 u8 delta vs days? +0x1C8 vs date doy? age?
ages = 2026-u16(W2[0],0x312)-np.where(210<(u16(W2[0],0x310)&0x1FF),1,0)
print("\nages range", ages.min(), ages.max(), Counter(ages.tolist()).most_common(3), "n>=32:", int((ages>=32).sum()), "n>=33:", int((ages>=33).sum()))
for o in (0x200,0x1C8,0x220,0x1D8):
    v=W2[0][:,o].astype(float)
    print(f" +0x{o:X} corr with age: {np.corrcoef(v,ages)[0,1]:+.3f}")

# FM24 t1 stride forensics
print("\n== FM24 t1 stride check ==")
FB=0x140000000
for pi in (0,1):
    d1=json.loads((ROOT/f"captures/wave4_fm24/fm24_pool{pi}_t1.json").read_text())
    raw=(ROOT/f"captures/wave4_fm24/fm24_pool{pi}_t1.bin").read_bytes()
    print(f"pool{pi}_t1 records[:3] =", d1["records"][:3])
    # search for known vtable bytes in first 3MB
    for vtname,vt in [("pool1_a","0x145a4e958"),("pool1_b","0x145c7e798"),("pool0_a","0x145a4c308")]:
        pat=struct.pack("<Q",int(vt,16)); idxs=[]; s=0
        while len(idxs)<3:
            j=raw.find(pat,s)
            if j<0: break
            idxs.append(j); s=j+1
        print(f"  {vtname} {vt}: occurrences(sample) {idxs[:3]} mod1024={[i%1024 for i in idxs[:3]]} mod8={[i%8 for i in idxs[:3]]}")
    offs=[r["bin_offset"] for r in d1["records"][:10]]
    print(f"  bin_offsets first10: {offs} stride diffs: {[offs[i+1]-offs[i] for i in range(9)]}")
    M=np.stack([np.frombuffer(raw[r['bin_offset']:r['bin_offset']+8],dtype=np.uint8) for r in d1['records'][:100]])
    print(f"  first-100 vt==recordfirst8 check bytes row0={M[0].tolist()}")

# age curve quick: pace/jumping by age W2 46d and W4 33d
ATTR=["crossing","dribbling","finishing","heading","long_shots","marking","off_the_ball","passing","penalty_taking","tackling","vision","handling","aerial_reach","command_of_area","communication","kicking","throwing","anticipation","decisions","one_on_ones","positioning","reflexes","first_touch","technique","left_foot","right_foot","flair","corners","teamwork","work_rate","long_throws","eccentricity","rushing_out","punching","acceleration","free_kicks","strength","stamina","pace","jumping_reach","leadership","dirtiness","balance","bravery","consistency","aggression","agility","important_matches","injury_proneness","versatility","natural_fitness","determination","composure","concentration"]
def attrs(M): return M[:,0x15F:0x15F+54].astype(int)  # pos15 @0x150 len15 -> attrs @0x15F
for Ms,lab,days in [(W2,"W2-46d",46),(W4,"W4-33d",33)]:
    A0,A1=attrs(Ms[0]),attrs(Ms[-1]); ag=2026-u16(Ms[0],0x312)-np.where(210<(u16(Ms[0],0x310)&0x1FF),1,0)
    print(f"\n== {lab} pace(38)/accel(34)/jump(39)/stamina(37) mean delta by age:")
    for a in range(28,37):
        m=ag==a
        if m.sum()<10: print(f" age{a} n={int(m.sum())}"); continue
        d=(A1[m]-A0[m]).mean(axis=0)
        print(f" age{a} n={int(m.sum())} pace={d[38]:+.3f} accel={d[34]:+.3f} jump={d[39]:+.3f} stam={d[37]:+.3f} str={d[36]:+.3f} agility={d[46]:+.3f}")
    # verify attr offset via corpus? check min/max
    print(f" attrs sanity min={A0.min()} max={A0.max()} leftfoot col24 median={np.median(A0[:,24])} rightfoot col25 median={np.median(A0[:,25])}")
    pos0=Ms[0][:,0x150].astype(int); best=np.argmax(Ms[0][:,0x150:0x15F].astype(int),axis=1)
    gk=best==0
    print(f" GK(argmax0) n={int(gk.sum())} pos0==20 n={int((pos0==20).sum())} both={int((gk&(pos0==20)).sum())}")
    for grp,mk in [("GK",gk),("OUT",~gk)]:
        m32=mk&(ag>=32); m28=mk&(ag>=28)&(ag<=31)
        d32=(A1[m32]-A0[m32]).mean(axis=0) if m32.sum() else None
        d28=(A1[m28]-A0[m28]).mean(axis=0) if m28.sum() else None
        print(f"  {grp} 28-31 pace={d28[38]:+.3f} jump={d28[39]:+.3f} | >=32 n={int(m32.sum())} pace={d32[38]:+.3f} accel={d32[34]:+.3f} jump={d32[39]:+.3f} stam={d32[37]:+.3f} reflex={d32[21]:+.3f} handling={d32[11]:+.3f}")
print("done")
