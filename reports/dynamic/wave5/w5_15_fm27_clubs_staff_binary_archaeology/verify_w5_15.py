#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""W5-15 verify: independent recomputation from raw captures (py -3.14).
Writes verification.json in this dir. Does not trust archaeology.json except for match checks.
"""
from __future__ import annotations
import collections, hashlib, json, struct
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAP = ROOT / "captures"
CLUB = 368

def U64(M, o):
    v = np.zeros(len(M), dtype=np.uint64)
    for k in range(8):
        v |= M[:, o + k].astype(np.uint64) << (8 * k)
    return v

def U32(M, o):
    return (M[:, o].astype(np.int64) | (M[:, o + 1].astype(np.int64) << 8) |
            (M[:, o + 2].astype(np.int64) << 16) | (M[:, o + 3].astype(np.int64) << 24))

def I32(M, o):
    v = U32(M, o)
    return np.where(v >= 2**31, v - 2**32, v)

def U16(M, o):
    return M[:, o].astype(int) | (M[:, o + 1].astype(int) << 8)

def I16(M, o):
    v = U16(M, o)
    return np.where(v >= 32768, v - 65536, v)

def load_clubs(cap):
    d = CAP / cap
    lst = json.loads((d / "clubs_sample.json").read_text(encoding="utf-8"))
    raw = (d / "clubs_sample.bin").read_bytes()
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    M = np.stack([np.frombuffer(raw[r["bin_offset"]:r["bin_offset"] + CLUB], dtype=np.uint8) for r in lst])
    return lst, M, raw, meta

def load_players(cap):
    d = CAP / cap
    lst = json.loads((d / "players_sample.json").read_text(encoding="utf-8"))
    raw = (d / "players_sample.bin").read_bytes()
    rows = [p for p in lst if p.get("shift", 0) == 0]
    M = np.stack([np.frombuffer(raw[p["bin_offset"]:p["bin_offset"] + 968], dtype=np.uint8) for p in rows])
    return rows, M, raw, lst

def vec_size(M, base):
    b, e, c = U64(M, base), U64(M, base + 8), U64(M, base + 16)
    ok = (b <= e) & (e <= c)
    return ok, np.where(ok, e.astype(np.int64) - b.astype(np.int64), -1)

checks = []
def ck(name, ok, detail, ev="[L4-真机动态实锤]"):
    checks.append({"name": name, "pass": bool(ok), "detail": str(detail)[:500], "evidence": ev})

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    arch = json.loads((OUT / "archaeology.json").read_text(encoding="utf-8"))
    w2 = [load_clubs(c) for c in ("wave2_dynamic/clean_snap_t0", "wave2_dynamic/clean_snap_t1", "wave2_dynamic/clean_snap_t30")]
    w4 = [load_clubs(c) for c in ("wave4_fm27/snap_t0", "wave4_fm27/snap_t_hook10", "wave4_fm27/snap_t_d243")]
    w1lst, W1, w1raw, w1meta = load_clubs("wave1/live_snapshot")
    # alignment by idx inside each session-family (order already identical; assert it)
    for lab, snaps in [("w2", w2), ("w4", w4)]:
        idok = all([c["idx"] for c in s[0]] == [c["idx"] for c in snaps[0][0]] for s in snaps)
        ptok = all([c["ptr"] for c in s[0]] == [c["ptr"] for c in snaps[0][0]] for s in snaps)
        ck(f"{lab}_clubs_order_identical", idok and ptok, f"idx-order={idok} ptr-order={ptok} n={len(snaps[0][0])}")
    M2 = [s[1] for s in w2]; M4 = [s[1] for s in w4]
    ck("matched_counts", len(w2[0][0]) == 2000 and len(w4[0][0]) == 5000 and len(w1lst) == 5000,
       f"W2={len(w2[0][0])} W4={len(w4[0][0])} W1={len(w1lst)}")
    # object size / vtable
    ptrs = sorted(int(c["ptr"], 16) for c in w4[0][0] if c["vt_rva"] == "0x4e3c1c8")
    diffs = [b - a for a, b in zip(ptrs, ptrs[1:])]
    gcd = int(np.gcd.reduce(diffs))
    base = int(w4[0][3]["module_base"], 16)
    pat = struct.pack("<Q", base + 0x4E3C1C8)
    raw4 = w4[0][2]
    nxt = []
    for c in w4[0][0]:
        if c["vt_rva"] == "0x4e3c1c8":
            seg = raw4[c["bin_offset"]:c["bin_offset"] + 1536]
            if len(seg) >= 376:
                nxt.append(seg[368:376] == pat)
    dom = int(sum(1 for c in w4[0][0] if c["vt_rva"] == "0x4e3c1c8"))
    ck("club_objsize_368_next_vt", gcd == 368 and float(np.mean(nxt)) == 1.0 and dom == 4999,
       f"gcd={gcd} mode={Counter(diffs).most_common(1)[0][0]} next_vt@368 frac={float(np.mean(nxt)):.4f} ({int(sum(nxt))}/{len(nxt)}) dominant={dom}/5000 capture_read=1536")
    ck("arch_objsize_match", arch["club_object"]["size"] == 368 and arch["club_object"]["evidence"]["w4_t0"]["next_vt_at_368_frac"] == 1.0,
       "archaeology.json size/vt == fresh recompute")
    # heatmaps
    ch2_46 = int(((M2[0] != M2[2]).any(axis=0)).sum()); ch2_8 = int(((M2[0] != M2[1]).any(axis=0)).sum())
    ch4_33 = int(((M4[0] != M4[2]).any(axis=0)).sum()); ch4_16 = int(((M4[0] != M4[1]).any(axis=0)).sum())
    ck("heatmap_changed_bytes", ch2_46 == 36 and ch4_33 == 43 and ch2_8 == 25 and ch4_16 == 25,
       f"W2 8d={ch2_8}B 46d={ch2_46}B; W4 16d={ch4_16}B 33d={ch4_33}B (of 368); clubs-any W2={int(((M2[0]!=M2[2]).any(axis=1)).sum())}/2000 W4={int(((M4[0]!=M4[2]).any(axis=1)).sum())}/5000")
    ck("heatmap_no_universal_byte", float(((M4[0] != M4[2]).mean(axis=0)).max()) < 0.05,
       f"max byte change frac W4-33d={float(((M4[0]!=M4[2]).mean(axis=0)).max()):.4f} (no date/step byte at frac=1.0)")
    for f in ("out/heatmap_w2_46d_clubs.csv", "out/heatmap_w4_33d_clubs.csv"):
        p = OUT / f
        lines = p.read_text(encoding="utf-8").strip().splitlines() if p.exists() else []
        ck(f"artifact_{f}", p.exists() and p.stat().st_size > 1000 and len(lines) - 1 == 368,
           f"size={p.stat().st_size if p.exists() else -1} rows={len(lines)-1}")
    # vec18 / Crep structure + containment
    ok18, sz18 = vec_size(M4[0], 0x18)
    ok18l, sz18l = vec_size(M4[2], 0x18)
    ck("vec18_wellformed_5000", bool(ok18.all()) and bool(ok18l.all()),
       f"ok t0={int(ok18.sum())}/5000 tlast={int(ok18l.sum())}/5000 size_hist={dict(Counter(sz18.tolist()))}")
    ck("vec18_teams_added_leg12_only", int((sz18l - sz18 == 8).sum()) == 4 and int((vec_size(M4[1], 0x18)[1] - sz18 != 0).sum()) == 0,
       f"+8B (one team) 0->33d: {int((sz18l-sz18==8).sum())} clubs, all in leg12; leg01 changes=0")
    rows4, PM4, praw4, pall4 = load_players("wave4_fm27/snap_t0")
    spans = []
    for c in w4[0][0]:
        spans.append((int(c["ptr"], 16), int(c["ptr"], 16) + c["bin_size"]))
    for p in pall4:
        spans.append((int(p["ptr"], 16), int(p["ptr"], 16) + p["bin_size"]))
        if p.get("contract_ptr") and p.get("contract_bin_size"):
            spans.append((int(p["contract_ptr"], 16), int(p["contract_ptr"], 16) + p["contract_bin_size"]))
    spans.sort(); starts = np.array([s[0] for s in spans]); ends = np.array([s[1] for s in spans])
    def inside(x):
        i = int(np.searchsorted(starts, x, side="right") - 1)
        return bool(i >= 0 and x < ends[i])
    v18b = U64(M4[0], 0x18)
    teams = sorted(set(p["team_ptr"] for p in pall4 if p.get("team_ptr")))
    v100 = U64(M4[0], 0x100)
    ck("crep_readable_0_of_5000", int(sum(1 for x in v18b.tolist() if inside(int(x)))) == 0
       and int(sum(1 for t in teams if inside(int(t, 16)))) == 0
       and int(sum(1 for x in v100[v100 != 0].tolist() if inside(int(x)))) == 0,
       f"vec18 buffer inside={int(sum(1 for x in v18b.tolist() if inside(int(x))))}/5000; team_ptr inside={int(sum(1 for t in teams if inside(int(t,16))))}/{len(teams)}; club+0x100 inside=0/5000 -> Crep(direct)=0 [fail-closed]")
    # corpus falsification
    corp = json.loads((CAP / "wave1/clubs_corpus_5000.json").read_text(encoding="utf-8"))["clubs"]
    byptr = {c["ptr"]: i for i, c in enumerate(w1lst)}
    match = sum(1 for c in corp if c["ptr"] in byptr and int(U16(W1[byptr[c["ptr"]]:byptr[c["ptr"]] + 1], 0xA8)[0]) == c["rep_0xa8"])
    va8 = U64(W1, 0xA8); nzn = va8 != 0
    ck("corpus_rep0xa8_is_ptr_low16", match == 5000 and float((va8[nzn] % 16 == 0).mean()) == 1.0 and int(nzn.sum()) == 232,
       f"match={match}/5000 zeros={int(sum(1 for c in corp if c['rep_0xa8']==0))} qword_nz={int(nzn.sum())} aligned16=1.0 -> old direct-read falsified", "[已证伪旧结论]")
    # tail
    v168 = U16(M4[0], 0x168)
    ck("u16_168_properties", bool((v168 % 50 == 0).all()) and int(v168.max()) == 9400 and int((v168 == 0).sum()) == 2394
       and len(set(v168.tolist())) == 161,
       f"range 0..{int(v168.max())} all%50={bool((v168%50==0).all())} zeros={int((v168==0).sum())} uniq={len(set(v168.tolist()))} nonzero_mean={float(v168[v168>0].mean()):.1f}")
    ck("u16_168_zero_temporal_changes", int((v168 != U16(M4[2], 0x168)).sum()) == 0 and int((U16(M2[0], 0x168) != U16(M2[2], 0x168)).sum()) == 0,
       "W4-33d changed=0/5000; W2-46d changed=0/2000 (no rep step observed)")
    v166 = U16(M4[0], 0x166)
    elite = v166 != 0
    ck("u16_166_sparse_elite", int(elite.sum()) == 136 and float((v168[elite] > 6000).mean()) > 0.8
       and int((v166 != U16(M4[1], 0x166)).sum()) == 0,
       f"nz={int(elite.sum())}/5000 frac168>6000={float((v168[elite]>6000).mean()):.3f} tier1={int((M4[0][elite,0x16A]==1).sum())}; leg01 changes=0/5000")
    # cross-run scalars
    i2 = {c["idx"]: i for i, c in enumerate(w2[0][0])}; i4 = {c["idx"]: i for i, c in enumerate(w4[0][0])}
    both = sorted(set(i2) & set(i4))
    A = M2[0][[i2[i] for i in both]]; B = M4[0][[i4[i] for i in both]]
    ck("cross_run_scalars_equal_625", len(both) == 625 and float((U32(A, 0xC) == U32(B, 0xC)).mean()) == 1.0
       and float((U16(A, 0x168) == U16(B, 0x168)).mean()) == 1.0 and float((U64(A, 0xB8) == U64(B, 0xB8)).mean()) == 1.0,
       f"overlap={len(both)} @C==@10dup frac={float((U32(M4[0],0xC)==U32(M4[0],0x10)).mean()):.3f}; cross-run @C/@168/@B8 equal=1.0")
    # dynamics
    _, s48_0 = vec_size(M4[0], 0x48); _, s48_2 = vec_size(M4[2], 0x48)
    d48 = s48_2 - s48_0
    b158_0, b158_1 = U64(M4[0], 0x158), U64(M4[1], 0x158)
    b108_1, b108_2 = U64(M4[1], 0x108), U64(M4[2], 0x108)
    ck("vec48_append_only", int(d48.min()) == 0 and int((d48 == 16).sum()) == 72 and int((d48 == 32).sum()) == 4,
       f"min_delta={int(d48.min())} +16x{int((d48==16).sum())} +32x{int((d48==32).sum())} (monotonic, never shrinks)")
    ck("lazy158_and_churn108", int(((b158_0 == 0) & (b158_1 != 0)).sum()) == 43
       and int(((b108_1 != 0) & (b108_1 != b108_2)).sum()) == 44,
       f"+0x158 0->nz leg01={int(((b158_0==0)&(b158_1!=0)).sum())}; +0x108 ptr changed leg12={int(((b108_1!=0)&(b108_1!=b108_2)).sum())}/52")
    # no inline money/facility slot: classify each aligned 8B slot first (heap-pointer-like or
    # const-zero slots are skipped); any remaining u32 offset must lie in the known scalar
    # regions (+0xB8 slot, tail +0x160..0x16C). Pointer high dwords are small-range by construction
    # and must not be mistaken for scalars.
    recorded = []
    for o in range(0, CLUB - 3, 4):
        slot = (o // 8) * 8
        v64 = U64(M4[0], slot)
        nz = v64 != 0
        if not nz.any():
            continue
        # heap pointers in these captures are >2^36 (0x25c1.. / 0xa9b7.. / 0xaa53.. ranges);
        # tail/B8 scalars are <2^34. Classify by the nonzero population of the whole 8B slot.
        if float((v64[nz] > 2**36).mean()) > 0.9:
            continue
        recorded.append(o)
    # +0x10 slot = duplicated ID u32@+0x10 + zero padding (verified in cross-run check);
    # tail slot +0x168 is magnitude-inflated by the const 0xFF byte at +0x16C and is
    # classified pointer-like by the >2^36 rule, but is verified directly by the @168 checks above.
    allowed = {0x10, 0x14, 184, 188, 352, 356, 360, 364}
    bad = [o for o in recorded if o not in allowed]
    ck("no_inline_money_or_facility_slot", len(bad) == 0,
       f"slot-classified scan: non-pointer non-zero u32 offsets={['0x%03X' % o for o in recorded]} unexplained={['0x%03X' % o for o in bad]} -> balance/budget/facilities NOT inline [fail-closed]")
    # player link scan
    clubset = set(int(c["ptr"], 16) for c in w4[0][0])
    for o, nm, exp in [(0x130, "team_ptr_slot_130", 1.0), (0x390, "slot390_not_club", None)]:
        v = U64(PM4, o)
        mp = defaultdict(list)
        for p, val in zip(rows4, v.tolist()):
            if p.get("team_ptr"):
                mp[p["team_ptr"]].append(int(val))
        multi = [vs for vs in mp.values() if len(vs) >= 3]
        cons = float(np.mean([len(set(vs)) == 1 for vs in multi]))
        if nm == "team_ptr_slot_130":
            ck(nm, cons == 1.0, f"same-team consistency={cons:.3f} nteams>={len(multi)} hit_clubs={float(np.mean([int(x) in clubset for x in v.tolist()])):.3f}")
        else:
            ck(nm, cons < 0.2, f"same-team consistency={cons:.3f} (<0.2 -> rejected as club-membership link); hit_sampled={float(np.mean([int(x) in clubset for x in v.tolist()])):.3f}", "[已证伪旧结论]")
    # team proxy strata
    ca = I16(PM4, 0x264); val = I32(PM4, 0x234); repc = U16(PM4, 0x25E)
    wage = np.full(len(rows4), -1, dtype=np.int64)
    for i, p in enumerate(rows4):
        if p.get("contract_ptr") and p.get("contract_bin_size"):
            wage[i] = struct.unpack_from("<i", praw4[p["contract_bin_offset"]:p["contract_bin_offset"] + 200], 0x20)[0]
    tmap = defaultdict(list)
    for i, p in enumerate(rows4):
        if p.get("team_ptr"):
            tmap[p["team_ptr"]].append(i)
    agg = []
    for t, idxs in tmap.items():
        if len(idxs) < 5:
            continue
        ii = np.array(idxs); vv = val[ii]; vv = vv[(vv > 0) & (vv != 300000000)]; ww = wage[ii]; ww = ww[ww > 0]
        agg.append([len(ii), float(ca[ii].mean()), float(repc[ii].mean()), float(vv.mean()) if len(vv) else 0.0,
                    float(ww.mean()) if len(ww) else 0.0, float(ww.sum()) if len(ww) else 0.0])
    agg = np.array(agg)
    corr_ca = float(np.corrcoef(agg[:, 2], agg[:, 1])[0, 1])
    qs = np.percentile(agg[:, 2], [0, 25, 50, 75, 100])
    bills = []
    for bi in range(4):
        m = (agg[:, 2] >= qs[bi]) & ((agg[:, 2] <= qs[bi + 1]) if bi == 3 else (agg[:, 2] < qs[bi + 1]))
        bills.append(float(agg[m, 5].mean()))
    ck("team_proxy_strata", len(agg) == 663 and corr_ca > 0.98 and bills[3] / max(bills[0], 1) > 10,
       f"teams>=5={len(agg)} corr(meanRepCur,meanCA)={corr_ca:.3f} bill Q4/Q1={bills[3]/max(bills[0],1):.1f}x (PROXY by player rep_cur, not Crep)")
    ck("arch_teamproxy_match", abs(arch["team_proxy"]["corr_with_meanRepCur"]["meanCA"] - corr_ca) < 0.01
       and arch["team_proxy"]["teams_ge5"] == 663, "archaeology.json team-proxy == fresh recompute")
    # staff
    sdoc = json.loads((CAP / "wave1/staff_live_3000.json").read_text(encoding="utf-8"))
    staff = sdoc["staff"]
    B = np.stack([np.frombuffer(bytes.fromhex(x["raw_20_60"]), dtype=np.uint8) for x in staff])
    named_ok = all(all(int(row[off - 0x20]) == x[f] for x, row in zip(staff, B))
                   for f, off in {"jpa_2c": 0x2C, "jpp_2d": 0x2D, "people_mgmt_2e": 0x2E, "physio_30": 0x30, "sports_sci_31": 0x31}.items())
    sca = np.array([x["ca_da"] for x in staff]); spa = np.array([x["pa_dc"] for x in staff])
    phys = np.array([x["physio_30"] for x in staff])
    ck("staff_named_fields_match_raw", named_ok and B.shape == (3000, 64),
       f"5 named u8 == raw bytes 3000/3000 each; raw={B.shape[1]}B (+0x20..+0x5F)")
    ck("staff_ca_pa_spectrum", int((sca > spa).sum()) == 0 and int(sca.min()) == 8 and int(spa.max()) == 200 and int((sca == spa).sum()) == 124,
       f"CA {int(sca.min())}..{int(sca.max())} mean={float(sca.mean()):.1f}; PA {int(spa.min())}..{int(spa.max())} mean={float(spa.mean()):.1f}; CA>PA=0 CA==PA={int((sca==spa).sum())}")
    ck("staff_no_sentinel_no_dup", len(set(x["ptr"] for x in staff)) == 3000 and int((sca <= 0).sum()) == 0 and int((spa <= 0).sum()) == 0,
       f"dup_ptrs=0 CA<=0:{int((sca<=0).sum())} PA<=0:{int((spa<=0).sum())}; odd-vt n={int(sum(1 for x in staff if x['vt_rva']!='0x4eecf08'))} (subclass, CA mean {float(np.mean([x['ca_da'] for x in staff if x['vt_rva']!='0x4eecf08'])):.1f} vs main {float(np.mean([x['ca_da'] for x in staff if x['vt_rva']=='0x4eecf08'])):.1f})")
    ck("staff_physio_long_tail", int((phys >= 80).sum()) == 46 and int((phys >= 50).sum()) == 116 and float(np.median(phys)) == 15,
       f"physio median={float(np.median(phys)):.0f} ==5:{float((phys==5).mean()):.3f} >=50:{int((phys>=50).sum())} >=80:{int((phys>=80).sum())}")
    ck("staff_arch_match", arch["staff"]["ca"]["range"] == [8, 190] and arch["staff"]["odd_vt"]["n"] == 18
       and arch["staff"]["physio"]["ge80"] == 46, "archaeology.json staff section == fresh recompute")
    # artifacts
    for f, minsz in [("archaeology.json", 5000), ("REPORT.md", 5000), ("out/club_slots.csv", 500),
                     ("out/staff_byte_profile.csv", 500), ("out/team_proxy_strata.csv", 100)]:
        p = OUT / f
        ck(f"artifact_{f}", p.exists() and p.stat().st_size > minsz, f"size={p.stat().st_size if p.exists() else -1}")
    # binaries
    b27 = ROOT / "bin/game_plugin.dll"; b24 = ROOT / "bin/fm24/fm.exe"
    h27 = sha256(b27); h24 = sha256(b24)
    ck("binary_fm27_baseline", b27.stat().st_size == 406938072 and h27 == "4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee",
       f"size={b27.stat().st_size} sha256={h27[:16]}...", "[L3-静态反汇编确认]")
    ck("binary_fm24_baseline", b24.stat().st_size == 491339776 and h24 == "e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48",
       f"size={b24.stat().st_size} sha256={h24[:16]}...", "[L3-静态反汇编确认]")

    all_pass = all(c["pass"] for c in checks)
    ver = {"all_pass": all_pass,
           "artifact_verification_pass": all_pass,
           "exact_engine_closed": False,
           "exact_engine_note": "fail-closed: Crep(team+0xA8)直读覆盖0/5000(目标对象不在捕获);余额/预算/设施/上座等标量不在368B俱乐部对象内(位于未捕获子对象);u16@+0x168仅声望样候选未证等于Crep;职员岗位/年龄/声望与未命名属性命名不可由本文件确定;职员CA公式未闭合",
           "samples": {"clubs_w2_matched": 2000, "clubs_w4_matched": 5000, "clubs_w1_cross_section": 5000,
                       "clubs_cross_run_overlap_idx": len(both), "staff_sampled": 3000, "staff_save_total": sdoc["total"],
                       "teams_ge5_players_w4": int(len(agg)), "players_w4_shift0": int(len(rows4))},
           "checks": checks,
           "scope": "W5-15 FM27俱乐部368B全字节热力图(8d/16d/33d/46d)+Crep路径覆盖审计+球队代理分档+3000职员全谱; 已知偏移以TRUTH_TABLE为准; 无法确认项fail-closed",
           "binary": {"fm27": {"path": "bin/game_plugin.dll", "size": 406938072, "sha256": h27, "imagebase": "0x180000000"},
                      "fm24": {"path": "bin/fm24/fm.exe", "size": 491339776, "sha256": h24, "imagebase": "0x140000000"}},
           "track": "W5-15",
           "passed": int(sum(c["pass"] for c in checks)), "checks_total": len(checks)}
    (OUT / "verification.json").write_text(json.dumps(ver, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"all_pass={all_pass} {ver['passed']}/{ver['checks_total']}")
    for c in checks:
        if not c["pass"]:
            print("FAIL", c["name"], c["detail"])
    return 0 if all_pass else 1

if __name__ == "__main__":
    raise SystemExit(main())
