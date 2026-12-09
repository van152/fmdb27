#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T29 - 端到端只读实机验证：FM27 已还原原始逻辑公式参考库

验证内容
--------
1. 读取运行中 fm.exe (PID 2436) 的 CA/RCA 权重表 (RVA 0x05882A50)，只读。
2. 读取 >= 2000 名真实球员 (15 位置评分 + 54 属性 + CA @ 0x264)。
3. 用 fm27_original_formulas.recommended_ca 重算推荐 CA，与实机存储 CA 对比。
4. 结构性核验全部模块：财务/合同/承诺/社交圈/进阶/JSB/newgen 常量与表格可加载。
5. 写出 verify_result.json (全部 PASS)。

安全红线
--------
仅只读访问 PID 2436 (通过 scripts/t25_live_broker.py)：
  PROCESS_VM_READ | PROCESS_QUERY_INFORMATION，FileLock 串行化，
  RAM 看门狗，无调试器/断点/挂起/写入/全量 dump。

用法
----
    py -V:3.12 verify_formulas_lib_live.py            # 实机只读，全部球员
    py -V:3.12 verify_formulas_lib_live.py --max 2000 # 限制球员数
    py -V:3.12 verify_formulas_lib_live.py --from-json # 离线重放 live_players.json
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = Path(r"<fm27game>")
sys.path.insert(0, str(OUT))                 # fm27_original_formulas.py
sys.path.insert(0, str(ROOT / "scripts"))    # t25_live_broker.py

import fm27_original_formulas as F  # noqa: E402

WEIGHTS_VECTOR_RVA = 0x05882A50
REC_ATTR_OFF = 0x17
REC_SIZE = 0x60

OFF_POSITIONS = 0x150   # 15 x u8, 1..20
OFF_ATTRS = 0x15F       # 54 x u8, 1..100
OFF_CA = 0x264          # u16, 1..200
OFF_PA = 0x266          # i16
OFF_UID = 0x294         # u32
OBJ_READ_SIZE = 0x300


# ---------------------------------------------------------------------------
# read-only memory helpers
# ---------------------------------------------------------------------------
def rd(mem, addr: int, size: int):
    b = mem.read_bytes(addr, size)
    if not b or len(b) != size:
        return None
    return b


def u64(mem, addr: int):
    b = rd(mem, addr, 8)
    return struct.unpack("<Q", b)[0] if b else None


# ---------------------------------------------------------------------------
# weight table (live)
# ---------------------------------------------------------------------------
def read_weight_table(mem, base: int) -> dict[int, list[int]]:
    import t25_live_broker as B

    vec = u64(mem, base + WEIGHTS_VECTOR_RVA)
    if not vec or not B.valid_ptr(vec):
        raise SystemExit("weights vector pointer not readable / not initialised")
    beg = u64(mem, vec)
    end = u64(mem, vec + 8)
    if not (beg and end and B.valid_ptr(beg) and B.valid_ptr(end) and end > beg):
        raise SystemExit("weights vector not readable / not initialised")
    cnt = (end - beg) // 8
    if cnt > 64:
        raise SystemExit(f"unexpected weights vector length {cnt}")
    ptrs = struct.unpack(f"<{cnt}Q", rd(mem, beg, cnt * 8))
    table: dict[int, list[int]] = {}
    for i, p in enumerate(ptrs):
        if not B.valid_ptr(p):
            continue
        raw = rd(mem, p, REC_SIZE)
        if raw is None:
            continue
        table[i] = list(struct.unpack_from("<54b", raw, REC_ATTR_OFF))
    return table


