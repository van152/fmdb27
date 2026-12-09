#!/usr/bin/env python3
"""W4-10 empirical analysis of player+0x1F4..0x1FC and condition block
across wave1/wave2/wave4 real-machine snapshots. Read-only.
Writes snapshot_stats.json into this output dir."""
import json, struct, os
from collections import Counter, defaultdict
import numpy as np
import os
ROOT=os.environ.get("FM_DYNAMIC_ROOT", ".")
OUT=ROOT+r"\wave4\w4_10_fm27_training_condition_sharpness_jadedness"
SNAPS={
 "w1_t0":ROOT+r"\captures\wave1\live_snapshot",
 "w2_t0":ROOT+r"\captures\wave2_dynamic\clean_snap_t0",
 "w2_t1":ROOT+r"\captures\wave2_dynamic\clean_snap_t1",
 "w2_t30":ROOT+r"\captures\wave2_dynamic\clean_snap_t30",
 "w4_t0":ROOT+r"\captures\wave4_fm27\snap_t0",
 "w4_hook10":ROOT+r"\captures\wave4_fm27\snap_t_hook10",
 "w4_d243":ROOT+r"\captures\wave4_fm27\snap_t_d243",
}
CAT=["cat0_physical","cat1_GK","cat2_def_tac","cat3_def_tech","cat4_poss_tac","cat5_poss_tech","cat6_att_tac","cat7_att_tech","cat8_setpieces"]
def s8(x): return x-256 if x>=128 else x

def load(name,path):
    lst=json.load(open(os.path.join(path,"players_sample.json"),encoding="utf-8"))
    raw=open(os.path.join(path,"players_sample.bin"),"rb").read()
    meta=json.load(open(os.path.join(path,"meta.json"),encoding="utf-8"))
    byptr={}
    for r in lst:
        if r.get("shift",0)==0:
            byptr[int(r["ptr"],16)]=r["bin_offset"]
    return {"name":name,"lst":lst,"raw":raw,"byptr":byptr,"meta":meta}

def fields(s,p):
    o=s["byptr"][p]; b=s["raw"]
    cats=[s8(b[o+0x1F4+i]) for i in range(9)]
    return {
      "cats":cats,
      "intensity":s8(b[o+0x1F3]),
      "b1fd":s8(b[o+0x1FD]), "b1fe":b[o+0x1FE],
      "sharp":struct.unpack_from("<h",b,o+0x258)[0],
      "jade":struct.unpack_from("<h",b,o+0x25A)[0],
      "cond":struct.unpack_from("<H",b,o+0x25C)[0],
      "ca":struct.unpack_from("<H",b,o+0x264)[0],
      "pa":struct.unpack_from("<h",b,o+0x266)[0],
      "pos":list(b[o+0x150:o+0x15F]),
      "attrs":list(b[o+0x15F:o+0x15F+54]),
      "height":struct.unpack_from("<H",b,o+0x22E)[0],
      "byear":struct.unpack_from("<H",b,o+0x312)[0],
      "bdoy":struct.unpack_from("<H",b,o+0x310)[0]&0x1FF,
    }

res={}
snaps={k:load(k,v) for k,v in SNAPS.items()}
for k,s in snaps.items():
    ps=list(s["byptr"])
    cats=np.array([fields(s,p)["cats"] for p in ps],dtype=np.int16)
    print(f"\n=== {k}: n={len(ps)} date={s['meta'].get('current_date_str')} ===")
    st={}
    for i,c in enumerate(CAT):
        col=cats[:,i]
        cnt=Counter(col.tolist())
        st[c]={"min":int(col.min()),"max":int(col.max()),
               "n_neg100":int((col==-100).sum()),"n_50":int((col==50).sum()),
               "n_pos":int((col>0).sum()),"n_nonneg100":int((col>-100).sum()),
               "top10":cnt.most_common(10)}
        print(f"  {c:14s} range[{col.min():4d},{col.max():4d}] -100:{st[c]['n_neg100']:6d} 50:{st[c]['n_50']:5d} >0:{st[c]['n_pos']:6d} >-100:{st[c]['n_nonneg100']:6d} mode:{cnt.most_common(3)}")
    res[k]={"n":len(ps),"stats":st}
    # GK gating
    ff=[fields(s,p) for p in ps[:0]]  # placeholder
    # use full arrays
    pos=np.array([fields(s,p)["pos"][0] for p in ps])
    gk=cats[:,1]
    st["gk_gate"]={"pos0_lt14_n":int((pos<14).sum()),
                   "pos0_lt14_cat1_gt_neg100":int(((pos<14)&(gk>-100)).sum()),
                   "pos0_ge20_n":int((pos>=20).sum()),
                   "pos0_ge20_cat1_gt_neg100":int(((pos>=20)&(gk>-100)).sum())}
    print("  GK gate:",st["gk_gate"])
    res[k]["stats"].update(st.get("gk_gate",{}))
    # condition block
    conds=np.array([[fields(s,p)[x] for x in ("sharp","jade","cond","ca","pa")] for p in ps])
    res[k]["cond"]={"sharp_min":int(conds[:,0].min()),"sharp_max":int(conds[:,0].max()),
                    "jade_min":int(conds[:,1].min()),"jade_max":int(conds[:,1].max()),
                    "cond_min":int(conds[:,2].min()),"cond_max":int(conds[:,2].max())}

json.dump(res,open(os.path.join(OUT,"snapshot_stats.json"),"w",encoding="utf-8"),indent=1,ensure_ascii=False)
print("\nwrote snapshot_stats.json")
