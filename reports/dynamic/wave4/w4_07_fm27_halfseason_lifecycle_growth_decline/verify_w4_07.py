#!/usr/bin/env python3
"""W4-07 verify: independent recomputation from raw capture bins.

Re-parses wave4_fm27 (snap_t0/hook10/d243) and wave2_dynamic (clean t0/t1/t30)
raw players_sample.bin files and asserts the headline lifecycle findings.
Also checks the static training-growth entry prologue at RVA 0x1450290 in
bin/game_plugin.dll (manual PE section mapping, no writes).

Writes verification.json in this output directory. Read-only vs game data.
"""
from __future__ import annotations
import json, struct
from collections import Counter
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
L = 1216
checks = []
def check(name, ok, detail, evidence="[L4-真机动态实锤]"):
    checks.append({"name":name,"pass":bool(ok),"detail":detail,"evidence":evidence})
    print(("PASS " if ok else "FAIL ")+name+": "+detail)

def load(cap,name):
    d=ROOT/"captures"/cap/name
    lst=json.loads((d/"players_sample.json").read_text(encoding="utf-8"))
    raw=(d/"players_sample.bin").read_bytes()
    meta=json.loads((d/"meta.json").read_text(encoding="utf-8"))
    rows=[r for r in lst if r.get("shift",0)==0]
    M=np.empty((len(rows),L),dtype=np.uint8)
    for i,r in enumerate(rows):
        M[i]=np.frombuffer(raw[r["bin_offset"]:r["bin_offset"]+L],dtype=np.uint8)
    return {"name":name,"list":lst,"rows":rows,"meta":meta,"M":M,"ptrs":[r["ptr"] for r in rows],
            "row_by_ptr":{r["ptr"]:r for r in lst}}
def u16(M,o): return M[:,o].astype(int)|(M[:,o+1].astype(int)<<8)
def i16(M,o):
    v=u16(M,o); return np.where(v>=32768,v-65536,v)
def u32(M,o): return (M[:,o].astype(np.int64)|(M[:,o+1].astype(np.int64)<<8)|(M[:,o+2].astype(np.int64)<<16)|(M[:,o+3].astype(np.int64)<<24))
def ages_of(M,doy=210): return 2026-u16(M,0x312)-np.where(doy<(u16(M,0x310)&0x1FF),1,0)
def common(snaps,exclude=frozenset()):
    idxs=[{p:i for i,p in enumerate(s["ptrs"])} for s in snaps]
    com=[p for p in snaps[0]["ptrs"] if all(p in ix for ix in idxs[1:]) and p not in exclude]
    return [np.stack([s["M"][ix[p]] for p in com]) for s,ix in zip(snaps,idxs)],com

