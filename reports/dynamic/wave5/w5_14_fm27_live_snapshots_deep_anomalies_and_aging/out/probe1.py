#!/usr/bin/env python3
"""Probe: FM27 mystery offsets (0x3C8 heatmap), FM24 pool identity, contract clause pointers."""
import json, struct
from pathlib import Path
import numpy as np
from collections import Counter
import os

ROOT = Path(os.environ.get("FM_DYNAMIC_ROOT", "."))
L, W = 1216, 0x3C8

def load(cap, name):
    d = ROOT/"captures"/cap/name
    lst = json.loads((d/"players_sample.json").read_text(encoding="utf-8"))
    raw = (d/"players_sample.bin").read_bytes()
    rows = [r for r in lst if r.get("shift",0)==0]
    M = np.empty((len(rows), L), dtype=np.uint8)
    for i,r in enumerate(rows):
        M[i] = np.frombuffer(raw[r["bin_offset"]:r["bin_offset"]+L], dtype=np.uint8)
    return {"rows":rows,"M":M,"ptrs":[r["ptr"] for r in rows],
            "idx":{r["ptr"]:i for i,r in enumerate(rows)},
            "meta":json.loads((d/"meta.json").read_text(encoding="utf-8"))}

def u16(M,o): return M[:,o].astype(int)|(M[:,o+1].astype(int)<<8)
def u32(M,o): return (M[:,o].astype(np.int64)|(M[:,o+1].astype(np.int64)<<8)|(M[:,o+2].astype(np.int64)<<16)|(M[:,o+3].astype(np.int64)<<24))
def i32(M,o):
    v=u32(M,o); return np.where(v>=2**31, v-2**32, v)

pert = {e["ptr"] for e in json.loads((ROOT/"captures/wave2_dynamic/perturbations_clean_results.json").read_text())}

def heatmap(snaps, label, exclude_ptrs=()):
    com = [p for p in snaps[0]["ptrs"] if all(p in s["idx"] for s in snaps[1:]) and p not in exclude_ptrs]
    Ms = [np.stack([s["M"][s["idx"][p]] for p in com]) for s in snaps]
    a,b = Ms[0], Ms[-1]
    chg = (a[:,:W]!=b[:,:W])
    frac = chg.mean(axis=0)
    top = np.argsort(-frac)[:40]
    print(f"\n== {label} n={len(com)} top changed offsets (0..0x3C7):")
    for o in top:
        va, vb = a[:,o].astype(int), b[:,o].astype(int)
        d = vb-va
        print(f" +0x{o:03X} frac={frac[o]:.4f} mean_d={d.mean():+.3f} nz0={np.count_nonzero(va==0)/len(va):.3f} nz1={np.count_nonzero(vb==0)/len(vb):.3f} top0={Counter(va.tolist()).most_common(3)} top1={Counter(vb.tolist()).most_common(3)}")
    # 16-bit fields heatmap for offsets aligned 2
    chg16 = (a[:,:W-1].astype(int)|(a[:,1:W].astype(int)<<8)) != (b[:,:W-1].astype(int)|(b[:,1:W].astype(int)<<8))
    f16 = chg16.mean(axis=0)
    top16 = [o for o in np.argsort(-f16)[:25]]
    print(f"-- {label} top u16-at-offset:")
    for o in top16:
        print(f" +0x{o:03X} frac={f16[o]:.4f}")
    return Ms, com, frac

w2 = [load("wave2_dynamic",n) for n in ["clean_snap_t0","clean_snap_t1","clean_snap_t30"]]
w2_8,_ ,_ = heatmap(w2[:2], "W2 t0->t1 (8d)", pert)
w2_46,_,frac46 = heatmap(w2, "W2 t0->t30 (46d)", pert)
w4 = [load("wave4_fm27",n) for n in ["snap_t0","snap_t_hook10","snap_t_d243"]]
w4_33,com4,frac33 = heatmap(w4, "W4 t0->d243 (33d)")

# middle leg W2 t1->t30 and W4 hook->d243 mystery offsets: check 0x11A etc monotonic?
for Ms_, name, offs in [(w2_8,"W2",[0x11A,0x11B,0x11C,0x11D])]:
    pass

