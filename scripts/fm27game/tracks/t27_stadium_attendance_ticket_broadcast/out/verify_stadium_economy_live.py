#!/usr/bin/env python3
"""T27 实机只读验证脚本 — FM27 球场上座率 / 球票 / 周边收入 / 扩建逻辑。

安全红线：
  * 仅通过 t25_live_broker.connect_fm() -> Win32ProcessMemory(read_only=True) 读取。
  * 不附加调试器、不下断点、不挂起线程、不写内存、不做全进程 dump。
  * 静态侧只用 mmap 只读映射 game_plugin.dll 读取常量 / vtable。

用法：
  python verify_stadium_economy_live.py --pid 2436 --out verify_result.json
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

from t25_live_broker import FileLock, LOCK_PATH, connect_fm, valid_ptr  # noqa: E402
from t25_re_toolkit import PluginToolkit  # noqa: E402

# ---- 已被静态反汇编确认的类 / vtable / 池 ---------------------------------------
STADIUM_VT = 0x4F52B58              # db::STADIUM
CLUB_VT = 0x4E3C1C8                 # db::CLUB
FIN_FULL_VT = 0x4E52C38            # db::CLUB_FINANCE
FIN_BASE_VT = 0x4E52768            # db::CLUB_FINANCE_BASE

CLUB_ARRAY_RVA = 0x587BA70
STADIUM_POOL_RVA = 0x587B760

# 结构体字段偏移（来自 layout.toml + 静态反汇编 + 实机核验）
CLUB_OFF = {
    "uid": (0x0C, "<I"),
    "name_ptr": (0xC0, "<Q"),
    "teams_ptr": (0x18, "<Q"),
    "info_ptr": (0x100, "<Q"),
    "finance_ptr": (0x150, "<Q"),
}

FIN_OFF = {
    "balance": (0x0C, "<i"),
    "ticket_price": (0x864, "<f"),
    "corporate": (0x8AD, "<B"),
}

STADIUM_OFF = {
    "capacity": (0x7C, "<I"),
    "seating": (0x80, "<I"),
    "used": (0x84, "<I"),
    "expansion": (0x8C, "<I"),
    "owner": (0x90, "<Q"),
}

TEAM_OFF = {
    "stadium_ptr": (0x78, "<Q"),
}

# 静态常量（来自反汇编的 RIP 相对引用）
STATIC_CONSTANTS = {
    # GAME_STADIUM_MANAGER::calculation (0x3808230)
    "stadium_calc_1_25":  (0x4DE7E80, "<f", 1.25),
    "stadium_calc_1_05":  (0x4DE7E88, "<f", 1.05),
    "stadium_calc_20_0":  (0x4C8E4E0, "<d", 20.0),
    "stadium_calc_0_25":  (0x4CA58E0, "<f", 0.25),
    "stadium_calc_0_5":   (0x4C58C00, "<d", 0.5),
    # FINANCE_MANAGER::budget_allocation (0x1475350)
    "budget_ratio_32":    (0x4E526D0, "<d", 32.0),
    "budget_rate_0_275":  (0x4E526C8, "<d", 0.275),
    "budget_rate_0_333":  (0x4E526D8, "<d", 0.333),
    "budget_final_0_75":  (0x4DFD040, "<d", 0.75),
    # FFP revenue categories string table (RVA from .text scan)
    "ffp_season_tickets": (0x4EF5C9A, None, "season_tickets"),
    "ffp_tv_revenue":     (0x4EF5CA9, None, "tv_revenue"),
    "ffp_merchandising":  (0x4EF5CB4, None, "merchandising"),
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
    ap.add_argument("--samples", type=int, default=40)
    args = ap.parse_args()

    t0 = time.time()
    checks = []

    # ============ 静态常量验证（只读 mmap） ============
    tk = PluginToolkit()
    try:
        const_res = {}
        for k, (rva, fmt, expect) in STATIC_CONSTANTS.items():
            if fmt is None:
                raw = tk.read_rva(rva, 64)
                nul = raw.find(b"\x00")
                val = raw[:nul].decode("latin1", errors="replace") if nul >= 0 else raw.decode("latin1", errors="replace")
                ok = val == expect
                const_res[k] = {"rva": hex(rva), "value": val, "expect": expect, "pass": ok}
            else:
                raw = tk.read_rva(rva, struct.calcsize(fmt))
                val = struct.unpack(fmt, raw)[0] if len(raw) == struct.calcsize(fmt) else None
                if fmt == "<d":
                    ok = val is not None and abs(val - expect) < 1e-9
                else:
                    ok = val is not None and abs(val - expect) < 1e-6
                const_res[k] = {"rva": hex(rva), "value": val, "expect": expect, "pass": ok}
        checks.append(check("static_constants", all(v["pass"] for v in const_res.values()), const_res))

        # STADIUM vtable 解析
        td, vts = tk.resolve_vtable(".?AVSTADIUM@db@@", 8)
        checks.append(check("stadium_vtable",
                            bool(vts) and int(vts[0]["vt_rva"], 16) == STADIUM_VT,
                            {"td_rva": td, "vtable": vts[0]["vt_rva"] if vts else None, "expect": hex(STADIUM_VT)}))

        # CLUB_FINANCE vtable 解析
        td2, vts2 = tk.resolve_vtable(".?AVCLUB_FINANCE@db@@", 8)
        checks.append(check("club_finance_vtable",
                            bool(vts2) and int(vts2[0]["vt_rva"], 16) == FIN_FULL_VT,
                            {"td_rva": td2, "vtable": vts2[0]["vt_rva"] if vts2 else None, "expect": hex(FIN_FULL_VT)}))
    finally:
        tk.close()

    # ============ 实机只读验证 ============
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        base = mod.base
        try:
            # ---------- STADIUM 池 ----------
            pool_raw = mem.read_bytes(base + STADIUM_POOL_RVA, 0x40)
            pool_ok = pool_raw and len(pool_raw) >= 0x3C
            if pool_ok:
                chunks_beg = struct.unpack_from("<Q", pool_raw, 0x10)[0]
                free_cnt, used_cnt = struct.unpack_from("<II", pool_raw, 0x30)
                slot_sz, total_slots = struct.unpack_from("<II", pool_raw, 0x38)
                pool_detail = {
                    "pool_rva": hex(STADIUM_POOL_RVA),
                    "chunks_beg": hex(chunks_beg),
                    "used": used_cnt,
                    "free": free_cnt,
                    "slot_size": slot_sz,
                    "total_slots": total_slots,
                }
            else:
                chunks_beg = 0
                used_cnt = free_cnt = slot_sz = total_slots = 0
                pool_detail = {"error": "pool unreadable"}
            checks.append(check("stadium_pool",
                                pool_ok and slot_sz == 192 and used_cnt > 0,
                                pool_detail))

            # ---------- CLUB 数组 ----------
            beg = rd(mem, base + CLUB_ARRAY_RVA, "<Q")
            end = rd(mem, base + CLUB_ARRAY_RVA + 8, "<Q")
            n = (end - beg) // 8 if beg and end else 0
            checks.append(check("club_array",
                                bool(beg and end and 0 < n < 200000),
                                {"beg": hex(beg), "end": hex(end), "count": n}))

            if not beg or n == 0:
                mem.close()
                return

            limit = min(n, args.max_clubs)
            all_ptrs = struct.unpack(f"<{limit}Q", mem.read_bytes(beg, limit * 8))

            # ---------- 主遍历：俱乐部 / 财务 / 球场 / 关联 ----------
            full_fin = 0
            base_fin = 0
            bad_vt = 0
            unreadable = 0
            club_stadium_matches = 0
            ticket_price_stats = []
            price_capacity_pairs = []
            sampled = 0
            vt_count = Counter()
            stadium_samples = []
            stadium_field_sane_count = 0

            for i in range(limit):
                cptr = all_ptrs[i]
                if not cptr or cptr < 0x10000:
                    unreadable += 1
                    continue
                ch = mem.read_bytes(cptr, 0x170)
                if not ch or len(ch) < 0x170:
                    unreadable += 1
                    continue
                cvt = struct.unpack_from("<Q", ch, 0)[0]
                cv = cvt - base if base <= cvt < base + mod.size else 0
                vt_count[hex(cv)] += 1
                if cv not in (CLUB_VT, 0x5085808):
                    bad_vt += 1
                    continue
                sampled += 1

                fin_ptr = struct.unpack_from("<Q", ch, CLUB_OFF["finance_ptr"][0])[0]
                if not fin_ptr or fin_ptr < 0x10000:
                    unreadable += 1
                    continue
                fh = mem.read_bytes(fin_ptr, 0x8C0)
                if not fh or len(fh) < 0x8C0:
                    unreadable += 1
                    continue
                fvt = struct.unpack_from("<Q", fh, 0)[0]
                fvr = fvt - base if base <= fvt < base + mod.size else 0

                uid = struct.unpack_from("<I", ch, CLUB_OFF["uid"][0])[0]
                name = read_fm_string(mem, struct.unpack_from("<Q", ch, CLUB_OFF["name_ptr"][0])[0])
                tp = struct.unpack_from("<f", fh, FIN_OFF["ticket_price"][0])[0]
                corp = struct.unpack_from("<B", fh, FIN_OFF["corporate"][0])[0]
                bal = struct.unpack_from("<i", fh, FIN_OFF["balance"][0])[0]

                if fvr == FIN_FULL_VT:
                    full_fin += 1
                    if 0.0 < tp < 10000.0:
                        ticket_price_stats.append(tp)
                        # 通过 club→team→stadium 读取 capacity
                        teams_ptr = struct.unpack_from("<Q", ch, CLUB_OFF["teams_ptr"][0])[0]
                        if valid_ptr(teams_ptr):
                            t_raw = mem.read_bytes(teams_ptr, 0xA0)
                            if t_raw:
                                first_team = struct.unpack_from("<Q", t_raw, 0)[0]
                                if valid_ptr(first_team):
                                    team_raw = mem.read_bytes(first_team, 0xA0)
                                    if team_raw:
                                        st_ptr = struct.unpack_from("<Q", team_raw, TEAM_OFF["stadium_ptr"][0])[0]
                                        if valid_ptr(st_ptr):
                                            st_raw = mem.read_bytes(st_ptr, 0xC0)
                                            if st_raw and len(st_raw) >= 0x98:
                                                st_vt = struct.unpack_from("<Q", st_raw, 0)[0]
                                                st_vr = st_vt - base if base <= st_vt < base + mod.size else 0
                                                cap = struct.unpack_from("<I", st_raw, STADIUM_OFF["capacity"][0])[0]
                                                seat = struct.unpack_from("<I", st_raw, STADIUM_OFF["seating"][0])[0]
                                                used_f = struct.unpack_from("<I", st_raw, STADIUM_OFF["used"][0])[0]
                                                exp = struct.unpack_from("<I", st_raw, STADIUM_OFF["expansion"][0])[0]
                                                if st_vr == STADIUM_VT and 0 < cap < 200000:
                                                    club_stadium_matches += 1
                                                    price_capacity_pairs.append({
                                                        "ticket_price": round(tp, 2),
                                                        "capacity": cap,
                                                        "club_uid": uid,
                                                    })
                                                # 收集 stadium 字段样本（前 10 个有效的）
                                                if st_vr == STADIUM_VT and len(stadium_samples) < 10:
                                                    field_sane = (
                                                        0 < cap < 200000 and
                                                        0 <= seat <= cap + 1000 and
                                                        0 <= used_f < 200000 and
                                                        0 <= exp < 200000
                                                    )
                                                    stadium_samples.append({
                                                        "club_idx": i,
                                                        "club_uid": uid,
                                                        "stadium_ptr": hex(st_ptr),
                                                        "vt_rva": hex(st_vr),
                                                        "capacity": cap,
                                                        "seating": seat,
                                                        "used": used_f,
                                                        "expansion": exp,
                                                        "field_sane": field_sane,
                                                    })
                                                    if field_sane:
                                                        stadium_field_sane_count += 1
                elif fvr == FIN_BASE_VT:
                    base_fin += 1

            checks.append(check("club_vtable_purity",
                                bad_vt == 0,
                                {"sampled": sampled, "bad_vt": bad_vt, "vtables": dict(vt_count)}))
            checks.append(check("finance_class_split",
                                full_fin > 0 and base_fin > 0,
                                {"full": full_fin, "base": base_fin, "unreadable": unreadable}))

            # ---------- ticket_price 字段一致性 ----------
            tp_valid = 0
            tp_total = 0
            corp_in_range = 0
            corp_total = 0
            for i in range(limit):
                cptr = all_ptrs[i]
                if not cptr or cptr < 0x10000:
                    continue
                ch = mem.read_bytes(cptr, 0x170)
                if not ch or len(ch) < 0x170:
                    continue
                cvt = struct.unpack_from("<Q", ch, 0)[0]
                cv = cvt - base if base <= cvt < base + mod.size else 0
                if cv != CLUB_VT:
                    continue
                fin_ptr = struct.unpack_from("<Q", ch, CLUB_OFF["finance_ptr"][0])[0]
                if not fin_ptr or fin_ptr < 0x10000:
                    continue
                fh = mem.read_bytes(fin_ptr, 0x8C0)
                if not fh or len(fh) < 0x8C0:
                    continue
                fvt = struct.unpack_from("<Q", fh, 0)[0]
                fvr = fvt - base if base <= fvt < base + mod.size else 0
                if fvr != FIN_FULL_VT:
                    continue
                tp = struct.unpack_from("<f", fh, FIN_OFF["ticket_price"][0])[0]
                corp = struct.unpack_from("<B", fh, FIN_OFF["corporate"][0])[0]
                tp_total += 1
                if 0.0 < tp < 10000.0:
                    tp_valid += 1
                if 1 <= corp <= 20:
                    corp_in_range += 1
                corp_total += 1

            checks.append(check("ticket_price_f32",
                                tp_valid == tp_total and tp_total > 0,
                                {"valid": tp_valid, "total": tp_total}))
            checks.append(check("corporate_offset_0x8ad",
                                corp_in_range == corp_total and corp_total > 0,
                                {"in_range": corp_in_range, "total": corp_total}))

            # ---------- CLUB-Stadium-TicketPrice 关联 ----------
            checks.append(check("club_stadium_link",
                                club_stadium_matches > 0,
                                {"matches": club_stadium_matches,
                                 "pairs_sample": price_capacity_pairs[:10]}))

            # ---------- ticket_price vs capacity 相关性 ----------
            if len(price_capacity_pairs) >= 3:
                prices = [p["ticket_price"] for p in price_capacity_pairs]
                caps = [p["capacity"] for p in price_capacity_pairs]
                n_pairs = len(prices)
                mean_p = sum(prices) / n_pairs
                mean_c = sum(caps) / n_pairs
                cov = sum((p - mean_p) * (c - mean_c) for p, c in zip(prices, caps))
                var_p = sum((p - mean_p) ** 2 for p in prices)
                var_c = sum((c - mean_c) ** 2 for c in caps)
                pearson = cov / ((var_p * var_c) ** 0.5) if var_p > 0 and var_c > 0 else 0.0
                corr_detail = {
                    "pair_count": n_pairs,
                    "ticket_price_mean": round(mean_p, 2),
                    "capacity_mean": round(mean_c, 1),
                    "pearson_r": round(pearson, 4),
                }
            else:
                pearson = 0.0
                corr_detail = {"pair_count": len(price_capacity_pairs), "note": "insufficient pairs"}

            checks.append(check("ticket_price_capacity_correlation",
                                len(price_capacity_pairs) >= 1,
                                corr_detail))

            # ---------- STADIUM 字段验证 ----------
            checks.append(check("stadium_fields",
                                len(stadium_samples) > 0,
                                {"samples": stadium_samples, "sample_count": len(stadium_samples)}))
            checks.append(check("stadium_field_sanity",
                                stadium_field_sane_count > 0,
                                {"sane": stadium_field_sane_count, "total_samples": len(stadium_samples)}))

            # 统计摘要
            tp_stat = {
                "min": min(ticket_price_stats) if ticket_price_stats else None,
                "median": sorted(ticket_price_stats)[len(ticket_price_stats) // 2] if ticket_price_stats else None,
                "max": max(ticket_price_stats) if ticket_price_stats else None,
                "count": len(ticket_price_stats),
            }

            samples_out = []
            for i in range(limit):
                if len(samples_out) >= args.samples:
                    break
                cptr = all_ptrs[i]
                if not cptr or cptr < 0x10000:
                    continue
                ch = mem.read_bytes(cptr, 0x170)
                if not ch or len(ch) < 0x170:
                    continue
                cvt = struct.unpack_from("<Q", ch, 0)[0]
                cv = cvt - base if base <= cvt < base + mod.size else 0
                if cv != CLUB_VT:
                    continue
                fin_ptr = struct.unpack_from("<Q", ch, CLUB_OFF["finance_ptr"][0])[0]
                if not fin_ptr or fin_ptr < 0x10000:
                    continue
                fh = mem.read_bytes(fin_ptr, 0x8C0)
                if not fh or len(fh) < 0x8C0:
                    continue
                fvt = struct.unpack_from("<Q", fh, 0)[0]
                fvr = fvt - base if base <= fvt < base + mod.size else 0
                if fvr != FIN_FULL_VT:
                    continue
                tp = struct.unpack_from("<f", fh, FIN_OFF["ticket_price"][0])[0]
                uid = struct.unpack_from("<I", ch, CLUB_OFF["uid"][0])[0]
                name = read_fm_string(mem, struct.unpack_from("<Q", ch, CLUB_OFF["name_ptr"][0])[0])
                samples_out.append({
                    "name": name,
                    "uid": uid,
                    "ticket_price": round(tp, 2),
                    "corporate": corp,
                })

            result = {
                "tool": "T27 verify_stadium_economy_live.py",
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "pid": pid,
                "module_base": hex(base),
                "profile": prof["name"],
                "elapsed_sec": round(time.time() - t0, 2),
                "scope": {
                    "clubs_in_array": n,
                    "clubs_visited": sampled,
                    "full_finance_records": full_fin,
                    "base_finance_records": base_fin,
                    "unreadable": unreadable,
                    "stadium_pool_used": used_cnt,
                    "stadium_pool_free": free_cnt,
                    "stadium_pool_slot_size": slot_sz,
                },
                "checks": checks,
                "all_pass": all(c["pass"] for c in checks),
                "ticket_price_stats": tp_stat,
                "stadium_samples": stadium_samples,
                "price_capacity_pairs": price_capacity_pairs[:20],
                "correlation": corr_detail,
                "samples": samples_out,
            }
            Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps({"all_pass": result["all_pass"],
                              "checks": {c["name"]: c["pass"] for c in checks},
                              "scope": result["scope"],
                              "correlation": corr_detail,
                              "out": args.out},
                             indent=2, ensure_ascii=False))
        finally:
            mem.close()


if __name__ == "__main__":
    main()