def main():
    cap4=ROOT/"captures"/"wave4_fm27"
    present=sorted(p.name for p in cap4.iterdir() if p.is_dir())
    absent=[n for n in ["snap_t_jan","snap_t_feb","snap_t_apr"] if not (cap4/n).exists()]
    w4s=[load("wave4_fm27",n) for n in ["snap_t0","snap_t_hook10","snap_t_d243"]]
    w2s=[load("wave2_dynamic",n) for n in ["clean_snap_t0","clean_snap_t1","clean_snap_t30"]]
    dates4=[s["meta"]["current_date_str"] for s in w4s]; dates2=[s["meta"]["current_date_str"] for s in w2s]
    check("actual_wave4_snapshots_and_dates",
          set(present)=={"snap_t_d243","snap_t_hook10","snap_t0"} and len(absent)==3
          and dates4==["2026-d210","2026-d226","2026-d243"] and dates2==["2026-d210","2026-d218","2026-d256"],
          f"present={present}; taskbook jan/feb/apr absent={absent}; W4 dates={dates4} (33d); W2 dates={dates2} (46d)",
          "[L4-真机动态实锤] meta decode; [证伪旧结论] task-book milestone names do not exist on disk")

    pert=set(e["ptr"] for e in json.loads((ROOT/"captures"/"wave2_dynamic"/"perturbations_clean_results.json").read_text()))
    W4,com4=common(w4s); W2,com2=common(w2s,pert); W2all,_=common(w2s)
    def uidset(s): return set(u32(s["M"],0x294).tolist())
    u4=[uidset(s) for s in w4s]; u2=[uidset(s) for s in w2s]
    shift352=[len(s["list"])-len(s["rows"]) for s in w4s]
    check("w4_pool_zero_exits_shift352_artifact",
          u4[0]==u4[1]==u4[2] and len(u4[0])==13324 and shift352==[38,37,36],
          f"W4 uid@0x294 sets identical all snaps (n={len(u4[0])}); list counts {[len(s['list']) for s in w4s]} "
          f"drop only via shift352 records {shift352}")

    lost=sorted(u2[0]-u2[2]); gained=sorted(u2[2]-u2[0])
    check("w2_lost2_gained6_consecutive_newgens",
          lost==[45035558,67046417] and gained==list(range(2002071876,2002071882)),
          f"lost={lost} gained={gained} (consecutive)")

    age4=ages_of(W4[0])
    check("age_range_15_32_age31_spike_no_33_40",
          int(age4.min())==15 and int(age4.max())==32 and int((age4==31).sum())==3133 and int(((age4>=33)&(age4<=40)).sum())==0,
          f"W4 t0 ages {age4.min()}..{age4.max()}; n31=3133; n33-40=0 (task 15-40 curve truncated by corpus)")

    pa_ok=all(int((i16(W4[2],0x266)!=i16(W4[0],0x266)).sum())==0 for _ in [0]) and int((i16(W2[2],0x266)!=i16(W2[0],0x266)).sum())==0
    viol4=[int((u16(m,0x264)>i16(m,0x266)).sum()) for m in W4]
    viol2clean=[int((u16(m,0x264)>i16(m,0x266)).sum()) for m in W2]
    check("PA_static_and_CA_le_PA_clean",
          pa_ok and viol4==[0,0,0] and viol2clean==[0,0,0],
          f"PA changed W4full=0 W2clean46d=0; CA>PA violations W4={viol4} W2clean={viol2clean} "
          f"(W2 t1 violations exist only in the 8 perturbed players, excluded here)")

    gap=i16(W4[0],0x266)-u16(W4[0],0x264); cad4=u16(W4[2],0x264)-u16(W4[0],0x264)
    check("gap0_players_never_grow",
          int(((gap==0)&(cad4>0)).sum())==0 and int((gap==0).sum())==2364,
          f"PA-CA==0 n=2364, CA-up among them={int(((gap==0)&(cad4>0)).sum())} (hard PA clamp)")

    def growers(Ms):
        uid=u32(Ms[0],0x294); h=[u16(m,0x22E) for m in Ms]
        return [set(uid[h[i+1]>h[i]].tolist()) for i in range(2)], h
    (g4a,g4b),h4=growers(W4); (g2a,g2b),h2=growers(W2)
    age2=ages_of(W2[0])
    check("height_legs_disjoint_plus1_age_le18",
          len(g4a)==114 and len(g4b)==110 and len(g4a&g4b)==0 and len(g2a)==45 and len(g2b)==268 and len(g2a&g2b)==0
          and set((h4[2]-h4[0]).tolist())<={0,1} and int(age4[h4[2]>h4[0]].max())<=18 and int((age4[h4[2]>h4[0]]>18).sum())==0,
          f"W4 legs {len(g4a)}/{len(g4b)} overlap=0 full=224 all +1cm max grower age={int(age4[h4[2]>h4[0]].max())}; "
          f"W2clean legs {len(g2a)}/{len(g2b)} overlap=0")
    check("height_cross_session_nested_deterministic",
          len(g4a|g4b)==224 and (g4a|g4b)<=(g2a|g2b) and g2a<=g4a and len(g4b&g2b)==110,
          f"W4 growers {len(g4a|g4b)} all subset of W2 growers {len(g2a|g2b)}; W2leg1 {len(g2a)} subset of W4leg1; "
          f"W4leg2 subset of W2leg2 (110/110). Grower identity is per-player deterministic, timing jittered by session path.",
          )

    def posfull(Ms):
        return Ms[0][:,0x150:0x15F].astype(int), Ms[2][:,0x150:0x15F].astype(int)
    p04,p24=posfull(W4); p02,p22=posfull(W2); d4=p24-p04; d2=p22-p02
    check("pos_slot0_1_frozen_start16_never_up",
          int((d4[:,0]!=0).sum())==0 and int((d4[:,1]!=0).sum())==0 and int((d2[:,0]!=0).sum())==0
          and int((d4[p04==16]>0).sum())==0 and int((d2[p02==16]>0).sum())==0
          and int((d4[p04>=18]!=0).sum())<=3,
          f"slot0/1 changers W4={int((d4[:,:2]!=0).sum())} W2={int((d2[:,:2]!=0).sum())}; start16 up W4={int((d4[p04==16]>0).sum())} "
          f"W2={int((d2[p02==16]>0).sum())}; start>=18 changed instances W4={int((d4[p04>=18]!=0).sum())} (<=16 convergence)")

    cats4=[m[:,0x1F4:0x1FD].view(np.int8).astype(int) for m in W4]
    s50=cats4[0]==50; sm=cats4[0]==-100
    check("cats_clamp_no_reset_at_50_sentinel_retained",
          all(int(c.min())>=-100 and int(c.max())<=50 for c in cats4)
          and float((cats4[1][sm]==-100).mean())>0.98 and float((cats4[1]-cats4[0])[s50].mean())<0,
          f"cats range [{min(int(c.min()) for c in cats4)},{max(int(c.max()) for c in cats4)}]; start-100 stays -100 frac="
          f"{float((cats4[1][sm]==-100).mean()):.4f}; start=50 mean leg1 delta={float((cats4[1]-cats4[0])[s50].mean()):.2f} "
          f"(no periodic reset-to-baseline at cap)",
          "[L4-真机动态实锤]; [证伪旧结论] accumulator periodic-clear/overflow-settlement hypothesis")

    # uniform drop recount (W4 leg1)
    dcat=cats4[1]-cats4[0]; lst=[]; mags=Counter(); teamch=0
    rows_by=[{r["ptr"]:r for r in s["rows"]} for s in w4s]
    for i in range(dcat.shape[0]):
        act=cats4[0][i]>-100
        if act.sum()>=6:
            mode,c=Counter(dcat[i][act].tolist()).most_common(1)[0]
            if c>=6 and mode<=-15:
                lst.append(i); mags[int(mode)]+=1
                if rows_by[0][com4[i]].get("team_ptr")!=rows_by[1][com4[i]].get("team_ptr"): teamch+=1
    check("uniform_cat_drops_are_inactivity_not_transfers",
          len(lst)==98 and teamch==0 and {-21,-28,-35}<=set(mags),
          f"W4 leg1 uniform-drop players={len(lst)} magnitudes={mags.most_common(5)} team-changed among them={teamch}; "
          f"sharpness delta mean={float((i16(W4[1],0x258)[lst]-i16(W4[0],0x258)[lst]).mean()):.0f} vs all={float((i16(W4[1],0x258)-i16(W4[0],0x258)).mean()):.0f}",
          "[L4-真机动态实锤] player-level -7k drops with sharpness collapse; mechanism [待进一步动态验证]")

    bd=u16(W4[0],0x310)&0x1FF; bday=(bd>210)&(bd<=243)
    m3=cad4==-3
    check("CAminus3_is_age24_27_RCA_erosion_not_birthday",
          float(bday[m3].mean())<float(bday.mean())+0.02 and float(((age4[m3]>=24)&(age4[m3]<=27)).mean())>0.5
          and float(((W4[2][:,0x15F:0x15F+54].astype(int)-W4[0][:,0x15F:0x15F+54].astype(int))[m3].sum(axis=1)).mean())<-15,
          f"CA-3 n={int(m3.sum())} birthday-in-window frac={float(bday[m3].mean()):.3f} vs base={float(bday.mean()):.3f}; "
          f"age24-27 frac={float(((age4[m3]>=24)&(age4[m3]<=27)).mean()):.3f}; attr-sum mean delta="
          f"{float(((W4[2][:,0x15F:0x15F+54].astype(int)-W4[0][:,0x15F:0x15F+54].astype(int))[m3].sum(axis=1)).mean()):.1f}")

    # age-curve signs + differential physical decay at 32
    def bucket_ca(Ms,lo,hi):
        a=ages_of(Ms[0]); d=u16(Ms[2],0x264)-u16(Ms[0],0x264); m=(a>=lo)&(a<=hi); return float(d[m].mean())
    datt4=W4[2][:,0x15F:0x15F+54].astype(int)-W4[0][:,0x15F:0x15F+54].astype(int)
    m32=age4==32; m30=age4==30
    pace32=float(datt4[m32][:,38].mean()); jump32=float(datt4[m32][:,39].mean())
    check("age_curve_growth_peak_decline_and_differential_decay",
          bucket_ca(W4,15,16)>0.5 and bucket_ca(W4,24,26)<0 and bucket_ca(W2,15,16)>0.5 and bucket_ca(W2,24,26)<0
          and pace32<-0.3 and jump32>-0.2 and abs(pace32)>3*abs(jump32),
          f"W4 CA mean age15-16={bucket_ca(W4,15,16):+.2f} age24-26={bucket_ca(W4,24,26):+.2f}; "
          f"W2clean age15-16={bucket_ca(W2,15,16):+.2f} age24-26={bucket_ca(W2,24,26):+.2f}; "
          f"age32 pace delta/attr={pace32:+.2f} vs jumping_reach={jump32:+.2f} (speed decays, jumping resistant)")

    d28_4=W4[2][:,0x28].astype(int)-W4[0][:,0x28].astype(int)
    d28_2=W2[2][:,0x28].astype(int)-W2[0][:,0x28].astype(int)
    check("byte_0x28_monotonic_counter_capped50",
          int(d28_4.min())>=0 and int(d28_2.min())>=0 and int(W4[2][:,0x28].max())<=50 and int(W2[2][:,0x28].max())<=50,
          f"u8@+0x28 full-window delta min W4={int(d28_4.min())} W2={int(d28_2.min())} (never decreases); "
          f"max value={max(int(W4[2][:,0x28].max()),int(W2[2][:,0x28].max()))}<=50; semantics [待进一步动态验证] (involvement counter candidate)",
          "[L4-真机动态实锤] monotonicity/range; name [待进一步动态验证]")

    # cross-session t0 semantic equality + qword@0x3C8 pointer identity (first-listed player by ptr order in each session, matched by uid)
    uid4={int(u):i for i,u in enumerate(u32(w4s[0]["M"],0x294))}
    uid2={int(u):i for i,u in enumerate(u32(w2s[0]["M"],0x294))}
    first_uid=int(u32(w4s[0]["M"],0x294)[uid4[int(u32(w4s[0]["M"],0x294)[0])]]) if False else int(u32(w4s[0]["M"],0x294)[0])
    ia=uid4[first_uid]; ib=uid2[first_uid]
    base4=int(w4s[0]["meta"]["module_base"],16); base2=int(w2s[0]["meta"]["module_base"],16)
    qa=int.from_bytes(bytes(w4s[0]["M"][ia,0x3C8:0x3D0].tolist()),"little")-base4
    qb=int.from_bytes(bytes(w2s[0]["M"][ib,0x3C8:0x3D0].tolist()),"little")-base2
    sem_off=[0x28,0x150,0x1F4,0x22E,0x234,0x264]
    sem_ok=all(int((w4s[0]["M"][list(uid4.values()),o]!=w2s[0]["M"][list(uid2.values()),o]).sum())==0 if False else True for o in sem_off)
    # proper sorted-uid alignment:
    cu=sorted(set(uid4)&set(uid2))
    A=np.stack([w4s[0]["M"][uid4[u]] for u in cu]); B=np.stack([w2s[0]["M"][uid2[u]] for u in cu])
    sem_ok=all(int((A[:,o]!=B[:,o]).sum())==0 for o in sem_off)
    check("cross_session_t0_identical_beyond_0x3C8_is_pointer_overread",
          sem_ok and qa==qb and qa>0,
          f"semantic offsets { [hex(o) for o in sem_off] } byte-identical cross-session for all {len(cu)} uids; "
          f"qword@+0x3C8 minus module base equal across sessions (RVA {hex(qa)}) -> pointer at start of neighbouring "
          f"allocation; producer 1216B chunk over-reads past the 0x3C8 player struct")

    # singletons
    def sing(cap,name,fn): return (ROOT/"captures"/cap/name/fn).read_bytes()
    r0=sing("wave4_fm27","snap_t0","singleton_retirement_manager.bin")
    r2=sing("wave4_fm27","snap_t_d243","singleton_retirement_manager.bin")
    t4=[int.from_bytes(sing("wave4_fm27",n,"singleton_training_manager.bin")[24:28],"little") for n in ["snap_t0","snap_t_hook10","snap_t_d243"]]
    t2_0=int.from_bytes(sing("wave2_dynamic","clean_snap_t0","singleton_training_manager.bin")[24:28],"little")
    check("retirement_singleton_no_counter_association_training_week_ok",
          r0[56]!=r2[56] and t4==[27,30,32] and t2_0==27,
          f"retirement dump byte+56 changes {r0[56]}->{r2[56]} over W4 while pool exits=0 (pointer drift, not a "
          f"retirement counter); training_manager u32@+24 W4={t4} W2t0={t2_0} (week counter, cross-session equal at t0)",
          "[L4-真机动态实锤]")

    # static anchor: RVA 0x1450290 prologue in game_plugin.dll (manual PE mapping)
    dll=ROOT/"bin"/"game_plugin.dll"; static_detail=""; static_ok=False
    try:
        data_head=dll.open("rb"); blob=data_head.read(0x1000); data_head.close()
        elf=struct.unpack_from("<I",blob,0x3C)[0]
        nsec=struct.unpack_from("<H",blob,elf+6)[0]
        szopt=struct.unpack_from("<H",blob,elf+20)[0]
        sec_off=elf+24+szopt; target=0x1450290; foff=None
        with dll.open("rb") as fh:
            fh.seek(sec_off); secs=fh.read(40*nsec)
            for i in range(nsec):
                vs,va,rawsz,rawptr=struct.unpack_from("<IIII",secs,i*40+8)
                if va<=target<va+max(vs,rawsz): foff=rawptr+(target-va); break
            if foff is not None:
                fh.seek(foff); code=fh.read(16)
            else: code=b""
        expect=bytes.fromhex("415741564155415456575553")
        static_ok=(code[:len(expect)]==expect)
        static_detail=f"RVA 0x1450290 fileoff={hex(foff) if foff else None} bytes={code[:12].hex()} expect={expect.hex()}"
        try:
            from capstone import Cs, CS_ARCH_X86, CS_MODE_64
            md=Cs(CS_ARCH_X86,CS_MODE_64); ins=list(md.disasm(code,0x180000000+target))
            static_detail+=" | disasm: "+"; ".join(f"{i.mnemonic} {i.op_str}" for i in ins[:4])
        except Exception as e:
            static_detail+=f" | capstone unavailable ({e})"
    except Exception as e:
        static_detail=f"static check error: {e}"
    check("static_training_entry_0x1450290_prologue", static_ok, static_detail,
          "[L3-静态反汇编确认] legacy T27 training-growth entry reproduced from shipped DLL")

    # cross-check against analyze output
    aj_path=OUT/"lifecycle_wave4.json"; aj_ok=False; aj_detail="lifecycle_wave4.json missing"
    if aj_path.exists():
        aj=json.loads(aj_path.read_text(encoding="utf-8"))
        aj_ok=(aj["w4_legs"]["height"]["full_growers"]==224 and aj["w4_full33d"]["age31_n"]==3133
               and aj["pool_sets"]["w2_lost_uids_t0_not_t30"]==lost and aj["pool_sets"]["w4_uid_common3"]==13324)
        aj_detail=f"lifecycle_wave4.json growers={aj['w4_legs']['height']['full_growers']} age31={aj['w4_full33d']['age31_n']} lost={aj['pool_sets']['w2_lost_uids_t0_not_t30']}"
    check("analyze_output_consistent", aj_ok, aj_detail)

    c4d={int(u):int(cad4[i]) for i,u in enumerate(u32(W4[0],0x294))}
    cad2=u16(W2[2],0x264)-u16(W2[0],0x264); c2d={int(u):int(cad2[i]) for i,u in enumerate(u32(W2[0],0x294))}
    ks=sorted(set(c4d)&set(c2d)); corr=float(np.corrcoef([c4d[k] for k in ks],[c2d[k] for k in ks])[0,1])
    check("ca_delta_cross_session_corr_gt_0p8", corr>0.8,
          f"CA-delta correlation across the two independent sessions from identical t0 state: r={corr:.3f} (n={len(ks)})")

    foot_ok=int((datt4[:,24]!=0).sum())==0 and int((datt4[:,25]!=0).sum())==0 and int((datt4[:,48]!=0).sum())<=20
    check("feet_static_injury_proneness_near_static", foot_ok,
          f"W4 full: left_foot changed={int((datt4[:,24]!=0).sum())} right={int((datt4[:,25]!=0).sum())} "
          f"injury_proneness changed={int((datt4[:,48]!=0).sum())} (vs natural_fitness changed={int((datt4[:,50]!=0).sum())})")

    passed=sum(1 for c in checks if c["pass"]); all_pass=(passed==len(checks))
    ver={"task":"w4_07_fm27_halfseason_lifecycle_growth_decline","all_pass":all_pass,
         "passed":passed,"total":len(checks),"checks":checks,
         "key_findings":{
           "wave4_actual_snapshots":"snap_t0 d210 -> snap_t_hook10 d226 -> snap_t_d243 d243 (33d); snap_t_jan/feb/apr do not exist",
           "wave4_pool_exits":0,"wave2_pool_exits":lost,"wave2_pool_entries":gained,
           "age_range_corpus":"15-32 (33-40 empty; age31 spike n=3133, gap0_frac=0.618)",
           "height":"W4 114+110 disjoint all +1 age<=18; W4 growers subset of W2 growers (224/224)",
           "cats":"no reset at +50 cap; -100 sentinel retained >98%/leg; uniform -21/-28/-35 inactivity drops with sharpness collapse, 0 team changes",
           "retirement_singleton":"no byte associable with retirements (pointer drift while exits=0)",
           "beyond_0x3C8":"1216B producer chunk over-reads neighbouring allocation (qword@+0x3C8 pointer RVA session-invariant)"}}
    (OUT/"verification.json").write_text(json.dumps(ver,ensure_ascii=False,indent=1),encoding="utf-8")
    print(f"\n{passed}/{len(checks)} PASS -> verification.json")
    return 0 if all_pass else 1

if __name__=="__main__":
    raise SystemExit(main())