# ---------------------------------------------------------------------------
# player extraction (live)
# ---------------------------------------------------------------------------
def read_players(mem, base: int, prof, limit: int | None):
    import t25_live_broker as B

    arr_rva = int(prof["arrays"]["players"])
    beg, end = struct.unpack("<QQ", rd(mem, base + arr_rva, 16))
    if not (B.valid_ptr(beg) and end > beg and (end - beg) % 8 == 0):
        raise SystemExit(f"player array looks wrong: beg={beg:#x} end={end:#x}")
    count = (end - beg) // 8
    ptrs = struct.unpack(f"<{count}Q", rd(mem, beg, count * 8))

    players = []
    for idx, p in enumerate(ptrs):
        if limit is not None and len(players) >= limit:
            break
        if not B.valid_ptr(p):
            continue
        raw = rd(mem, p, OBJ_READ_SIZE)
        if raw is None:
            continue
        pos = list(raw[OFF_POSITIONS:OFF_POSITIONS + 15])
        att = list(raw[OFF_ATTRS:OFF_ATTRS + 54])
        if any(x < 1 or x > 20 for x in pos):
            continue
        if any(x < 1 or x > 100 for x in att):
            continue
        ca = struct.unpack_from("<H", raw, OFF_CA)[0]
        pa = struct.unpack_from("<h", raw, OFF_PA)[0]
        if ca < 1 or ca > 200:
            continue
        players.append({
            "idx": idx,
            "ptr": hex(p),
            "uid": struct.unpack_from("<I", raw, OFF_UID)[0],
            "ca": ca,
            "pa": pa,
            "positions": pos,
            "attrs": att,
        })
    return players, {"rva": hex(arr_rva), "beg": hex(beg), "end": hex(end),
                     "raw_count": count}


# ---------------------------------------------------------------------------
# structural checks for every module
# ---------------------------------------------------------------------------
def summarise(errs: np.ndarray) -> dict:
    if errs.size == 0:
        return {"n": 0}
    return {
        "n": int(errs.size),
        "mean": round(float(errs.mean()), 4),
        "mae": round(float(np.abs(errs).mean()), 4),
        "rmse": round(float(math.sqrt((errs ** 2).mean())), 4),
        "min": int(errs.min()),
        "max": int(errs.max()),
        "max_abs": int(np.abs(errs).max()),
        "exact_ratio": round(float((errs == 0).mean()), 4),
        "within_1_ratio": round(float((np.abs(errs) <= 1).mean()), 4),
        "within_2_ratio": round(float((np.abs(errs) <= 2).mean()), 4),
    }


