#!/usr/bin/env python3
"""W4-07 analyze: FM27 long-cycle lifecycle (growth/decline/retirement/training accumulators).

Reads only (never writes game memory):
  captures/wave4_fm27/snap_t0 (2026-d210) -> snap_t_hook10 (d226) -> snap_t_d243 (d243)
  captures/wave2_dynamic/clean_snap_t0 (d210) -> clean_snap_t1 (d218) -> clean_snap_t30 (d256)
The two sessions start from the identical save state (verified by uid@+0x294
cross-session byte equality) and are analysed as two separate trajectories,
never spliced into one timeline. W2's 8 perturbed players are excluded from
clean population statistics.

Writes lifecycle_wave4.json in this output directory.
Matching key within a session: player object ptr (players_sample.json), shift==0.
Cross-session key: u32@+0x294 (true uid candidate; json 'uid' field is constant).
Player struct width: 0x3C8 (968) per W2-D1; the 1216-byte producer read chunk
beyond +0x3C7 is scanned separately as likely neighbouring-allocation over-read.
"""
from __future__ import annotations
import json, struct
from collections import Counter
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
L = 1216  # producer read chunk per player record (bin_size)
W = 0x3C8  # player struct width established in W2-D1

ATTR = ["crossing","dribbling","finishing","heading","long_shots","marking","off_the_ball","passing",
"penalty_taking","tackling","vision","handling","aerial_reach","command_of_area","communication","kicking",
"throwing","anticipation","decisions","one_on_ones","positioning","reflexes","first_touch","technique",
"left_foot","right_foot","flair","corners","teamwork","work_rate","long_throws","eccentricity","rushing_out",
"punching","acceleration","free_kicks","strength","stamina","pace","jumping_reach","leadership","dirtiness",
"balance","bravery","consistency","aggression","agility","important_matches","injury_proneness","versatility",
"natural_fitness","determination","composure","concentration"]
CATS = ["cat0_physical","cat1_goalkeeping","cat2_def_tactical","cat3_def_technical","cat4_poss_tactical",
        "cat5_poss_technical","cat6_att_tactical","cat7_att_technical","cat8_set_pieces"]
PHYS = [34,36,37,38,39,42,46,50]; PHYSNF = [34,36,37,38,39,42,46]
TECH = [0,1,2,3,4,7,8,9,22,23]
MENT = [6,10,17,18,26,28,29,40,43,44,45,47,51,52,53]
GKATTR = [11,12,13,14,15,16,19,20,21,31,32,33]; SETP = [27,30,35]
AGE_BUCKETS = [(15,16,"15-16"),(17,17,"17"),(18,18,"18"),(19,20,"19-20"),(21,23,"21-23"),
               (24,26,"24-26"),(27,29,"27-29"),(30,30,"30"),(31,31,"31"),(32,32,"32"),(33,40,"33-40")]

def load(cap, name):
    d = ROOT/"captures"/cap/name
    lst = json.loads((d/"players_sample.json").read_text(encoding="utf-8"))
    raw = (d/"players_sample.bin").read_bytes()
    meta = json.loads((d/"meta.json").read_text(encoding="utf-8"))
    rows = [r for r in lst if r.get("shift",0)==0]
    M = np.empty((len(rows), L), dtype=np.uint8)
    for i,r in enumerate(rows):
        M[i] = np.frombuffer(raw[r["bin_offset"]:r["bin_offset"]+L], dtype=np.uint8)
    return {"name":name,"cap":cap,"list":lst,"rows":rows,"raw":raw,"meta":meta,"M":M,
            "ptrs":[r["ptr"] for r in rows],
            "row_by_ptr":{r["ptr"]:r for r in lst}}

def u16(M,o): return M[:,o].astype(int) | (M[:,o+1].astype(int)<<8)
def i16(M,o):
    v=u16(M,o); return np.where(v>=32768, v-65536, v)
