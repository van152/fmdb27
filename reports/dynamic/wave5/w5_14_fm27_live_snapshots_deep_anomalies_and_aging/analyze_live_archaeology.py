#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""W5-14 FM27/FM24 全量真机快照深度考古.

Reads (never writes gamememory):
  captures/wave1/live_snapshot (d099), captures/wave2_dynamic/clean_snap_t0|t1|t30 (d210->d218->d256),
  captures/wave4_fm27/snap_t0|snap_t_hook10|snap_t_d243 (d210->d226->d243),
  captures/wave4_fm24/fm24_pool{0,1,2}_t{0,1}.{bin,json}
Writes (this dir only): archaeology.json, out/heatmap_w2_46d.csv, out/heatmap_w4_33d.csv
FM27 player width 0x3C8 (968) per TRUTH_TABLE/W2-D1; 1216B producer chunk beyond +0x3C7 is
neighbour over-read and excluded from the heatmap. Matching within a run: ptr, shift==0.
Use py -3.14.
"""
from __future__ import annotations
import json, struct
from collections import Counter
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAP = ROOT / "captures"
L, W = 1216, 0x3C8
PVT = 0x4E893D8  # ACTUAL_PLAYER vtable RVA (TRUTH_TABLE B)

ATTR = ["crossing","dribbling","finishing","heading","long_shots","marking","off_the_ball","passing",
        "penalty_taking","tackling","vision","handling","aerial_reach","command_of_area","communication",
        "kicking","throwing","anticipation","decisions","one_on_ones","positioning","reflexes",
        "first_touch","technique","left_foot","right_foot","flair","corners","teamwork","work_rate",
        "long_throws","eccentricity","rushing_out","punching","acceleration","free_kicks","strength",
        "stamina","pace","jumping_reach","leadership","dirtiness","balance","bravery","consistency",
        "aggression","agility","important_matches","injury_proneness","versatility","natural_fitness",
        "determination","composure","concentration"]
POSN = "GK SW DL DC DR DM ML MC MR AML AMC AMR ST WBL WBR".split()
CATS = {
    "physical": [34,36,37,38,39,42,46,50],
    "technical": [0,1,2,3,4,5,7,8,9,22,23],
    "mental": [6,10,17,18,26,28,29,40,43,45,51,52,53],
    "gk_specific": [11,12,13,14,15,16,19,20,21,31,32,33],
    "set_pieces": [27,30,35],
    "special": [24,25,41,44,47,48,49],
}
GROUPS = {"GK":[0], "CB":[1,3], "FB":[2,4,13,14], "CM":[5,6,7,8], "AMW":[9,11], "AMC":[10], "ST":[12]}
KNOWN = {  # offset ranges already named in TRUTH_TABLE / prior waves (W2-D1, W4-07, W4-10)
    "vtable": (0x00,0x08), "status_ptr": (0xF8,0x100), "fam_ptr": (0x100,0x108),
    "lazy_ptr118": (0x118,0x120), "team_ptr": (0x130,0x138),
    "pos15": (0x150,0x15F), "attrs54": (0x15F,0x195),
    "club_intensity": (0x1F3,0x1F4), "train9": (0x1F4,0x1FD), "load_count": (0x1FE,0x1FF),
    "height": (0x22E,0x230), "valuation": (0x234,0x238), "ask_price": (0x238,0x23C),
    "sharp_jaded_cond": (0x258,0x25E),  # i16 sharpness@258 / jadedness@25A / u16 condition@25C (W4-10)
    "rep3": (0x25E,0x264), "CA_PA": (0x264,0x268), "uid": (0x294,0x298), "dob": (0x310,0x314),
    "contract_loan_ptrs": (0x330,0x340),
}
def known_label(o):
    for k,(a,b) in KNOWN.items():
        if a <= o < b: return k
    return None

def u16(M,o): return M[:,o].astype(int)|(M[:,o+1].astype(int)<<8)
def i16(M,o):
    v=u16(M,o); return np.where(v>=32768, v-65536, v)
def u32(M,o): return (M[:,o].astype(np.int64)|(M[:,o+1].astype(np.int64)<<8)|
                      (M[:,o+2].astype(np.int64)<<16)|(M[:,o+3].astype(np.int64)<<24))
def i32(M,o):
    v=u32(M,o); return np.where(v>=2**31, v-2**32, v)
def u64(M,o):
    v=np.zeros(len(M),dtype=np.uint64)
    for k in range(8): v |= M[:,o+k].astype(np.uint64)<<(8*k)
    return v
def ages_of(M, doy=210):
    return 2026 - u16(M,0x312) - np.where(doy < (u16(M,0x310)&0x1FF), 1, 0)
def attrs_of(M): return M[:,0x15F:0x15F+54].astype(int)
def pos_of(M): return M[:,0x150:0x15F].astype(int)

def load(cap, name):
    d = CAP/cap/name
    lst = json.loads((d/"players_sample.json").read_text(encoding="utf-8"))
    raw = (d/"players_sample.bin").read_bytes()
    meta = json.loads((d/"meta.json").read_text(encoding="utf-8"))
    rows=[]; Mlist=[]
    for r in lst:
        if r.get("shift",0)!=0: continue
        if int(r.get("vt_rva","0"),16)!=PVT: continue  # coach-variant deferred (shifted layout)
        rows.append(r)
        Mlist.append(np.frombuffer(raw[r["bin_offset"]:r["bin_offset"]+L], dtype=np.uint8))
    M = np.stack(Mlist)
    return {"name":name, "rows":rows, "M":M, "raw":raw, "meta":meta,
            "ptrs":[r["ptr"] for r in rows], "idx":{r["ptr"]:i for i,r in enumerate(rows)},
            "all_list":lst}

def common(snaps, exclude_ptrs=()):
    com=[p for p in snaps[0]["ptrs"] if all(p in s["idx"] for s in snaps[1:]) and p not in exclude_ptrs]
    return [np.stack([s["M"][s["idx"][p]] for p in com]) for s in snaps], com

def q(v):
    v=np.asarray(v,dtype=float)
    return [round(float(np.nanpercentile(v,p)),2) for p in (5,25,50,75,95)]

def main():
    R={}
    w2s=[load("wave2_dynamic",n) for n in ("clean_snap_t0","clean_snap_t1","clean_snap_t30")]
    w4s=[load("wave4_fm27",n) for n in ("snap_t0","snap_t_hook10","snap_t_d243")]
    w1=load("wave1","live_snapshot")
    pert={e["ptr"] for e in json.loads((CAP/"wave2_dynamic/perturbations_clean_results.json").read_text())}
    W2,com2=common(w2s,pert); W4,com4=common(w4s)
    R["inventory"]={
        "w2_dates":[s["meta"]["current_date_str"] for s in w2s],
        "w4_dates":[s["meta"]["current_date_str"] for s in w4s],
        "w1_date":w1["meta"]["current_date_str"],
        "matched_w2_3snap_excl_perturbed":len(com2), "matched_w4_3snap":len(com4),
        "w2_perturbed_excluded":len(pert),
        "coach_variant_excluded_per_snap":{s["name"]: len(s["all_list"])-len([r for r in s["all_list"] if r.get("shift",0)==0])-len(s["rows"]) if False else int(sum(1 for r in s["all_list"] if r.get("shift",0)==0 and int(r.get("vt_rva","0"),16)!=PVT)) for s in w2s+w4s},
        "shift_nonzero_per_snap":{s["name"]: int(sum(1 for r in s["all_list"] if r.get("shift",0)!=0)) for s in w2s+w4s},
    }
    # cross-run identity: uid@+0x294 sets + t0 byte equality by uid
    def uidset(M): return set(u32(M,0x294).tolist())
    u2,u4=uidset(W2[0]),uidset(W4[0])
    R["inventory"]["cross_run_uid_common_t0"]=len(u2&u4)
    R["inventory"]["cross_run_uid_only_w2"]=len(u2-u4); R["inventory"]["cross_run_uid_only_w4"]=len(u4-u2)
    # byte equality of the 0x3C8 blocks between runs (same save state claim, W4-07)
    i2={int(u):i for i,u in enumerate(u32(W2[0],0x294).tolist())}
    i4={int(u):i for i,u in enumerate(u32(W4[0],0x294).tolist())}
    both=sorted(u2&u4)
    eq=int(((W2[0][[i2[u] for u in both]][:,:W]==W4[0][[i4[u] for u in both]][:,:W]).all(axis=1)).sum())
    R["inventory"]["cross_run_t0_block_equal"]=eq; R["inventory"]["cross_run_t0_compared"]=len(both)

    # ---------- B. aging curves ----------
    def aging(Ms, days, label):
        A0,A1=attrs_of(Ms[0]),attrs_of(Ms[-1])
        ag=ages_of(Ms[0]); ca0=i16(Ms[0],0x264); cad=i16(Ms[-1],0x264)-ca0
        best=np.argmax(pos_of(Ms[0]),axis=1)
        out={"days":days,"n":int(len(ag)),"age_min":int(ag.min()),"age_max":int(ag.max()),
             "age_hist":{str(a):int((ag==a).sum()) for a in range(int(ag.min()),int(ag.max())+1)},
             "per_age":{},"per_age_cat":{},"per_group_ageband":{},"attr32":{}}
        d_all=(A1-A0).astype(float)
        for a in range(15,41):
            m=ag==a
            if m.sum()==0:
                out["per_age"][str(a)]={"n":0}; continue
            dm=d_all[m].mean(axis=0)
            out["per_age"][str(a)]={"n":int(m.sum()),"ca_delta_mean":round(float(cad[m].mean()),4),
                "pace":round(float(dm[38]),4),"accel":round(float(dm[34]),4),
                "jumping":round(float(dm[39]),4),"stamina":round(float(dm[37]),4),
                "strength":round(float(dm[36]),4),"agility":round(float(dm[46]),4)}
            out["per_age_cat"][str(a)]={c:round(float(dm[idx].mean()),4) for c,idx in CATS.items()}
        # group x ageband: 15-20, 21-27, 28-31, 32
        for gname,gidx in GROUPS.items():
            gm=np.isin(best,gidx)
            for band,(lo,hi) in {"15-20":(15,20),"21-27":(21,27),"28-31":(28,31),"32":(32,32)}.items():
                m=gm&(ag>=lo)&(ag<=hi)
                if m.sum()<10: continue
                dm=d_all[m].mean(axis=0)
                out["per_group_ageband"][f"{gname}|{band}"]={"n":int(m.sum()),
                    "ca_delta":round(float(cad[m].mean()),4),
                    "pace":round(float(dm[38]),4),"accel":round(float(dm[34]),4),
                    "jumping":round(float(dm[39]),4),"stamina":round(float(dm[37]),4),
                    **{c:round(float(dm[idx].mean()),4) for c,idx in CATS.items()}}
        m32=ag>=32; m3131=(ag==31)
        d32=d_all[m32].mean(axis=0)
        out["attr32"]={ATTR[i]:round(float(d32[i]),4) for i in range(54)}
        out["attr32_n"]=int(m32.sum())
        out["pace_jump_ratio_32plus"]=round(float(d32[38]/d32[39]),3) if d32[39]!=0 else None
        out["accel_jump_ratio_32plus"]=round(float(d32[34]/d32[39]),3) if d32[39]!=0 else None
        out["pace_jump_ratio_31"]=round(float(d_all[m3131].mean(axis=0)[38]/d_all[m3131].mean(axis=0)[39]),3) if m3131.sum() else None
        # GK vs outfield delay: physical-cat delta at 32 and 28-31
        gk=pos_of(Ms[0])[:,0]==20
        for gname,gm in (("GK_pos020",gk),("OUTFIELD",~gk)):
            for band,(lo,hi) in {"28-31":(28,31),"32":(32,32)}.items():
                m=gm&(ag>=lo)&(ag<=hi)
                if m.sum()<10: continue
                dm=d_all[m].mean(axis=0)
                out["per_group_ageband"][f"{gname}|{band}"]={"n":int(m.sum()),
                    "ca_delta":round(float(cad[m].mean()),4),"pace":round(float(dm[38]),4),
                    "jumping":round(float(dm[39]),4),"stamina":round(float(dm[37]),4),
                    "reflexes":round(float(dm[21]),4),"handling":round(float(dm[11]),4),
                    **{c:round(float(dm[idx].mean()),4) for c,idx in CATS.items()}}
        return out
    R["aging_w2_46d"]=aging(W2,46,"W2")
    R["aging_w4_33d"]=aging(W4,33,"W4")

    # ---------- C. mystery heatmap ----------
    def heat(Ms, days, label, fname):
        a,b=Ms[0][:,:W],Ms[-1][:,:W]
        changed=(a!=b); frac=changed.mean(axis=0)
        p118_0=u64(Ms[0],0x118); p118_1=u64(Ms[1],0x118); p118_2=u64(Ms[2],0x118)
        rows=[]
        for o in range(W):
            va,vb=a[:,o].astype(int),b[:,o].astype(int)
            rows.append({"offset":f"0x{o:03X}","frac_changed":round(float(frac[o]),5),
                         "mean_delta_u8":round(float((vb-va).mean()),4),
                         "known":known_label(o) or "",
                         "top_t0":Counter(va.tolist()).most_common(2),
                         "top_end":Counter(vb.tolist()).most_common(2)})
        (OUT/"out"/fname).write_text("offset,frac_changed,mean_delta_u8,known,top_t0,top_end\n"+
            "\n".join(f"{r['offset']},{r['frac_changed']},{r['mean_delta_u8']},{r['known']},\"{r['top_t0']}\",\"{r['top_end']}\"" for r in rows), encoding="utf-8")
        top=[r for r in rows if not r["known"]]
        top.sort(key=lambda r:-r["frac_changed"])
        return {"label":label,"days":days,
                "top_unknown":[{"offset":r["offset"],"frac":r["frac_changed"],"mean_delta":r["mean_delta_u8"],
                                "top_t0":r["top_t0"],"top_end":r["top_end"]} for r in top[:25]],
                "frac_ge_05_offsets":[r["offset"] for r in rows if r["frac_changed"]>=0.5],
                "ptr118":{"leg01_0_to_non0":int(((p118_0==0)&(p118_1!=0)).sum()),
                          "leg12_non0_stable":int(((p118_1!=0)&(p118_1==p118_2)).sum()),
                          "leg12_non0_changed":int(((p118_1!=0)&(p118_1!=p118_2)).sum()),
                          "leg12_0_to_non0":int(((p118_1==0)&(p118_2!=0)).sum()),
                          "leg12_non0_to_0":int(((p118_1!=0)&(p118_2==0)).sum()),
                          "end_nonzero":int((p118_2!=0).sum()),"n":int(len(p118_0)),
                          "unique_nonzero":int(len(set(p118_2[p118_2!=0].tolist()))),
                          "align8":int(((p118_2[p118_2!=0]%8)==0).sum())}}
    R["heatmap_w2_46d"]=heat(W2,46,"W2 t0->t30","heatmap_w2_46d.csv")
    R["heatmap_w4_33d"]=heat(W4,33,"W4 t0->d243","heatmap_w4_33d.csv")
    # 8d leg for rates
    ch8=(W2[0][:,:W]!=W2[1][:,:W]).mean(axis=0)
    R["heatmap_w2_8d_top_unknown"]=[{"offset":f"0x{o:03X}","frac":round(float(ch8[o]),5),"known":known_label(o) or ""}
                                    for o in np.argsort(-ch8)[:60] if not known_label(int(o))][:20]
    # deep cards (both runs pooled legs)
    def card(Ms, legs_days):
        ag=ages_of(Ms[0]); ca=i16(Ms[0],0x264)
        out={}
        # +0x200 date-ish: byte200 modal vs doy-1 per leg (doys passed in)
        out["b200_minus_doy1_mode"]=[]
        for M,doy in zip(Ms,legs_days):
            b=M[:,0x200].astype(int)
            out["b200_minus_doy1_mode"].append({"doy":doy,"mode":int(Counter(b.tolist()).most_common(1)[0][0]),
                "frac_eq_doy_minus1":round(float((b==doy-1).mean()),4)})
        out["u32_200"]={"t0_min":int(i32(Ms[0],0x200).min()),"t0_max":int(i32(Ms[0],0x200).max()),
                        "year_u16_202_mode":int(Counter(u16(Ms[0],0x202).tolist()).most_common(1)[0][0]),
                        "b201_t0_top":Counter(Ms[0][:,0x201].astype(int).tolist()).most_common(4),
                        "b201_end_top":Counter(Ms[-1][:,0x201].astype(int).tolist()).most_common(4)}
        out["b204"]={"t0_top":Counter(Ms[0][:,0x204].astype(int).tolist()).most_common(3),
                     "end_top":Counter(Ms[-1][:,0x204].astype(int).tolist()).most_common(3),
                     "u16_206_mode_t0":int(Counter(u16(Ms[0],0x206).tolist()).most_common(1)[0][0])}
        for o,nm in [(0x1C8,"b1C8"),(0x220,"b220"),(0x28,"b028")]:
            legd=[]
            for i in range(2):
                d=Ms[i+1][:,o].astype(int)-Ms[i][:,o].astype(int)
                legd.append({"leg":i,"mean":round(float(d.mean()),4),
                             "top":Counter(d.tolist()).most_common(4),
                             "frac_pos":round(float((d>0).mean()),4),"frac_zero":round(float((d==0).mean()),4),
                             "frac_neg":round(float((d<0).mean()),4)})
            out[nm]={"legs":legd,"t0_top":Counter(Ms[0][:,o].astype(int).tolist()).most_common(4),
                     "end_top":Counter(Ms[-1][:,o].astype(int).tolist()).most_common(4),
                     "delta01_12_corr":round(float(np.corrcoef(Ms[1][:,o].astype(float)-Ms[0][:,o].astype(float),
                                                              Ms[2][:,o].astype(float)-Ms[1][:,o].astype(float))[0,1]),4)}
        out["corr_b220_age"]=round(float(np.corrcoef(Ms[0][:,0x220].astype(float),ag)[0,1]),4)
        out["corr_b220_ca"]=round(float(np.corrcoef(Ms[0][:,0x220].astype(float),ca)[0,1]),4)
        for o in (0x258,0x25C):
            out[f"u16_{o:X}"]={"t0":[int(u16(Ms[0],o).min()),int(u16(Ms[0],o).max())],
                               "end":[int(u16(Ms[-1],o).min()),int(u16(Ms[-1],o).max())],
                               "t0_top":Counter(u16(Ms[0],o).tolist()).most_common(3)}
        out["u16_25A_t0_top"]=Counter(u16(Ms[0],0x25A).tolist()).most_common(4)
        out["b1D8_t0_top"]=Counter(Ms[0][:,0x1D8].astype(int).tolist()).most_common(4)
        out["b1DA_t0_top"]=Counter(Ms[0][:,0x1DA].astype(int).tolist()).most_common(4)
        out["ptr60_shared"]={"t0_distinct_nonzero":int(len(set(u64(Ms[0],0x60)[u64(Ms[0],0x60)!=0].tolist()))),
                             "t0_nonzero":int((u64(Ms[0],0x60)!=0).sum()),
                             "top_t0":Counter([hex(int(x)) for x in u64(Ms[0],0x60).tolist()]).most_common(3)}
        out["i32_24C"]={"t0_zero_frac":round(float((i32(Ms[0],0x24C)==0).mean()),4),
                        "t0_top_nonzero":[[int(k),int(v)] for k,v in Counter(i32(Ms[0],0x24C).tolist()).most_common(4)]}
        return out
    R["cards_w2"]=card(W2,[210,218,256])
    R["cards_w4"]=card(W4,[210,226,243])
    # ptr118 null profile (W2 end)
    p2=u64(W2[2],0x118); null=p2==0; ag2=ages_of(W2[0]); ca2=i16(W2[0],0x264); va2=i32(W2[0],0x234)
    R["ptr118_null_profile_w2"]={"n_null":int(null.sum()),"age_mean_null":round(float(ag2[null].mean()),3),
        "age_mean_ptr":round(float(ag2[~null].mean()),3),"ca_mean_null":round(float(ca2[null].mean()),2),
        "ca_mean_ptr":round(float(ca2[~null].mean()),2),"val_median_null":float(np.median(va2[null])),
        "val_median_ptr":float(np.median(va2[~null]))}

    # ---------- D. contracts (W1 full 9889 + W4 t0) ----------
    def contracts(snap):
        raw=snap["raw"]; M=snap["M"]; idx=snap["idx"]
        out=[]; spans=[]
        for r in snap["all_list"]:
            spans.append((int(r["ptr"],16), r["bin_size"]))
            if r.get("contract_ptr"):
                spans.append((int(r["contract_ptr"],16), r["contract_bin_size"]))
        spans.sort(); starts=np.array([s[0] for s in spans]); ends=np.array([s[0]+s[1] for s in spans])
        def inside(ptr,nbytes):
            i=np.searchsorted(starts,ptr,side="right")-1
            return bool(i>=0 and ptr+nbytes<=ends[i])
        for r in snap["rows"]:
            if not r.get("contract_ptr") or not r.get("contract_bin_size"): continue
            cb=raw[r["contract_bin_offset"]:r["contract_bin_offset"]+r["contract_bin_size"]]
            if len(cb)<200: continue
            i=idx[r["ptr"]]; pr=M[i]
            beg,end,capv=struct.unpack_from("<QQQ",cb,0x68)
            beg2,end2,cap2=struct.unpack_from("<QQQ",cb,0x80)
            def nent(b,e,c):
                return int((e-b)//8) if (b<=e<=c and (e-b)%8==0) else -1
            exp=struct.unpack_from("<I",cb,0x48)[0]
            out.append({"uid":int(u32(pr[None,:],0x294)[0]),"age":int(ages_of(pr[None,:],210 if snap["name"]!="live_snapshot" else 99)[0]),
                "ca":int(i16(pr[None,:],0x264)[0]),"pa":int(i16(pr[None,:],0x266)[0]),
                "val":int(i32(pr[None,:],0x234)[0]),"rep_cur":int(u16(pr[None,:],0x25E)[0]),
                "rep_home":int(u16(pr[None,:],0x260)[0]),"rep_world":int(u16(pr[None,:],0x262)[0]),
                "wage":struct.unpack_from("<i",cb,0x20)[0],
                "expiry_year":exp>>16,"expiry_day":exp&0xFFFF,
                "n_entries":nent(beg,end,capv),"n2_entries":nent(beg2,end2,cap2),
                "payload_inside":inside(beg,end-beg) if beg and end>beg else None,
                "payload_range":[int(beg),int(end)]})
        return out
    cw1=contracts(w1); cw4=contracts(w4s[0])
    def wstats(clist):
        w=np.array([c["wage"] for c in clist],dtype=float); v=np.array([c["val"] for c in clist],dtype=float)
        ca=np.array([c["ca"] for c in clist],dtype=float); pa=np.array([c["pa"] for c in clist],dtype=float)
        ag=np.array([c["age"] for c in clist],dtype=float); rw=np.array([c["rep_world"] for c in clist],dtype=float)
        ne=np.array([c["n_entries"] for c in clist])
        ok=(v>0)&(v!=300000000)
        ratio=np.where(ok, w/np.where(ok,v,1), np.nan)
        def bands_report(x, edges, name):
            rep={}
            for lo,hi in edges:
                m=(x>=lo)&(x<hi)
                if m.sum()<20: continue
                rep[f"{lo}-{hi if hi<10**9 else '+'}" ]={"n":int(m.sum()),
                    "wage_med":float(np.median(w[m])),"ratio_q":q(ratio[m][~np.isnan(ratio[m])]) if (~np.isnan(ratio[m])).sum() else None}
            return rep
        # OLS descriptive: wage ~ ca+pa+age+rep_world (log wage for >0)
        m=w>0
        X=np.column_stack([np.ones(int(m.sum())),ca[m],pa[m],ag[m],rw[m]])
        beta,res,_,_=np.linalg.lstsq(X,np.log(w[m]),rcond=None)
        pred=X@beta; ss=1-((np.log(w[m])-pred)**2).sum()/((np.log(w[m])-np.log(w[m]).mean())**2).sum()
        sent={}
        for lab,mask in [("300M",v==300000000),("-1",v==-1),("0",v==0)]:
            if mask.sum():
                sent[lab]={"n":int(mask.sum()),"age_mean":round(float(ag[mask].mean()),2),
                           "ca_mean":round(float(ca[mask].mean()),2),"wage_med":float(np.median(w[mask])),
                           "rep_world_mean":round(float(rw[mask].mean()),1)}
        return {"n":len(clist),"wage":{"min":int(w.min()),"max":int(w.max()),"median":float(np.median(w)),
                "mean":round(float(w.mean()),2),"zero":int((w==0).sum()),"cap500M":int((w==500000000).sum()),"neg":int((w<0).sum())},
            "entries_hist":{str(k):int(vv) for k,vv in sorted(Counter(ne.tolist()).items())},
            "entries2_hist":{str(k):int(vv) for k,vv in sorted(Counter([c["n2_entries"] for c in clist]).items())},
            "payload_inside_count":int(sum(1 for c in clist if c["payload_inside"])),
            "payload_nonempty":int(sum(1 for c in clist if c["payload_inside"] is not None)),
            "wage_log_ols":{"beta_intercept_ca_pa_age_repworld":[round(float(x),6) for x in beta],"r2":round(float(ss),4),"n":int(m.sum())},
            "ratio_by_age":bands_report(ag,[(15,21),(21,25),(25,29),(29,32),(32,99)],"age"),
            "ratio_by_repworld":bands_report(rw,[(0,3000),(3000,6000),(6000,8000),(8000,10001)],"rep"),
            "sentinels":sent,
            "expiry_year_hist":{str(k):int(vv) for k,vv in sorted(Counter([c["expiry_year"] for c in clist]).items())}}
    R["contracts_w1_d99"]=wstats(cw1)
    R["contracts_w4_t0"]=wstats(cw4)
    # val sentinel full-population (all FM27 snaps at t0)
    def sent_snap(snap, doy):
        M=snap["M"]; v=i32(M,0x234); ag=ages_of(M,doy); ca=i16(M,0x264)
        out={}
        for lab,mask in [("300M",v==300000000),("-1",v==-1),("0",v==0),("neg_other",(v<0)&(v!=-1))]:
            out[lab]={"n":int(mask.sum()),"age_mean":round(float(ag[mask].mean()),2) if mask.sum() else None,
                      "ca_mean":round(float(ca[mask].mean()),2) if mask.sum() else None}
        return out
    R["val_sentinels_t0"]={"w1_d99":sent_snap(w1,99),"w2_t0":sent_snap(w2s[0],210),"w4_t0":sent_snap(w4s[0],210)}

    # ---------- E. FM24 pools ----------
    FB=0x140000000
    pools={}
    for pi in range(3):
        d0=json.loads((CAP/f"wave4_fm24/fm24_pool{pi}_t0.json").read_text())
        raw0=(CAP/f"wave4_fm24/fm24_pool{pi}_t0.bin").read_bytes()
        M=np.stack([np.frombuffer(raw0[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in d0["records"]])
        vt=u64(M,0)
        ca24=u16(M,0x200); pa24=u16(M,0x202)
        attrs_ok=float(((M[:,0x208:0x240]>=1)&(M[:,0x208:0x240]<=100)).mean())
        ptrs=[int(r["ptr"],16) for r in d0["records"]]
        diffs=[ptrs[i+1]-ptrs[i] for i in range(min(500,len(ptrs)-1)) if ptrs[i+1]>ptrs[i]]
        d1=json.loads((CAP/f"wave4_fm24/fm24_pool{pi}_t1.json").read_text())
        raw1=(CAP/f"wave4_fm24/fm24_pool{pi}_t1.bin").read_bytes()
        p1set={r["ptr"] for r in d1["records"]}; p0set={r["ptr"] for r in d0["records"]}
        vtbytes=Counter([hex(int(x)-FB) for x in vt.tolist()]).most_common(4)
        # search any dominant t0 vtable pattern in t1 bin
        found={}
        for hx,_ in vtbytes[:2]:
            pat=struct.pack("<Q",int(hx,16)+FB)
            found[hx]=int(raw1.count(pat))
        pools[f"pool{pi}"]={"global_rva":d0["global_rva"],"count_total":d0["count_total"],"dumped_t0":d0["dumped"],
            "dumped_t1":d1["dumped"],"obj_stride_dump":d0["obj_size"],
            "vtable_rva_top":vtbytes,
            "ca200_range":[int(ca24.min()),int(ca24.max())],"pa202_range":[int(pa24.min()),int(pa24.max())],
            "attrs208_frac_1_100":round(attrs_ok,4),
            "val1D0_median":float(np.median(i32(M,0x1D0).astype(np.int64))),
            "zero_frac":round(float((M==0).mean()),4),
            "ptr_stride_top":Counter(diffs).most_common(3),
            "t1_ptr_overlap_with_t0":len(p0set&p1set),"t1_records":len(d1["records"]),
            "t0_vtable_in_t1_bin_count":found}
    R["fm24_pools"]=pools
    # pool2 t1 matched subset diff
    d0=json.loads((CAP/"wave4_fm24/fm24_pool2_t0.json").read_text()); d1=json.loads((CAP/"wave4_fm24/fm24_pool2_t1.json").read_text())
    r0=(CAP/"wave4_fm24/fm24_pool2_t0.bin").read_bytes()
    r1=(CAP/"wave4_fm24/fm24_pool2_t1.bin").read_bytes()
    i0={r["ptr"]:r["bin_offset"] for r in d0["records"]}
    com=[r for r in d1["records"] if r["ptr"] in i0]
    if com:
        A=np.stack([np.frombuffer(r0[i0[r["ptr"]]:i0[r["ptr"]]+1024],dtype=np.uint8) for r in com])
        B=np.stack([np.frombuffer(r1[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in com])
        R["fm24_pool2_t1_subset"]={"matched":len(com),"fully_equal":int((A==B).all(axis=1).sum()),
            "top_offsets":[(f"0x{o:X}",round(float((A[:,o]!=B[:,o]).mean()),3)) for o in np.argsort(-(A!=B).mean(axis=0))[:10]]}
    # ---------- F. deep tests: bootstrap, countdown scan, mystery cards, ppm hunt, FM24 ext ----------
    rng=np.random.default_rng(7)
    def boot_ratio(Ms):
        A0=attrs_of(Ms[0]); A1=attrs_of(Ms[-1]); ag=ages_of(Ms[0]); m=np.where(ag>=32)[0]
        d=(A1[m]-A0[m]).astype(float)
        def ratio(dd): return float(dd[:,38].mean()/dd[:,39].mean())
        boots=[]
        for _ in range(2000):
            boots.append(ratio(d[rng.integers(0,len(d),len(d))]))
        boots=np.array(boots)
        return {"n":int(len(d)),"pace_jump":round(ratio(d),3),
                "ci95":[round(float(np.percentile(boots,2.5)),3),round(float(np.percentile(boots,97.5)),3)],
                "accel_jump":round(float(d[:,34].mean()/d[:,39].mean()),3),
                "pace_mean":round(float(d[:,38].mean()),4),"jump_mean":round(float(d[:,39].mean()),4)}
    R["bootstrap_ratio32"]={"w2_46d":boot_ratio(W2),"w4_33d":boot_ratio(W4)}
    def gk_curve(Ms):
        ag=ages_of(Ms[0]); cad=i16(Ms[-1],0x264)-i16(Ms[0],0x264)
        gk=pos_of(Ms[0])[:,0]==20; best=np.argmax(pos_of(Ms[0]),axis=1)
        out={}
        for lab,mask in [("gk_pos020",gk),("outfield",~gk)]:
            per={}
            for a in range(15,33):
                mm=mask&(ag==a)
                per[str(a)]={"n":int(mm.sum()),"ca_delta":round(float(cad[mm].mean()),4) if mm.sum() else None}
            onset=None
            for a in range(21,32):
                x,y=per[str(a)]["ca_delta"],per[str(a+1)]["ca_delta"]
                if x is not None and y is not None and x<0 and y<0: onset=a; break
            out[lab]={"per_age":per,"onset_sustained_neg":onset}
        out["n_gk_pos020"]=int(gk.sum()); out["n_best0"]=int((best==0).sum())
        out["overlap_gk"]=int((gk&(best==0)).sum())
        return out
    R["gk_onset"]={"w2_46d":gk_curve(W2),"w4_33d":gk_curve(W4)}
    def countdown(Ms,legs):
        res={}
        Ac=[M[:,:W] for M in Ms]
        for (i,j,span) in legs:
            bn=[]; bp=[]
            for o in range(0,W-1,2):
                dd=(Ac[j][:,o].astype(np.int64)|(Ac[j][:,o+1].astype(np.int64)<<8))-(Ac[i][:,o].astype(np.int64)|(Ac[i][:,o+1].astype(np.int64)<<8))
                bn.append((float((dd==-span).mean()),o)); bp.append((float((dd==span).mean()),o))
            bn.sort(reverse=True); bp.sort(reverse=True)
            res[f"leg{i}{j}_{span}d"]={"top_neg":[[f"0x{o:03X}",round(f,4)] for f,o in bn[:3]],
                                      "top_pos":[[f"0x{o:03X}",round(f,4)] for f,o in bp[:3]]}
        return res
    R["countdown_scan"]={"w2":countdown(W2,[(0,1,8),(1,2,38),(0,2,46)]),
                         "w4":countdown(W4,[(0,1,16),(1,2,17),(0,2,33)])}
    def byte_card(Ms,o):
        a=Ms[0][:,o].astype(int); b=Ms[-1][:,o].astype(int); trans={}
        for v,c in Counter(a.tolist()).most_common(4):
            sel=a==v
            trans[str(v)]={"n":int(sel.sum()),"end_top":[[int(k),int(cnt)] for k,cnt in Counter(b[sel].tolist()).most_common(3)]}
        return {"t0_range":[int(a.min()),int(a.max())],"end_range":[int(b.min()),int(b.max())],
                "t0_top":[[int(k),int(v)] for k,v in Counter(a.tolist()).most_common(5)],
                "end_top":[[int(k),int(v)] for k,v in Counter(b.tolist()).most_common(5)],
                "trans_from_top":trans,"frac_changed":round(float((a!=b).mean()),4)}
    R["mystery_cards"]={lab:{f"0x{o:03X}":byte_card(Ms,o) for o in (0x21A,0x26C,0x1F1,0x1E0,0x65,0x67,0x27A,0x27E,0x24C)}
                       for lab,Ms in [("w2",W2),("w4",W4)]}
    def posdep(Ms,o):
        best=np.argmax(pos_of(Ms[0]),axis=1); a=Ms[0][:,o].astype(int); b=Ms[-1][:,o].astype(int); out={}
        for gname,gidx in GROUPS.items():
            m=np.isin(best,gidx)
            out[gname]={"n":int(m.sum()),"mean_t0":round(float(a[m].mean()),3),"frac_changed":round(float((a[m]!=b[m]).mean()),4) if m.sum() else None}
        return out
    R["posdep"]={"w2":{f"0x{o:03X}":posdep(W2,o) for o in (0x28,0x27A,0x27E)},
                 "w4":{f"0x{o:03X}":posdep(W4,o) for o in (0x28,0x27A,0x27E)}}
    def corr(x,y): return round(float(np.corrcoef(np.asarray(x,float),np.asarray(y,float))[0,1]),4)
    R["mystery_corrs"]={}
    for lab,Ms in [("w2",W2),("w4",W4)]:
        dsh=i16(Ms[-1],0x258)-i16(Ms[0],0x258)
        R["mystery_corrs"][lab]={
            "d26C_dsharp":corr(Ms[-1][:,0x26C].astype(int)-Ms[0][:,0x26C].astype(int),dsh),
            "d1F1_dsharp":corr(Ms[-1][:,0x1F1].astype(int)-Ms[0][:,0x1F1].astype(int),dsh),
            "b1F1_injuryproneness":corr(Ms[0][:,0x1F1].astype(int),attrs_of(Ms[0])[:,48]),
            "b27A_finishing":corr(Ms[0][:,0x27A].astype(int),attrs_of(Ms[0])[:,2]),
            "b27E_finishing":corr(Ms[0][:,0x27E].astype(int),attrs_of(Ms[0])[:,2]),
            "b028_finishing":corr(Ms[0][:,0x28].astype(int),attrs_of(Ms[0])[:,2]),
            "b028_age":corr(Ms[0][:,0x28].astype(int),ages_of(Ms[0]))}
    # ppm_mask hunt vs wave1 corpus (u64 scan, step 8)
    corp=json.loads((CAP/"wave1/players_corpus_all.json").read_text())["players"]
    idxmap={r["idx"]:w1["idx"][r["ptr"]] for r in w1["rows"]}
    tgt=[]; posrows=[]
    for c in corp:
        p=idxmap.get(c["idx"])
        if p is not None: tgt.append(int(c["ppm_mask"],16)); posrows.append(p)
        if len(posrows)>=1200: break
    tgt=np.array(tgt,dtype=np.uint64); sub=w1["M"][posrows]; bestppm=[]
    for o in range(0,W-7,8):
        bestppm.append((float((u64(sub,o)==tgt).mean()),o))
    bestppm.sort(reverse=True)
    R["ppm_hunt"]={"n":len(posrows),"best":[{"offset":f"0x{o:03X}","match_frac":round(f,4)} for f,o in bestppm[:4]]}
    # sentinel transitions
    def valtrans(Ms):
        def cat(v): return np.where(v==300000000,"300M",np.where(v==-1,"m1",np.where(v==0,"0","norm")))
        a=cat(i32(Ms[0],0x234)); b=cat(i32(Ms[-1],0x234)); out={}
        for x in ("300M","m1","0","norm"):
            m=a==x; out[x]={"n0":int(m.sum()),**{y:int((b[m]==y).sum()) for y in ("300M","m1","0","norm")}}
        return out
    R["sentinel_transitions"]={"w2_46d":valtrans(W2),"w4_33d":valtrans(W4)}
    # wage outliers from the same OLS specification as contracts_w1_d99
    _w=np.array([c["wage"] for c in cw1],float); _ca=np.array([c["ca"] for c in cw1],float)
    _pa=np.array([c["pa"] for c in cw1],float); _ag=np.array([c["age"] for c in cw1],float); _rw=np.array([c["rep_world"] for c in cw1],float)
    _m=_w>0; _ids=np.where(_m)[0]
    _X=np.column_stack([np.ones(int(_m.sum())),_ca[_m],_pa[_m],_ag[_m],_rw[_m]])
    _beta,_,_,_=np.linalg.lstsq(_X,np.log(_w[_m]),rcond=None)
    _resid=np.log(_w[_m])-(_X@_beta)
    _top=_ids[np.argsort(-_resid)[:15]]
    R["wage_outliers_top15"]=[{"uid":cw1[i]["uid"],"wage":int(_w[i]),"ca":int(_ca[i]),"pa":int(_pa[i]),"age":int(_ag[i]),
                              "val":cw1[i]["val"],"resid_log":round(float(_resid[list(_ids).index(i)]),3)} for i in _top]
    # FM24 extensions: object sizes, per-vtable signatures, attr block, id fields, t1 fingerprints
    ext={}
    for pi in range(3):
        d0=json.loads((CAP/f"wave4_fm24/fm24_pool{pi}_t0.json").read_text())
        raw0=(CAP/f"wave4_fm24/fm24_pool{pi}_t0.bin").read_bytes()
        M=np.stack([np.frombuffer(raw0[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in d0["records"]])
        vt=u64(M,0); dom=Counter(vt.tolist()).most_common(1)[0][0]
        sizes={}
        for s in (80,616,640,1000):
            if s<1024: sizes[str(s)]=round(float((u64(M,s)==dom).mean()),4)
        e={"vt_repeat_frac_at_size":sizes}
        if pi==1:
            ca24=i16(M,0x200); pa24=i16(M,0x202); val=i32(M,0x1D0)
            e["per_vtable"]={}
            for vv,_cnt in Counter(vt.tolist()).most_common(2):
                m=vt==vv
                e["per_vtable"][hex(int(vv)-FB)]={"n":int(m.sum()),"ca_med":float(np.median(ca24[m])),
                    "ca_le_pa":round(float((ca24[m]<=pa24[m]).mean()),4),
                    "pos_frac_1_20":round(float(((M[m][:,0x208:0x217]>=1)&(M[m][:,0x208:0x217]<=20)).mean()),4),
                    "attrs_frac_1_100":round(float(((M[m][:,0x217:0x24D]>=1)&(M[m][:,0x217:0x24D]<=100)).mean()),4),
                    "val300M_frac":round(float((val[m]==300000000).mean()),4)}
        if pi==0:
            fr20=((M[:,:616]>=1)&(M[:,:616]<=20)).mean(axis=0)
            ranges=[]; s0=None
            for o in range(617):
                on=o<616 and fr20[o]>0.99
                if on and s0 is None: s0=o
                if not on and s0 is not None: ranges.append([int(s0),int(o-1)]); s0=None
            e["attr_cols_1_20_ranges_gt99pct"]=ranges
        if pi==2:
            M80=M[:,:80]
            a8=u32(M80,8); cc=u32(M80,12); dd=u32(M80,16)
            e["id_fields"]={"u32_08_uniq":int(len(set(a8.tolist()))),"u32_08_min":int(a8.min()),"u32_08_max":int(a8.max()),
                            "frac_0C_eq_08plus1":round(float((cc==a8+1).mean()),4),
                            "frac_10_eq_0C":round(float((dd==cc).mean()),4),
                            "u32_18_uniq":int(len(set(u32(M80,0x18).tolist()))),
                            "u32_20_uniq":int(len(set(u32(M80,0x20).tolist())))}
        # t1 fingerprint exact matches
        d1=json.loads((CAP/f"wave4_fm24/fm24_pool{pi}_t1.json").read_text())
        raw1=(CAP/f"wave4_fm24/fm24_pool{pi}_t1.bin").read_bytes()
        M1=np.stack([np.frombuffer(raw1[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in d1["records"]]) if d1["records"] else M[:0]
        if pi==1:
            s0={M[i,0x208:0x24D].tobytes() for i in range(len(M))}
            e["t1_attrs69_fingerprint_hits"]=int(sum(1 for i in range(len(M1)) if M1[i,0x208:0x24D].tobytes() in s0))
        elif pi==0:
            s0={M[i,8:128].tobytes() for i in range(len(M))}
            e["t1_bytes8_128_hits"]=int(sum(1 for i in range(len(M1)) if M1[i,8:128].tobytes() in s0))
        else:
            s0={M[i,:80].tobytes() for i in range(len(M))}
            e["t1_first80_hits"]=int(sum(1 for i in range(len(M1)) if M1[i,:80].tobytes() in s0))
        ext[f"pool{pi}"]=e
    R["fm24_extensions"]=ext
    (OUT/"archaeology.json").write_text(json.dumps(R,ensure_ascii=False,indent=1),encoding="utf-8")
    print("OK", R["inventory"])
    print("aging32 ratios W2", R["aging_w2_46d"]["pace_jump_ratio_32plus"], "W4", R["aging_w4_33d"]["pace_jump_ratio_32plus"])
    print("heatmap top unknown W2", R["heatmap_w2_46d"]["top_unknown"][:6])
    print("contracts w1 entries", R["contracts_w1_d99"]["entries_hist"], "payload inside", R["contracts_w1_d99"]["payload_inside_count"])
    print("fm24 pools", {k:(v["count_total"],v["vtable_rva_top"][:1],v["t1_ptr_overlap_with_t0"]) for k,v in pools.items()})
    return 0

if __name__=="__main__":
    raise SystemExit(main())
