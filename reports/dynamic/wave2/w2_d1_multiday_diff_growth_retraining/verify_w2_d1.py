#!/usr/bin/env python3
"""W2-D1 verify: recompute multiday dynamic anatomy from raw wave2 snapshots.

Reads only (never writes game memory):
  captures/wave2_dynamic/clean_snap_t0 | clean_snap_t1 | clean_snap_t30
    players_sample.bin + players_sample.json + meta.json
  clean_7day_players_diff.json, clean_30day_players_diff.json (cross-check)
  perturbations_clean_results.json, perturbations_t30_results.json

Writes (this output dir only):
  multiday_dynamic_anatomy.json
  verification.json

Matching key = player object ptr (players_sample.json), shift==0 only.
The 8 perturbed players are excluded from population statistics and
analysed separately. All numbers below are computed from the raw bins;
producer-side capped samples in the diff JSONs are cross-checked, not trusted.
"""
from __future__ import annotations

import json
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]  # fm_dynamic
CAP = ROOT / "captures" / "wave2_dynamic"
PLAYER_LEN = 0x3C8  # 968, producer diff width (wave2_clean_7day_diff.py)

ATTR_NAMES = [
    "crossing", "dribbling", "finishing", "heading", "long_shots", "marking",
    "off_the_ball", "passing", "penalty_taking", "tackling", "vision",
    "handling", "aerial_reach", "command_of_area", "communication", "kicking",
    "throwing", "anticipation", "decisions", "one_on_ones", "positioning",
    "reflexes", "first_touch", "technique", "left_foot", "right_foot", "flair",
    "corners", "teamwork", "work_rate", "long_throws", "eccentricity", "rushing_out",
    "punching", "acceleration", "free_kicks", "strength", "stamina", "pace",
    "jumping_reach", "leadership", "dirtiness", "balance", "bravery",
    "consistency", "aggression", "agility", "important_matches",
    "injury_proneness", "versatility", "natural_fitness", "determination",
    "composure", "concentration",
]  # 54, person69 layout; anchors: 24 left_foot, 25 right_foot,
# 44 consistency (@0x18B), 47 important_matches (@0x18E), 49 versatility (@0x190)

CAT_NAMES = [
    "cat0_physical", "cat1_goalkeeping", "cat2_def_tactical",
    "cat3_def_technical", "cat4_poss_tactical", "cat5_poss_technical",
    "cat6_att_tactical", "cat7_att_technical", "cat8_set_pieces",
]  # inherited T25 layout names for i8@[0x1F4..0x1FC]; cat1=GK validated below

checks: list[dict] = []


def check(name: str, ok: bool, detail: str, evidence: str = "[L4-真机动态实锤]") -> None:
    checks.append({"name": name, "pass": bool(ok), "detail": detail, "evidence": evidence})


def s8(b: int) -> int:
    return b - 256 if b >= 128 else b


def load_snap(name: str):
    d = CAP / name
    meta_list = json.loads((d / "players_sample.json").read_text(encoding="utf-8"))
    raw = (d / "players_sample.bin").read_bytes()
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    by_ptr = {}
    order = []
    for rec in meta_list:
        if rec.get("shift", 0) == 0:
            by_ptr[rec["ptr"]] = rec["bin_offset"]
            order.append(rec["ptr"])
    return {"name": name, "list": meta_list, "raw": raw, "by_ptr": by_ptr,
            "order": order, "meta": meta}


def mat(snap, ptrs):
    """(n, 0x3C8) uint8 matrix in the given ptr order."""
    raw = snap["raw"]
    bp = snap["by_ptr"]
    return np.stack([np.frombuffer(raw[bp[p]:bp[p] + PLAYER_LEN], dtype=np.uint8)
                     for p in ptrs])


def U(snap, p, off, fmt="<H"):
    return struct.unpack_from(fmt, snap["raw"], snap["by_ptr"][p] + off)[0]


def byte_at(snap, p, off):
    return snap["raw"][snap["by_ptr"][p] + off]


def decode_date_raw(raw_date: int):
    return (raw_date >> 16) & 0xFFFF, raw_date & 0x1FF


def age_at(snaps_t0, p, cur_doy, cur_year=2026):
    yr = U(snaps_t0, p, 0x312)
    doy = U(snaps_t0, p, 0x310) & 0x1FF
    return cur_year - yr - (1 if cur_doy < doy else 0)


