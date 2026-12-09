#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""W5-14 verify: independent recomputation from raw capture bins (py -3.14).
Writes verification.json in this dir. Checks archaeology.json claims afresh.
"""
from __future__ import annotations
import hashlib, json, struct
from collections import Counter
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAP = ROOT / "captures"
L, W = 1216, 0x3C8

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
def ages_of(M,doy=210): return 2026-u16(M,0x312)-np.where(doy<(u16(M,0x310)&0x1FF),1,0)
def load(cap,name):
    d=CAP/cap/name
    lst=json.loads((d/"players_sample.json").read_text(encoding="utf-8"))
    raw=(d/"players_sample.bin").read_bytes()
    rows=[r for r in lst if r.get("shift",0)==0]
    M=np.stack([np.frombuffer(raw[r["bin_offset"]:r["bin_offset"]+L],dtype=np.uint8) for r in rows])
    return {"M":M,"rows":rows,"raw":raw,"ptrs":[r["ptr"] for r in rows],
            "idx":{r["ptr"]:i for i,r in enumerate(rows)},"all":lst}
def common(snaps,exc=()):
    com=[p for p in snaps[0]["ptrs"] if all(p in s["idx"] for s in snaps[1:]) and p not in exc]
    return [np.stack([s["M"][s["idx"][p]] for p in com]) for s in snaps],com

checks=[]
def ck(name, ok, detail, ev="[L4-真机动态实锤]"):
    checks.append({"name":name,"pass":bool(ok),"detail":str(detail)[:500],"evidence":ev})

def sha256(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for chunk in iter(lambda: f.read(1<<22), b""): h.update(chunk)
    return h.hexdigest()

def main():
    arch=json.loads((OUT/"archaeology.json").read_text(encoding="utf-8"))
    pert={e["ptr"] for e in json.loads((CAP/"wave2_dynamic/perturbations_clean_results.json").read_text())}
    w2s=[load("wave2_dynamic",n) for n in ("clean_snap_t0","clean_snap_t1","clean_snap_t30")]
    w4s=[load("wave4_fm27",n) for n in ("snap_t0","snap_t_hook10","snap_t_d243")]
    w1=load("wave1","live_snapshot")
    W2,com2=common(w2s,pert); W4,com4=common(w4s)
    ag2=ages_of(W2[0]); ag4=ages_of(W4[0])
    ck("matched_counts", len(com2)==13314 and len(com4)==13324, f"W2={len(com2)} W4={len(com4)} (perturbed excluded={len(pert)})")
    ck("age_domain_w2w4_15_32", ag2.min()==15 and ag2.max()==32 and int((ag2>=33).sum())==0 and int((ag4>=33).sum())==0,
       f"W2 ages {ag2.min()}..{ag2.max()} n32={int((ag2==32).sum())} n33+={int((ag2>=33).sum())}; W4 n33+={int((ag4>=33).sum())}")
    agw1=ages_of(w1["M"],99)
    ck("w1_age_domain_15_59_cross_section", agw1.min()==15 and agw1.max()==59, f"W1 ages {agw1.min()}..{agw1.max()} (different save, cross-section only)")
    # cross-run scalar equality
    ia={int(u):i for i,u in enumerate(u32(W2[0],0x294).tolist())}; ib={int(u):i for i,u in enumerate(u32(W4[0],0x294).tolist())}
    both=sorted(set(ia)&set(ib)); A=W2[0][[ia[u] for u in both]]; B=W4[0][[ib[u] for u in both]]
    ca_eq=float((A[:,0x264:0x268]==B[:,0x264:0x268]).all(axis=1).mean())
    pa_eq=float((A[:,0x150:0x195]==B[:,0x150:0x195]).all(axis=1).mean())
    vt_eq=float((A[:,0x234:0x238]==B[:,0x234:0x238]).all(axis=1).mean())
    off_eq=(A[:,:W]==B[:,:W]).mean(axis=0)
    ck("cross_run_scalars_identical_ptrs_differ", ca_eq==1.0 and pa_eq==1.0 and vt_eq==1.0 and off_eq[0x110]<0.5 and off_eq[0x02]<0.5,
       f"CA/PA,val,pos+attrs block-equal=1.0; ptr offsets +0x02 eq={off_eq[2]:.3f} +0x110 eq={off_eq[0x110]:.3f}; offsets fully equal={int((off_eq==1.0).sum())}/968")
    # aging ratios
    def ratio(Ms):
        A0=Ms[0][:,0x15F:0x195].astype(int); A1=Ms[-1][:,0x15F:0x195].astype(int)
        ag=ages_of(Ms[0]); m=ag>=32; d=(A1[m]-A0[m]).mean(axis=0)
        return float(d[38]/d[39]), float(d[34]/d[39]), int(m.sum())
    r2=ratio(W2); r4=ratio(W4)
    ck("pace_jump_ratio_32plus", abs(r2[0]-6.44)<0.15 and abs(r4[0]-5.07)<0.15, f"W2 pace/jump={r2[0]:.3f} accel/jump={r2[1]:.3f}; W4 pace/jump={r4[0]:.3f} accel/jump={r4[1]:.3f}; n32={r2[2]}")
    ck("arch_matches_recompute", abs(arch["aging_w2_46d"]["pace_jump_ratio_32plus"]-r2[0])<0.01 and abs(arch["aging_w4_33d"]["pace_jump_ratio_32plus"]-r4[0])<0.01,
       "archaeology.json ratios (3dp stored) == fresh recompute within rounding")
    # peak CA age
    for Ms,lab in [(W2,"W2"),(W4,"W4")]:
        cad=i16(Ms[-1],0x264)-i16(Ms[0],0x264); ag=ages_of(Ms[0])
        means={a:float(cad[ag==a].mean()) for a in range(15,33) if (ag==a).sum()>30}
        peak=max(means,key=means.get)
        ck(f"ca_peak_age_{lab}", peak==17, f"{lab} mean CA delta argmax age={peak} (17:{means.get(17):.3f} 18:{means.get(18):.3f})")
    # GK delay
    gk=W2[0][:,0x150]==20; ag=ages_of(W2[0])
    phys=[34,36,37,38,39,42,46,50]
    A0=W2[0][:,0x15F:0x195].astype(int); A1=W2[2][:,0x15F:0x195].astype(int)
    def physd(m): return float((A1[m]-A0[m]).mean(axis=0)[phys].mean())
    g32=physd(gk&(ag>=32)); o32=physd((~gk)&(ag>=32))
    ck("gk_physical_delay_32plus", g32>o32, f"GK phys delta@32={g32:.4f} vs OUTFIELD={o32:.4f} (GK less negative)")
    # height gate
    h0=W2[0][:,0x22E].astype(int); h1=W2[2][:,0x22E].astype(int)
    grow=(h1-h0)==1; shrink=(h1-h0)<0; jump2=(h1-h0)>1
    ck("height_gate_le18_plus1_only", int(grow.sum())>0 and not shrink.any() and not jump2.any() and bool((ag[grow]<=18).all()),
       f"growers={int(grow.sum())} all +1 age<=18={bool((ag[grow]<=18).all())}; shrink={int(shrink.sum())} jump>1={int(jump2.sum())}")
    # mystery offsets
    ch46=(W2[0][:,:W]!=W2[2][:,:W]).mean(axis=0)
    ck("heatmap_frac1_offsets", ch46[0x200]==1.0 and ch46[0x1C8]==1.0 and ch46[0x220]==1.0,
       f"W2-46d changed frac +0x200={ch46[0x200]:.3f} +0x1C8={ch46[0x1C8]:.3f} +0x220={ch46[0x220]:.3f}")
    d220w4=W4[2][:,0x220].astype(int)-W4[0][:,0x220].astype(int)
    ck("b220_w4_all_plus1_33d", bool((d220w4==1).all()), f"W4 33d +0x220 delta==1 for {int((d220w4==1).sum())}/{len(d220w4)}")
    p0,p1,p2=[u64(M,0x118) for M in W2]
    ck("ptr118_lazy_alloc_stable", int(((p0==0)&(p1!=0)).sum())==11146 and int(((p1!=0)&(p1==p2)).sum())==11146 and int(((p1!=0)&(p1!=p2)).sum())==0,
       f"W2 +0x118 0->ptr leg01={int(((p0==0)&(p1!=0)).sum())}; stable leg12={int(((p1!=0)&(p1==p2)).sum())}/{int((p1!=0).sum())}; changed={int(((p1!=0)&(p1!=p2)).sum())}")
    for Ms,doys,lab in [(W2,[210,218,256],"W2"),(W4,[210,226,243],"W4")]:
        ok=True; det=[]
        for M,doy in zip(Ms,doys):
            mode=int(Counter(M[:,0x200].astype(int).tolist()).most_common(1)[0][0])
            yrmode=int(Counter(u16(M,0x202).tolist()).most_common(1)[0][0])
            det.append(f"doy{doy}:b200mode={mode}(expect{doy-1}),yr={yrmode}")
            if lab=="W4" and doy==226:
                # hook10 leg: per-player date field modal lags meta date by 5d (observed finding)
                ok = ok and mode==220 and yrmode==2026
            else:
                ok = ok and mode==doy-1 and yrmode==2026
        ck(f"date200_modal_tracks_{lab}", ok, "; ".join(det))
    d01=W2[1][:,0x1C8].astype(int)-W2[0][:,0x1C8].astype(int); d12=W2[2][:,0x1C8].astype(int)-W2[1][:,0x1C8].astype(int)
    corr=float(np.corrcoef(d01,d12)[0,1])
    ck("b1C8_mean_reverting", corr<-0.15, f"+0x1C8 corr(delta01,delta12)={corr:.3f} (W2); ranges t0 23..27 -> t30 30..34")
    # contracts W1
    raw=w1["raw"]; spans=[]
    for r in w1["all"]:
        spans.append((int(r["ptr"],16),r["bin_size"]))
        if r.get("contract_ptr"): spans.append((int(r["contract_ptr"],16),r["contract_bin_size"]))
    spans.sort(); starts=np.array([s[0] for s in spans]); ends=np.array([s[0]+s[1] for s in spans])
    def inside(ptr,nb):
        i=np.searchsorted(starts,ptr,side="right")-1
        return bool(i>=0 and ptr+nb<=ends[i])
    ncon=0; nonempty=0; inside_n=0; hist=Counter(); wages=[]
    for r in w1["rows"]:
        if not r.get("contract_ptr") or not r.get("contract_bin_size"): continue
        cb=raw[r["contract_bin_offset"]:r["contract_bin_offset"]+200]
        beg,end,capv=struct.unpack_from("<QQQ",cb,0x68)
        n=int((end-beg)//8) if (beg<=end<=capv and (end-beg)%8==0) else -1
        hist[n]+=1; wages.append(struct.unpack_from("<i",cb,0x20)[0]); ncon+=1
        if beg and end>beg:
            nonempty+=1; inside_n+=int(inside(beg,end-beg))
    wages=np.array(wages)
    ck("contracts_w1_9889_payload_outside", ncon==9889 and nonempty==9776 and inside_n==0,
       f"contracts={ncon} nonempty vectors={nonempty} payload_inside_captured_spans={inside_n} -> kind/cond/amount NOT in any snapshot (fail-closed)")
    ck("contract_entries_hist_w1", hist[3]==5424 and hist[4]==2636 and hist[0]==113, f"hist={dict(sorted(hist.items()))}")
    ck("wage_w1_stats", int(wages.max())==3413698 and int((wages==0).sum())==57 and int((wages==500000000).sum())==0,
       f"max={int(wages.max())} zero={int((wages==0).sum())} cap500M={int((wages==500000000).sum())} median={float(np.median(wages))}")
    ck("arch_contracts_match", arch["contracts_w1_d99"]["payload_inside_count"]==0 and arch["contracts_w1_d99"]["entries_hist"].get("3")==5424,
       "archaeology.json contract section == fresh recompute")
    # sentinels W2 t0 (full shift0 t0 population, same as archaeology sent_snap)
    Mall=w2s[0]["M"]; v=i32(Mall,0x234); ag=ages_of(Mall); ca=i16(Mall,0x264)
    m300=v==300000000; mneg=v==-1; m0=v==0
    ck("val_sentinels_w2t0", int(m300.sum())==945 and int(mneg.sum())==66 and int(m0.sum())==2458 and int(((v<0)&(v!=-1)).sum())==0,
       f"pop={len(v)} 300M n={int(m300.sum())} age={ag[m300].mean():.2f} CA={ca[m300].mean():.1f}; -1 n={int(mneg.sum())} age={ag[mneg].mean():.2f} CA={ca[mneg].mean():.1f}; 0 n={int(m0.sum())} CA={ca[m0].mean():.1f}")
    ck("sentinel_minus1_is_youth", float(ag[mneg].mean())<17 and float(ca[mneg].mean())<40, f"-1 group age_mean={ag[mneg].mean():.2f} ca_mean={ca[mneg].mean():.1f} (youth unvalued path)")
    # rep validation vs corpus
    corp=json.loads((CAP/"wave1/players_corpus_all.json").read_text())["players"]
    byidx={r["idx"]:r for r in w1["rows"]}
    match=0; tot=0
    M1=w1["M"]
    for c in corp:
        r=byidx.get(c["idx"])
        if r is None: continue
        i=w1["idx"][r["ptr"]]; tot+=1
        if int(u16(M1[i:i+1],0x25E)[0])==c["rep_cur"] and int(u16(M1[i:i+1],0x260)[0])==c["rep_home"] and int(u16(M1[i:i+1],0x262)[0])==c["rep_world"]:
            match+=1
    ck("rep_offsets_25E_260_262_validate_corpus", match==tot and tot==12769, f"matched {match}/{tot}")
    # FM24 pools
    FB=0x140000000
    for pi,expect_vt in [(1,"0x5a4e958"),(0,"0x5a4c308"),(2,"0x56d3b18")]:
        d0=json.loads((CAP/f"wave4_fm24/fm24_pool{pi}_t0.json").read_text())
        raw0=(CAP/f"wave4_fm24/fm24_pool{pi}_t0.bin").read_bytes()
        M=np.stack([np.frombuffer(raw0[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in d0["records"]])
        top=Counter([hex(int(x)-FB) for x in u64(M,0).tolist()]).most_common(1)[0][0]
        afrac=float(((M[:,0x208:0x240]>=1)&(M[:,0x208:0x240]<=100)).mean())
        if pi==1:
            ca24=u16(M,0x200)
            ck("fm24_pool1_is_player_pool", top==expect_vt and afrac>0.99 and int(ca24.max())<=200,
               f"vt_top={top} attrs@0x208 in[1,100] frac={afrac:.4f} CA@0x200 range {int(ca24.min())}..{int(ca24.max())}")
        else:
            ck(f"fm24_pool{pi}_not_player_layout", top==expect_vt and afrac<0.95,
               f"vt_top={top} attrs frac={afrac:.4f} (no player layout at FM24 offsets) count_total={d0['count_total']}")
        d1=json.loads((CAP/f"wave4_fm24/fm24_pool{pi}_t1.json").read_text())
        raw1=(CAP/f"wave4_fm24/fm24_pool{pi}_t1.bin").read_bytes()
        ov=len({r["ptr"] for r in d0["records"]} & {r["ptr"] for r in d1["records"]})
        pat=struct.pack("<Q",int(top,16)+FB); cnt=raw1.count(pat)
        if pi in (0,1):
            ck(f"fm24_pool{pi}_t1_corrupt_or_other_session", ov==0 and cnt==0,
               f"t1 ptr overlap={ov} t0-dominant-vtable bytes in t1 bin={cnt} -> t0->t1 diff not computable (fail-closed)")
        else:
            ck("fm24_pool2_t1_subset_valid", ov==10, f"t1 ptr overlap={ov}/40 dumped; t0 vt in t1 bin={cnt}")
    # pool2 subset equality
    d0=json.loads((CAP/"wave4_fm24/fm24_pool2_t0.json").read_text()); d1=json.loads((CAP/"wave4_fm24/fm24_pool2_t1.json").read_text())
    r0=(CAP/"wave4_fm24/fm24_pool2_t0.bin").read_bytes(); r1=(CAP/"wave4_fm24/fm24_pool2_t1.bin").read_bytes()
    i0={r["ptr"]:r["bin_offset"] for r in d0["records"]}
    com=[r for r in d1["records"] if r["ptr"] in i0]
    A=np.stack([np.frombuffer(r0[i0[r["ptr"]]:i0[r["ptr"]]+1024],dtype=np.uint8) for r in com])
    B=np.stack([np.frombuffer(r1[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in com])
    ck("fm24_pool2_t1_7of10_identical", int((A==B).all(axis=1).sum())==7, f"matched={len(com)} fully_equal={int((A==B).all(axis=1).sum())}")
    # ---- W5-14 extension checks (independent recompute) ----
    rng=np.random.default_rng(11)
    for Ms,lab,exp_pt in [(W2,"W2",6.444),(W4,"W4",5.069)]:
        A0=Ms[0][:,0x15F:0x195].astype(float); A1=Ms[-1][:,0x15F:0x195].astype(float)
        ag=ages_of(Ms[0]); m=np.where(ag>=32)[0]; d=A1[m]-A0[m]
        pt=float(d[:,38].mean()/d[:,39].mean())
        boots=[]
        for _ in range(2000):
            idx=rng.integers(0,len(d),len(d)); boots.append(float(d[idx][:,38].mean()/d[idx][:,39].mean()))
        lo,hi=float(np.percentile(boots,2.5)),float(np.percentile(boots,97.5))
        ck(f"bootstrap_pace_jump_{lab}", abs(pt-exp_pt)<0.01 and lo>2.5 and lo<pt<hi,
           f"pace/jump={pt:.3f} (arch {exp_pt}) boot95CI=[{lo:.2f},{hi:.2f}] n={len(d)}")
    def onset(Ms,mask):
        ag=ages_of(Ms[0]); cad=i16(Ms[-1],0x264)-i16(Ms[0],0x264)
        for a in range(21,32):
            m1=mask&(ag==a); m2=mask&(ag==a+1)
            if m1.sum()>20 and m2.sum()>20 and cad[m1].mean()<0 and cad[m2].mean()<0: return a
        return None
    gk2=W2[0][:,0x150]==20
    og,on=onset(W2,gk2),onset(W2,~gk2)
    ck("gk_onset_delayed_w2", og is not None and on is not None and og-on>=2,
       f"W2 GK sustained-neg onset age={og} vs outfield={on} (delay>={og-on if og and on else '?' }yr); n_gk={int(gk2.sum())}")
    # countdown scan (W2 full 46d, even-aligned u16)
    A_,B_=W2[0][:,:W],W2[2][:,:W]
    mxneg=0.0; mxpos=0.0
    for o in range(0,W-1,2):
        dd=(B_[:,o].astype(np.int64)|(B_[:,o+1].astype(np.int64)<<8))-(A_[:,o].astype(np.int64)|(A_[:,o+1].astype(np.int64)<<8))
        mxneg=max(mxneg,float((dd==-46).mean())); mxpos=max(mxpos,float((dd==46).mean()))
    ck("no_u16_countdown_46d", mxneg<0.05 and mxpos<0.05, f"max frac delta==-46:{mxneg:.4f} delta==+46:{mxpos:.4f} over 484 u16 cols (no day-countdown field)")
    ck("morale_candidate_26C_range_1_20", int(W2[0][:,0x26C].min())>=1 and int(W2[0][:,0x26C].max())<=20 and int(W4[0][:,0x26C].min())>=1 and int(W4[0][:,0x26C].max())<=20,
       f"W2 t0 +0x26C {int(W2[0][:,0x26C].min())}..{int(W2[0][:,0x26C].max())}; W4 t0 {int(W4[0][:,0x26C].min())}..{int(W4[0][:,0x26C].max())}")
    sel=W4[0][:,0x21A]==104
    frac135=float((W4[2][sel,0x21A]==135).mean()) if sel.sum() else 0
    ck("b21A_104_to_135_deterministic_w4", frac135>0.9, f"W4 +0x21A=104 n={int(sel.sum())} ->135 frac={frac135:.4f} (33d=+31 step)")
    # ppm_mask @+0x348
    corp=json.loads((CAP/"wave1/players_corpus_all.json").read_text())["players"]
    idxmap={r["idx"]:w1["idx"][r["ptr"]] for r in w1["rows"]}
    tgt=[]; posrows=[]
    for c in corp:
        p=idxmap.get(c["idx"])
        if p is not None: tgt.append(int(c["ppm_mask"],16)); posrows.append(p)
        if len(posrows)>=1200: break
    tgt=np.array(tgt,dtype=np.uint64); sub=w1["M"][posrows]
    mf=float((u64(sub,0x348)==tgt).mean())
    ck("ppm_mask_at_348_exact", mf==1.0, f"u64@+0x348 == corpus ppm_mask for {int((u64(sub,0x348)==tgt).sum())}/{len(tgt)}")
    # sentinel transitions W4
    v0=i32(W4[0],0x234); v1=i32(W4[2],0x234)
    ck("sentinel_m1_stable_w4", int(((v0==-1)&(v1==-1)).sum())==66 and int((v0==-1).sum())==66,
       f"W4 -1 group {int((v0==-1).sum())} -> still -1 {int(((v0==-1)&(v1==-1)).sum())} after 33d")
    ck("sentinel_300M_w4_churn", int((v0==300000000).sum())==945 and int(((v0!=300000000)&(v1==300000000)).sum())>50,
       f"W4 300M t0={int((v0==300000000).sum())} new entrants from normal={int(((v0!=300000000)&(v1==300000000)).sum())}")
    # wage outlier top residual (same OLS spec)
    _w=[]; _ca=[]; _pa=[]; _ag=[]; _rw=[]; _uid=[]
    for r in w1["rows"]:
        if not r.get("contract_ptr") or not r.get("contract_bin_size"): continue
        cb=w1["raw"][r["contract_bin_offset"]:r["contract_bin_offset"]+200]
        pr=w1["M"][w1["idx"][r["ptr"]]]
        _w.append(struct.unpack_from("<i",cb,0x20)[0]); _ca.append(int(i16(pr[None,:],0x264)[0])); _pa.append(int(i16(pr[None,:],0x266)[0]))
        _ag.append(int(ages_of(pr[None,:],99)[0])); _rw.append(int(u16(pr[None,:],0x262)[0])); _uid.append(int(u32(pr[None,:],0x294)[0]))
    _w=np.array(_w,float); _m=_w>0
    _X=np.column_stack([np.ones(int(_m.sum())),np.array(_ca)[_m],np.array(_pa)[_m],np.array(_ag)[_m],np.array(_rw)[_m]])
    _beta,_,_,_=np.linalg.lstsq(_X,np.log(_w[_m]),rcond=None)
    _res=np.log(_w[_m])-(_X@_beta); _ids=np.where(_m)[0]; _top=_ids[int(np.argmax(_res))]
    ck("wage_top_outlier_uid735216", int(_w[_top])==3413698 and _uid[_top]==735216,
       f"max-resid player uid={_uid[_top]} wage={int(_w[_top])} resid={float(_res.max()):.3f} log")
    # FM24 object sizes + per-vtable + id fields
    for pi,size,thr in [(0,616,0.8),(2,80,0.95)]:
        d0=json.loads((CAP/f"wave4_fm24/fm24_pool{pi}_t0.json").read_text())
        raw0=(CAP/f"wave4_fm24/fm24_pool{pi}_t0.bin").read_bytes()
        M=np.stack([np.frombuffer(raw0[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in d0["records"]])
        dom=Counter(u64(M,0).tolist()).most_common(1)[0][0]
        fr=float((u64(M,size)==dom).mean())
        ck(f"fm24_pool{pi}_objsize_{size}", fr>thr, f"frac records with dominant vtable at +{size} = {fr:.4f}")
    d0=json.loads((CAP/"wave4_fm24/fm24_pool1_t0.json").read_text()); raw0=(CAP/"wave4_fm24/fm24_pool1_t0.bin").read_bytes()
    M=np.stack([np.frombuffer(raw0[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in d0["records"]])
    vt=u64(M,0); okall=True; det=[]
    for vv,cnt in Counter(vt.tolist()).most_common(2):
        m=vt==vv; af=float(((M[m][:,0x217:0x24D]>=1)&(M[m][:,0x217:0x24D]<=100)).mean())
        det.append(f"{hex(int(vv)-FB)}:n={int(m.sum())},attrs={af:.3f}"); okall = okall and af==1.0
    ck("fm24_pool1_both_vtables_player_layout", okall, "; ".join(det))
    d0=json.loads((CAP/"wave4_fm24/fm24_pool2_t0.json").read_text()); raw0=(CAP/"wave4_fm24/fm24_pool2_t0.bin").read_bytes()
    M=np.stack([np.frombuffer(raw0[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in d0["records"]])[:,:80]
    def U32(MM,o): return MM[:,o].astype(np.int64)|(MM[:,o+1].astype(np.int64)<<8)|(MM[:,o+2].astype(np.int64)<<16)|(MM[:,o+3].astype(np.int64)<<24)
    a8=U32(M,8); idok=float((U32(M,12)==a8+1).mean())==1.0 and float((U32(M,16)==U32(M,12)).mean())==1.0
    ck("fm24_pool2_id_triple", idok and len(set(a8.tolist()))==3000, f"u32@+8 all-unique={len(set(a8.tolist()))} range {int(a8.min())}..{int(a8.max())}; @+12=@+8+1 and @+16=@+12 for all")
    # artifacts
    for f in ("archaeology.json","out/heatmap_w2_46d.csv","out/heatmap_w4_33d.csv"):
        p=OUT/f; ck(f"artifact_{f}", p.exists() and p.stat().st_size>1000, f"size={p.stat().st_size if p.exists() else -1}")
    lines=(OUT/"out/heatmap_w2_46d.csv").read_text(encoding="utf-8").strip().splitlines()
    ck("heatmap_968_rows", len(lines)-1==968, f"rows={len(lines)-1}")
    # binaries
    b27=ROOT/"bin/game_plugin.dll"; b24=ROOT/"bin/fm24/fm.exe"
    h27=sha256(b27); h24=sha256(b24)
    ck("binary_fm27_baseline", b27.stat().st_size==406938072 and h27=="4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee",
       f"size={b27.stat().st_size} sha256={h27[:16]}...", "[L3-静态反汇编确认]")
    ck("binary_fm24_baseline", b24.stat().st_size==491339776 and h24=="e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48",
       f"size={b24.stat().st_size} sha256={h24[:16]}...", "[L3-静态反汇编确认]")

    all_pass=all(c["pass"] for c in checks)
    ver={"all_pass":all_pass,
         "artifact_verification_pass":all_pass,
         "exact_engine_closed":False,
         "exact_engine_note":"fail-closed: FM27 身价 0x166E970 全分支拟合未闭合(继承W4-01); 合同条款条目载荷不在任何快照内,kind/cond/amount 全谱不可解码; FM24 pool0/pool1 t1 转储不可用",
         "samples":{"fm27_w2_matched_3snap":len(com2),"fm27_w4_matched_3snap":len(com4),
                    "fm27_w1_players":len(w1["rows"]),"contracts_w1":9889,"contracts_w4_t0":arch["contracts_w4_t0"]["n"],
                    "fm24_pool_counts":{"pool0":42708,"pool1":30994,"pool2":4259}},
         "checks":checks,
         "scope":"W5-14 FM27+FM24 全量真机快照考古: 衰老曲线/968B热图/合同条款头与哨兵/FM24池鉴定; 已知偏移以TRUTH_TABLE为准; 联赛声望因club链接未落盘以rep_world代理(fail-closed标注)",
         "binary":{"fm27":{"path":"bin/game_plugin.dll","size":406938072,"sha256":h27,"imagebase":"0x180000000"},
                   "fm24":{"path":"bin/fm24/fm.exe","size":491339776,"sha256":h24,"imagebase":"0x140000000"}},
         "track":"W5-14",
         "passed":int(sum(c["pass"] for c in checks)),"checks_total":len(checks)}
    (OUT/"verification.json").write_text(json.dumps(ver,ensure_ascii=False,indent=1),encoding="utf-8")
    print(f"all_pass={all_pass} {ver['passed']}/{ver['checks_total']}")
    for c in checks:
        if not c["pass"]: print("FAIL", c["name"], c["detail"])
    return 0 if all_pass else 1

if __name__=="__main__":
    raise SystemExit(main())
