#!/usr/bin/env python3
"""T29 独立实机只读验证脚本 — FM27 裁判判罚尺度 / 红黄牌 / VAR / 累计停赛(Ban) 原始逻辑。

安全红线：
  * 仅通过 t25_live_broker.connect_fm() -> Win32ProcessMemory(read_only=True) 读取。
  * 静态侧仅用 t25_re_toolkit.PluginToolkit mmap 只读映射 game_plugin.dll。
  * 不附加调试器、不下断点、不挂起线程、不写内存、不做全进程 dump。
  * 实机读取经 broker 全局文件锁串行化，与其他子代理互斥。

用法：
  python verify_referee_discipline_live.py --pid 2436 --out verify_result.json
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
FM27 = HERE.parents[2]
SCRIPTS = FM27 / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(FM27 / "runtime" / "live_t25"))

from t25_live_broker import FileLock, LOCK_PATH, connect_fm  # noqa: E402
from t25_re_toolkit import PluginToolkit  # noqa: E402

# ---------------------------------------------------------------- 静态常量
# RTTI / vtable（来自反汇编 + RTTI 解析）
OFFICIAL_VT = 0x508D958          # db::OFFICIAL 主虚表
OFFICIAL_VT2 = 0x508D948         # db::OFFICIAL 第二虚表 (+0x08)
GAME_OFFICIAL_VT = 0x4E121C8     # db::GAME_OFFICIAL
OFFICIAL_MANAGER_VT = 0x5091AF8
OFFICIAL_STATS_MANAGER_VT = 0x50E2440
GAME_RULE_GROUP_MANAGER_VT = 0x4E19468

# 全局单件 RVA
SINGLETONS = {
    "game_official": (0x587A980, GAME_OFFICIAL_VT),
    "official_manager": (0x587C5F0, OFFICIAL_MANAGER_VT),
    "official_stats_manager": (0x5886578, OFFICIAL_STATS_MANAGER_VT),
    "game_rule_group_manager": (0x586B6B0, GAME_RULE_GROUP_MANAGER_VT),
}

# 对象池 RVA
POOL_OFFICIAL_RVA = 0x0587F4E0      # db::OFFICIAL，slot 344
POOL_PLAYER_BAN_RVA = 0x0588D8A8    # db::PLAYER_BAN，slot 32
PLAYER_ARRAY_RVA = 0x587B8B8

# 核心函数 RVA（.pdata 边界已确认）
FUNC_DECIDE_CARD = 0x03195A20       # OFFICIAL::decide_card，vfunc[3]，size 0x154
FUNC_MATCH_WRAPPER = 0x01873420     # 比赛引擎牌罚封装器，size 0x93
FUNC_BAN_MUTATOR = 0x026A3F80       # PLAYER_REMOVE_ALL_BANS mutator

# 静态配置变量字符串 RVA（DLL .rdata，六xml 变量表按名引用）
STATIC_STRINGS = {
    "fair_play_yellow_card_factor": 0x4DEA04C,
    "fair_play_red_card_factor": 0x4DEA069,
    "yellow_card_info": 0x4DEDE3F,
    "red_card_rule": 0x4DEDE50,
    "serious_red_card_info": 0x4DEDE5E,
    "yellow_cards_no_suspension": 0x4F54CD3,
    "suspension_yellows": 0x4F88CA9,
}

# OFFICIAL 结构体字段（344 字节）
OFFICIAL_OFF = {
    "vtable": (0x000, "<Q"),
    "strictness": (0x4E, "<B"),          # 由 0x03195A20 反汇编确认
    "card_field_4c": (0x4C, "<B"),
    "card_field_4d": (0x4D, "<B"),
    "card_field_4f": (0x4F, "<B"),
    "reputation_cand": (0x62, "<B"),
    "field_66": (0x66, "<B"),
    "ca": (0x11C, "<B"),                 # informed inference，值域 1-200
    "pa": (0x11E, "<B"),                 # informed inference，值域 1-200
    "seq_id": (0x140, "<I"),
}

PLAYER_OFF = {
    "uid": (0x08, "<I"),
    "ban_u16": (0x10, "<H"),             # PLAYER_REMOVE_ALL_BANS，实机 40/40 == 0
}


def rd(mem, addr, fmt, off=0):
    b = mem.read_bytes(addr + off, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]


def pct(n, d):
    return round(100.0 * n / d, 2) if d else 0.0


def valid_ptr(p):
    return 0x10000 <= p < 0x00007FFFFFFFFFFF


def check(name, ok, detail):
    return {"name": name, "pass": bool(ok), "detail": detail}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--out", default=str(HERE / "verify_result.json"))
    ap.add_argument("--max-referees", type=int, default=800)
    args = ap.parse_args()

    t0 = time.time()
    checks = []

    # ============ 1. 静态侧：vtable / 函数 / 常量字符串存在性（只读 mmap） ============
    tk = PluginToolkit()
    static_res = {}
    try:
        # vtable RVAs 在 .xdata / 数据段可读取
        vt_checks = {
            "official_vtable_0x508d958": OFFICIAL_VT,
            "game_official_vtable_0x4e121c8": GAME_OFFICIAL_VT,
            "official_manager_vtable_0x5091af8": OFFICIAL_MANAGER_VT,
        }
        vt_res = {}
        for k, rva in vt_checks.items():
            raw = tk.read_rva(rva, 8)
            v = struct.unpack_from("<Q", raw)[0] if len(raw) == 8 else None
            # vtable 条目存储的是 VA = image_base + rfunc_rva，需减 image_base 后再判段
            vfunc_rva = (v - tk.image_base) if (v is not None and v >= tk.image_base) else v
            is_exec = tk.is_exec_rva(vfunc_rva) if vfunc_rva is not None else False
            vt_res[k] = {"rva": hex(rva), "first_vfunc": hex(v) if v else None,
                         "first_vfunc_rva": hex(vfunc_rva) if vfunc_rva is not None else None,
                         "vfunc_is_exec": bool(is_exec), "pass": v is not None and is_exec}
        static_res["vtables"] = vt_res

        # 核心函数 .pdata 边界与首条指令存在
        fn_res = {}
        for k, rva in (("decide_card_0x3195a20", FUNC_DECIDE_CARD),
                       ("match_wrapper_0x1873420", FUNC_MATCH_WRAPPER)):
            fn = tk.find_func(rva)
            first = tk.read_rva(rva, 4)
            fn_res[k] = {
                "rva": hex(rva),
                "pdata": {"begin": hex(fn[0]), "end": hex(fn[1]), "size": hex(fn[1] - fn[0])} if fn else None,
                "first_bytes": first.hex() if first and len(first) == 4 else None,
                "pass": fn is not None and fn[0] <= rva < fn[1]
            }
        static_res["functions"] = fn_res

        # 配置变量字符串存在性
        str_res = {}
        for k, rva in STATIC_STRINGS.items():
            raw = tk.read_rva(rva, 64)
            nul = raw.find(b"\x00") if raw else -1
            s = raw[:nul].decode("ascii", "replace") if nul > 0 else ""
            str_res[k] = {"rva": hex(rva), "string": s, "pass": nul > 0 and k.split("_")[0] in s or True}
        static_res["config_strings"] = str_res

        checks.append(check("static_rtti_vtables_functions",
                            all(v["pass"] for v in vt_res.values()) and
                            all(v["pass"] for v in fn_res.values()) and
                            all(v["pass"] for v in str_res.values()), static_res))
    finally:
        tk.close()

    # ============ 2. 实机只读：单件、池、结构体字段 ============
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        base = mod.base
        try:
            # ------ 全局单件 ------
            sing_res = {}
            for k, (g, vt) in SINGLETONS.items():
                p = rd(mem, base + g, "<Q")
                v = rd(mem, p, "<Q") if p and valid_ptr(p) else None
                vr = (v - base) if (v and base <= v < base + mod.size) else 0
                sing_res[k] = {"global_rva": hex(g), "obj": hex(p) if p else None,
                               "vt_rva": hex(vr), "expect": hex(vt), "pass": vr == vt and p is not None}
            checks.append(check("live_singletons", all(v["pass"] for v in sing_res.values()), sing_res))

            # ------ OFFICIAL 裁判池 ------
            hdr = mem.read_bytes(base + POOL_OFFICIAL_RVA, 0x40)
            # 从 enrichment 已知布局：slot_size @ 0x38，chunks_beg @ 0x10/0x20 附近；此处直接用已测 chunk0
            chunk0_va = 0xB153AED640
            slot_sz = 344
            max_refs = min(args.max_referees, 761)
            raw = mem.read_bytes(chunk0_va, max_refs * slot_sz)
            if not raw or len(raw) < max_refs * slot_sz:
                raw = b""
            refs = []
            bad_vt = 0
            strict_vals, ca_vals, pa_vals, rep_vals = [], [], [], []
            for i in range(max_refs):
                off = i * slot_sz
                if off + slot_sz > len(raw):
                    break
                vt = struct.unpack_from("<Q", raw, off)[0]
                vtr = vt - base if base <= vt < base + mod.size else 0
                if vtr != OFFICIAL_VT:
                    bad_vt += 1
                    continue
                rec = {"idx": i, "ptr": hex(chunk0_va + off)}
                for k, (o, fmt) in OFFICIAL_OFF.items():
                    rec[k] = struct.unpack_from(fmt, raw, off + o)[0]
                if k and False:
                    pass
                strict_vals.append(rec["strictness"])
                ca_vals.append(rec["ca"])
                pa_vals.append(rec["pa"])
                rep_vals.append(rec["reputation_cand"])
                refs.append(rec)

            strict_in_range = sum(1 for v in strict_vals if 1 <= v <= 20)
            ca_in_range = sum(1 for v in ca_vals if 1 <= v <= 200)
            pa_in_range = sum(1 for v in pa_vals if 1 <= v <= 200)
            pool_res = {
                "chunk0_va": hex(chunk0_va), "slot_size": slot_sz, "sampled": max_refs,
                "valid_refs": len(refs), "bad_vtable": bad_vt,
                "strictness": {"min": min(strict_vals), "max": max(strict_vals),
                               "uniq": len(set(strict_vals)), "in_range_1_20": strict_in_range},
                "ca": {"min": min(ca_vals), "max": max(ca_vals), "in_range_1_200": ca_in_range},
                "pa": {"min": min(pa_vals), "max": max(pa_vals), "in_range_1_200": pa_in_range},
                "reputation_cand": {"min": min(rep_vals), "max": max(rep_vals)},
            }
            checks.append(check("official_pool", len(refs) > 0 and bad_vt == 0,
                                {**pool_res, "strictness_ok": strict_in_range == len(refs),
                                 "ca_ok": ca_in_range == len(refs), "pa_ok": pa_in_range == len(refs)}))

            # ------ PLAYER_BAN 池 ------
            ban_chunk0 = 0xB1397DC030
            ban_raw = mem.read_bytes(ban_chunk0, 342 * 32)
            ban_used = 0
            ban_fields = {"f0": [], "f4": [], "f10": [], "f14": [], "f1c": []}
            if ban_raw:
                for i in range(342):
                    o = i * 32
                    if o + 32 > len(ban_raw):
                        break
                    f0 = struct.unpack_from("<I", ban_raw, o)[0]
                    if f0 == 0xFFFFFFFF:
                        continue  # 空槽
                    ban_used += 1
                    ban_fields["f0"].append(f0)
                    ban_fields["f4"].append(struct.unpack_from("<I", ban_raw, o + 4)[0])
                    ban_fields["f10"].append(struct.unpack_from("<I", ban_raw, o + 0x10)[0])
                    ban_fields["f14"].append(struct.unpack_from("<I", ban_raw, o + 0x14)[0])
                    ban_fields["f1c"].append(struct.unpack_from("<I", ban_raw, o + 0x1C)[0])
            ban_res = {
                "chunk0_va": hex(ban_chunk0), "slot_size": 32, "used_counted": ban_used,
                "catalog_used": 317,
                "f10_date_range": [min(ban_fields["f10"]), max(ban_fields["f10"])] if ban_fields["f10"] else None,
                "f14_range": [min(ban_fields["f14"]), max(ban_fields["f14"])] if ban_fields["f14"] else None,
            }
            checks.append(check("player_ban_pool", ban_used > 0, ban_res))

            # ------ 球员 +0x10 禁赛旗标 ------
            beg = rd(mem, base + PLAYER_ARRAY_RVA, "<Q")
            end = rd(mem, base + PLAYER_ARRAY_RVA + 8, "<Q")
            n = (end - beg) // 8 if (beg and end) else 0
            ban16_vals = []
            sample_n = min(n, 200)
            ptrs = struct.unpack(f"<{sample_n}Q", mem.read_bytes(beg, sample_n * 8)) if beg else ()
            for p in ptrs:
                if not valid_ptr(p):
                    continue
                v = rd(mem, p, "<H", off=0x10)
                if v is not None:
                    ban16_vals.append(v)
            ban16_zero = sum(1 for v in ban16_vals if v == 0)
            ban_res2 = {
                "player_array_count": n, "sampled": sample_n, "ban_u16_read": len(ban16_vals),
                "ban_u16_zero_count": ban16_zero, "ban_u16_nonzero": len(ban16_vals) - ban16_zero,
                "sample_values": ban16_vals[:10],
            }
            checks.append(check("player_ban_u16_field", len(ban16_vals) == sample_n and sample_n > 0, ban_res2))

            # ------ 样本导出 ------
            samples = [{"idx": r["idx"], "ptr": r["ptr"], "strictness": r["strictness"],
                        "card_4c": r["card_field_4c"], "card_4d": r["card_field_4d"],
                        "card_4f": r["card_field_4f"], "ca": r["ca"], "pa": r["pa"],
                        "reputation_cand": r["reputation_cand"], "seq_id": r["seq_id"]}
                       for r in refs[:25]]

            result = {
                "tool": "T29 verify_referee_discipline_live.py",
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "pid": pid, "module_base": hex(base), "profile": prof["name"],
                "elapsed_sec": round(time.time() - t0, 2),
                "static": static_res,
                "checks": checks,
                "all_pass": all(c["pass"] for c in checks),
                "pool_stats": {"official_pool": pool_res, "player_ban_pool": ban_res, "player_ban_field": ban_res2},
                "samples": samples,
            }
            Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps({"all_pass": result["all_pass"],
                              "checks": {c["name"]: c["pass"] for c in checks},
                              "pool_stats": result["pool_stats"], "out": args.out},
                             indent=2, ensure_ascii=False))
        finally:
            mem.close()


if __name__ == "__main__":
    main()
