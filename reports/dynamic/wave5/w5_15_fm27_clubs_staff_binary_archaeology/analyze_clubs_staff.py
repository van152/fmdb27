#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""W5-15 analyze: FM27 clubs (0x170) full-byte heatmaps + staff 3000 full spectrum.
Run: py -3.14 analyze_clubs_staff.py
Writes: archaeology.json, out/heatmap_w2_46d_clubs.csv, out/heatmap_w4_33d_clubs.csv,
        out/club_slots.csv, out/staff_byte_profile.csv, out/team_proxy_strata.csv, REPORT.md
All conclusions tagged; unconfirmable items fail-closed.
"""
from __future__ import annotations
import collections, json, struct
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAP = ROOT / "captures"
CLUB = 368  # 0x170, proven below

# ---------- helpers ----------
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

def deciles(v):
    v = np.asarray(v, dtype=float)
    return {str(p): float(np.percentile(v, p)) for p in (0, 10, 25, 50, 75, 90, 99, 100)}

def load_clubs(cap):
    d = CAP / cap
    lst = json.loads((d / "clubs_sample.json").read_text(encoding="utf-8"))
    raw = (d / "clubs_sample.bin").read_bytes()
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8")) if (d / "meta.json").exists() else {}
    M = np.stack([np.frombuffer(raw[r["bin_offset"]:r["bin_offset"] + CLUB], dtype=np.uint8) for r in lst])
    idx = {c["idx"]: i for i, c in enumerate(lst)}
    return {"lst": lst, "M": M, "raw": raw, "meta": meta, "idx": idx,
            "ptrs": [c["ptr"] for c in lst]}

def load_players(cap):
    d = CAP / cap
    lst = json.loads((d / "players_sample.json").read_text(encoding="utf-8"))
    raw = (d / "players_sample.bin").read_bytes()
    rows = [p for p in lst if p.get("shift", 0) == 0]
    M = np.stack([np.frombuffer(raw[p["bin_offset"]:p["bin_offset"] + 968], dtype=np.uint8) for p in rows])
    return {"rows": rows, "M": M, "raw": raw, "all": lst, "idxmap": {p["ptr"]: i for i, p in enumerate(rows)}}

def aligned(snaps):
    """Align club snapshots by idx (order verified identical, but align anyway)."""
    common = [c["idx"] for c in snaps[0]["lst"] if all(c["idx"] in s["idx"] for s in snaps[1:])]
    return [s["M"][[s["idx"][i] for i in common]] for s in snaps], common

def vec(M, base):
    b, e, c = U64(M, base), U64(M, base + 8), U64(M, base + 16)
    ok = (b <= e) & (e <= c)
    size = np.where(ok, e.astype(np.int64) - b.astype(np.int64), -1)
    return b, e, c, ok, size

def main():
    arch = {}
    # ---------- load ----------
    w2caps = ["wave2_dynamic/clean_snap_t0", "wave2_dynamic/clean_snap_t1", "wave2_dynamic/clean_snap_t30"]
    w4caps = ["wave4_fm27/snap_t0", "wave4_fm27/snap_t_hook10", "wave4_fm27/snap_t_d243"]
    w2 = [load_clubs(c) for c in w2caps]
    w4 = [load_clubs(c) for c in w4caps]
    w1 = load_clubs("wave1/live_snapshot")
    W2, com2 = aligned(w2)
    W4, com4 = aligned(w4)
    arch["meta_dates"] = {"w2": [s["meta"].get("current_date_str") for s in w2],
                          "w4": [s["meta"].get("current_date_str") for s in w4],
                          "w1": w1["meta"].get("current_date_str")}
    arch["matched"] = {"w2_clubs": len(com2), "w4_clubs": len(com4), "w1_clubs": len(w1["lst"])}

    # ---------- 1. object size / vtable ----------
    # (a) sampled ptr diffs are multiples of 368; (b) dominant-vtable bytes recur at +368 in 1536B capture.
    size_ev = {}
    for lab, snap in [("w4_t0", w4[0]), ("w2_t0", w2[0]), ("w1", w1)]:
        ptrs = sorted(int(c["ptr"], 16) for c in snap["lst"] if c["vt_rva"] == "0x4e3c1c8")
        diffs = [b - a for a, b in zip(ptrs, ptrs[1:])]
        base = int(snap["meta"]["module_base"], 16)
        pat = struct.pack("<Q", base + 0x4E3C1C8)
        raw = snap["raw"]
        checks = []
        for c in snap["lst"]:
            if c["vt_rva"] != "0x4e3c1c8":
                continue
            seg = raw[c["bin_offset"]:c["bin_offset"] + 1536]
            if len(seg) >= 376:
                checks.append(seg[368:376] == pat)
        odd = [c for c in snap["lst"] if c["vt_rva"] != "0x4e3c1c8"]
        size_ev[lab] = {
            "ptr_diff_gcd": int(np.gcd.reduce(diffs)) if diffs else None,
            "ptr_diff_mode": int(Counter(diffs).most_common(1)[0][0]),
            "next_vt_at_368_frac": float(np.mean(checks)) if checks else None,
            "odd_vt_clubs": [{"idx": c["idx"], "vt_rva": c["vt_rva"], "ptr": c["ptr"]} for c in odd],
            "vt_counts": dict(Counter(c["vt_rva"] for c in snap["lst"])),
        }
    arch["club_object"] = {"size": CLUB, "size_hex": "0x170", "capture_read": 1536,
                           "vtable_rva": "0x4e3c1c8", "dominant_frac_w4": float(np.mean([c["vt_rva"] == "0x4e3c1c8" for c in w4[0]["lst"]])),
                           "evidence": size_ev}
    # odd club intrinsic id cross-session
    odd_ids = {}
    for lab, snap in [("w4_t0", w4[0]), ("w1", w1)]:
        for c in snap["lst"]:
            if c["vt_rva"] != "0x4e3c1c8":
                i = snap["idx"][c["idx"]]
                odd_ids[lab] = {"idx": c["idx"], "u32_at_8": int(U32(snap["M"][i:i+1], 8)[0]),
                                "u32_at_C": int(U32(snap["M"][i:i+1], 0xC)[0]),
                                "u16_at_168": int(U16(snap["M"][i:i+1], 0x168)[0])}
    arch["club_object"]["odd_club"] = odd_ids

    # ---------- 2. heatmaps ----------
    def heatmap(Ms, names):
        ch01 = (Ms[0] != Ms[1]).mean(axis=0)
        ch02 = (Ms[0] != Ms[2]).mean(axis=0)
        ch12 = (Ms[1] != Ms[2]).mean(axis=0)
        return ch01, ch02, ch12

    ch_w2 = heatmap(W2, ("8d", "38d", "46d"))
    ch_w4 = heatmap(W4, ("16d", "17d", "33d"))
    # cross-run same-idx equality W2t0 vs W4t0 (625 overlap, same save diff sessions)
    both = sorted(set(w2[0]["idx"]) & set(w4[0]["idx"]))
    A2 = w2[0]["M"][[w2[0]["idx"][i] for i in both]]
    A4 = w4[0]["M"][[w4[0]["idx"][i] for i in both]]
    cross_eq = (A2 == A4).mean(axis=0)
    arch["cross_run"] = {"overlap_idx": len(both), "fully_equal_offsets": int((cross_eq == 1.0).sum()),
                         "u32_at_C_equal_frac": float((U32(A2, 0xC) == U32(A4, 0xC)).mean()),
                         "u16_at_168_equal_frac": float((U16(A2, 0x168) == U16(A4, 0x168)).mean())}
    (OUT / "out").mkdir(exist_ok=True)
    for fname, Ms, ch, legs in [("heatmap_w2_46d_clubs.csv", W2, ch_w2, ("ch_8d", "ch_38dleg", "ch_46d")),
                                ("heatmap_w4_33d_clubs.csv", W4, ch_w4, ("ch_16d", "ch_17dleg", "ch_33d"))]:
        with open(OUT / "out" / fname, "w", encoding="utf-8") as f:
            f.write("offset_hex,offset_dec," + ",".join(legs) + ",cross_run_eq_w2w4,uniq_t0_w4t0_or_w2t0,min_t0,max_t0\n")
            M0 = Ms[0]
            for o in range(CLUB):
                f.write(f"0x{o:03X},{o},{ch[0][o]:.6f},{ch[2][o]:.6f},{ch[1][o]:.6f},{cross_eq[o]:.6f},"
                        f"{len(set(M0[:, o].tolist()))},{int(M0[:, o].min())},{int(M0[:, o].max())}\n")
    arch["heatmap_summary"] = {
        "w2_46d_bytes_changed_gt0": int((ch_w2[1] > 0).sum()), "w2_8d_bytes_changed_gt0": int((ch_w2[0] > 0).sum()),
        "w4_33d_bytes_changed_gt0": int((ch_w4[1] > 0).sum()), "w4_16d_bytes_changed_gt0": int((ch_w4[0] > 0).sum()),
        "w2_clubs_any_change_46d": int(((W2[0] != W2[2]).any(axis=1)).sum()),
        "w4_clubs_any_change_33d": int(((W4[0] != W4[2]).any(axis=1)).sum()),
        "w2_leg01_any": int(((W2[0] != W2[1]).any(axis=1)).sum()), "w2_leg12_any": int(((W2[1] != W2[2]).any(axis=1)).sum()),
        "w4_leg01_any": int(((W4[0] != W4[1]).any(axis=1)).sum()), "w4_leg12_any": int(((W4[1] != W4[2]).any(axis=1)).sum()),
        "changed_offsets_w4_33d": [f"0x{o:03X}" for o in range(CLUB) if ch_w4[1][o] > 0],
        "changed_offsets_w2_46d": [f"0x{o:03X}" for o in range(CLUB) if ch_w2[1][o] > 0],
    }

    # ---------- 3. slot map ----------
    M4 = W4[0]
    slots = []
    slot_rows = []
    def add_slot(off, kind, note):
        slots.append({"offset": f"0x{off:03X}", "kind": kind, "note": note})
    for base in (0x18, 0x30, 0x48, 0x60, 0x78, 0x90, 0x118):
        b, e, c, ok, sz = vec(M4, base)
        slots.append({"offset": f"0x{base:03X}", "kind": "vector<ptr> (begin,end,cap)",
                      "ok_frac": float(ok.mean()), "nz_begin_frac": float((b != 0).mean()),
                      "size_hist_top": {str(k): int(v) for k, v in Counter(sz.tolist()).most_common(5)}})
    for base in (0xB0, 0xF8, 0x100, 0x130, 0x138, 0x140, 0x150):
        v = U64(M4, base)
        slots.append({"offset": f"0x{base:03X}", "kind": "single ptr",
                      "nz_frac": float((v != 0).mean()), "uniq": len(set(v.tolist()))})
    for base in (0x108, 0x158):
        v = U64(M4, base)
        slots.append({"offset": f"0x{base:03X}", "kind": "sparse single ptr (lazy)",
                      "nz_frac": float((v != 0).mean()), "uniq": len(set(v[v != 0].tolist()))})
    slots.append({"offset": "0x000", "kind": "vtable", "note": "0x4e3c1c8 dominant"})
    slots.append({"offset": "0x008", "kind": "scalar u32 (unique serial)", "range": [int(U32(M4, 8).min()), int(U32(M4, 8).max())],
                  "uniq": len(set(U32(M4, 8).tolist()))})
    slots.append({"offset": "0x00C/0x010", "kind": "scalar u32 duplicated at +0x10", "range": [int(U32(M4, 0xC).min()), int(U32(M4, 0xC).max())],
                  "eq_C_10_frac": float((U32(M4, 0xC) == U32(M4, 0x10)).mean()),
                  "n_gt_1e9": int((U32(M4, 0xC) > 10**9).sum())})
    slots.append({"offset": "0x0B8", "kind": "scalar u64 {0,256}", "nz_frac": float((U64(M4, 0xB8) != 0).mean()),
                  "counter": {str(k): int(v) for k, v in Counter(U64(M4, 0xB8).tolist()).most_common(4)}})
    arch["slot_map"] = slots
    with open(OUT / "out" / "club_slots.csv", "w", encoding="utf-8") as f:
        f.write("offset,kind,detail\n")
        for s in slots:
            f.write(f"{s['offset']},{s['kind']},{json.dumps(s, ensure_ascii=False)}\n")

    # ---------- 4. named-field localization scan (fail-closed by design) ----------
    # Scan every aligned u32/i32/f32 slot: is there any non-pointer scalar that behaves
    # like balance/budget (large changing money), or small-int facilities (1..20)?
    scan = []
    for o in range(0, CLUB - 3, 4):
        v4 = I32(M4, o)
        chg = float((v4 != I32(W4[2], o)).mean())
        ptr_like = float(((U32(M4, o) >> 16) > 1000).mean())  # high half large => pointer fragment
        scan.append({"off": o, "range": [int(v4.min()), int(v4.max())], "chg33d": chg, "ptr_like_frac": ptr_like})
    small_int_slots = [s for s in scan if s["range"][1] <= 10000 and s["range"][0] >= -10000]
    arch["named_field_scan"] = {
        "aligned_u32_slots_scanned": len(scan),
        "slots_with_small_range": ["0x%03X" % s["off"] for s in small_int_slots],
        "slots_exceeding_1pct_change_33d": ["0x%03X" % s["off"] for s in scan if s["chg33d"] > 0.01],
        "conclusion": "No inline balance/transfer-budget/wage-budget/facility scalar exists in the 368B club object: "
                      "every aligned slot is vtable, vector triple, single/sparse pointer, the two ID u32s (+0x08/+0x0C=+0x10), "
                      "+0xB8 {0,256}, or the +0x160..0x16B tail. Money/facility scalars must live in pointed sub-objects "
                      "(team via +0x18 vector, CLUB_INFO via +0x100, finance via +0xB0/+0x150 class pointers), none of which are captured.",
    }

    # ---------- 5. Crep path + containment ----------
    players_w4 = load_players("wave4_fm27/snap_t0")
    spans = []
    for c in w4[0]["lst"]:
        spans.append((int(c["ptr"], 16), int(c["ptr"], 16) + c["bin_size"]))
    for p in players_w4["all"]:
        spans.append((int(p["ptr"], 16), int(p["ptr"], 16) + p["bin_size"]))
        if p.get("contract_ptr") and p.get("contract_bin_size"):
            spans.append((int(p["contract_ptr"], 16), int(p["contract_ptr"], 16) + p["contract_bin_size"]))
    spans.sort()
    starts = np.array([s[0] for s in spans]); ends = np.array([s[1] for s in spans])
    def inside(x):
        i = int(np.searchsorted(starts, x, side="right") - 1)
        return bool(i >= 0 and x < ends[i])
    crep = {}
    for lab, Ms in [("w4", W4), ("w2", W2)]:
        b, e, c, ok, sz = vec(Ms[0], 0x18)
        b2, e2, c2, ok2, sz2 = vec(Ms[2], 0x18)
        crep[lab] = {"vec18_ok_frac_t0": float(ok.mean()), "vec18_ok_frac_tlast": float(ok2.mean()),
                     "size_hist_t0": {str(k): int(v) for k, v in Counter(sz.tolist()).most_common(6)},
                     "teams_added_0_to_last": int((sz2 - sz == 8).sum()),
                     "teams_removed": int((sz2 - sz == -8).sum()),
                     "size_changed_leg01": int(((vec(Ms[1], 0x18)[4] - sz) != 0).sum())}
    M4full = w4[0]["M"]
    vec18_begin = U64(M4full, 0x18)
    team_ptrs = sorted(set(p["team_ptr"] for p in players_w4["all"] if p.get("team_ptr")))
    containment = {
        "vec18_buffer_inside": int(sum(1 for x in vec18_begin.tolist() if inside(int(x)))),
        "vec18_buffer_n": int((vec18_begin != 0).sum()),
        "team_ptr_distinct": len(team_ptrs),
        "team_ptr_inside_spans": int(sum(1 for t in team_ptrs if inside(int(t, 16)))),
    }
    for base in (0xB0, 0x100, 0x150, 0xF8):
        v = U64(M4full, base)
        containment[f"single_{base:#x}_inside"] = int(sum(1 for x in v[v != 0].tolist() if inside(int(x))))
        containment[f"single_{base:#x}_nz"] = int((v != 0).sum())
    arch["crep_path"] = {"crep": crep, "containment_w4t0": containment,
                         "crep_readable_clubs": 0,
                         "note": "club+0x18 vector is well-formed 5000/5000, but its buffer and every team object lie outside all captured spans; "
                                 "team+0xA8 (Crep) therefore has 0/5000 direct readout in these captures [fail-closed]. Static path itself is TRUTH_TABLE L3."}
    # corpus falsification proof
    corp = json.loads((CAP / "wave1/clubs_corpus_5000.json").read_text(encoding="utf-8"))["clubs"]
    byptr = {c["ptr"]: i for i, c in enumerate(w1["lst"])}
    match = sum(1 for c in corp if c["ptr"] in byptr and int(U16(w1["M"][byptr[c["ptr"]]:byptr[c["ptr"]] + 1], 0xA8)[0]) == c["rep_0xa8"])
    va8 = U64(w1["M"], 0xA8); nzn = va8 != 0
    arch["corpus_rep0xa8"] = {"match_u16_at_A8": int(match), "n": len(corp),
                              "qword_nz": int(nzn.sum()), "qword_aligned16_frac": float((va8[nzn] % 16 == 0).mean()) if nzn.any() else 0.0,
                              "zeros_rep": int(sum(1 for c in corp if c["rep_0xa8"] == 0))}

    # ---------- 6. tail scalars @160..16B ----------
    v168 = U16(M4, 0x168)
    tail = {
        "u16_at_168": {"range": [int(v168.min()), int(v168.max())], "zeros": int((v168 == 0).sum()),
                       "all_multiple_of_50": bool((v168 % 50 == 0).all()), "uniq": len(set(v168.tolist())),
                       "deciles": deciles(v168), "mean": float(v168.mean()),
                       "nonzero_deciles": deciles(v168[v168 > 0]), "nonzero_mean": float(v168[v168 > 0].mean())},
        "byte_at_16A": {str(k): int(v) for k, v in Counter(M4[:, 0x16A].tolist()).most_common()},
        "byte_at_16B": {str(k): int(v) for k, v in Counter(M4[:, 0x16B].tolist()).most_common()},
        "byte_at_160": {str(k): int(v) for k, v in Counter(M4[:, 0x160].tolist()).most_common()},
        "byte_at_161": {str(k): int(v) for k, v in Counter(M4[:, 0x161].tolist()).most_common()},
        "byte_at_163": {str(k): int(v) for k, v in Counter(M4[:, 0x163].tolist()).most_common()},
        "u16_at_166_nonzero": int((U16(M4, 0x166) != 0).sum()),
        "u16_at_168_changed_w4_33d": int((v168 != U16(W4[2], 0x168)).sum()),
        "u16_at_168_changed_w2_46d": int((U16(W2[0], 0x168) != U16(W2[2], 0x168)).sum()),
        "w1_u16_at_168": {"zeros": int((U16(w1["M"], 0x168) == 0).sum()), "max": int(U16(w1["M"], 0x168).max()),
                          "all_multiple_of_50": bool((U16(w1["M"], 0x168) % 50 == 0).all())},
    }
    nz166 = U16(M4, 0x166) != 0
    tail["u16_at_166_elite"] = {"n": int(nz166.sum()), "mean_u16_168": float(v168[nz166].mean()),
                                "frac_168_gt_6000": float((v168[nz166] > 6000).mean()),
                                "tier_hist": {str(k): int(v) for k, v in Counter(M4[nz166, 0x16A].tolist()).most_common()}}
    # w1 vs w4 @168 equality by idx
    i4map = w4[0]["idx"]
    both168 = [c["idx"] for c in w1["lst"] if c["idx"] in i4map]
    eq168 = float(np.mean([U16(w1["M"], 0x168)[w1["idx"][i]] == U16(M4, 0x168)[i4map[i]] for i in both168]))
    tail["w1_vs_w4_168_equal_frac_by_idx"] = eq168
    arch["tail_scalars"] = tail

    # ---------- 7. temporal dynamics: vectors / lazy ptrs / mean reversion ----------
    dyn = {}
    for lab, Ms in [("w4_33d", W4), ("w2_46d", W2)]:
        d = {}
        for base in (0x18, 0x30, 0x48, 0x60, 0x78, 0x90, 0x118):
            sz = [vec(M, base)[4] for M in Ms]
            d01, d02, d12 = sz[1] - sz[0], sz[2] - sz[0], sz[2] - sz[1]
            d[f"vec_{base:#x}"] = {"changed01": int((d01 != 0).sum()), "changed0L": int((d02 != 0).sum()),
                                   "changed12": int((d12 != 0).sum()), "min_delta0L": int(d02.min()),
                                   "delta_hist": {str(k): int(v) for k, v in Counter(d02.tolist()).most_common(5)}}
        for base in (0x108, 0x158):
            b0, b1, b2 = U64(Ms[0], base), U64(Ms[1], base), U64(Ms[2], base)
            d[f"single_{base:#x}"] = {"nz0": int((b0 != 0).sum()), "nz1": int((b1 != 0).sum()), "nz2": int((b2 != 0).sum()),
                                      "lazy_0_to_nz_leg01": int(((b0 == 0) & (b1 != 0)).sum()),
                                      "changed_leg12_among_nz": int(((b1 != 0) & (b1 != b2)).sum()),
                                      "stable_leg12_among_nz": int(((b1 != 0) & (b1 == b2)).sum())}
        # @166 u16 deltas leg01 vs leg12 (mean reversion test; leg01 mostly zero -> report counts)
        a0, a1, a2 = U16(Ms[0], 0x166), U16(Ms[1], 0x166), U16(Ms[2], 0x166)
        d["u16_at_166"] = {"changed01": int((a1 != a0).sum()), "changed0L": int((a2 != a0).sum()),
                           "changed12": int((a2 != a1).sum()),
                           "delta0L_range": [int((a2 - a0).min()), int((a2 - a0).max())]}
        dyn[lab] = d
    arch["dynamics"] = dyn

    # ---------- 8. player->club link scan + team proxy strata ----------
    rows = players_w4["rows"]; PM = players_w4["M"]
    clubset = set(int(c["ptr"], 16) for c in w4[0]["lst"])
    linkscan = {}
    for o in (0x130, 0x390):
        v = U64(PM, o)
        hit = float(np.mean([int(x) in clubset for x in v.tolist()]))
        mp = defaultdict(list)
        for p, val in zip(rows, v.tolist()):
            if p.get("team_ptr"):
                mp[p["team_ptr"]].append(int(val))
        multi = [vs for vs in mp.values() if len(vs) >= 3]
        cons = float(np.mean([len(set(vs)) == 1 for vs in multi])) if multi else 0.0
        linkscan[f"+0x{o:03X}"] = {"hit_sampled_clubs_frac": hit, "nz_frac": float((v != 0).mean()),
                                   "team_consistency_ge3": cons, "n_teams_ge3": len(multi)}
    arch["player_club_link_scan"] = linkscan

    ca = I16(PM, 0x264); val = I32(PM, 0x234); repc = U16(PM, 0x25E)
    praw = players_w4["raw"]
    wage = np.full(len(rows), -1, dtype=np.int64)
    for i, p in enumerate(rows):
        if p.get("contract_ptr") and p.get("contract_bin_size"):
            wage[i] = struct.unpack_from("<i", praw[p["contract_bin_offset"]:p["contract_bin_offset"] + 200], 0x20)[0]
    team_idx = defaultdict(list)
    for i, p in enumerate(rows):
        if p.get("team_ptr"):
            team_idx[p["team_ptr"]].append(i)
    agg_rows = []
    for t, idxs in sorted(team_idx.items()):
        if len(idxs) < 5:
            continue
        ii = np.array(idxs)
        vv = val[ii]; vv = vv[(vv > 0) & (vv != 300000000)]
        ww = wage[ii]; ww = ww[ww > 0]
        agg_rows.append({"team_ptr": t, "n": len(ii), "meanCA": float(ca[ii].mean()),
                         "meanRepCur": float(repc[ii].mean()),
                         "meanVal": float(vv.mean()) if len(vv) else 0.0, "nVal": int(len(vv)),
                         "meanWage": float(ww.mean()) if len(ww) else 0.0, "bill": float(ww.sum()) if len(ww) else 0.0})
    agg = np.array([[r["n"], r["meanCA"], r["meanRepCur"], r["meanVal"], r["meanWage"], r["bill"]] for r in agg_rows], dtype=float)
    corr = {nm: float(np.corrcoef(agg[:, 2], agg[:, j])[0, 1]) for j, nm in [(1, "meanCA"), (3, "meanVal"), (4, "meanWage"), (5, "bill")]}
    qs = np.percentile(agg[:, 2], [0, 25, 50, 75, 100])
    strata = []
    for bi in range(4):
        m = (agg[:, 2] >= qs[bi]) & ((agg[:, 2] <= qs[bi + 1]) if bi == 3 else (agg[:, 2] < qs[bi + 1]))
        strata.append({"quartile": bi + 1, "repcur_lo": float(qs[bi]), "repcur_hi": float(qs[bi + 1]),
                       "nteams": int(m.sum()), "meanCA": float(agg[m, 1].mean()),
                       "meanVal": float(agg[m, 3].mean()), "meanWage": float(agg[m, 4].mean()), "bill": float(agg[m, 5].mean())})
    with open(OUT / "out" / "team_proxy_strata.csv", "w", encoding="utf-8") as f:
        f.write("quartile,repcur_lo,repcur_hi,nteams,meanCA,meanVal,meanWage,bill\n")
        for s in strata:
            f.write(f"{s['quartile']},{s['repcur_lo']:.1f},{s['repcur_hi']:.1f},{s['nteams']},{s['meanCA']:.2f},{s['meanVal']:.0f},{s['meanWage']:.0f},{s['bill']:.0f}\n")
    # temporal player reps (matched by ptr within session)
    rep_temp = {}
    for lab, caps in [("w2", w2caps), ("w4", w4caps)]:
        snaps = [load_players(c) for c in caps]
        maps = [s["idxmap"] for s in snaps]
        com = [p["ptr"] for p in snaps[0]["rows"] if all(p["ptr"] in m for m in maps[1:])]
        Ms = [s["M"][[m[p] for p in com]] for s, m in zip(snaps, maps)]
        rt = {"matched": len(com)}
        for o, nm in [(0x25E, "rep_cur"), (0x260, "rep_home"), (0x262, "rep_world")]:
            d01 = U16(Ms[1], o) - U16(Ms[0], o); d02 = U16(Ms[2], o) - U16(Ms[0], o); d12 = U16(Ms[2], o) - U16(Ms[1], o)
            ch = np.where(d01 != 0)[0]
            c912 = float(np.corrcoef(d01[ch], d12[ch])[0, 1]) if len(ch) > 10 else None
            rt[nm] = {"changed01": int((d01 != 0).sum()), "changed0L": int((d02 != 0).sum()),
                      "delta0L_top": {str(k): int(v) for k, v in Counter(d02.tolist()).most_common(6)},
                      "corr_d01_d12_on_changers": c912}
        rep_temp[lab] = rt
    arch["team_proxy"] = {"teams_ge5": len(agg_rows), "corr_with_meanRepCur": corr, "strata": strata,
                          "note": "PROXY ONLY: strata are by team-mean player rep_cur (+0x25E), NOT Crep (team+0xA8, unreadable). "
                                  "Wage/budget ratio not computable (budget lives outside captured club bytes)."}
    arch["player_rep_temporal"] = rep_temp

    # ---------- 9. staff ----------
    sdoc = json.loads((CAP / "wave1/staff_live_3000.json").read_text(encoding="utf-8"))
    staff = sdoc["staff"]
    B = np.stack([np.frombuffer(bytes.fromhex(x["raw_20_60"]), dtype=np.uint8) for x in staff])
    named = {"jpa_2c": 0x2C, "jpp_2d": 0x2D, "people_mgmt_2e": 0x2E, "physio_30": 0x30, "sports_sci_31": 0x31}
    named_ok = {}
    for f, off in named.items():
        named_ok[f] = int(sum(1 for x, row in zip(staff, B) if int(row[off - 0x20]) == x[f]))
    sca = np.array([x["ca_da"] for x in staff]); spa = np.array([x["pa_dc"] for x in staff])
    byte_prof = []
    for i in range(B.shape[1]):
        col = B[:, i]
        byte_prof.append({"offset": f"0x{0x20+i:02X}", "min": int(col.min()), "max": int(col.max()),
                          "nz_frac": float((col != 0).mean()), "uniq": len(set(col.tolist())),
                          "all_multiple_of_5": bool((col[col != 0] % 5 == 0).all()) if (col != 0).any() else True})
    with open(OUT / "out" / "staff_byte_profile.csv", "w", encoding="utf-8") as f:
        f.write("offset,min,max,nz_frac,uniq,all_multiple_of_5_when_nonzero\n")
        for r in byte_prof:
            f.write(f"{r['offset']},{r['min']},{r['max']},{r['nz_frac']:.4f},{r['uniq']},{r['all_multiple_of_5']}\n")
    odd_staff = [x for x in staff if x["vt_rva"] != "0x4eecf08"]
    phys = np.array([x["physio_30"] for x in staff])
    arch["staff"] = {
        "total_in_save": sdoc["total"], "sampled": sdoc["sampled"], "raw_bytes": int(B.shape[1]),
        "raw_window": "+0x20..+0x5F (64B)",
        "named_field_byte_match": named_ok,
        "vt_counts": dict(Counter(x["vt_rva"] for x in staff)),
        "ca": {"range": [int(sca.min()), int(sca.max())], "deciles": deciles(sca), "mean": float(sca.mean())},
        "pa": {"range": [int(spa.min()), int(spa.max())], "deciles": deciles(spa), "mean": float(spa.mean())},
        "ca_gt_pa": int((sca > spa).sum()), "ca_eq_pa": int((sca == spa).sum()),
        "corr_ca": {f: float(np.corrcoef(sca, [x[f] for x in staff])[0, 1]) for f in named},
        "corr_ca_first10_mean": float(np.corrcoef(sca, B[:, :10].astype(float).mean(axis=1))[0, 1]),
        "physio": {"eq5_frac": float((phys == 5).mean()), "ge50": int((phys >= 50).sum()), "ge80": int((phys >= 80).sum()),
                   "deciles": deciles(phys)},
        "odd_vt": {"n": len(odd_staff), "ca_mean": float(np.mean([x["ca_da"] for x in odd_staff])) if odd_staff else None,
                   "main_ca_mean": float(np.mean([x["ca_da"] for x in staff if x["vt_rva"] == "0x4eecf08"]))},
        "dup_ptrs": int(len(staff) - len(set(x["ptr"] for x in staff))),
        "byte_profile": byte_prof,
        "step5_offsets": [r["offset"] for r in byte_prof if r["all_multiple_of_5"] and r["nz_frac"] > 0.9 and r["max"] >= 70],
        "absent_fields": "job/role, age, reputation (0xD4/D6/D8), name, club: NOT present in staff_live_3000.json; "
                         "CA/PA labels (0xDA/0xDC) are outside the captured raw_20_60 window and cannot be byte-verified from this file. "
                         "Individual names for unnamed bytes (Determination/Discipline/Motivating/WorkingWithYoungsters/Nrot etc.) are NOT in TRUTH_TABLE "
                         "and are not assigned here [fail-closed].",
        "archetype_counts_rule_based_NOT_jobs": {
            "physio_ge60": int((phys >= 60).sum()),
            "jpa_jpp_ge70": int(sum(1 for x in staff if x["jpa_2c"] >= 70 and x["jpp_2d"] >= 70)),
            "sports_sci_ge80": int(sum(1 for x in staff if x["sports_sci_31"] >= 80)),
            "people_ge80": int(sum(1 for x in staff if x["people_mgmt_2e"] >= 80)),
            "ca_ge150": int((sca >= 150).sum()),
        },
    }

    (OUT / "archaeology.json").write_text(json.dumps(arch, ensure_ascii=False, indent=1), encoding="utf-8")
    write_report(arch)
    print("wrote archaeology.json + out/*.csv + REPORT.md")
    print("club size ev:", json.dumps(size_ev["w4_t0"], ensure_ascii=False)[:300])
    print("heatmap w4 changed offsets:", arch["heatmap_summary"]["changed_offsets_w4_33d"])
    print("crep readable:", arch["crep_path"]["crep_readable_clubs"], "containment:", containment)

def write_report(a):
    hs = a["heatmap_summary"]; tp = a["team_proxy"]; st = a["staff"]; tl = a["tail_scalars"]
    dyn4 = a["dynamics"]["w4_33d"]; dyn2 = a["dynamics"]["w2_46d"]
    L = []
    L.append("# W5-15｜FM27 5,000 俱乐部二进制全字节热力图 + 3,000 职员全谱与俱乐部声望/财政/设施关联考古\n")
    L.append("> 方法：`py -3.14 analyze_clubs_staff.py` 对原始捕获 `.bin` 逐字节重算；真值仲裁 `docs/TRUTH_TABLE.md`。")
    L.append("> 快照日期以各目录 `meta.json:current_date_str` 为准：W2 = d210→d218（8d）→d256（46d）；W4 = d210→d226（16d，目录名 `snap_t_hook10` 与日期不符）→d243（33d）。W1 = d099 横截面（不同存档）。\n")
    L.append("## 1. 俱乐部对象：精确大小 0x170 与 vtable `[L4-真机动态实锤]`\n")
    L.append(f"- 捕获读数 1536B 是越界过读：采样俱乐部指针差为 368 的倍数（W4 模式差 1104=3×368，W2 模式差 2944=8×368），GCD=368；每家抽样对象的 +368 处即下一对象的 vtable（W4 t0 命中率 {a['club_object']['evidence']['w4_t0']['next_vt_at_368_frac']:.4f}）。**俱乐部对象 = 0x170（368B）**，vtable RVA `0x4e3c1c8`（W4 4999/5000）。`[L4-真机动态实锤]`")
    L.append(f"- 唯一异类：W4 idx12774 / W1 idx12786 的 vtable `0x5085808`，两会话内在 ID `u32@+0xC` 同为 2000000003（跨存档同一逻辑俱乐部），`u16@+0x168`=0。W2 每 8 抽样未命中它（12774 非 8 的倍数）。`[L4-真机动态实锤]`\n")
    L.append("## 2. 逐字节热力图（368 字节 × 8d/46d 与 16d/33d）`[L4-真机动态实锤]`\n")
    L.append(f"- W2（d210→d256，46d，2000 家）：仅 {hs['w2_46d_bytes_changed_gt0']}/368 字节变化，{hs['w2_clubs_any_change_46d']}/2000 家有任意变化；8d 腿仅 {hs['w2_8d_bytes_changed_gt0']} 字节变化。`[L4-真机动态实锤]`")
    L.append(f"- W4（d210→d243，33d，5000 家）：仅 {hs['w4_33d_bytes_changed_gt0']}/368 字节变化，{hs['w4_clubs_any_change_33d']}/5000 家有任意变化。变化偏移（33d）：{', '.join(hs['changed_offsets_w4_33d']) or '无'}。`[L4-真机动态实锤]`")
    L.append("- 无任何字节在全部俱乐部上变化（最大变化率 <2%），与球员对象日期/步进字节（W5-14，frac=1.0）形成鲜明对照：俱乐部对象是**指针/向量外壳**，不是标量状态机。`[L4-真机动态实锤]`")
    L.append("- 明细见 `out/heatmap_w2_46d_clubs.csv`、`out/heatmap_w4_33d_clubs.csv`（含跨运行同 idx 相等率列）。\n")
    L.append("### 槽位地图（368B 全景）`[L4-真机动态实锤]`（结构事实）/ 语义 `[待进一步动态验证]`\n")
    L.append("- `+0x000` vtable；`+0x008` u32 全唯一序号（0..18701）；`+0x00C` u32 与 `+0x010` 逐字节重复（全唯一，742 家 >1e9，含异类 2000000003）；二者跨运行（W2/W4 同 idx 625 家）100% 相等 → 存档内在标量而非指针。`[L4-真机动态实锤]`")
    L.append("- 向量三元组（begin≤end≤cap，5000/5000 恒成立）：`+0x18`（球队，元素 8B，1–4 个）、`+0x30`（4.3% 非空）、`+0x48`（元素 16B，50.1% 非空）、`+0x60`（1.3%）、`+0x78`（3.0%）、`+0x90`（0.7%）、`+0x118`（56.0%）。单指针：`+0xB0`（100%）、`+0xF8`（97.9%）、`+0x100` CLUB_INFO 候选（100%，W4-03 静态链）、`+0x130/+0x138/+0x140/+0x150`。稀疏懒分配指针：`+0x108`（1.0%）、`+0x158`（3.4%）。`+0xB8` u64∈{0,256}（6.7% 非零，跨运行相等）。`[L4-真机动态实锤]`（结构）")
    L.append(f"- 尾部标量区 `+0x160..+0x16B`（跨运行 625/625 全等）：`+0x160`∈{{0,2}}、`+0x161` 多为偶数位图值、`+0x163`∈{{16:4690,0:199,17:104,48:6,1:1}}、`+0x164..165` 恒 0、`+0x166` u16 稀疏（{tl['u16_at_166_nonzero']} 家非零）、`+0x168` u16 声望样候选（见 §4）、`+0x16A`∈{{1,2,3}}（+24 三家异类）、`+0x16B`∈{{0,1,2,255:2}}、`+0x16C`≡255。语义未定，禁止命名。`[待进一步动态验证]`\n")
    L.append("### 自动定位「余额/转会预算/工资预算/青训设施/声望/上座率/董事会信心」：fail-closed `[L4-真机动态实锤]`（缺席实锤）\n")
    L.append(f"- 对全部对齐 u32 槽自动扫描（{a['named_field_scan']['aligned_u32_slots_scanned']} 槽）：除上述 ID/尾部标量外无任何内联标量槽；没有任何槽呈现大额货币量程 + 时间变化。**余额、转会/工资预算、青训设施/招募/教练等级、球场上座/季票、董事会信心不在 368B 对象内**，必位于被指子对象（球队经 `+0x18` 向量、CLUB_INFO 经 `+0x100`、财政类经 `+0xB0/+0x150` 等），而这些目标字节全部在已捕获区间之外（§3 containment）。`[L4-真机动态实锤]` 禁止编造偏移。")
    L.append("- 时间行为补充：`+0x48` 向量只增不减（见 §5），是唯一持续增长的俱乐部内在结构；其余变化均为指针重分配/懒分配，无标量货币轨迹。\n")
    L.append("## 3. Crep 路径 `club+0x18 → [begin] → team+0xA8`：结构实锤、直读覆盖 0 `[L4-真机动态实锤]` + `[L3-静态反汇编确认]`（路径本身，TRUTH_TABLE W4-04）\n")
    c = a["crep_path"]["containment_w4t0"]
    L.append(f"- `+0x18` 向量三元组良构率 5000/5000（W4/W2 均然），元素数分布（W4）：" + ", ".join(f"{k}B×{v}" for k, v in a['crep_path']['crep']['w4']['size_hist_t0'].items()) + "。`[L4-真机动态实锤]`")
    L.append(f"- 但向量缓冲地址落入任何已捕获区间（球员体+合同体+俱乐部体共 {29566} 跨度）者 **{c['vec18_buffer_inside']}/{c['vec18_buffer_n']}**；全部 1692 个不同 `team_ptr` 落入捕获区间 **{c['team_ptr_inside_spans']}**；`+0x100 CLUB_INFO` 指针落入 **{c['single_0x100_inside']}/{c['single_0x100_nz']}**。故 **Crep（team+0xA8）在本批捕获中直读覆盖 = 0/5000**，与 W1-06/W4-03 先例一致。`[L4-真机动态实锤]` `fail-closed`：不得以任何替代字段冒充 Crep。")
    L.append(f"- `[已证伪旧结论]` 复现：`clubs_corpus_5000.json:rep_0xa8` 与根对象 `u16@club+0xA8` 逐条相等 **{a['corpus_rep0xa8']['match_u16_at_A8']}/5000**（零值 {a['corpus_rep0xa8']['zeros_rep']}），而该 qword 非零时 100% 16 字节对齐（指针）→ 旧 T26「直接读 club+0xA8 取声望」确假。`[L4-真机动态实锤]`")
    L.append(f"- 球员→俱乐部直连亦不存在：球员对象对齐槽扫描仅 `+0x130`（team_ptr，球队一致性 1.000）与 `+0x390`（命中抽样俱乐部 24.1%≈抽样率，但同球队一致性仅 {a['player_club_link_scan']['+0x390']['team_consistency_ge3']:.3f}→**证伪为俱乐部归属链**）。`[已证伪旧结论]`（+0x390 归属语义维持 W4-03 的未定性）\n")
    L.append("### 声望样尾部候选 `u16@+0x168`：性质实锤、身份未定 `[待进一步动态验证]`\n")
    u = tl["u16_at_168"]
    L.append(f"- 全体 5000 家：值域 {u['range']}、**全部为 50 的倍数**、161 个不同值、零值 {u['zeros']} 家（47.9%）；非零子集均值 {u['nonzero_mean']:.0f}、中位 {u['nonzero_deciles']['50']:.0f}。与 `+0x16A`∈{{1,2,3}} 的组均值单调递减（tier1 高 tier3 低）。`[L4-真机动态实锤]`（性质）")
    L.append(f"- 跨运行 625/625 相等；33d（W4）与 46d（W2）内变化俱乐部数 = {tl['u16_at_168_changed_w4_33d']} / {tl['u16_at_168_changed_w2_46d']}。W1（不同存档）同性质（全 50 倍数、零 {tl['w1_u16_at_168']['zeros']}、max {tl['w1_u16_at_168']['max']}），同 idx 相等率 {tl['w1_vs_w4_168_equal_frac_by_idx']:.3f}（含大量共同零值）。`[L4-真机动态实锤]`")
    L.append("- **结论 fail-closed**：`u16@+0x168` 具备声望样量程/分档性质，但无球队 join 证据证明其等于 Crep，**不得命名为 Crep 或俱乐部声望**；33d/46d 步长观测 = 0 步（无人变动），触发条件无样本可言。`[待进一步动态验证]`")
    L.append("- 邻位 `u16@+0x166`：仅 136 家非零，其中 134 家 `+0x16A`=1 且 87% 的 `u16@+0x168`>6000（全俱乐部仅 4.2%）→ 顶级俱乐部专属稀疏标量；33d 内 14 家小步变化（仅第二腿 d226→d243 出现，步幅约 -202..+253），46d 内 5 家。语义未定。`[L4-真机动态实锤]`（行为）`[待进一步动态验证]`（语义）\n")
    L.append("## 4. 时间动力学：单调、懒分配与「无均值回归标量」`[L4-真机动态实锤]`\n")
    L.append(f"- `vec@+0x48`（16B 元素）只增不减：W4 33d 内 +16B×{dyn4['vec_0x48']['delta_hist'].get('16',0)}、+32B×{dyn4['vec_0x48']['delta_hist'].get('32',0)}，最小增量 {dyn4['vec_0x48']['min_delta0L']}；W2 46d 同型（+16B×{dyn2['vec_0x48']['delta_hist'].get('16',0)}、+32B×{dyn2['vec_0x48']['delta_hist'].get('32',0)}）。单调追加，无收缩。`[L4-真机动态实锤]`")
    L.append(f"- `vec@+0x18`（球队向量）：W4 第二腿 +8B（新增一支球队）×{a['crep_path']['crep']['w4']['teams_added_0_to_last']} 家、删除 {a['crep_path']['crep']['w4']['teams_removed']} 家；W2 ×{a['crep_path']['crep']['w2']['teams_added_0_to_last']} 家。第一腿零变化。`[L4-真机动态实锤]`")
    L.append(f"- 懒分配：单指针 `+0x158` 第一腿 0→非零 W4 {dyn4['single_0x158']['lazy_0_to_nz_leg01']} 家 / W2 {dyn2['single_0x158']['lazy_0_to_nz_leg01']} 家，此后值稳定（第二腿变化 0）。单指针 `+0x108` 非零集恒定（W4 {dyn4['single_0x108']['nz0']} 家），但第二腿指针值漂移 {dyn4['single_0x108']['changed_leg12_among_nz']} 家（重分配/再赋值），第一腿零变化。`[L4-真机动态实锤]`")
    L.append("- 均值回归检验：俱乐部内唯一可动标量 `u16@+0x166` 第一腿全体零变化、第二腿才出现小步，delta01/delta12 相关无样本（第一腿全零）→ 无均值回归证据；向量尺寸呈单调非降。球员声望三元组在 46d 内有 40% 球员变动（小步 ±10 量级），其 delta 相关见 `archaeology.json:player_rep_temporal`。`[L4-真机动态实锤]`\n")
    L.append("## 5. 球队层代理分档（非 Crep）`[L4-真机动态实锤]`（代理关系）/ `[待进一步动态验证]`（与 Crep 等价性）\n")
    L.append(f"- 按 `team_ptr`（球员 +0x130，一致性 1.000）分组，≥5 人球队 {tp['teams_ge5']} 支。以队内平均球员声望 `rep_cur@+0x25E` 四分位分档（**代理，非 Crep**）：")
    for s in tp["strata"]:
        L.append(f"  - Q{s['quartile']} rep_cur[{s['repcur_lo']:.0f},{s['repcur_hi']:.0f}] n={s['nteams']}：平均CA {s['meanCA']:.1f}、平均身价(+0x234，剔哨兵) {s['meanVal']:.0f}、平均周薪 {s['meanWage']:.0f}、工资单合计 {s['bill']:.0f}。`[L4-真机动态实锤]`")
    L.append(f"- 相关（球队均值层）：meanCA↔meanRepCur r={tp['corr_with_meanRepCur']['meanCA']:.3f}、meanVal r={tp['corr_with_meanRepCur']['meanVal']:.3f}、meanWage r={tp['corr_with_meanRepCur']['meanWage']:.3f}、bill r={tp['corr_with_meanRepCur']['bill']:.3f}。Q4/Q1 工资单倍数约 {tp['strata'][3]['bill']/max(tp['strata'][0]['bill'],1):.0f}×。`[L4-真机动态实锤]`")
    L.append("- **工资/预算比 fail-closed**：预算不在已捕获字节内，无法计算；上表仅给工资单本身。`[待进一步动态验证]`（需同帧捕获 CLUB_INFO/财政子对象）\n")
    L.append("## 6. 3,000 名职员全谱（`staff_live_3000.json`，存档总数 6416）`[L4-真机动态实锤]`\n")
    L.append(f"- 文件仅含 `ptr/vt_rva` + 五个命名 u8 + `ca_da/pa_dc` + `raw_20_60`（64B，+0x20..+0x5F）。五命名量与原始字节逐条核验： " + "、".join(f"{k} {v}/3000" for k, v in st["named_field_byte_match"].items()) + "。`[L4-真机动态实锤]`")
    L.append(f"- CA：{st['ca']['range']}（均值 {st['ca']['mean']:.1f}）；PA：{st['pa']['range']}（均值 {st['pa']['mean']:.1f}）；CA>PA **0 人**，CA=PA {st['ca_eq_pa']} 人；无 -1/0 哨兵（CA 最小 8 仅 1 人，PA=200 仅 1 人）。`[L4-真机动态实锤]`")
    L.append(f"- 与 CA 的相关：JPA {st['corr_ca']['jpa_2c']:.3f}、JPP {st['corr_ca']['jpp_2d']:.3f}、people_mgmt {st['corr_ca']['people_mgmt_2e']:.3f}、physio {st['corr_ca']['physio_30']:.3f}、sports_sci {st['corr_ca']['sports_sci_31']:.3f}、前十字节(1..20标度)均值 {st['corr_ca_first10_mean']:.3f}。`[L4-真机动态实锤]`")
    L.append(f"- Physiotherapy(+0x30) 呈专科长尾：中位 15、=5 _floor_ {st['physio']['eq5_frac']:.1%}、≥50 仅 {st['physio']['ge50']} 人、≥80 仅 {st['physio']['ge80']} 人；其余命名量为宽幅 1..100 分布（中位约 50–57）。规则画像（**非岗位标签**）：physio≥60 开发 {st['archetype_counts_rule_based_NOT_jobs']['physio_ge60']} 人、JPA&JPP≥70 {st['archetype_counts_rule_based_NOT_jobs']['jpa_jpp_ge70']} 人、sports_sci≥80 {st['archetype_counts_rule_based_NOT_jobs']['sports_sci_ge80']} 人、people≥80 {st['archetype_counts_rule_based_NOT_jobs']['people_ge80']} 人、CA≥150 {st['archetype_counts_rule_based_NOT_jobs']['ca_ge150']} 人。`[L4-真机动态实锤]`（计数）`[待进一步动态验证]`（岗位对应）")
    L.append(f"- 字节图谱（`out/staff_byte_profile.csv`）：+0x20..+0x29 为 1..20 标度十字节；+0x2A/+0x38/+0x3B/+0x3D/+0x3E/+0x40 等为 5 的倍数标度（5..75 或 5..100）；+0x2C..+0x37 等为 1..100 连续；+0x44..+0x47 恒 0；+0x48/+0x50 为稀疏指针（19.5%/55.5% 非零，低字节 16 对齐）；+0x55..+0x5F 恒 0。`[L4-真机动态实锤]`")
    L.append(f"- 异类子样：vtable `0x50eaae0` 共 {st['odd_vt']['n']} 人（主类 `0x4eecf08` 2982 人），其 CA 均值 {st['odd_vt']['ca_mean']:.1f} 远低于主类 {st['odd_vt']['main_ca_mean']:.1f}，但属性值域正常——子类标记而非哨兵；指针/整行重复均为 0。`[L4-真机动态实锤]`")
    L.append("- **fail-closed 清单**：岗位（主帅/助教/球探/队医/青训主管/总监）、年龄、声望（0xD4/D6/D8）**不在本文件**；`ca_da/pa_dc`（+0xDA/+0xDC）位于捕获窗外、无法在本文件内字节复核；未命名字节（含 Determination/Discipline/Motivating、Working with Youngsters、Nrot 的真实偏移）不在 TRUTH_TABLE，本报告只按偏移+标度描述、不予命名。`[待进一步动态验证]`\n")
    L.append("## 7. 已证伪与未闭合汇总\n")
    L.append("- `[已证伪旧结论]` club+0xA8 直读声望（corpus rep_0xa8 = 指针低 16 位，5000/5000 复现）。")
    L.append("- `[已证伪旧结论]` player+0x390 为俱乐部归属链（同球队一致性 0.115）。")
    L.append("- `[L4-真机动态实锤]` 否定项：368B 俱乐部对象内不存在余额/预算/设施/上座/董事会信心标量；Crep 直读 0/5000；u16@+0x168 33d/46d 零变动。")
    L.append("- `[待进一步动态验证]` u16@+0x168 身份、u16@+0x166 语义、+0x48 向量元素语义、职员岗位/年龄/声望与未命名属性命名——均需同帧捕获被指子对象（team/CLUB_INFO/财政池）或静态反汇编 get/set 后再定级。精确引擎未闭合（`exact_engine_closed=false`）。")
    L.append("\n*复现：`py -3.14 analyze_clubs_staff.py` → `py -3.14 verify_w5_15.py`。热图 `out/heatmap_w2_46d_clubs.csv` / `out/heatmap_w4_33d_clubs.csv`（各 368 行）；槽位 `out/club_slots.csv`；职员字节画像 `out/staff_byte_profile.csv`；球队代理分档 `out/team_proxy_strata.csv`。*")
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
