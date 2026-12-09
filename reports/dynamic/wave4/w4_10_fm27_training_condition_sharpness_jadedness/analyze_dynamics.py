#!/usr/bin/env python3
"""Temporal dynamics of 9x i8 training accumulator across real-machine snapshots."""
import json, os
from collections import Counter, defaultdict
import numpy as np
import os
ROOT=os.environ.get("FM_DYNAMIC_ROOT", "."); OUT=ROOT+r"\wave4\w4_10_fm27_training_condition_sharpness_jadedness"
SNAPS={
 "w2_t0":ROOT+r"\captures\wave2_dynamic\clean_snap_t0",
 "w2_t1":ROOT+r"\captures\wave2_dynamic\clean_snap_t1",
 "w2_t30":ROOT+r"\captures\wave2_dynamic\clean_snap_t30",
 "w4_t0":ROOT+r"\captures\wave4_fm27\snap_t0",
 "w4_hook10":ROOT+r"\captures\wave4_fm27\snap_t_hook10",
 "w4_d243":ROOT+r"\captures\wave4_fm27\snap_t_d243",
}
CAT=["cat0_physical","cat1_GK","cat2_def_tac","cat3_def_tech","cat4_poss_tac","cat5_poss_tech","cat6_att_tac","cat7_att_tech","cat8_setpieces"]
def s8(x): return x-256 if x>=128 else x
def load(path):
    lst=json.load(open(os.path.join(path,"players_sample.json"),encoding="utf-8"))
    raw=open(os.path.join(path,"players_sample.bin"),"rb").read()
    d={}
    for r in lst:
        if r.get("shift",0)==0:
            o=r["bin_offset"]
            d[int(r["ptr"],16)]={"cats":np.array([s8(raw[o+0x1F4+i]) for i in range(9)],dtype=np.int16),
                "jade":np.int16(np.frombuffer(raw[o+0x25A:o+0x25C],dtype="<i2")[0]),
                "sharp":np.int16(np.frombuffer(raw[o+0x258:o+0x25A],dtype="<i2")[0]),
                "cond":np.uint16(np.frombuffer(raw[o+0x25C:o+0x25E],dtype="<u2")[0]),
                "ca":np.uint16(np.frombuffer(raw[o+0x264:o+0x266],dtype="<u2")[0]),
                "pos0":raw[o+0x150],"attrs":raw[o+0x15F:o+0x15F+54]}
    return d
S={k:load(v) for k,v in SNAPS.items()}
def matrix(k,order): return np.stack([S[k][p]["cats"] for p in order])

res={}
for (a,b,days) in [("w2_t0","w2_t1",8),("w2_t1","w2_t30",38),("w2_t0","w2_t30",46),
                   ("w4_t0","w4_hook10",16),("w4_hook10","w4_d243",17),("w4_t0","w4_d243",33)]:
    common=[p for p in S[a] if p in S[b]]
    A=matrix(a,common); B=matrix(b,common)
    D=B-A
    print(f"\n=== {a}->{b} ({days}d) n={len(common)} ===")
    e={"n":len(common),"days":days}
    for i,c in enumerate(CAT):
        d=D[:,i]
        dec=int((d<0).sum()); inc=int((d>0).sum()); ch=int((d!=0).sum())
        at50=int((A[:,i]==50).sum()); at50stay=int(((A[:,i]==50)&(B[:,i]==50)).sum())
        atn100=int((A[:,i]==-100).sum()); atn100stay=int(((A[:,i]==-100)&(B[:,i]==-100)).sum())
        print(f"  {c:14s} change:{ch:6d} ({100*ch/len(common):5.1f}%) +:{inc:6d} -:{dec:5d} "
              f"delta[min,max]=[{d.min()},{d.max()}] top:{Counter(d.tolist()).most_common(6)} "
              f"50->50 {at50stay}/{at50} -100->-100 {atn100stay}/{atn100}")
        e[c]={"change":ch,"inc":inc,"dec":dec,"dmin":int(d.min()),"dmax":int(d.max()),
              "delta_top":Counter(d.tolist()).most_common(12),
              "stay50":f"{at50stay}/{at50}","stayneg100":f"{atn100stay}/{atn100}"}
    # whole-vector weekly modes
    vc=Counter(map(tuple,D.tolist()))
    e["vector_top"]=[list(map(list,[k,str(v)])) for k,v in vc.most_common(12)]
    print("  vector delta top:", [(k,v) for k,v in vc.most_common(6)])
    res[f"{a}->{b}"]=e

# correlation of accumulator with age/CA/position and CONDITION block
print("\n=== correlations w4_t0 ===")
ps=list(S["w4_t0"]); A=matrix("w4_t0",ps)
ca=np.array([S["w4_t0"][p]["ca"] for p in ps]); jade=np.array([S["w4_t0"][p]["jade"] for p in ps])
sharp=np.array([S["w4_t0"][p]["sharp"] for p in ps]); cond=np.array([S["w4_t0"][p]["cond"] for p in ps])
res["corr"]={}
for i,c in enumerate(CAT):
    r=np.corrcoef(A[:,i],ca)[0,1]
    res["corr"][c]={"ca_pearson":round(float(r),4)}
    print(f"  {c:14s} corr(CA)={r:+.4f}  mean_by_CA_top={[round(float(A[:,i][ca==v].mean()),1) if (ca==v).sum()>10 else None for v in (50,100,150,200)]}")
print("  condition block ranges: sharp",sharp.min(),sharp.max(),"jade",jade.min(),jade.max(),"cond",cond.min(),cond.max())
res["cond_ranges"]={"sharp":[int(sharp.min()),int(sharp.max())],"jade":[int(jade.min()),int(jade.max())],"cond":[int(cond.min()),int(cond.max())]}
json.dump(res,open(os.path.join(OUT,"accumulator_dynamics.json"),"w",encoding="utf-8"),indent=1,ensure_ascii=False)
print("\nwrote accumulator_dynamics.json")