def main() -> int:
    t0 = load_snap("clean_snap_t0")
    t1 = load_snap("clean_snap_t1")
    t30 = load_snap("clean_snap_t30")
    snaps = [t0, t1, t30]

    pert_list = json.loads((CAP / "perturbations_clean_results.json").read_text(encoding="utf-8"))
    pert_ptrs = [e["ptr"] for e in pert_list]
    pert_set = set(pert_ptrs)

    diff7 = json.loads((CAP / "clean_7day_players_diff.json").read_text(encoding="utf-8"))
    diff30 = json.loads((CAP / "clean_30day_players_diff.json").read_text(encoding="utf-8"))

    # ---- dates from meta (fail-closed decode, not producer strings) ----
    dates = {}
    for s in snaps:
        yr, doy = decode_date_raw(s["meta"]["current_date_raw"])
        dates[s["name"]] = {"year": yr, "doy": doy, "str": f"{yr}-d{doy:03d}",
                            "meta_str": s["meta"]["current_date_str"]}
    elapsed_8d = dates["clean_snap_t1"]["doy"] - dates["clean_snap_t0"]["doy"]
    elapsed_full = dates["clean_snap_t30"]["doy"] - dates["clean_snap_t0"]["doy"]

    # ---- matched sets ----
    set0, set1, set30 = set(t0["by_ptr"]), set(t1["by_ptr"]), set(t30["by_ptr"])
    leg1_ptrs = [p for p in t0["order"] if p in set1 and p not in pert_set]
    full_ptrs = [p for p in t0["order"] if p in set30 and p not in pert_set]
    common3 = [p for p in t0["order"] if p in set1 and p in set30 and p not in pert_set]

    check("snap_counts_and_matching",
          len(t0["list"]) == 13362 and len(t1["list"]) == 13361 and len(t30["list"]) == 13363
          and len(set0) == 13324 and len(set0 & set1) == 13324 and len(set0 & set30) == 13322
          and len(leg1_ptrs) == 13316 and len(common3) == 13314 and len(pert_ptrs) == 8
          and all(p in set0 & set1 & set30 for p in pert_ptrs),
          f"t0/t1/t30 lists={len(t0['list'])}/{len(t1['list'])}/{len(t30['list'])}; "
          f"shift0={len(set0)}/{len(set1)}/{len(set30)}; leg1 clean={len(leg1_ptrs)}; "
          f"common3 clean={len(common3)}; perturbed in all snaps=8")

    check("elapsed_days_are_8_and_46_not_7_and_30",
          elapsed_8d == 8 and elapsed_full == 46
          and dates["clean_snap_t0"]["str"] == dates["clean_snap_t0"]["meta_str"]
          and dates["clean_snap_t30"]["str"] == dates["clean_snap_t30"]["meta_str"],
          f"decoded {dates['clean_snap_t0']['str']} -> {dates['clean_snap_t1']['str']} "
          f"-> {dates['clean_snap_t30']['str']}; elapsed leg1={elapsed_8d}d full={elapsed_full}d "
          f"(filenames say 7day/30day; meta strings match decode)",
          "[L4-真机动态实锤] meta decode; [证伪旧结论] '7天/30天' nominal labels")

    # ---- UID trap ----
    broker_uids = Counter(rec["uid"] for rec in t0["list"] if rec.get("shift", 0) == 0)
    true_uids = [U(t0, p, 0x294, "<I") for p in common3]
    check("broker_uid_is_constant_true_uid_at_0x294",
          len(broker_uids) == 1 and len(set(true_uids)) > 12000,
          f"players_sample.json uid unique(shift0)={len(broker_uids)} value={broker_uids.most_common(1)}; "
          f"u32@0x294 unique in clean common3={len(set(true_uids))}/{len(true_uids)}",
          "[证伪旧结论] diff JSONs' uid field (constant) cannot identify players; ptr used")

    # ---- Top-50 offset histograms (numpy, raw bins) ----
    def top_counts(ptrs, sa, sb):
        ma = mat(sa, ptrs)
        mb = mat(sb, ptrs)
        changed = (ma != mb)
        counts = changed.sum(axis=0)
        mutated = int((counts > 0).sum() and int(changed.any(axis=1).sum()))
        order_idx = np.argsort(-counts, kind="stable")
        top = []
        for rank, off in enumerate(order_idx[:50], 1):
            off = int(off)
            rows = np.nonzero(changed[:, off])[0][:3]
            samples = [{"idx_in_matched": int(r), "old_u8": int(ma[r, off]),
                        "new_u8": int(mb[r, off])} for r in rows]
            top.append({"rank": rank, "offset": hex(off), "players_changed": int(counts[off]),
                        "pct_of_matched": round(100.0 * int(counts[off]) / len(ptrs), 2),
                        "samples_u8": samples})
        return top, mutated, counts

    top_leg1, mutated_leg1, counts_leg1 = top_counts(leg1_ptrs, t0, t1)
    top_full, mutated_full, counts_full = top_counts(full_ptrs, t0, t30)

    check("leg1_mutated_and_top50_sorted",
          mutated_leg1 == diff7["mutated_players"] == 12372
          and len(top_leg1) == 50 and len(top_full) == 50
          and all(top_leg1[i]["players_changed"] >= top_leg1[i + 1]["players_changed"] for i in range(49))
          and all(top_full[i]["players_changed"] >= top_full[i + 1]["players_changed"] for i in range(49)),
          f"leg1 mutated recomputed={mutated_leg1} producer={diff7['mutated_players']}; "
          f"full46 mutated={mutated_full}/{len(full_ptrs)}")

    prod_counts = {int(e["offset"], 16): e["players_changed"] for e in diff7["top_mutated_offsets"]}
    top50_match = all(prod_counts.get(int(e["offset"], 16)) == e["players_changed"] for e in top_leg1)
    check("producer_top_offsets_match_recompute_leg1", top50_match,
          "all Top-50 leg1 per-offset changed-player counts equal clean_7day_players_diff.json values"
          if top50_match else "mismatch vs producer (see anatomy)")

    # focus interpretation map applied later
    FOCUS = {
        0x118: ("u64 ptr@+0x118 (bytes 118-11F)", "[L4-真机动态实锤] 懒初始化指针: t0全员0, t1起非零且永不换值(仅新增); 目标对象未在快照内捕获, 语义[待后续定向断点]"),
        0x1C8: ("u32@+0x1C8 last_processed_week(?)", "[L3-静态反汇编确认] T25布局 + [L4-动态实锤] 8d增量0..5/46d增量3..11 单调"),
        0x1F3: ("i8@+0x1F3 club_intensity", "[L3-静态反汇编确认] 取值{-2,-1,0,1,2}与T25一致"),
        0x1F4: ("i8x9 training cats @+0x1F4..0x1FC (本行为cat0)", "[L4-真机动态实锤] 每字节i8钳[-100,50]共151值; 非int32身价[证伪旧结论]"),
        0x1F5: ("i8 cat1_goalkeeping", "[L4-真机动态实锤] pos0<14者恒-100; cat1>-100者必pos0==20(125名GK未激活仍-100)"),
        0x1FD: ("i8@+0x1FD natural_intensity", "[L4-真机动态实锤] 全员恒-1, 三时点不变"),
        0x1FE: ("u8@+0x1FE load_count", "[L3-静态反汇编确认] T25布局 + [L4-动态实锤] 取值0..12"),
        0x200: ("packed pair @+0x200 {u16@200, u16@202=2026}", "[待后续定向断点] 疑似日期对: 低9位doy段+bits9-15非常量, 与全局日期编码不一致"),
        0x204: ("packed pair @+0x204 {u16@204, u16@206∈{2024,2026}}", "[待后续定向断点] 同上; 不得冒充纯日期"),
        0x220: ("u8@+0x220 monthly-delta count(?)", "[L3-静态反汇编确认] T25布局候选 + [L4-动态实锤] 计数1..8增长; @0x22D恒0与朴素ring-idx读法冲突[待后续定向断点]"),
        0x22E: ("u16 height_cm", "[L4-真机动态实锤] 15-18岁+1cm步长, 见身高节"),
        0x234: ("i32 transfer_value @+0x234", "[L4-真机动态实锤] 中位身价随CA单调暴涨+300M/-1哨兵; [L3-静态反汇编确认] 0x1605D50迟滞写回"),
        0x235: ("i32@+0x234 bits8-15", "[L4-真机动态实锤] 同上字段高字节"),
        0x258: ("i16 sharpness @+0x258", "[L3-静态反汇编确认] 日更函数布局 + [L4-动态实锤] 范围3500..10000"),
        0x25A: ("i16 jadedness @+0x25A", "[L3-静态反汇编确认] clamp[-500,1000] + [L4-动态实锤] 实测[-500,577]"),
        0x25C: ("u16 condition @+0x25C", "[L3-静态反汇编确认] + [L4-动态实锤] 范围1..10000"),
        0x25E: ("i16 rep_cur @+0x25E", "[L4-真机动态实锤] 范围96..9500"),
        0x259: ("i16 sharpness @+0x258 高字节", "[L4-真机动态实锤] 与@0x258同一i16"),
        0x25D: ("u16 condition @+0x25C 高字节", "[L4-真机动态实锤] 与@0x25C同一u16"),
        0x236: ("i32@+0x234 bits16-23", "[L4-真机动态实锤] 与@0x234同一i32身价"),
        0x26C: ("i16@+0x26C morale候选", "[L3-静态反汇编确认] T37日更布局候选; [L4-真机动态实锤] 仅Top计数, 语义待后续"),
        0x28: ("u8@+0x28 单调计数样字节", "[待后续定向断点] 两腿增量恒>=0 (8d:0..3, 46d:0..12), 语义未定"),
    }

    def annotate(top):
        out = []
        for e in top:
            off = int(e["offset"], 16)
            if off in FOCUS:
                field, ev = FOCUS[off]
            elif 0x119 <= off <= 0x11C:
                field, ev = "u64 ptr@+0x118 高字节", "[L4-真机动态实锤] 与@0x118同一指针的字节"
            elif 0x1F6 <= off <= 0x1FC:
                field, ev = f"i8 training cat{off - 0x1F4} @+0x{off:x}", "[L4-真机动态实锤] i8钳[-100,50], 同周+5/+6联动"
            elif 0x260 <= off <= 0x262:
                field, ev = ("i16 rep_home" if off == 0x260 else "i16 rep_world"), "[L4-真机动态实锤]"
            elif off == 0x201:
                field, ev = "packed pair @+0x200 高字节(bits8-15)", "[待后续定向断点] 与@0x200同对"
            elif off == 0x205:
                field, ev = "packed pair @+0x204 高字节(bits8-15)", "[待后续定向断点] 与@0x204同对"
            elif off == 0x264:
                field, ev = "u16 CA @+0x264", "[L4-真机动态实锤]"
            elif off == 0x266:
                field, ev = "i16 PA @+0x266", "[L4-真机动态实锤] 46天无人变化"
            elif 0x150 <= off <= 0x15E:
                field, ev = f"u8 pos{off - 0x150} proficiency(1..20)", "[L4-真机动态实锤]"
            elif 0x15F <= off <= 0x194:
                idx = off - 0x15F
                field, ev = f"u8 attr{idx}_{ATTR_NAMES[idx]}", "[L4-真机动态实锤]"
            else:
                field, ev = "未定性字节", "[待后续定向断点] 仅Top计数为实锤, 语义未定"
            out.append({**e, "field_guess": field, "evidence": ev})
        return out

    top_leg1_a = annotate(top_leg1)
    top_full_a = annotate(top_full)

    # ---- +0x1F4 nine i8 cats ----
    cats_range = {}
    cats_ok = True
    for off in range(0x1F4, 0x1FD):
        vals = [s8(byte_at(t0, p, off)) for p in common3]
        cats_range[hex(off)] = {"min": min(vals), "max": max(vals), "unique": len(set(vals)),
                                "n_at_minus100": sum(v == -100 for v in vals),
                                "n_at_plus50": sum(v == 50 for v in vals)}
        cats_ok &= (min(vals) >= -100 and max(vals) <= 50 and len(set(vals)) <= 151)
    check("cats_1f4_are_9xi8_clamped_-100_50", cats_ok,
          f"9字节i8范围/唯一值: {cats_range}")

    pos0_lt14 = [p for p in common3 if byte_at(t0, p, 0x150) < 14]
    pos0_eq20 = [p for p in common3 if byte_at(t0, p, 0x150) == 20]
    cat1_active = [p for p in common3 if s8(byte_at(t0, p, 0x1F5)) > -100]
    cat1_err_lt14 = sum(s8(byte_at(t0, p, 0x1F5)) != -100 for p in pos0_lt14)
    cat1_err_active = sum(byte_at(t0, p, 0x150) != 20 for p in cat1_active)
    cat1_inactive_gk = sum(s8(byte_at(t0, p, 0x1F5)) == -100 for p in pos0_eq20)
    check("cat1_is_goalkeeping_category",
          cat1_err_lt14 == 0 and cat1_err_active == 0 and len(cat1_active) > 1000,
          f"pos0<14 n={len(pos0_lt14)} cat1!=-100例外={cat1_err_lt14}; cat1>-100 n={len(cat1_active)} "
          f"其中pos0!=20例外={cat1_err_active}; 反之pos0==20共{len(pos0_eq20)}人中{cat1_inactive_gk}人cat1仍-100(未训练GK)",
          "[L4-真机动态实锤] GK类别字节: 非GK恒-100且仅GK可激活 (与T25 cat_names对照)")

    v1f4 = [U(t0, p, 0x1F4, "<i") for p in common3]
    neg_share = round(sum(v < 0 for v in v1f4) / len(v1f4), 4)
    in_filter = sum(5000 <= v <= 80_000_000 for v in v1f4)
    check("int32_at_1f4_is_nonsense_money", neg_share > 0.5,
          f"i32@+0x1F4 负值占比={neg_share} ({sum(v<0 for v in v1f4)}/{len(v1f4)}), "
          f"落入生产脚本5000..80M过滤窗仅{in_filter}人 (选择偏倚来源)",
          "[证伪旧结论] +0x1F4=int32身价/工作值")

    joint4 = Counter()
    joint9 = Counter()
    for p in common3:
        joint4[tuple(s8(byte_at(t1, p, o)) - s8(byte_at(t0, p, o)) for o in range(0x1F4, 0x1F8))] += 1
        joint9[tuple(s8(byte_at(t1, p, o)) - s8(byte_at(t0, p, o)) for o in range(0x1F4, 0x1FD))] += 1
    joint4_top = joint4.most_common(3)
    check("cats_joint_delta_modal_6_0_6_6",
          joint4_top[0][0] == (0, 0, 0, 0) and joint4_top[1][0] == (6, 0, 6, 6),
          f"4字节联动增量Top3={joint4_top}; 9字节Top2={joint9.most_common(2)}",
          "[L4-真机动态实锤] 周训练tick同批累加非GK类别, cat1恒0")

    # ---- real valuation @+0x234 ----
    def val_med(lo, hi, snap=t0, ptrs=common3):
        vv = sorted(U(snap, p, 0x234, "<i") for p in ptrs if lo <= U(snap, p, 0x264) < hi)
        return vv[len(vv) // 2] if vv else None

    buckets = [(0, 60), (60, 90), (90, 120), (120, 150), (150, 201)]
    medians = [val_med(lo, hi) for lo, hi in buckets]
    n_sent300 = sum(U(t0, p, 0x234, "<i") == 300_000_000 for p in common3)
    n_minus1 = sum(U(t0, p, 0x234, "<i") == -1 for p in common3)
    n_zero234 = sum(U(t0, p, 0x234, "<i") == 0 for p in common3)
    check("valuation_is_at_234_not_1f4",
          all(medians[i] < medians[i + 1] for i in range(4)) and n_sent300 > 0 and n_minus1 == 66,
          f"CA分档中位i32@+0x234: {medians}; t0哨兵300M={n_sent300}人, -1={n_minus1}人, 0={n_zero234}人",
          "[L4-真机动态实锤] + [L3-静态反汇编确认] 0x1605D50/迟滞@0x1407F89")

    f238 = {s["name"]: all(U(s, p, off, "<i") == -1 for p in common3 for off in (0x238,))
            for s in snaps}
    bytes238_all_neg1_t0 = all(byte_at(t0, p, o) == 255 for p in common3 for o in range(0x238, 0x23C))
    check("bytes_238_23b_all_255_at_t0", bytes238_all_neg1_t0,
          f"t0时238..23B全员0xFF; 三时点i32@0x238恒-1={f238} (所谓asking_price在此语料为常量哨兵)",
          "[L4-真机动态实锤] (t0逐字节); [待后续定向断点] 语义")

    # ---- height growth ----
    def growers(sa, sb, ptrs):
        return [p for p in ptrs if U(sa, p, 0x22E) != U(sb, p, 0x22E)]

    g8 = growers(t0, t1, common3)
    gleg2 = growers(t1, t30, common3)
    g46 = growers(t0, t30, common3)
    age_buckets = {}
    bucket_defs = [("<=14", lambda a: a <= 14), ("15-16", lambda a: a in (15, 16)),
                   ("17", lambda a: a == 17), ("18", lambda a: a == 18),
                   ("19-20", lambda a: a in (19, 20)), ("21-25", lambda a: 21 <= a <= 25),
                   ("26+", lambda a: a >= 26)]
    for label, pred in bucket_defs:
        sub = [p for p in common3 if pred(age_at(t0, p, 210))]
        age_buckets[label] = {
            "n": len(sub),
            "grow8": sum(p in set(g8) for p in sub),
            "grow46": sum(p in set(g46) for p in sub),
            "rate8_pct": round(100.0 * sum(p in set(g8) for p in sub) / len(sub), 3) if sub else 0,
            "rate46_pct": round(100.0 * sum(p in set(g46) for p in sub) / len(sub), 3) if sub else 0,
        }
    check("height_growers_8d_all_plus1_age15_18",
          len(g8) == 45 and all(U(t1, p, 0x22E) - U(t0, p, 0x22E) == 1 for p in g8)
          and all(15 <= age_at(t0, p, 210) <= 18 for p in g8),
          f"8d增长={len(g8)}人全+1cm; 年龄@210分布={sorted(Counter(age_at(t0,p,210) for p in g8).items())}; "
          f"CA@t0中位={sorted(U(t0,p,0x264) for p in g8)[len(g8)//2]}",
          "[L4-真机动态实锤]")
    check("height_growers_46d_all_plus1_age_le18_both_ends",
          len(g46) == 313 and all(U(t30, p, 0x22E) - U(t0, p, 0x22E) == 1 for p in g46)
          and all(age_at(t0, p, 210) <= 18 and age_at(t0, p, 256) <= 18 for p in g46)
          and age_buckets["19-20"]["grow46"] == 0 and age_buckets["21-25"]["grow46"] == 0
          and age_buckets["26+"]["grow46"] == 0,
          f"46d增长={len(g46)}人全+1cm(从未+2/缩短); 年龄分档={age_buckets}")
    check("height_legs_disjoint_no_repeat_in_window",
          set(g8) & set(gleg2) == set() and set(g8) | set(gleg2) == set(g46),
          f"|g8|={len(g8)} |gleg2|={len(gleg2)} 交集=0 并集={len(set(g8)|set(gleg2))} == |g46|",
          "[L4-真机动态实锤] 46天内每人至多+1cm (与独立重复抽样预期形成对比, 机制[待后续])")

    # ---- pos15 retraining ----
    def pos_instances(sb, ptrs):
        inst = []
        for p in ptrs:
            for i in range(15):
                a = byte_at(t0, p, 0x150 + i)
                b = byte_at(sb, p, 0x150 + i)
                if a != b:
                    inst.append((p, i, a, b - a))
        return inst

    inst8 = pos_instances(t1, common3)
    inst46 = pos_instances(t30, common3)
    players8 = set(p for p, _, _, _ in inst8)
    players46 = set(p for p, _, _, _ in inst46)
    start16_46 = [dl for _, _, a, dl in inst46 if a == 16]
    start15_46 = Counter(dl for _, _, a, dl in inst46 if a == 15)
    vers_ge80_neg46 = sum(1 for p, _, _, dl in inst46 if dl < 0 and byte_at(t0, p, 0x190) >= 80)

    def rate_by_age(pred, sb_inst):
        denom = sum(1 for p in common3 if pred(age_at(t0, p, 210)))
        ch = len(set(p for p, _, _, _ in sb_inst if pred(age_at(t0, p, 210))))
        return denom, ch, round(100.0 * ch / denom, 2) if denom else 0

    pos_age_rates = {
        "15-16": rate_by_age(lambda a: a <= 16, inst8),
        "17-20": rate_by_age(lambda a: 17 <= a <= 20, inst8),
        "21-25": rate_by_age(lambda a: 21 <= a <= 25, inst8),
        "26+": rate_by_age(lambda a: a >= 26, inst8),
    }
    vers_bucket_rates = {}
    for lo, hi in [(0, 40), (40, 60), (60, 80), (80, 101)]:
        denom = sum(1 for p in common3 if lo <= byte_at(t0, p, 0x190) < hi)
        ch = len(set(p for p, _, _, _ in inst46 if lo <= byte_at(t0, p, 0x190) < hi))
        vers_bucket_rates[f"{lo}-{hi - 1}"] = {"n": denom, "changers46": ch,
                                                "rate46_pct": round(100.0 * ch / denom, 2) if denom else 0}

    def nz_rate(ptrs, off):
        return round(sum(U(t0, p, off, "<Q") != 0 for p in ptrs) / len(ptrs), 4) if ptrs else 0

    ptr_rates = {
        "fam@0x100": (nz_rate(sorted(players46), 0x100), nz_rate(common3, 0x100)),
        "indfocus@0x198": (nz_rate(sorted(players46), 0x198), nz_rate(common3, 0x198)),
        "oop@0x1a0": (nz_rate(sorted(players46), 0x1A0), nz_rate(common3, 0x1A0)),
    }
    check("pos15_changers_8d_137_46d_342",
          len(players8) == 137 and len(players46) == 342
          and len(players8) == diff7["field_delta_counts"]["pos15_changed"],
          f"8d球员={len(players8)} 实例={len(inst8)} 增量直方图={sorted(Counter(dl for *_, dl in inst8).items())}; "
          f"46d球员={len(players46)} 实例={len(inst46)} 直方图={sorted(Counter(dl for *_, dl in inst46).items())}")
    check("pos15_start15_up_start16_down_crosstab",
          start15_46.get(1, 0) >= 50 and len(start16_46) > 0 and all(dl == -1 for dl in start16_46),
          f"46d start=15增量={sorted(start15_46.items())}; start=16实例{len(start16_46)}例增量全-1; "
          f"start=2含-1衰减{sum(1 for _,_,a,dl in inst46 if a==2 and dl<0)}例 (小样本勿过度编码化)")
    check("pos15_age_concentration_8d",
          pos_age_rates["15-16"][2] > 10 * max(pos_age_rates["26+"][2], 0.01),
          f"8d任意位置变化率(denom,changers,%): {pos_age_rates}")
    check("pos15_vers80_no_decay_instances46",
          vers_ge80_neg46 == 0 and vers_bucket_rates["80-100"]["changers46"] > 0,
          f"versatility>=80者在46d无负增量实例; 分档率={vers_bucket_rates}; "
          f"变化者vers均值低于全员(悖论: 高vers不等于更易变化, 见报告)",
          "[L4-真机动态实锤] 统计规律; 因果公式[待后续定向断点]")

    # ---- CA / PA / attrs ----
    pa_changed = sum(U(t0, p, 0x266) != U(t30, p, 0x266) for p in common3)
    ca8 = [p for p in common3 if U(t0, p, 0x264) != U(t1, p, 0x264)]
    ca46 = [p for p in common3 if U(t0, p, 0x264) != U(t30, p, 0x264)]
    check("pa_never_changes_ca_changers_uncapped",
          pa_changed == 0 and len(ca8) == 870 and len(ca46) == 4763
          and diff7["field_delta_counts"]["ca_changed"] == 300,
          f"PA变化={pa_changed}人/46d; CA变化8d={len(ca8)}人(生产JSON仅存样本前300, 已截断[证伪旧计数口径]) "
          f"46d={len(ca46)}人; 46d增量直方图={sorted(Counter(U(t30,p,0x264)-U(t0,p,0x264) for p in ca46).items())}")

    attr_stats = {}
    for label, sb in [("8d", t1), ("46d", t30)]:
        per = []
        for i in range(54):
            ch = sum(1 for p in common3 if byte_at(t0, p, 0x15F + i) != byte_at(sb, p, 0x15F + i))
            net = sum(byte_at(sb, p, 0x15F + i) - byte_at(t0, p, 0x15F + i) for p in common3)
            per.append((i, ATTR_NAMES[i], ch, net))
        per.sort(key=lambda x: -x[2])
        attr_stats[label] = [{"idx": i, "name": n, "changed": c, "net": net} for i, n, c, net in per[:8]]
    top_attr_8 = attr_stats["8d"][0]
    check("attrs44_49_net_positive_outliers",
          top_attr_8["idx"] in (44, 49) and attr_stats["8d"][0]["net"] > 800
          and attr_stats["8d"][1]["net"] > 800,
          f"8d变化Top8(idx,name,changed,net)={[(a['idx'],a['changed'],a['net']) for a in attr_stats['8d']]}; "
          f"consistency(44)/versatility(49)净正漂移为仅有大幅正净值属性")

    # ---- 258 block + peak + counters ----
    blk = {}
    for off, fmt in [(0x258, "<h"), (0x25A, "<h"), (0x25C, "<H"), (0x25E, "<h"), (0x260, "<h"), (0x262, "<h")]:
        vv = [U(t0, p, off, fmt) for p in common3]
        blk[hex(off)] = {"min": min(vv), "max": max(vv)}
    peak_ok = all(byte_at(s, p, 0x26A) >= U(s, p, 0x264) for s in snaps for p in common3)
    cnt1c8_neg = sum(U(t1, p, 0x1C8, "<I") < U(t0, p, 0x1C8, "<I") for p in common3)
    cnt28_neg8 = sum(byte_at(t1, p, 0x28) < byte_at(t0, p, 0x28) for p in common3)
    cnt28_neg46 = sum(byte_at(t30, p, 0x28) < byte_at(t0, p, 0x28) for p in common3)
    check("sharp_jaded_cond_ranges_and_peak_invariant",
          blk["0x258"]["max"] <= 10000 and -500 <= blk["0x25a"]["min"] and blk["0x25a"]["max"] <= 1000
          and blk["0x25c"]["max"] <= 10000 and peak_ok,
          f"258块t0范围={blk}; peakCA@0x26A>=CA恒成立(全员三时点)={peak_ok}")
    check("counters_1c8_and_byte28_monotonic",
          cnt1c8_neg == 0 and cnt28_neg8 == 0 and cnt28_neg46 == 0,
          f"u32@0x1C8负增量={cnt1c8_neg}; u8@0x28负增量8d={cnt28_neg8} 46d={cnt28_neg46} "
          f"(单调计数样, 语义待后续)")

    # ---- +0x118 pointer ----
    nz118 = {s["name"]: sum(U(s, p, 0x118, "<Q") != 0 for p in common3) for s in snaps}
    ptr_change_leg2 = sum(1 for p in common3
                          if U(t1, p, 0x118, "<Q") != 0 and U(t30, p, 0x118, "<Q") not in (0, U(t1, p, 0x118, "<Q")))
    ptr_lose = sum(1 for p in common3
                   if U(t1, p, 0x118, "<Q") != 0 and U(t30, p, 0x118, "<Q") == 0)
    check("ptr118_lazy_init_then_stable",
          nz118["clean_snap_t0"] == 0 and ptr_change_leg2 == 0 and ptr_lose == 0
          and 11000 < nz118["clean_snap_t1"] < 11300,
          f"非零计数 t0/t1/t30={nz118}; leg2换值={ptr_change_leg2} 丢失={ptr_lose} "
          f"仅新增={nz118['clean_snap_t30'] - nz118['clean_snap_t1']}")

    # ---- perturbations (causal) ----
    def attr_sum(p, sa, sb, excl=()):
        return sum(byte_at(sb, p, 0x15F + i) - byte_at(sa, p, 0x15F + i)
                   for i in range(54) if i not in excl)

    pop_attrsum_leg1 = sorted(attr_sum(p, t0, t1) for p in common3)
    pop_min_leg1 = pop_attrsum_leg1[0]
    pert_detail = []
    for ent in pert_list:
        p = ent["ptr"]
        d = {"group": ent["group"], "ptr": p, "writes": ent["writes"],
             "CA": [U(s, p, 0x264) for s in snaps], "PA": [U(s, p, 0x266) for s in snaps],
             "peakCA_26A": [byte_at(s, p, 0x26A) for s in snaps],
             "val234_i32": [U(s, p, 0x234, "<i") for s in snaps],
             "int32_1f4": [U(s, p, 0x1F4, "<i") for s in snaps],
             "cats_i8_1f4_1fc": [[s8(byte_at(s, p, o)) for o in range(0x1F4, 0x1FD)] for s in snaps],
             "feet_LR": [(byte_at(s, p, 0x177), byte_at(s, p, 0x178)) for s in snaps],
             "cons_imp_vers": [(byte_at(s, p, 0x18B), byte_at(s, p, 0x18E), byte_at(s, p, 0x190)) for s in snaps],
             "rep_cur_world": [(U(s, p, 0x25E, "<h"), U(s, p, 0x262, "<h")) for s in snaps],
             "pos15_changes_t0_t30": [[i, byte_at(t0, p, 0x150 + i), byte_at(t30, p, 0x150 + i)]
                                     for i in range(15) if byte_at(t0, p, 0x150 + i) != byte_at(t30, p, 0x150 + i)],
             "attr_sum_excl_written_leg1": attr_sum(p, t0, t1, excl=(24, 25, 44, 47, 49)),
             "attr_sum_excl_written_leg2": attr_sum(p, t1, t30, excl=(24, 25, 44, 47, 49)),
             "oop_nz_t0": U(t0, p, 0x1A0, "<Q") != 0, "indfocus_nz_t0": U(t0, p, 0x198, "<Q") != 0}
        pert_detail.append(d)

    carep = [d for d in pert_detail if d["group"] == "CA_REP_BOOST"]
    foot = [d for d in pert_detail if d["group"] == "FOOT_POS_BOOST"]
    pavers = [d for d in pert_detail if d["group"] == "PA_VERS_BOOST"]
    cons = [d for d in pert_detail if d["group"] == "CONSISTENCY_BOOST"]
    check("pert_ca_rep_clamped_to_pa_by_t30",
          all(d["CA"][1] == d["writes"]["ca"] and d["CA"][2] == d["PA"][2] for d in carep),
          f"CA_REP两例 CA序列={[(d['CA'], d['PA']) for d in carep]}; rep_world写入后不变, rep_cur 46d衰减"
          f"={[ (d['rep_cur_world'][1], d['rep_cur_world'][2]) for d in carep]}")

    foot_leg1_sums = [d["attr_sum_excl_written_leg1"] for d in foot]
    foot_leg2_sums = [d["attr_sum_excl_written_leg2"] for d in foot]
    foot_cats_delta_leg1 = [[foot[i]["cats_i8_1f4_1fc"][1][j] - foot[i]["cats_i8_1f4_1fc"][0][j]
                             for j in range(9)] for i in range(2)]
    check("pert_foot_attr_funding_below_population_min_leg1_only",
          all(s < pop_min_leg1 for s in foot_leg1_sums) and all(abs(s) <= 5 for s in foot_leg2_sums)
          and all(d["CA"][0] == d["CA"][1] == d["CA"][2] for d in foot)
          and all(d["feet_LR"][1] == (100, 100) and d["feet_LR"][2] == (100, 100) for d in foot),
          f"FOOT两例leg1属性总和(除写入外)={foot_leg1_sums} < 全员最小{pop_min_leg1}; leg2={foot_leg2_sums}; "
          f"CA恒定={[d['CA'] for d in foot]}; cats leg1增量={foot_cats_delta_leg1} "
          f"(i32@1F4增量0x06060006即前4字节[6,0,6,6]的算术伪影)",
          "[L4-真机动态实锤] n=2 双脚成本由其余属性均匀下调(-3/-4)出资, CA不变")

    cons1_cats_delta = [cons[0]["cats_i8_1f4_1fc"][1][j] - cons[0]["cats_i8_1f4_1fc"][0][j] for j in range(9)]
    check("pert_persistence_and_no_pos_change",
          all(d["PA"][1] == 200 and d["PA"][2] == 200 and d["CA"][0] == d["CA"][1] == d["CA"][2]
              and d["pos15_changes_t0_t30"] == [] for d in pavers)
          and all(d["cons_imp_vers"][1][:2] == (100, 100) and d["cons_imp_vers"][2][:2] == (100, 100) for d in cons)
          and cons1_cats_delta == [5, 0, 5, 5, 6, 6, 6, 6, 5],
          f"PA_VERS: PA=200持久, CA不变, vers=100持久, pos15零变化(oop/ind指针t0均为False: "
          f"{[(d['oop_nz_t0'], d['indfocus_nz_t0']) for d in pavers]}); "
          f"CONS1 cats leg1增量={cons1_cats_delta} (i32增量0x05050005伪影); CONS CA序列={[d['CA'] for d in cons]}")

    # ---- producer capped-sample audit ----
    check("producer_field_samples_are_capped_not_totals",
          diff7["field_delta_counts"] == {"ca_changed": 300, "valuation_changed": 300,
                                          "attrs_changed": 300, "pos15_changed": 137,
                                          "height_changed": 45, "rep_changed": 200}
          and diff30["counts"]["pos15"] == 342 and diff30["counts"]["height"] == 300,
          f"7d JSON计数(样本上限300/200, 身高45/位置137未触上限故为全量): {diff7['field_delta_counts']}; "
          f"30d JSON计数height=300已截断(全量重算313): {diff30['counts']}",
          "[证伪旧结论] 把样本条数当全库变化人数")

    check("producer_30d_counts_vs_recompute",
          diff30["counts"]["pos15"] == len(players46) and diff30["counts"]["ca"] == 600,
          f"30d JSON pos15={diff30['counts']['pos15']} 与common3重算{len(players46)}一致; "
          f"ca/val/attrs命中600上限(截断), 全量CA={len(ca46)} (46d口径)")

    # ---- anatomy ----
    anatomy = {
        "task": "W2-D1 8日&46日全库动态差分 (文件名7day/30day, 实测8d/46d)",
        "build": "FM27 Steam build 26797085, game_plugin.dll ImageBase 0x180000000 (快照meta)",
        "dates_decoded": dates,
        "elapsed_days": {"leg1_t0_t1": elapsed_8d, "full_t0_t30": elapsed_full,
                         "leg2_t1_t30": elapsed_full - elapsed_8d},
        "population": {
            "snap_lists": {"t0": len(t0["list"]), "t1": len(t1["list"]), "t30": len(t30["list"])},
            "shift0": {"t0": len(set0), "t1": len(set1), "t30": len(set30)},
            "matched_leg1_clean_excl_pert": len(leg1_ptrs),
            "matched_full_clean_excl_pert": len(full_ptrs),
            "common3_clean_excl_pert": len(common3),
            "mutated_leg1": mutated_leg1, "mutated_full46": mutated_full,
            "identity_key": "player ptr (shift0); players_sample.json uid恒定不可用, 真uid候选@+0x294",
            "ages_t0_range": [min(age_at(t0, p, 210) for p in common3),
                              max(age_at(t0, p, 210) for p in common3)],
        },
        "field_layout_used": {
            "pos15": "u8[15] @+0x150..0x15E 取值1..20",
            "attrs54": "u8[54] @+0x15F..0x194; 24=left_foot 25=right_foot 44=consistency 47=important_matches 49=versatility",
            "cats9": "i8[9] @+0x1F4..0x1FC 钳[-100,50], cat1=goalkeeping",
            "club_intensity": "i8 @+0x1F3 ∈{-2..2}; natural_intensity i8 @+0x1FD 恒-1; load u8 @+0x1FE",
            "height": "u16 @+0x22E (cm)", "transfer_value": "i32 @+0x234",
            "sharp_jaded_cond": "i16@+0x258 / i16@+0x25A / u16@+0x25C",
            "rep": "i16@+0x25E(cur) / +0x260(home) / +0x262(world)",
            "CA_PA_peak": "u16@+0x264 / i16@+0x266 / u8 peak@+0x26A",
            "DOB": "u16 doy@+0x310 (&0x1FF), u16 year@+0x312",
            "oop_indfocus_ptrs": "u64@+0x1A0 (oop), u64@+0x198 (individual focus), u64@+0x100 (fam?)",
            "ptr118": "u64@+0x118 懒初始化, t0全零",
        },
        "cats_1f4_detail": cats_range,
        "cats_joint_delta_leg1_top": [{"delta4": list(k), "n": v} for k, v in joint4_top],
        "valuation_234": {"ca_bucket_medians_t0": medians, "sentinel_300M_t0": n_sent300,
                          "minus1_t0": n_minus1, "zero_t0": n_zero234,
                          "changed_t0_t30_clean": sum(U(t0, p, 0x234, "<i") != U(t30, p, 0x234, "<i") for p in common3)},
        "block_258_t0_ranges": blk,
        "height_growth": {
            "grow8": len(g8), "grow_leg2": len(gleg2), "grow46": len(g46),
            "step": "恒+1cm, 无+2/缩短", "age_buckets": age_buckets,
            "note": "触发门槛: 出生年/doy@+0x310换算年龄<=18 (t0与t30端点均<=18); 19+零增长; 生长双腿不重复",
        },
        "pos15_retraining": {
            "players8": len(players8), "instances8": len(inst8),
            "delta_hist8": {str(k): v for k, v in sorted(Counter(dl for *_, dl in inst8).items())},
            "players46": len(players46), "instances46": len(inst46),
            "delta_hist46": {str(k): v for k, v in sorted(Counter(dl for *_, dl in inst46).items())},
            "age_rates8": {k: {"denom": v[0], "changers": v[1], "pct": v[2]} for k, v in pos_age_rates.items()},
            "vers_bucket_rates46": vers_bucket_rates,
            "start15_delta46": {str(k): v for k, v in sorted(start15_46.items())},
            "start16_all_minus1_n46": len(start16_46),
            "ptr_nonzero_rates_changers46_vs_all": ptr_rates,
            "versatility_self_change8": {str(k): v for k, v in sorted(Counter(
                byte_at(t1, p, 0x190) - byte_at(t0, p, 0x190) for p in common3).items())},
            "note": "学习(+)/衰减(-)并存; 15-16岁主导8d变化; vers>=80无衰减(小样本); fam/oop指针非零与变化强相关但可能为活跃度混杂",
        },
        "ca_pa": {"pa_changed_46d": pa_changed, "ca_changers8": len(ca8), "ca_changers46": len(ca46),
                  "ca_delta_hist46": {str(k): v for k, v in sorted(Counter(
                      U(t30, p, 0x264) - U(t0, p, 0x264) for p in ca46).items())}},
        "attr_top_changes": attr_stats,
        "ptr118": {"nonzero_by_snap": nz118, "leg2_change_to_other": ptr_change_leg2,
                   "leg2_lose": ptr_lose},
        "perturbations": pert_detail,
        "pop_attrsum_leg1_min": pop_min_leg1,
        "top50_leg1_8d": top_leg1_a,
        "top50_full_46d": top_full_a,
        "verdicts": [
            "[证伪旧结论] +0x1F4=int32身价: 实为9×i8训练类别累加器@+0x1F4..0x1FC; 0x06060006/0x05050005系相邻字节同增6/5的算术伪影; 真身价i32在+0x234",
            "[证伪旧结论] 7天/30天标称时长: meta解码实为8d/46d (t1->t30腿38d)",
            "[证伪旧结论] diff JSON样本条数=全库人数: ca/rep/val/height(30d)均达样本上限截断, 全量须由原始bin重算",
            "[证伪旧结论] diff JSON uid可识别球员: uid恒定2373292988(shift0), 真键为ptr",
        ],
        "unknowns_todo": [
            "[待后续定向断点] pos15与height(+0x22E)每日writer RVA未定位 (W1-09已结论, 本波端点差分不能替代写断点)",
            "[待后续定向断点] +0x118指针目标对象语义; +0x200/+0x204打包对bits9-15字段; u8@+0x28计数语义; @+0x238恒-1哨兵语义",
            "[待后续定向断点] 训练类别累加->属性/CA结算的精确公式 (本波仅得周tick联动模式与FOOT出资因果)",
            "[待后续] Versatility->重训速率公式: 本波仅统计关联, 且变化者vers均值低于全员, 不得反推单调因果",
        ],
    }

    metrics = {
        "dates": dates, "elapsed": {"leg1": elapsed_8d, "full": elapsed_full},
        "matched": {"leg1_clean": len(leg1_ptrs), "common3_clean": len(common3),
                    "mutated_leg1": mutated_leg1, "mutated_full46": mutated_full},
        "height": {"grow8": len(g8), "grow46": len(g46), "buckets": age_buckets},
        "pos": {"players8": len(players8), "players46": len(players46),
                "age_rates8": {k: v[2] for k, v in pos_age_rates.items()}},
        "ca": {"changers8": len(ca8), "changers46": len(ca46), "pa_changed46": pa_changed},
        "valuation234_medians_by_ca": medians,
        "cats_neg100_counts": {k: v["n_at_minus100"] for k, v in cats_range.items()},
    }

    all_pass = all(c["pass"] for c in checks)
    verification = {
        "task": "W2-D1 multiday dynamic anatomy",
        "all_pass": all_pass,
        "checks_passed": sum(c["pass"] for c in checks),
        "checks_total": len(checks),
        "checks": checks,
        "metrics": metrics,
        "inputs": {
            "t0": "captures/wave2_dynamic/clean_snap_t0 (2026-d210)",
            "t1": "captures/wave2_dynamic/clean_snap_t1 (2026-d218, +8d)",
            "t30": "captures/wave2_dynamic/clean_snap_t30 (2026-d256, +46d from t0)",
            "method": "ptr匹配shift0, 排除8名扰动球员后0..0x3C7全968字节逐偏移重算; 生产JSON仅交叉核对",
        },
        "outputs": ["multiday_dynamic_anatomy.json", "verification.json", "REPORT.md", "verify_w2_d1.py"],
    }

    (OUT / "multiday_dynamic_anatomy.json").write_text(
        json.dumps(anatomy, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "verification.json").write_text(
        json.dumps(verification, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({"all_pass": all_pass,
                      "checks": f"{verification['checks_passed']}/{verification['checks_total']}",
                      "failed": [c["name"] for c in checks if not c["pass"]],
                      "metrics": metrics}, ensure_ascii=False, indent=2))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
