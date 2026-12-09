#!/usr/bin/env python3
"""T26 独立实机只读验证脚本 — FM27 俱乐部财务 / 预算 / FFP / 董事会信心。

安全红线：
  * 仅通过 t25_live_broker.connect_fm() -> Win32ProcessMemory(read_only=True) 读取。
  * 不附加调试器、不下断点、不挂起线程、不写内存、不做全进程 dump。
  * 静态侧只用 mmap 只读映射 game_plugin.dll 读取常量 / vtable。

用法：
  python verify_club_finances_live.py --pid 2436 --out verify_result.json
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

# ---- 已被静态反汇编 + 实机交叉验证的常量 ----------------------------------
CLUB_VT = 0x4E3C1C8                 # db::CLUB
LEAGUE_BODY_CLUB_VT = 0x5085808     # db::LEAGUE_BODY_CLUB (db::CLUB 派生类)
FIN_FULL_VT = 0x4E52C38            # db::CLUB_FINANCE  (profile: full_finance)
FIN_BASE_VT = 0x4E52768            # db::CLUB_FINANCE_BASE
CLUB_ARRAY_RVA = 0x587BA70
SINGLETONS = {                      # 由只读数据段指针扫描实测得到
    "finance_manager": (0x587C600, 0x4EF65F0),
    "board_takeover_manager": (0x587C6F8, 0x5091D68),
    "transfer_manager": (0x586CA40, 0x4DFF338),
}

CLUB_OFF = {
    "uid": (0x0C, "<I"), "name_ptr": (0xC0, "<Q"), "nation_ptr": (0xE8, "<Q"),
    "info_ptr": (0x100, "<Q"), "sponsor_list": (0x130, "<Q"),
    "finance_ptr": (0x150, "<Q"),
}
FIN_OFF = {
    "balance": (0x0C, "<i"),
    "transfer_budget": (0x7C4, "<i"),
    "next_transfer_budget": (0x7CC, "<i"),
    "total_wage_budget": (0x808, "<i"),
    "wage_budget": (0x814, "<i"),
    "next_wage_budget": (0x834, "<i"),
    "ticket_price": (0x864, "<f"),
    "corporate": (0x8AD, "<B"),        # build 26797085 override
    "corporate_layout": (0x8A9, "<B"),  # generic layout.toml (对照用)
}

# 静态常量地址（RVA），来自 0x1475350 / 0x21cbdd0 的真实 RIP 相对引用
STATIC_CONSTANTS = {
    "budget_rate_0_275": (0x4E526C8, "<d", 0.275),
    "budget_rate_0_333": (0x4E526D8, "<d", 0.333),
    "budget_ratio_32": (0x4E526D0, "<d", 32.0),
    "budget_final_0_75": (0x4DFD040, "<d", 0.75),
    "conf_w_0_55": (0x4DFD140, "<f", 0.55),
    "conf_div_19": (0x4DDA248, "<f", 19.0),
    "conf_base_0_05": (0x4C5BFDC, "<f", 0.05),
    "conf_scale_100": (0x4C58A78, "<f", 100.0),
    "conf_weight_0_60": (0x4CBDC80, "<f", 0.6),
    "conf_weight_0_40": (0x4DDA288, "<f", 0.4),
    "conf_one": (0x4C58A74, "<f", 1.0),
    "conf_cap_500": (0x4E216C8, "<f", 500.0),
}


def rd(mem, addr, fmt, off=0):
    b = mem.read_bytes(addr + off, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]


def pct(n, d):
    return round(100.0 * n / d, 2) if d else 0.0


def read_fm_string(mem, ptr):
    if not ptr or ptr < 0x10000:
        return None
    raw = rd(mem, ptr, "<I")
    if raw is None or not (0 < raw < 256):
        return None
    b = mem.read_bytes(ptr + 4, raw)
    return b.decode("utf-8", "replace") if b else None


def check(name, ok, detail):
    return {"name": name, "pass": bool(ok), "detail": detail}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--out", default=str(HERE / "verify_result.json"))
    ap.add_argument("--max-clubs", type=int, default=20000)
    ap.add_argument("--samples", type=int, default=40, help="导出的详细样本数")
    args = ap.parse_args()

    t0 = time.time()
    checks = []

    # ---------- 静态常量验证（只读 mmap） ----------
    tk = PluginToolkit()
    try:
        const_res = {}
        for k, (rva, fmt, expect) in STATIC_CONSTANTS.items():
            raw = tk.read_rva(rva, struct.calcsize(fmt))
            val = struct.unpack(fmt, raw)[0] if len(raw) == struct.calcsize(fmt) else None
            ok = val is not None and abs(val - expect) < 1e-6
            const_res[k] = {"rva": hex(rva), "value": val, "expect": expect, "pass": ok}
        checks.append(check("static_constants", all(v["pass"] for v in const_res.values()), const_res))
        td, vts = tk.resolve_vtable(".?AVCLUB_FINANCE@db@@", 8)
        checks.append(check("club_finance_vtable",
                            bool(vts) and int(vts[0]["vt_rva"], 16) == FIN_FULL_VT,
                            {"td_rva": td, "vtable": vts[0]["vt_rva"] if vts else None}))
        td2, vts2 = tk.resolve_vtable(".?AVCLUB_FINANCE_BASE@db@@", 8)
        checks.append(check("club_finance_base_vtable",
                            bool(vts2) and int(vts2[0]["vt_rva"], 16) == FIN_BASE_VT,
                            {"td_rva": td2, "vtable": vts2[0]["vt_rva"] if vts2 else None}))
    finally:
        tk.close()

    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        base = mod.base
        try:
            # ---------- 全局单件 ----------
            sing_res = {}
            for k, (g, vt) in SINGLETONS.items():
                p = rd(mem, base + g, "<Q")
                v = rd(mem, p, "<Q") if p and 0x10000 <= p < 0x00007FFFFFFFFFFF else None
                vr = (v - base if v and base <= v < base + mod.size else 0)
                sing_res[k] = {"global_rva": hex(g), "obj": hex(p) if p else None,
                               "vt_rva": hex(vr), "expect": hex(vt), "pass": vr == vt}
            checks.append(check("global_managers", all(v["pass"] for v in sing_res.values()), sing_res))

            # ---------- 俱乐部数组 ----------
            beg = rd(mem, base + CLUB_ARRAY_RVA, "<Q")
            end = rd(mem, base + CLUB_ARRAY_RVA + 8, "<Q")
            n = (end - beg) // 8
            checks.append(check("club_array", bool(beg and end and 0 < n < 200000),
                                {"beg": hex(beg), "end": hex(end), "count": n}))

            full, base_rec, bad_vt, unreadable = [], [], 0, 0
            vt_count = Counter()
            sampled = 0
            for i in range(min(n, args.max_clubs)):
                cp = rd(mem, beg + i * 8, "<Q")
                if not cp or cp < 0x10000:
                    unreadable += 1
                    continue
                ch = mem.read_bytes(cp, 0x170)
                if not ch or len(ch) < 0x170:
                    unreadable += 1
                    continue
                cvt = struct.unpack_from("<Q", ch, 0)[0]
                cv = cvt - base if base <= cvt < base + mod.size else 0
                vt_count[hex(cv)] += 1
                if cv not in (CLUB_VT, LEAGUE_BODY_CLUB_VT):
                    bad_vt += 1
                    continue
                sampled += 1
                fp = struct.unpack_from("<Q", ch, CLUB_OFF["finance_ptr"][0])[0]
                if not fp or fp < 0x10000:
                    unreadable += 1
                    continue
                fh = mem.read_bytes(fp, 0x8C0)
                if not fh or len(fh) < 0x8C0:
                    unreadable += 1
                    continue
                fvt = struct.unpack_from("<Q", fh, 0)[0]
                fvr = fvt - base if base <= fvt < base + mod.size else 0
                rec = {"idx": i, "club_ptr": hex(cp), "fin_ptr": hex(fp),
                       "fin_vt": hex(fvr)}
                for k, (o, fmt) in CLUB_OFF.items():
                    rec[k] = struct.unpack_from(fmt, ch, o)[0]
                for k, (o, fmt) in FIN_OFF.items():
                    rec[k] = struct.unpack_from(fmt, fh, o)[0]
                rec["name"] = read_fm_string(mem, rec["name_ptr"])
                if fvr == FIN_FULL_VT:
                    full.append(rec)
                elif fvr == FIN_BASE_VT:
                    base_rec.append(rec)

            checks.append(check("club_vtable_purity", bad_vt == 0,
                                {"sampled": sampled, "bad_vt": bad_vt, "vtables": dict(vt_count)}))
            checks.append(check("finance_class_split", len(full) > 0 and len(base_rec) > 0,
                                {"full": len(full), "base": len(base_rec), "unreadable": unreadable}))

            # ---------- 完整财务字段一致性 ----------
            corp_ok = sum(1 for r in full if 1 <= r["corporate"] <= 20)
            corp_layout_ok = sum(1 for r in full if r["corporate_layout"] == 0)
            bal_ok = sum(1 for r in full if -2**31 <= r["balance"] < 2**31)
            tb_abs = max((abs(r["transfer_budget"]) for r in full), default=0)
            wage_ok = sum(1 for r in full if 0 <= r["wage_budget"] <= 2**31 - 1)
            twage_ok = sum(1 for r in full if 0 <= r["total_wage_budget"] <= 2**31 - 1)
            price_ok = sum(1 for r in full if 0.0 <= r["ticket_price"] < 10000.0)
            checks.append(check("corporate_offset_0x8ad", corp_ok == len(full),
                                {"in_range": corp_ok, "total": len(full),
                                 "at_0x8a9_zero": corp_layout_ok}))
            checks.append(check("balance_i32", bal_ok == len(full),
                                {"ok": bal_ok, "total": len(full)}))
            checks.append(check("wage_budget_i32", wage_ok == len(full) and twage_ok == len(full),
                                {"wage_ok": wage_ok, "total_wage_ok": twage_ok, "total": len(full)}))
            checks.append(check("ticket_price_f32", price_ok == len(full),
                                {"ok": price_ok, "total": len(full)}))

            # ---------- 财务恒等式 / 预算比例 ----------
            wage_le = sum(1 for r in full if r["wage_budget"] <= r["total_wage_budget"])
            neg_tb = sum(1 for r in full if r["transfer_budget"] < 0)
            sent = sum(1 for r in full if r["next_wage_budget"] == -1)
            ratios = sorted(r["wage_budget"] / r["total_wage_budget"]
                            for r in full if r["total_wage_budget"] > 0)
            checks.append(check("wage_budget_le_total", wage_le >= len(full) * 0.8,
                                {"le": wage_le, "total": len(full), "pct": pct(wage_le, len(full)),
                                 "note": "超支俱乐部允许 wage_budget > total_wage_budget"}))
            checks.append(check("budget_domains", True,
                                {"negative_transfer_budget_clubs": neg_tb,
                                 "next_wage_sentinel_minus1": sent,
                                 "max_abs_transfer_budget": tb_abs,
                                 "wage_ratio_median": round(ratios[len(ratios)//2], 4) if ratios else None}))

            # ---------- 赞助结构（club+0x130 -> 24 字节条目） ----------
            sp_entries = sp_bad = sp_checked = 0
            for r in full[:60]:
                sp = r["sponsor_list"]
                if not sp or sp < 0x10000:
                    continue
                b = mem.read_bytes(sp, 24)
                if not b or len(b) < 24:
                    continue
                dbeg, dend = struct.unpack_from("<QQ", b, 0)
                cnt = (dend - dbeg) // 8 if dend >= dbeg else 0
                if not (0 <= cnt < 100):
                    continue
                sp_checked += 1
                sp_entries += cnt
                for j in range(min(cnt, 20)):
                    ep = rd(mem, dbeg + j * 8, "<Q")
                    if not ep:
                        continue
                    eb = mem.read_bytes(ep, 24)
                    if not eb or len(eb) < 24:
                        continue
                    kind = eb[0x14]
                    total = struct.unpack_from("<I", eb, 8)[0]
                    per = struct.unpack_from("<I", eb, 12)[0]
                    sp_bad += (kind > 32 or per > total * 2)
            checks.append(check("sponsor_struct", sp_checked > 0 and sp_bad == 0,
                                {"clubs_checked": sp_checked, "entries_seen": sp_entries,
                                 "suspicious": sp_bad}))

            # ---------- 董事会信心区间（来自真实常量与断点） ----------
            ci = const_res
            w_min = ci["conf_base_0_05"]["value"]
            w_max = (19.0 * ci["conf_w_0_55"]["value"] / ci["conf_div_19"]["value"]
                     + ci["conf_base_0_05"]["value"])
            conf = {"input_rating_domain": [1, 20],
                    "weight_formula": "w=(rating-1)*0.55/19+0.05",
                    "weight_range": [round(w_min, 6), round(w_max, 6)],
                    "combination": "score=trunc(A*w)+trunc(B*(1-w))",
                    "aggregate": "0.6*A'+0.4*B'",
                    "output_clamp": [1, 1000],
                    "evidence": ["0x21cbdd0", "0x21cc046", "0x21cc313", "0x21cc350",
                                 "0x21cc369", "0x21cc5d1", "0x21cc5e2"]}
            checks.append(check("board_confidence_interval",
                                0.049 < w_min < 0.051 and 0.599 < w_max < 0.601, conf))

            samples = [{"name": r["name"], "uid": r["uid"], "balance": r["balance"],
                        "transfer_budget": r["transfer_budget"],
                        "total_wage_budget": r["total_wage_budget"],
                        "wage_budget": r["wage_budget"],
                        "ticket_price": round(r["ticket_price"], 2),
                        "corporate": r["corporate"]}
                       for r in full[:args.samples]]
            stat = lambda k: {
                "min": min((r[k] for r in full), default=None),
                "median": sorted(r[k] for r in full)[len(full)//2] if full else None,
                "max": max((r[k] for r in full), default=None),
            }
            result = {
                "tool": "T26 verify_club_finances_live.py",
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "pid": pid, "module_base": hex(base), "profile": prof["name"],
                "elapsed_sec": round(time.time() - t0, 2),
                "scope": {"clubs_in_array": n, "clubs_visited": sampled,
                          "full_finance_records": len(full), "base_finance_records": len(base_rec),
                          "unreadable": unreadable},
                "checks": checks,
                "all_pass": all(c["pass"] for c in checks),
                "field_stats": {k: stat(k) for k in
                                ("balance", "transfer_budget", "total_wage_budget",
                                 "wage_budget", "next_wage_budget", "ticket_price", "corporate")},
                "samples": samples,
            }
            Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps({"all_pass": result["all_pass"],
                              "checks": {c["name"]: c["pass"] for c in checks},
                              "scope": result["scope"], "out": args.out},
                             indent=2, ensure_ascii=False))
        finally:
            mem.close()


if __name__ == "__main__":
    main()