def u32(M,o): return (M[:,o].astype(np.int64)|(M[:,o+1].astype(np.int64)<<8)|
                      (M[:,o+2].astype(np.int64)<<16)|(M[:,o+3].astype(np.int64)<<24))
def cats_of(M): return M[:,0x1F4:0x1FD].view(np.int8).astype(int)
def ages_of(M, doy=210):
    return 2026 - u16(M,0x312) - np.where(doy < (u16(M,0x310)&0x1FF), 1, 0)
def common_mats(snaps, exclude_ptrs=frozenset()):
    idxs=[{p:i for i,p in enumerate(s["ptrs"])} for s in snaps]
    com=[p for p in snaps[0]["ptrs"] if all(p in ix for ix in idxs[1:]) and p not in exclude_ptrs]
    return [np.stack([s["M"][ix[p]] for p in com]) for s,ix in zip(snaps,idxs)], com, idxs

def main():
    res = {}
    w4s = [load("wave4_fm27",n) for n in ["snap_t0","snap_t_hook10","snap_t_d243"]]
    w2s = [load("wave2_dynamic",n) for n in ["clean_snap_t0","clean_snap_t1","clean_snap_t30"]]
    # --- inventory / task-book correction ---
    cap4 = ROOT/"captures"/"wave4_fm27"
    res["snapshot_inventory"] = {
        "wave4_dirs_present": sorted(p.name for p in cap4.iterdir() if p.is_dir()),
        "taskbook_dirs_absent": [n for n in ["snap_t_jan","snap_t_feb","snap_t_apr"]
                                 if not (cap4/n).exists()],
        "wave4_dates": [s["meta"]["current_date_str"] for s in w4s],
        "wave4_span_days": (w4s[-1]["meta"]["current_date_raw"]&0x1FF) - (w4s[0]["meta"]["current_date_raw"]&0x1FF),
        "wave2_dates": [s["meta"]["current_date_str"] for s in w2s],
        "wave2_span_days": (w2s[-1]["meta"]["current_date_raw"]&0x1FF) - (w2s[0]["meta"]["current_date_raw"]&0x1FF),
        "per_snap": {s["name"]: {"list_count":len(s["list"]), "shift0":len(s["rows"]),
                                 "shift352":len(s["list"])-len(s["rows"]),
                                 "players_array_count":s["meta"]["arrays"]["players"]["count"],
                                 "staff_array_count":s["meta"]["arrays"]["staff"]["count"]} for s in w4s+w2s},
        "note": "list-count changes are shift==352 duplicate-window records (38->37->36 in W4), "
                "not player-pool exits: shift0 ptr and uid@0x294 sets are identical across W4 snaps.",
    }
    pert_ptrs = set(e["ptr"] for e in json.loads(
        (ROOT/"captures"/"wave2_dynamic"/"perturbations_clean_results.json").read_text()))
    pert_uids = None
    W4, com4, ix4 = common_mats(w4s)
    W2, com2, ix2 = common_mats(w2s, pert_ptrs)
    W2all, com2all, _ = common_mats(w2s)
    pert_uids = sorted(int(u32(W2all[0],0x294)[com2all.index(p)]) for p in pert_ptrs if p in com2all)
    res["wave2_perturbed_excluded"] = {"n_ptrs": len(pert_ptrs), "uids_at_0x294": pert_uids}

    # --- pool sets ---
    def uidset(s): return set(u32(s["M"],0x294).tolist())
    def ptrset(s): return set(s["ptrs"])
    res["pool_sets"] = {
        "w4_ptr_common3": len(set.intersection(*[ptrset(s) for s in w4s])),
        "w4_uid_common3": len(set.intersection(*[uidset(s) for s in w4s])),
        "w4_only_first_uids": sorted(uidset(w4s[0])-uidset(w4s[2])),
        "w4_only_last_uids": sorted(uidset(w4s[2])-uidset(w4s[0])),
        "w2_lost_uids_t0_not_t30": sorted(uidset(w2s[0])-uidset(w2s[2])),
        "w2_gained_uids_t30_not_t0": sorted(uidset(w2s[2])-uidset(w2s[0])),
        "w2_lost_also_absent_at_t1": sorted((uidset(w2s[0])-uidset(w2s[2])) - uidset(w2s[1])),
    }
    # lost/gained details
    def uid_index(s): return {int(u):i for i,u in enumerate(u32(s["M"],0x294))}
    details=[]
    for u in res["pool_sets"]["w2_lost_uids_t0_not_t30"]:
        for si,s in enumerate(w2s):
            ix=uid_index(s)
            if u in ix:
                i=ix[u]; M=s["M"]
                details.append({"uid":u,"snap":s["name"],"present":True,
                    "age_at_d210": int(2026-u16(M,0x312)[i]-((210<(u16(M,0x310)[i]&0x1FF)))),
                    "CA":int(u16(M,0x264)[i]),"PA":int(i16(M,0x266)[i]),"height":int(u16(M,0x22E)[i]),
                    "team_ptr":s["rows"][i].get("team_ptr"),"contract_ptr":s["rows"][i].get("contract_ptr")})
            else:
                details.append({"uid":u,"snap":s["name"],"present":False})
    gained=[]
    ix30=uid_index(w2s[2])
    for u in res["pool_sets"]["w2_gained_uids_t30_not_t0"]:
        i=ix30[u]; M=w2s[2]["M"]
        gained.append({"uid":u,"birth_year":int(u16(M,0x312)[i]),"birth_doy":int(u16(M,0x310)[i]&0x1FF),
                       "CA":int(u16(M,0x264)[i]),"PA":int(i16(M,0x266)[i]),"height":int(u16(M,0x22E)[i])})
    res["pool_turnover_details"] = {"lost":details, "gained":gained}

    # --- cross-session t0 persistence ---
    i4=uid_index(w4s[0]); i2=uid_index(w2s[0]); cu=sorted(set(i4)&set(i2))
    A=np.stack([w4s[0]["M"][i4[u]] for u in cu]); B=np.stack([w2s[0]["M"][i2[u]] for u in cu])
    xcnt=(A!=B).sum(axis=0)
    base4=int(w4s[0]["meta"]["module_base"],16); base2=int(w2s[0]["meta"]["module_base"],16)
    def qword_off0(M,row,off): return int.from_bytes(bytes(M[row,off:off+8].tolist()),"little")
    rva3c8_4 = qword_off0(A,0,0x3C8)-base4; rva3c8_2 = qword_off0(B,0,0x3C8)-base2
    res["cross_session_t0"] = {
        "common_uids": len(cu),
        "offsets_equal_for_all_players": int((xcnt==0).sum()),
        "offsets_with_any_diff": int((xcnt>0).sum()),
        "semantic_offsets_diff_players": {hex(o): int(xcnt[o]) for o in
            [0x28,0x150,0x15F,0x1C8,0x1F4,0x22E,0x234,0x258,0x264,0x294,0x3F0]},
        "qword_at_0x3C8_minus_module_base": {"wave4_first_player": hex(rva3c8_4),
                                             "wave2_first_player": hex(rva3c8_2),
                                             "same_rva_across_sessions": rva3c8_4==rva3c8_2},
        "interpretation": "Bytes >=+0x3C8 begin with a qword whose value minus module base is "
                          "session-independent -> a vtable/object pointer of a neighbouring "
                          "allocation captured by the 1216-byte producer read chunk, not part "
                          "of the 0x3C8 player struct. +0x3F0 (=neighbour +0x28) is that "
                          "object's own involvement counter, hence identical marginal "
                          "distribution but different changers than player +0x28.",
    }

    # --- lifecycle curves per session ---
    def lifecycle(Ms, label, doy_end):
        aM,bM = Ms[0], Ms[-1]
        age=ages_of(aM); ca0=u16(aM,0x264); pa0=i16(aM,0x266); cad=u16(bM,0x264)-ca0; gap=pa0-ca0
        datt=bM[:,0x15F:0x15F+54].astype(int)-aM[:,0x15F:0x15F+54].astype(int)
        out={"n":len(age),"age_min":int(age.min()),"age_max":int(age.max()),
             "age31_n":int((age==31).sum()),"age33_40_n":int(((age>=33)&(age<=40)).sum()),
             "PA_changed_full":int((i16(bM,0x266)!=pa0).sum()),
             "CA_gt_PA_t0":int((ca0>pa0).sum()),"CA_gt_PA_tend":int((u16(bM,0x264)>i16(bM,0x266)).sum()),
             "buckets":{},"single_age_phys":{},"gap_by_age":{},"gap_overall":{},
             "ca_steps":{},"birthday_test":{}}
        for lo,hi,lab in AGE_BUCKETS:
            m=(age>=lo)&(age<=hi)
            if m.sum()==0:
                out["buckets"][lab]={"n":0}; continue
            out["buckets"][lab]={
                "n":int(m.sum()),"CA_delta_mean":round(float(cad[m].mean()),3),
                "CA_up_pct":round(100*float((cad[m]>0).mean()),2),"CA_down_pct":round(100*float((cad[m]<0).mean()),2),
                "gap0_frac":round(float((gap[m]==0).mean()),4),"gap_mean":round(float(gap[m].mean()),2),
                "physNF_sum_mean":round(float(datt[m][:,PHYSNF].sum(axis=1).mean()),3),
                "tech_sum_mean":round(float(datt[m][:,TECH].sum(axis=1).mean()),3),
                "ment_sum_mean":round(float(datt[m][:,MENT].sum(axis=1).mean()),3),
                "gkattr_sum_mean":round(float(datt[m][:,GKATTR].sum(axis=1).mean()),3),
                "setp_sum_mean":round(float(datt[m][:,SETP].sum(axis=1).mean()),3)}
        for av in range(15,33):
            m=age==av
            if m.sum():
                out["single_age_phys"][str(av)]={
                    "n":int(m.sum()),"CA_delta_mean":round(float(cad[m].mean()),3),
                    "gap0_frac":round(float((gap[m]==0).mean()),3),
                    "per_attr_mean":{ATTR[j]:round(float(datt[m][:,j].mean()),3) for j in PHYS}}
        gapb=[(0,0),(1,5),(6,10),(11,20),(21,35),(36,60),(61,1000)]
        for lo,hi in gapb:
            m=(gap>=lo)&(gap<=hi)
            if m.sum(): out["gap_overall"][f"{lo}-{hi}"]={"n":int(m.sum()),"CA_delta_mean":round(float(cad[m].mean()),3),
                "up_pct":round(100*float((cad[m]>0).mean()),2),"down_pct":round(100*float((cad[m]<0).mean()),2),
                "age_mean":round(float(age[m].mean()),2)}
        for alo,ahi,alab in [(15,18,"15-18"),(19,23,"19-23"),(24,27,"24-27"),(28,32,"28-32")]:
            row={}
            for lo,hi in [(0,5),(6,20),(21,1000)]:
                m=(age>=alo)&(age<=ahi)&(gap>=lo)&(gap<=hi)
                row[f"gap{lo}-{hi}"]={"n":int(m.sum()),
                    "CA_delta_mean":round(float(cad[m].mean()),3) if m.sum() else None,
                    "up_pct":round(100*float((cad[m]>0).mean()),1) if m.sum() else None}
            out["gap_by_age"][alab]=row
        for nm,m in [("CA_minus3",cad==-3),("CA_minus1",cad==-1),("CA_up",cad>0),("CA_zero",cad==0)]:
            out["ca_steps"][nm]={
                "n":int(m.sum()),
                "age_hist_top":[[int(k),int(v)] for k,v in Counter(age[m].tolist()).most_common(5)],
                "age24_27_frac":round(float(((age[m]>=24)&(age[m]<=27)).mean()),4) if m.sum() else None,
                "gap_mean":round(float(gap[m].mean()),2) if m.sum() else None,
                "attr_sum_mean":round(float(datt[m].sum(axis=1).mean()),2) if m.sum() else None,
                "phys_sum_mean":round(float(datt[m][:,PHYS].sum(axis=1).mean()),2) if m.sum() else None,
                "tech_sum_mean":round(float(datt[m][:,TECH].sum(axis=1).mean()),2) if m.sum() else None}
        bd=u16(aM,0x310)&0x1FF; bday=(bd>210)&(bd<=doy_end)
        out["birthday_test"]={"n_birthday_in_window":int(bday.sum()),
            "frac_birthday_among_CAminus3":round(float(bday[cad==-3].mean()),4) if (cad==-3).any() else None,
            "frac_birthday_all":round(float(bday.mean()),4),
            "CA_delta_birthday_group":round(float(cad[bday].mean()),3),
            "CA_delta_nonbirthday_group":round(float(cad[~bday].mean()),3)}
        # GK vs outfield
        gk=aM[:,0x150]==20
        out["gk_vs_outfield"]={"gk_n":int(gk.sum()),"CA_delta_gk":round(float(cad[gk].mean()),3),
            "physNF_gk":round(float(datt[gk][:,PHYSNF].sum(axis=1).mean()),3),
            "gkattr_gk":round(float(datt[gk][:,GKATTR].sum(axis=1).mean()),3),
            "physNF_out":round(float(datt[~gk][:,PHYSNF].sum(axis=1).mean()),3),
            "tech_out":round(float(datt[~gk][:,TECH].sum(axis=1).mean()),3)}
        out["attr_changers_top"]=[[ATTR[j],int((datt[:,j]!=0).sum()),int(datt[:,j].sum())]
                                  for j in np.argsort(-(datt!=0).sum(axis=0))[:10]]
        out["static_attrs"]={"left_foot_changed":int((datt[:,24]!=0).sum()),
            "right_foot_changed":int((datt[:,25]!=0).sum()),
            "injury_proneness_changed":int((datt[:,48]!=0).sum()),
            "natural_fitness_changed":int((datt[:,50]!=0).sum()),
            "natural_fitness_net":int(datt[:,50].sum())}
        return out
    res["w4_full33d"] = lifecycle(W4,"w4",243)
    res["w2_full46d_clean"] = lifecycle(W2,"w2",256)

    # --- height / pos / cats legs ---
    def legs_analysis(Ms, snaps, com, label):
        uid=u32(Ms[0],0x294); age=ages_of(Ms[0])
        h=[u16(m,0x22E) for m in Ms]
        grow=[set(uid[h[i+1]>h[i]].tolist()) for i in range(2)]
        pos=[m[:,0x150:0x15F].astype(int) for m in Ms]
        cats=[cats_of(m) for m in Ms]
        def pos_leg(a,b):
            d=pos[b]-pos[a]; ch=d!=0
            return {"players":int(ch.any(axis=1).sum()),"instances":int(ch.sum()),
                    "delta_hist":[[int(k),int(v)] for k,v in Counter(d[ch].tolist()).most_common()]}
        def cat_leg(a,b):
            d=cats[b]-cats[a]
            return {"players_any":int((d!=0).any(axis=1).sum()),"instances":int((d[0]!=0).sum()) if False else int((d!=0).sum()),
                    "delta_top":[[int(k),int(v)] for k,v in Counter(d.flatten().tolist()).most_common(12)],
                    "drop_le_-20_instances":int((d<=-20).sum()),"drop_le_-30_instances":int((d<=-30).sum())}
        # uniform-drop players: >=6 active cats sharing modal delta <=-15
        rowlook=[{r["ptr"]:r for r in s["rows"]} for s in snaps]
        uni={}
        up_uids={}
        for a,b in [(0,1),(1,2)]:
            d=cats[b]-cats[a]; lst=[]; mags=Counter(); teamch=0; sharp=[]
            for i in range(d.shape[0]):
                act=cats[a][i]>-100
                if act.sum()>=6:
                    mode,c=Counter(d[i][act].tolist()).most_common(1)[0]
                    if c>=6 and mode<=-15:
                        lst.append(i); mags[int(mode)]+=1
                        if rowlook[a][com[i]].get("team_ptr")!=rowlook[b][com[i]].get("team_ptr"): teamch+=1
            if lst:
                sharp=[float(x) for x in (i16(Ms[b],0x258)[lst]-i16(Ms[a],0x258)[lst])]
            uni[f"leg{a}->{b}"]={"n_players":len(lst),"magnitude_hist":[[k,v] for k,v in mags.most_common()],
                "team_changed_among_them":teamch,
                "sharpness_delta_mean":round(float(np.mean(sharp)),1) if sharp else None,
                "sharpness_delta_mean_all":round(float((i16(Ms[b],0x258)-i16(Ms[a],0x258)).mean()),1)}
            up_uids[f"leg{a}->{b}"]=set(uid[lst].tolist()) if lst else set()
        # start->delta pos table (full)
        p0,p2=pos[0],pos[2]; pd=p2-p0
        starttab={}
        for st in range(1,21):
            m=p0==st
            if m.sum(): starttab[str(st)]={"n":int(m.sum()),"mean_delta":round(float(pd[m].mean()),4),
                "up_pct":round(100*float((pd[m]>0).mean()),3),"down_pct":round(100*float((pd[m]<0).mean()),3),
                "max_delta":int(pd[m].max()),"min_delta":int(pd[m].min())}
        ch=pd!=0
        vers0=Ms[0][:,0x190].astype(int)
        neg_mask=(pd<0)
        out={
          "height":{"leg1_growers":len(grow[0]),"leg2_growers":len(grow[1]),
            "leg_overlap":len(grow[0]&grow[1]),
            "full_growers":len(grow[0]|grow[1]),
            "full_delta_hist":[[int(k),int(v)] for k,v in Counter((h[2]-h[0]).tolist()).items() if k!=0],
            "grower_age_max_t0":int(age[h[2]>h[0]].max()) if (h[2]>h[0]).any() else None,
            "growers_age_gt18":int((age[h[2]>h[0]]>18).sum())},
          "pos":{"leg1":pos_leg(0,1),"leg2":pos_leg(1,2),"full":pos_leg(0,2),
            "per_slot_changed_full":[int(x) for x in ch.sum(axis=0)],
            "start_to_delta_full":starttab,
            "changed_start_hist":[[int(k),int(v)] for k,v in Counter(p0[ch].tolist()).most_common()],
            "changed_end_hist":[[int(k),int(v)] for k,v in Counter(p2[ch].tolist()).most_common()],
            "up_then_down_instances":int(((pos[1]-pos[0]>0)&(pos[2]-pos[1]<0)).sum()),
            "down_then_up_instances":int(((pos[1]-pos[0]<0)&(pos[2]-pos[1]>0)).sum()),
            "vers_ge80_negative_instances_full":int((neg_mask & (vers0[:,None]>=80)).sum()),
            "vers_ge80_players":int((vers0>=80).sum())},
          "cats":{"range_t0":[int(cats[0].min()),int(cats[0].max())],
            "cat1_nonGK_minus100_exceptions":int(((cats[0][:,1]!=-100)&(Ms[0][:,0x150]<14)).sum()),
            "leg1":cat_leg(0,1),"leg2":cat_leg(1,2),"full":cat_leg(0,2),
            "n_at_minus100_per_snap":[int((c==-100).sum()) for c in cats],
            "n_at_plus50_per_snap":[int((c==50).sum()) for c in cats],
            "uniform_drop":uni},
        }
        # cats start-bucket behaviour per leg
        cb={}
        for a,b in [(0,1),(1,2)]:
            d=cats[b]-cats[a]; entry={}
            for lo,hi,lab in [(-100,-100,"-100"),(-99,-1,"-99..-1"),(0,24,"0..24"),(25,49,"25..49"),(50,50,"50")]:
                m=(cats[a]>=lo)&(cats[a]<=hi)
                entry[lab]={"n":int(m.sum()),"mean_delta":round(float(d[m].mean()),3) if m.sum() else None,
                    "frac_drop20":round(float((d[m]<=-20).mean()),4) if m.sum() else None}
            sel=cats[a]==50
            entry["start50_end_top"]=[[int(k),int(v)] for k,v in Counter(cats[b][sel].tolist()).most_common(6)]
            selm=cats[a]==-100
            entry["start-100_stays_frac"]=round(float((cats[b][selm]==-100).mean()),4)
            cb[f"leg{a}->{b}"]=entry
        out["cats"]["start_bucket"]=cb
        # corr cat delta with CA delta (full)
        cad=u16(Ms[2],0x264)-u16(Ms[0],0x264); dcat=cats[2]-cats[0]
        out["cats"]["corr_with_CA_full"]=[round(float(np.corrcoef(dcat[:,k],cad)[0,1]),3) for k in range(9)]
        datt=Ms[2][:,0x15F:0x15F+54].astype(int)-Ms[0][:,0x15F:0x15F+54].astype(int)
        dropg=(dcat<=-20).any(axis=1)
        out["cats"]["dropgroup_vs_rest"]={"drop_players":int(dropg.sum()),
            "attr_sum_mean_drop":round(float(datt[dropg].sum(axis=1).mean()),2),
            "attr_sum_mean_rest":round(float(datt[~dropg].sum(axis=1).mean()),2),
            "CA_mean_drop":round(float(cad[dropg].mean()),3),"CA_mean_rest":round(float(cad[~dropg].mean()),3)}
        return out, grow
    res["w4_legs"], grow4 = legs_analysis(W4, w4s, com4, "w4")
    res["w2_legs_clean"], grow2 = legs_analysis(W2, w2s, com2, "w2")

    # height cross-session nesting (by uid)
    res["height_cross_session"]={
        "w4_growers":len(grow4[0]|grow4[1]),"w2_growers":len(grow2[0]|grow2[1]),
        "overlap":len((grow4[0]|grow4[1])&(grow2[0]|grow2[1])),
        "w2leg1_subset_w4leg1":len(grow2[0]&grow4[0]),
        "w4leg2_in_w2leg2":len(grow4[1]&grow2[1]),
        "note":"All W4 growers also grow in W2; all W2-leg1 (<=d218) growers already grew in W4 leg1 (<=d226).",
    }
    # CA cross-session correlation by uid (clean)
    def ca_delta_by_uid(Ms):
        uid=u32(Ms[0],0x294); d=u16(Ms[2],0x264)-u16(Ms[0],0x264)
        return {int(u):int(d[i]) for i,u in enumerate(uid)}
    c4=ca_delta_by_uid(W4); c2=ca_delta_by_uid(W2); ks=sorted(set(c4)&set(c2))
    res["ca_cross_session"]={"n":len(ks),
        "corr":round(float(np.corrcoef([c4[k] for k in ks],[c2[k] for k in ks])[0,1]),4),
        "sign_agree_frac":round(float(np.mean([np.sign(c4[k])==np.sign(c2[k]) for k in ks])),4),
        "both_changed":int(sum(1 for k in ks if c4[k]!=0 and c2[k]!=0))}

    # --- full offset scan (1216 producer chunk), W4 full + focus offsets ---
    def scan(Ms, label):
        ch=(Ms[0]!=Ms[2]); cnt=ch.sum(axis=0)
        order=np.argsort(-cnt)[:40]
        top=[]
        for o in order:
            o=int(o); v=Ms[0][:,o].astype(int); d=Ms[2][:,o].astype(int)-v
            top.append({"offset":hex(o),"changed":int(cnt[o]),"pct":round(100*float(cnt[o]/len(v)),2),
                        "t0_min":int(v.min()),"t0_max":int(v.max()),"distinct_t0":int(len(set(v.tolist()))),
                        "up":int((d>0).sum()),"down":int((d<0).sum()),
                        "cross_session_t0_diff_players":int(xcnt[o])})
        focus={}
        for o in [0x28,0x65,0x1C8,0x1D8,0x1DA,0x1E0,0x1F1,0x1FE,0x200,0x204,0x21A,0x21E,0x220,0x26C,0x27A,0x27E,0x3F0]:
            v=Ms[0][:,o].astype(int); d=Ms[2][:,o].astype(int)-v
            u16v=u16(Ms[0],o) if o+1<L else v
            focus[hex(o)]={"changed":int(cnt[o]),"t0_u8_range":[int(v.min()),int(v.max())],
                "t0_u8_top":[[int(k),int(vv)] for k,vv in Counter(v.tolist()).most_common(3)],
                "t0_u16_distinct":int(len(set(u16v.tolist()))),"delta_min":int(d.min()),"delta_max":int(d.max()),
                "cross_session_t0_diff_players":int(xcnt[o])}
        beyond={hex(o):int(cnt[o]) for o in range(W,L) if cnt[o]>1000}
        return {"top40":top,"focus":focus,"changed_over_1000_beyond_0x3C8":beyond}
    res["offset_scan_w4full"] = scan(W4,"w4")
    res["offset_scan_w2full_clean"] = scan(W2,"w2")

    # --- singletons ---
    sing={}
    for fn in ["singleton_retirement_manager.bin","singleton_training_manager.bin","singleton_tactics_manager.bin"]:
        w4d=[(ROOT/"captures"/"wave4_fm27"/n/fn).read_bytes() for n in ["snap_t0","snap_t_hook10","snap_t_d243"]]
        w2d=[(ROOT/"captures"/"wave2_dynamic"/n/fn).read_bytes() for n in ["clean_snap_t0","clean_snap_t1","clean_snap_t30"]]
        sing[fn]={
          "w4_diff_bytes_leg1":int(sum(1 for x,y in zip(w4d[0],w4d[1]) if x!=y)),
          "w4_diff_bytes_leg2":int(sum(1 for x,y in zip(w4d[1],w4d[2]) if x!=y)),
          "cross_session_t0_diff_bytes":int(sum(1 for x,y in zip(w4d[0],w2d[0]) if x!=y)),
          "u32_at_24_w4": [int.from_bytes(d[24:28],"little") for d in w4d],
          "u32_at_24_w2": [int.from_bytes(d[24:28],"little") for d in w2d],
          "byte_at_56_w4": [d[56] for d in w4d],
          "bytes_at_152_153_w4": [[d[152],d[153]] for d in w4d],
        }
    res["singletons"]=sing
    res["retirement_conclusion"]={
        "w4_pool_exits_33d":0,
        "evidence":"Retirement-manager dump bytes change every leg in W4 (incl. +56/+152 pointer-sized "
                   "fields drifting) while the player pool is byte-identical in membership; >50% of the "
                   "8192-byte dump differs cross-session at the same game date (heap pointers). No byte "
                   "of this dump can be associated with retirement events from this corpus. The only "
                   "candidate exits are W2's two lost uids (ages 31/32 at disappearance window)."}

    (OUT/"lifecycle_wave4.json").write_text(json.dumps(res,ensure_ascii=False,indent=1),encoding="utf-8")
    print("W4 span",res["snapshot_inventory"]["wave4_span_days"],"d; pool common3 uid",res["pool_sets"]["w4_uid_common3"])
    print("W2 lost",res["pool_sets"]["w2_lost_uids_t0_not_t30"],"gained",res["pool_sets"]["w2_gained_uids_t30_not_t0"])
    print("ages W4",res["w4_full33d"]["age_min"],"-",res["w4_full33d"]["age_max"],"age31 n=",res["w4_full33d"]["age31_n"],"33-40 n=",res["w4_full33d"]["age33_40_n"])
    print("height W4 legs",res["w4_legs"]["height"],"cross",res["height_cross_session"])
    print("wrote lifecycle_wave4.json")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