# ---- FM24 pools ----
print("\n== FM24 pools ==")
for pi in range(3):
    for t in (0,1):
        jp = ROOT/f"captures/wave4_fm24/fm24_pool{pi}_t{t}.json"
        bp = ROOT/f"captures/wave4_fm24/fm24_pool{pi}_t{t}.bin"
        d = json.loads(jp.read_text())
        raw = bp.read_bytes()
        recs = d["records"]
        print(f"pool{pi} t{t} global={d['global_rva']} count={d['count_total']} dumped={d['dumped']} obj={d['obj_size']} binlen={len(raw)} recs={len(recs)}")
        if recs:
            M = np.stack([np.frombuffer(raw[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in recs[:3000]])
            vt = Counter((M[:,0].astype(np.int64)|(M[:,1].astype(np.int64)<<8)|(M[:,2].astype(np.int64)<<16)|(M[:,3].astype(np.int64)<<24)|(M[:,4].astype(np.int64)<<32)|(M[:,5].astype(np.int64)<<40)|(M[:,6].astype(np.int64)<<48)|(M[:,7].astype(np.int64)<<56)).tolist())
            print("  vt top:", [(hex(k),v) for k,v in vt.most_common(3)])
            # FM24 player layout checks: pos+attrs @+0x208.., CA+0x200, PA+0x202, val+0x1D0, uid?
            ca = M[:,0x200].astype(int)|(M[:,0x201].astype(int)<<8)
            pa = M[:,0x202].astype(int)|(M[:,0x203].astype(int)<<8)
            val = M[:,0x1D0].astype(np.int64)|(M[:,0x1D1].astype(np.int64)<<8)|(M[:,0x1D2].astype(np.int64)<<16)|(M[:,0x1D3].astype(np.int64)<<24)
            print(f"  CA@0x200 range {ca.min()}..{ca.max()} | PA@0x202 {pa.min()}..{pa.max()} | attrs@0x208.. min/max {M[:,0x208:0x240].min()}/{M[:,0x208:0x240].max()} | val@0x1D0 {val.min()}..{val.max()} median {np.median(val)}")
            print(f"  bytes 0x1C3..0x1CD (FM24 train11?) sample row0: {M[0,0x1C3:0x1CE].tolist()}")

# FM24 t0->t1 diff matched by ptr
for pi in range(3):
    d0 = json.loads((ROOT/f"captures/wave4_fm24/fm24_pool{pi}_t0.json").read_text())
    d1 = json.loads((ROOT/f"captures/wave4_fm24/fm24_pool{pi}_t1.json").read_text())
    r0 = (ROOT/f"captures/wave4_fm24/fm24_pool{pi}_t0.bin").read_bytes()
    r1 = (ROOT/f"captures/wave4_fm24/fm24_pool{pi}_t1.bin").read_bytes()
    i0 = {r["ptr"]:r["bin_offset"] for r in d0["records"]}
    com = [r for r in d1["records"] if r["ptr"] in i0]
    print(f"pool{pi} ptr-matched t0->t1: {len(com)} of t1 dumped {len(d1['records'])}")
    if com:
        A = np.stack([np.frombuffer(r0[i0[r["ptr"]]:i0[r["ptr"]]+1024],dtype=np.uint8) for r in com])
        B = np.stack([np.frombuffer(r1[r["bin_offset"]:r["bin_offset"]+1024],dtype=np.uint8) for r in com])
        frac = (A!=B).mean(axis=0)
        top = np.argsort(-frac)[:15]
        print("  top offsets:", [(f"+0x{o:X}", round(float(frac[o]),3)) for o in top])
        print(f"  fully-equal objects: {int((A==B).all(axis=1).sum())}/{len(com)}")

# ---- contracts W1: clause vector pointers vs captured spans ----
print("\n== W1 contracts clause pointers ==")
d = ROOT/"captures/wave1/live_snapshot"
lst = json.loads((d/"players_sample.json").read_text())
raw = (d/"players_sample.bin").read_bytes()
meta = json.loads((d/"meta.json").read_text())
spans=[]
for r in lst:
    spans.append((int(r["ptr"],16), r["bin_offset"], r["bin_size"]))
    if r.get("contract_ptr"):
        spans.append((int(r["contract_ptr"],16), r["contract_bin_offset"], r["contract_bin_size"]))
spans.sort()
starts = np.array([s[0] for s in spans]); ends = np.array([s[0]+s[2] for s in spans])
def in_spans(ptr, n=8):
    i = np.searchsorted(starts, ptr, side="right")-1
    return bool(i>=0 and ptr+n <= ends[i])
cnt=Counter(); examples=[]
for r in lst:
    if not r.get("contract_ptr") or not r.get("contract_bin_size"): continue
    cb = raw[r["contract_bin_offset"]:r["contract_bin_offset"]+r["contract_bin_size"]]
    beg,end,cap = struct.unpack_from("<QQQ", cb, 0x68)
    n = (end-beg)//8 if beg<=end<=cap and (end-beg)%8==0 else -1
    cnt[f"n={n}"]+=1
    if beg and end>beg and len(examples)<3:
        examples.append((r["contract_ptr"], hex(beg), hex(end), hex(cap), n, in_spans(beg, min(end-beg,64))))
    if beg and end>beg:
        cnt["payload_in_spans" if in_spans(beg,end-beg) else "payload_outside"]+=1
print(cnt.most_common(20))
print("examples:", examples)
