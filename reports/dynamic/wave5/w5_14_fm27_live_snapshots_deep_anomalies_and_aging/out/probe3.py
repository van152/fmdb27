#!/usr/bin/env python3
import json, struct
from pathlib import Path
import numpy as np
from collections import Counter
import os
ROOT = Path(os.environ.get("FM_DYNAMIC_ROOT", ".")); L=1216
def load(cap,name):
    d=ROOT/"captures"/cap/name
    lst=json.loads((d/"players_sample.json").read_text()); raw=(d/"players_sample.bin").read_bytes()
    rows=[r for r in lst if r.get("shift",0)==0]
    M=np.empty((len(rows),L),dtype=np.uint8)
    for i,r in enumerate(rows): M[i]=np.frombuffer(raw[r["bin_offset"]:r["bin_offset"]+L],dtype=np.uint8)
    return {"M":M,"ptrs":[r["ptr"] for r in rows],"idx":{r["ptr"]:i for i,r in enumerate(rows)},"rows":rows,"raw":raw}
def u16(M,o): return M[:,o].astype(int)|(M[:,o+1].astype(int)<<8)
def u32(M,o): return (M[:,o].astype(np.int64)|(M[:,o+1].astype(np.int64)<<8)|(M[:,o+2].astype(np.int64)<<16)|(M[:,o+3].astype(np.int64)<<24))
def u64(M,o):
    v=np.zeros(len(M),dtype=np.uint64)
    for k in range(8): v|=M[:,o+k].astype(np.uint64)<<(8*k)
    return v
def i32(M,o):
    v=u32(M,o); return np.where(v>=2**31,v-2**32,v)
pert={e["ptr"] for e in json.loads((ROOT/"captures/wave2_dynamic/perturbations_clean_results.json").read_text())}
w2=[load("wave2_dynamic",n) for n in ["clean_snap_t0","clean_snap_t1","clean_snap_t30"]]
w4=[load("wave4_fm27",n) for n in ["snap_t0","snap_t_hook10","snap_t_d243"]]
def com3(snaps,exc=()):
    com=[p for p in snaps[0]["ptrs"] if all(p in s["idx"] for s in snaps[1:]) and p not in exc]
    return [np.stack([s["M"][s["idx"][p]] for p in com]) for s in snaps],com
W2,_=com3(w2,pert); W4,_=com3(w4)
M0,M1,M2=W2
ages=2026-u16(M0,0x312)-np.where(210<(u16(M0,0x310)&0x1FF),1,0)
ca=u16(M0,0x264); pos=M0[:,0x150:0x15F].astype(int); best=np.argmax(pos,axis=1)

print("== bytes 0x1FD..0x207 region (t0/t1/t30 W2) ==")
for o in range(0x1FD,0x208):
    print(f" +0x{o:X}: t0 top={Counter(M0[:,o].astype(int).tolist()).most_common(3)} | t1 {Counter(M1[:,o].astype(int).tolist()).most_common(3)} | t30 {Counter(M2[:,o].astype(int).tolist()).most_common(3)}")