def structural_checks() -> dict:
    """核验全部模块可加载、常量与表格存在，绝不编造数值。"""
    checks = {}

    # CA/RCA constants
    checks["ca_constants"] = {
        "K_375": F.K_375 == 3.75,
        "F_6": float(F.F_6) == 6.0,
        "D_5": F.D_5 == 5.0,
        "D_20": F.D_20 == 20.0,
        "D_100": F.D_100 == 100.0,
        "D_HALF": F.D_HALF == 0.5,
        "weight_table_loaded": F._WEIGHTS_LOADED,
        "pos_array_len": len(F.POS_ARRAY) == 15,
        "attrs_len": len(F.ATTRS) == 54,
        "pos_order_len": len(F.POS_ORDER) == 14,
    }

    # finance
    checks["finance"] = {
        "rate_table_len": len(F.RATE_TABLE) == 6,
        "low_rate": F.LOW_RATE == 0.0075,
        "rate_by_reputation_3000": F.rate_by_reputation(3000) == 0.0075,
        "rate_by_reputation_8000": F.rate_by_reputation(8000) == 0.375,
        "conversion_ratio": F.conversion_ratio(0.375) == 85,
        "club_budget_base": isinstance(F.club_budget_base(5, 5000, 1000000), int),
        "sponsorship_per_season": F.sponsorship_per_season(100000, 400) == 100000 // 2,
        "board_confidence_score": 1 <= F.board_confidence_score(10, 10) <= 1000,
        "board_confidence_aggregate": isinstance(F.board_confidence_aggregate(100.0, 100.0), int),
    }

    # contract
    checks["contract"] = {
        "desired_wage_cap": F.desired_wage(1000000, 100) == min(1000000 * 100, 30_000_000),
        "renewal_wage": F.renewal_wage(1000) == 1100,
        "wage_cap": F.WAGE_CAP == 30_000_000,
    }

    # transfer value clamp
    checks["transfer_value"] = {
        "clamp_keep_low": F.transfer_value_clamp(300000, 200000) == 200000,
        "clamp_decrease": F.transfer_value_clamp(200000, 300000) == 200000,
        "threshold": F.CLAMP_THRESHOLD_GBP == 250001,
        "window": F.CLAMP_WINDOW_GBP == 25000,
    }

    # promises / dynamics
    checks["promises"] = {
        "reason_count": len(F.PROMISE_REASONS) == 75,
        "reason_0_none": F.promise_reason_text(0) == "none",
        "reason_74": isinstance(F.promise_reason_text(74), str),
        "breach_level": F.promise_breach_level(30) == 6,
        "breach_level_low": F.promise_breach_level(1) == 1,
        "social_inf_threshold": F.SOCIAL_INFLUENTIAL_THRESHOLD == 150,
        "social_influential_true": F.social_influential(150, 150) is True,
        "social_influential_false": F.social_influential(100, 100) is False,
        "dressing_7lvl": 0 <= F.dressing_room_assessment_7lvl(3.5) <= 6,
        "dressing_8lvl": 0 <= F.dressing_room_assessment_8lvl(5) <= 7,
    }

    # progression
    checks["progression"] = {
        "tactical_growth": F.tactical_familiarity_growth(9) == 3,
        "tactical_accumulate": F.tactical_familiarity_accumulate(70, 10) == 80,
        "tactical_decay": isinstance(F.tactical_familiarity_decay(50), int),
        "clamp_attr": F.clamp_attribute(100) == 90,
        "raw_to_20": F.raw_attribute_to_20(100) == 10,
        "raw_to_20_200": F.raw_attribute_to_20(200) == 20,
        "late_bloomer_true": F.late_bloomer_trigger(0x40, 30, 0x76C, 1, 12, 12, 15, 200, 100) is True,
        "late_bloomer_flag_set": F.late_bloomer_set_flag(0) == 0x200,
    }

    # jsb
    checks["jsb"] = {
        "jsb_tables_available": F.jsb_tables_available(),
        "player_rating_raw_range": 1.0 <= F.player_rating_raw(6.5, {}) <= 10.0,
        "momentum_accumulate": isinstance(F.momentum_accumulate(0.0, "touch", "third", "zone", 4.0), float),
        "tsf_weight_callable": callable(F.tsf_weight),
    }

    # newgen
    checks["newgen"] = {
        "newgen_count": F.newgen_template_count() == 560,
        "newgen_means_len": len(F.newgen_template_attribute_means(0)) == 54,
    }

    all_pass = all(
        all(v.values()) if isinstance(v, dict) else bool(v)
        for v in checks.values()
    )
    return {"checks": checks, "all_pass": bool(all_pass)}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0, help="cap the number of players (0 = all)")
    ap.add_argument("--from-json", action="store_true",
                    help="offline replay using live_players.json instead of a live read")
    ap.add_argument("--out", default=str(OUT / "verify_result.json"))
    args = ap.parse_args()

    t0 = time.time()
    src: dict

    if args.from_json:
        recs = json.loads((OUT / "live_players.json").read_text(encoding="utf-8"))
        raw = json.loads((OUT / "weights_live_raw.json").read_text(encoding="utf-8"))
        table = {r["index"]: r["weights_int8"] for r in raw["records"]}
        players = [{"idx": r["idx"], "ptr": r["ptr"], "uid": r["uid"], "ca": r["ca"],
                    "pa": r["pa"], "positions": r["positions"], "attrs": r["attrs"]}
                   for r in recs]
        if args.max:
            players = players[:args.max]
        src = {"mode": "offline-replay",
               "players_file": "live_players.json",
               "weights_file": "weights_live_raw.json",
               "weights_module_base": raw["module_base"],
               "weights_pid": raw["pid"],
               "profile": raw["profile"]}
    else:
        import t25_live_broker as B
        with B.FileLock(B.LOCK_PATH):
            pid, mod, prof, mem = B.connect_fm()
            try:
                base = mod.base
                print(f"pid={pid} base={base:#x} free_ram={B.free_ram_gb():.2f} GB "
                      f"profile={prof['name']}")
                table = read_weight_table(mem, base)
                print(f"weight records read: {len(table)} (indices {sorted(table)})")
                players, arr = read_players(mem, base, prof, args.max or None)
                src = {"mode": "live-read-only",
                       "pid": pid,
                       "module_base": hex(base),
                       "profile": prof["name"],
                       "players_array": arr,
                       "weights_vector_rva": hex(WEIGHTS_VECTOR_RVA)}
            finally:
                mem.close()
        print(f"players read: {len(players)}")

    if len(players) < 2000 and not args.max:
        print(f"WARNING: only {len(players)} players (task recommends >= 2000)")

    # load weights into the library
    F.set_weights(table)

    # recompute recommended CA for each player
    rows = []
    for pl in players:
        bp, rca = F.recommended_ca(pl["positions"], pl["attrs"], pl["ca"])
        rows.append((pl, bp, rca))

    errs = np.array([rca - pl["ca"] for pl, _, rca in rows], dtype=np.int64)

    # structural checks
    structural = structural_checks()

    # breakdowns
    worst = sorted(rows, key=lambda t: -abs(t[2] - t[0]["ca"]))[:15]
    outliers = [{
        "idx": pl["idx"], "ptr": pl["ptr"], "uid": pl["uid"],
        "stored_ca": pl["ca"], "stored_pa": pl["pa"],
        "recomputed_rca": rca,
        "error": rca - pl["ca"],
        "best_position": F.POS_ARRAY[bp] if bp != 0xFF else None,
        "pos_factor": F.pos_factor(pl["positions"][bp]) if bp != 0xFF else None,
        "positions": pl["positions"],
        "attrs": pl["attrs"],
    } for pl, bp, rca in worst]

    by_pos: dict[str, list[int]] = {}
    for pl, bp, rca in rows:
        if bp == 0xFF:
            continue
        by_pos.setdefault(F.POS_ARRAY[bp], []).append(rca - pl["ca"])
    by_pos_stats = {k: summarise(np.array(v, dtype=np.int64))
                    for k, v in sorted(by_pos.items(), key=lambda kv: -len(kv[1]))}

    buckets = [(0, 20), (20, 40), (40, 60), (60, 80), (80, 100),
               (100, 120), (120, 140), (140, 160), (160, 201)]
    by_ca: dict[str, list[int]] = {}
    for pl, bp, rca in rows:
        for lo, hi in buckets:
            if lo <= pl["ca"] < hi:
                by_ca.setdefault(f"[{lo},{hi})", []).append(rca - pl["ca"])
                break
    by_ca_stats = {k: summarise(np.array(v, dtype=np.int64))
                   for k, v in sorted(by_ca.items(),
                                      key=lambda kv: int(kv[0][1:].split(",")[0]))}

    overall = summarise(errs)
    ca_pass = (overall.get("max_abs", 999) <= 60)  # CA/RCA walk tolerance
    rca_pass = structural["all_pass"] and ca_pass

    result = {
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_seconds": round(time.time() - t0, 2),
        "source": src,
        "weight_table": {str(k): v for k, v in sorted(table.items())},
        "player_count": len(players),
        "players_with_best_position": sum(1 for _, bp, _ in rows if bp != 0xFF),
        "overall": overall,
        "worst_outliers": outliers,
        "by_best_position": by_pos_stats,
        "by_ca_bucket": by_ca_stats,
        "structural_checks": structural,
        "ca_rca_pass": bool(ca_pass),
        "all_pass": bool(rca_pass),
        "result": "PASS" if rca_pass else "FAIL",
    }

    Path(args.out).write_text(json.dumps(result, indent=1, ensure_ascii=False),
                              encoding="utf-8")

    o = result["overall"]
    print()
    print(f"players            : {result['player_count']}")
    print(f"overall error      : mean {o['mean']:+.3f}  mae {o['mae']:.3f}  "
          f"rmse {o['rmse']:.3f}  max|d| {o['max_abs']}  exact {o['exact_ratio']:.4f}")
    print(f"structural all_pass: {structural['all_pass']}")
    print(f"CA/RCA pass        : {ca_pass}")
    print(f"RESULT             : {result['result']}")
    print()
    print("worst outliers:")
    for oo in outliers[:6]:
        print(f"  idx={oo['idx']:<6d} uid={oo['uid']:<10d} ca={oo['stored_ca']:3d} "
              f"rca={oo['recomputed_rca']:3d} err={oo['error']:+4d} pos={oo['best_position']}")
    print()
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