v32=i32(M0,0x200); print(f" i32@0x200 t0: {v32.min()}..{v32.max()} top={Counter(v32.tolist()).most_common(5)}")
f32=M0[:,0x200:0x204].copy().view('<f4').ravel(); print(f" f32@0x200 t0: min={f32.min():.4g} max={f32.max():.4g} median={np.median(f32):.4g}")
v16=u16(M0,0x200); v16b=u16(M2,0x200)
print(f" u16@0x200: t0 {v16.min()}..{v16.max()} t30 {v16b.min()}..{v16b.max()} | delta01 mean={(u16(M1,0x200)-v16).mean():+.2f} delta12 mean={(u16(M2,0x200)-u16(M1,0x200)).mean():+.2f}")
# is u16@0x200 - related to contract expiry? check corr with date-like fields
print(f" corr u16@0x200 vs CA {np.corrcoef(v16,ca)[0,1]:+.3f} vs age {np.corrcoef(v16,ages)[0,1]:+.3f} vs byte0x1C8 {np.corrcoef(v16,M0[:,0x1C8].astype(float))[0,1]:+.3f}")
# +0x1C8: delta distribution vs days: legs 8/38. check per-player delta01 vs delta12 corr
d01=(M1[:,0x1C8].astype(int)-M0[:,0x1C8].astype(int)); d12=(M2[:,0x1C8].astype(int)-M1[:,0x1C8].astype(int))
print(f" +0x1C8 corr(d01,d12)={np.corrcoef(d01,d12)[0,1]:+.3f} | frac d01=0: {(d01==0).mean():.3f} (8/30 monthly=0.267? 8/7day-week tick)")
# +0x220 crossing analysis
for Ms,lab in [(W2,"W2"),(W4,"W4")]:
    ch=[int((Ms[i+1][:,0x220].astype(int)-Ms[i][:,0x220].astype(int)==1).sum()) for i in range(2)]
    print(f" {lab} +0x220 +1 counts legs: {ch} of {len(Ms[0])}; corr(+0x220_t0, age)={np.corrcoef(Ms[0][:,0x220].astype(float), 2026-u16(Ms[0],0x312)-np.where(210<(u16(Ms[0],0x310)&0x1FF),1,0))[0,1]:+.3f}")
    print(f"   corr(+0x220_t0, birth_doy)={np.corrcoef(Ms[0][:,0x220].astype(float), u16(Ms[0],0x310)&0x1FF)[0,1]:+.3f} corr vs CA={np.corrcoef(Ms[0][:,0x220].astype(float), u16(Ms[0],0x264))[0,1]:+.3f}")
    # who crosses in leg1 W4 (16d): phase variable? birth doy mod 30?
    cr=(Ms[1][:,0x220].astype(int)-Ms[0][:,0x220].astype(int))==1
    bd=u16(Ms[0],0x310)&0x1FF
    print(f"   leg1 crossers birth_doy mean={bd[cr].mean():.1f} vs non={bd[~cr].mean():.1f}")

print("\n== +0x118 null group profile (W2 t30 still null) ==")
p2=u64(M2,0x118); null=p2==0
print(f" null n={int(null.sum())} ({null.mean()*100:.1f}%) | age mean null={ages[null].mean():.2f} vs ptr={ages[~null].mean():.2f} | CA mean null={ca[null].mean():.1f} vs {ca[~null].mean():.1f}")
print(f" null bestpos hist: {Counter(best[null].tolist()).most_common(5)} | ptr bestpos: {Counter(best[~null].tolist()).most_common(5)}")
print(f" null age hist top: {Counter(ages[null].tolist()).most_common(5)}")
val=i32(M2,0x234)
print(f" null val median={np.median(val[null])} vs ptr={np.median(val[~null])}")
# pointer alignment
p1n=p1=u64(M1,0x118); nz=p1n[p1n!=0]
print(f" ptr align: %16==0 {int((nz%16==0).sum())}/{len(nz)} %8==0 {int((nz%8==0).sum())} unique {len(set(nz.tolist()))}/{len(nz)}")

print("\n== rep offsets validation vs corpus (W1) ==")
corp=json.loads((ROOT/"captures/wave1/players_corpus_all.json").read_text())["players"]
w1=load("wave1","live_snapshot")
# corpus idx order == players_sample order? build by idx
byidx={r["idx"]:r for r in w1["rows"]}
ok=Counter()
for c in corp[:20000]:
    r=byidx.get(c["idx"]); 
    if r is None: continue
    i=w1["idx"][r["ptr"]]; M=w1["M"][i]
    def U(o): return int(M[o])|(int(M[o+1])<<8)
    for name,off,key in [("258",0x258,"rep_cur"),("25A",0x25A,"rep_home"),("25C",0x25C,"rep_world"),("25E",0x25E,"rep_cur"),("260",0x260,"rep_home"),("262",0x262,"rep_world")]:
        if U(off)==c[key]: ok[f"{name}=={key}"]+=1
print(ok.most_common())
print(f" corpus n={len(corp)} rows n={len(w1['rows'])}")

print("\n== wage/val/CA sentinel quick look (W4 t0, contracts resolved inline) ==")
# contract at bin_offset+1216? players bin_size 1216 already includes? check: bin layout per record: player 968 read? Actually bin_size=1216 and contract_bin_offset separate.
s=w4[0]
rows=s["rows"]; raw=s["raw"]
ncon=0; wages=[]; vals=[]; cas=[]; ags=[]
for r in rows[:4000]:
    if r.get("contract_ptr") and r.get("contract_bin_size"):
        cb=raw[r["contract_bin_offset"]:r["contract_bin_offset"]+200]
        i=s["idx"][r["ptr"]]; M=s["M"][i]
        w=struct.unpack_from("<i",cb,0x20)[0]
        v=int(i32(M[None,:],0x234)[0]); c_=int(u16(M[None,:],0x264)[0])
        a=int(2026-u16(M[None,:],0x312)[0]-(1 if 210<(u16(M[None,:],0x310)[0]&0x1FF) else 0))
        wages.append(w); vals.append(v); cas.append(c_); ags.append(a); ncon+=1
wages=np.array(wages); vals=np.array(vals); cas=np.array(cas); ags=np.array(ags)
print(f" resolved(first4000 sampled rows): {ncon} wage max={wages.max()} val==300M:{int((vals==300000000).sum())} val==-1:{int((vals==-1).sum())} val==0:{int((vals==0).sum())} val<0:{int((vals<0).sum())}")
sent=(vals==300000000)|(vals==-1)|(vals==0)
print(f" sentinel profile: n={int(sent.sum())} age mean={ags[sent].mean() if sent.sum() else 0:.1f} CA mean={cas[sent].mean() if sent.sum() else 0:.1f} | nonsent age={ags[~sent].mean():.1f} CA={cas[~sent].mean():.1f}")
print(f" val hist neg values: {Counter([v for v in vals.tolist() if v<0 and v!=-1][:0])} neg!=sentinel n={int(((vals<0)&(vals!=-1)).sum())} sample={sorted(set(vals[vals<0].tolist()))[:10]}")
# wage==500M cap?
print(f" wage==500M: {int((wages==500000000).sum())} wage==0: {int((wages==0).sum())} wage<0: {int((wages<0).sum())}")

print("\n== FM24 pool0/pool2 deeper ==")
for pi in range(3):
    d=json.loads((ROOT/f"captures/wave4_fm24/fm24_pool{pi}_t0.json").read_text())
    raw=(ROOT/f"captures/wave4_fm24/fm24_pool{pi}_t0.bin").read_bytes()
    M=np.stack([np.frombuffer(raw[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in d["records"]])
    zero=(M==0).mean()
    print(f" pool{pi}: zero_frac={zero:.3f} | +0x200 u16 top={Counter((M[:,0x200].astype(int)|(M[:,0x201].astype(int)<<8)).tolist()).most_common(3)} | +0x208 bytes min/max {M[:,0x208:0x240].min()}/{M[:,0x208:0x240].max()}")
    # stride reality: check second object vtable at +1024 (dump stride) already by construction; real obj size unknown. Check ptr deltas
    ptrs=[int(r["ptr"],16) for r in d["records"][:200]]
    diffs=Counter([ptrs[i+1]-ptrs[i] for i in range(len(ptrs)-1) if ptrs[i+1]>ptrs[i]])
    print(f"   ptr delta top: {diffs.most_common(3)}")

print("\n== contract second vector +0x80 (W1) ==")
d=ROOT/"captures/wave1/live_snapshot"
lst=json.loads((d/"players_sample.json").read_text()); raw=(d/"players_sample.bin").read_bytes()
c2=Counter()
for r in lst:
    if r.get("contract_ptr") and r.get("contract_bin_size"):
        cb=raw[r["contract_bin_offset"]:r["contract_bin_offset"]+200]
        beg,end,cap=struct.unpack_from("<QQQ",cb,0x80)
        n=(end-beg)//8 if beg<=end<=cap and (end-beg)%8==0 else -1
        c2[f"n2={n if n<=3 else '>3'}"]+=1
        w=struct.unpack_from("<i",cb,0x20)[0]
        c2["wage0" if w==0 else "wage>0" if w>0 else "wage<0"]+=1
print(c2.most_common(12))
# contract fields +0x10/+0x18 pointers: player backref?
cb0=None
for r in lst[:5]:
    if r.get("contract_ptr"):
        cb=raw[r["contract_bin_offset"]:r["contract_bin_offset"]+200]
        print(f"  contract {r['contract_ptr']} player_ptr={r['ptr']} +0x10={hex(struct.unpack_from('<Q',cb,0x10)[0])} +0x18={hex(struct.unpack_from('<Q',cb,0x18)[0])} +0x08={hex(struct.unpack_from('<Q',cb,0x08)[0])}")
print("done")
