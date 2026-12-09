#!/usr/bin/env python3
"""T28 独立实机只读验证脚本 — FM27 卫星俱乐部 / 梯队青训 / 转会窗截止日。

安全红线：
  * 仅通过 t25_live_broker.connect_fm() -> Win32ProcessMemory(read_only=True) 读取。
  * 不附加调试器、不下断点、不挂起线程、不写内存、不做全进程 dump。
  * 静态侧只用 mmap 只读映射 game_plugin.dll 读取常量 / vtable。

用法：
  python verify_affiliate_squads_live.py --pid 2436 --out verify_result.json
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

# ---- 已被静态反汇编 + 实机交叉验证的常量（RVA） -----------------------------
# db::CLUB / db::TEAM vtable（来自 RTTI + active_pools_enriched.json 对齐）
CLUB_VT = 0x4E3C1C8
TEAM_VT = 0x4E42F38

# 对象池全局 RVA（来自 active_pools_enriched.json 实机扫描）
POOL_CLUB_LINK = 0x587A4A0        # used=8891, slot_size=56, 无虚表（POD）
POOL_TEAM = 0x587B5E8             # used=44897, slot_size=184, vt=0x4E42F38
POOL_CLUB = 0x587A448             # used=23042, slot_size=368, vt=0x4E3C1C8
POOL_TRANSFER_WINDOW = 0x5882C38  # used=465, slot_size=120
POOL_TRANSFER_DEADLINE_DAY = 0x587C960  # used=644, slot_size=16

# CLUB 字段偏移（T26 report + layout.toml 交叉验证）
CLUB_OFF = {
    "uid": (0x0C, "<I"),
    "name_ptr": (0xC0, "<Q"),
    "finance_ptr": (0x150, "<Q"),
}

# TEAM 字段偏移（db::TEAM）
TEAM_OFF = {
    "uid": (0x0C, "<I"),
    "name_ptr": (0xC0, "<Q"),
}

# 全局单例（只读数据段指针扫描实测；来自 track25 单例地图）
SINGLETONS = {
    "feeder_club_manager": (0x587C700, 0x4F1B170),
    "game_ui": (0x587C470, 0x4C3ED08),
    "transfer_manager": (0x586CA40, 0x4DFF338),
}

# 静态 RTTI 类名（vtable 解析目标）
RTTI_TARGETS = [
    ".?AVCLUB_LINK_TYPE_TRANSLATABLE@db@@",
    ".?AVCLUB_LINK_TYPE_DEFAULT_FORMATTER@?A0xE5316689@db@@",
    ".?AVAFFILIATE_HAS_HIGHER_REP_THAN_SENIOR_AFFILIATE@@",
    ".?AVTRANSFER_WINDOW_UI_HANDLER@game_plugin@@",
    ".?AVTRANSFER_WINDOW_UI_HANDLER_SERVER@game_plugin@@",
    ".?AVCLUB_IS_IN_TRANSFER_WINDOW@@",
    ".?AVCLUB_HAS_YOUTH_TEAM_PLAYERS@@",
    ".?AVTEAM_IS_YOUTH_TEAM@@",
    ".?AVPLAYER_IS_IN_CLUB_YOUTH_TEAM@@",
    ".?AVSTARTING_RESERVE_TEAM@db@@",
    ".?AVMOVE_PLAYER_TO_AFFILIATE_RESPONSE@@",
    ".?AVMOVE_PLAYERS_TO_AFFILIATES_ACTION@@",
]

# pre-validated vtable RVAs (from static resolve, see REPORT.md)
EXPECTED_VTABLE = {
    "CLUB_LINK_TYPE_TRANSLATABLE": 0x4C5E7A8,
    "CLUB_LINK_TYPE_DEFAULT_FORMATTER": 0x4E3D5B8,
    "AFFILIATE_HAS_HIGHER_REP_THAN_SENIOR_AFFILIATE": 0x4E6FC48,
    "TRANSFER_WINDOW_UI_HANDLER": 0x4C67598,
    "TRANSFER_WINDOW_UI_HANDLER_SERVER": 0x4C6EDD8,
    "CLUB_IS_IN_TRANSFER_WINDOW": 0x4E6F6C8,
    "CLUB_HAS_YOUTH_TEAM_PLAYERS": 0x4E6FDC8,
    "TEAM_IS_YOUTH_TEAM": 0x4E6FD48,
    "PLAYER_IS_IN_CLUB_YOUTH_TEAM": 0x4E75EE8,
    "MOVE_PLAYER_TO_AFFILIATE_RESPONSE": 0x515A0C8,
    "MOVE_PLAYERS_TO_AFFILIATES_ACTION": 0x4E2D3A8,
}


def rd(mem, addr, fmt, off=0):
    b = mem.read_bytes(addr + off, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]


def pct(n, d):
    return round(100.0 * n / d, 2) if d else 0.0


def valid_ptr(p):
    return p is not None and 0x10000 <= p < 0x00007FFFFFFFFFFF


def read_fm_string(mem, ptr):
    if not valid_ptr(ptr):
        return None
    raw = rd(mem, ptr, "<I")
    if raw is None or not (0 < raw < 512):
        return None
    b = mem.read_bytes(ptr + 4, raw)
    return b.decode("utf-8", "replace") if b else None


def read_pool_header(mem, base, pool_rva):
    """读取 MEMORY_POOL 头部（0x50 字节，track25 已校对布局）。

    返回 chunks_beg/chunks_end 作为 chunk 指针数组的 VA（需进一步解引用
    得到真实 chunk 对象区 VA）。
    """
    hdr = mem.read_bytes(base + pool_rva, 0x50)
    if not hdr or len(hdr) < 0x38:
        return None
    (_name, _flags, chunks_beg, chunks_end, _cap,
     _first_free, _free_cnt, used_cnt, slot_sz,
     chunk_slots, _first_chunk, _growth, _extra) = struct.unpack_from(
        "<QQQQQQIIIIIIQ", hdr, 0)
    return {
        "pool_rva": hex(pool_rva),
        "chunks_beg": hex(chunks_beg),
        "chunks_end": hex(chunks_end),
        "used": used_cnt,
        "slot_size": slot_sz,
        "chunk_slots": chunk_slots,
        "approx_bytes": used_cnt * slot_sz,
    }


def get_chunk_vas(mem, base, chunks_beg_va, chunks_end_va):
    """从 chunk 指针数组读取所有 chunk 的 VA。"""
    n = (chunks_end_va - chunks_beg_va) // 8
    if n <= 0 or n > 10000:
        return []
    raw = mem.read_bytes(chunks_beg_va, n * 8)
    if not raw:
        return []
    vas = struct.unpack(f"<{n}Q", raw)
    return [v for v in vas if valid_ptr(v)]


def iter_pool_objects(mem, base, pool_info, max_objects):
    """遍历对象池中的对象，yield (obj_ptr, raw_bytes)。"""
    chunks_beg_va = int(pool_info["chunks_beg"], 16)
    chunks_end_va = int(pool_info["chunks_end"], 16)
    used = pool_info["used"]
    slot_sz = pool_info["slot_size"]
    chunk_vas = get_chunk_vas(mem, base, chunks_beg_va, chunks_end_va)
    count = 0
    for cva in chunk_vas:
        # 读取整个 chunk（假设 chunk 内对象连续，slot_sz 字节对齐）
        # 先读一段足够大的缓冲，按 slot_sz 切分
        chunk_slots = pool_info["chunk_slots"]
        buf = mem.read_bytes(cva, slot_sz * chunk_slots)
        if not buf:
            continue
        n_in_buf = len(buf) // slot_sz
        for j in range(n_in_buf):
            if count >= max_objects:
                return
            obj_ptr = cva + j * slot_sz
            raw = buf[j * slot_sz:(j + 1) * slot_sz]
            yield obj_ptr, raw
            count += 1


def check(name, ok, detail):
    return {"name": name, "pass": bool(ok), "detail": detail}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--out", default=str(HERE / "verify_result.json"))
    ap.add_argument("--max-clubs", type=int, default=20000)
    ap.add_argument("--max-teams", type=int, default=60000)
    ap.add_argument("--samples", type=int, default=40)
    args = ap.parse_args()

    t0 = time.time()
    checks = []

    # ---------- 静态 RTTI / vtable 验证（只读 mmap） ----------
    tk = PluginToolkit()
    vt_res = {}
    try:
        for name in RTTI_TARGETS:
            td, vts = tk.resolve_vtable(name, 16)
            key = name.split("@")[0].replace(".?AV", "")
            exp = EXPECTED_VTABLE.get(key)
            got = None
            if vts:
                got = int(vts[0]["vt_rva"], 16)
            vt_res[key] = {
                "td_rva": td,
                "vtable_rva": vts[0]["vt_rva"] if vts else None,
                "expect": hex(exp) if exp else None,
                "pass": got == exp if exp is not None else bool(vts),
                "vfunc_count": len(vts[0]["vfuncs"]) if vts else 0,
            }
        checks.append(check("rtti_vtable",
                            all(v["pass"] for v in vt_res.values()), vt_res))
    finally:
        tk.close()

    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        base = mod.base
        try:
            # ---------- 全局单例 ----------
            sing_res = {}
            for k, (g, vt) in SINGLETONS.items():
                p = rd(mem, base + g, "<Q")
                v = rd(mem, p, "<Q") if valid_ptr(p) else None
                vr = (v - base) if v and base <= v < base + mod.size else 0
                sing_res[k] = {"global_rva": hex(g), "obj": hex(p) if p else None,
                               "vt_rva": hex(vr), "expect": hex(vt), "pass": vr == vt}
            checks.append(check("global_singletons",
                                all(v["pass"] for v in sing_res.values()), sing_res))

            # ---------- 对象池头部（只读） ----------
            pool_res = {}
            for pname, prva in (("CLUB_LINK", POOL_CLUB_LINK),
                                ("TEAM", POOL_TEAM),
                                ("CLUB", POOL_CLUB),
                                ("TRANSFER_WINDOW", POOL_TRANSFER_WINDOW),
                                ("TRANSFER_DEADLINE_DAY", POOL_TRANSFER_DEADLINE_DAY)):
                pool_res[pname] = read_pool_header(mem, base, prva)
            checks.append(check("pool_headers",
                                all(v is not None and v["used"] > 0 for v in pool_res.values()),
                                pool_res))

            # ---------- CLUB 池全量扫描（vtable 纯度） ----------
            cl = pool_res["CLUB"]
            cl_used = cl["used"]
            club_full, club_bad, club_unread = [], 0, 0
            club_vt_count = Counter()
            for cp, ch in iter_pool_objects(mem, base, cl, args.max_clubs):
                cvt = struct.unpack_from("<Q", ch, 0)[0]
                cv = cvt - base if base <= cvt < base + mod.size else 0
                club_vt_count[hex(cv)] += 1
                if cv != 0 and cv != CLUB_VT:
                    club_bad += 1
                    continue
                club_full.append({"club_ptr": hex(cp),
                                  "uid": struct.unpack_from("<I", ch, CLUB_OFF["uid"][0])[0]})
            checks.append(check("club_pool_vtable_purity",
                                club_bad == 0,
                                {"used": cl_used, "visited": len(club_full),
                                 "bad_vt": club_bad,
                                 "vtables": dict(club_vt_count)}))

            # ---------- TEAM 池全量扫描（team_type 枚举分布） ----------
            tm = pool_res["TEAM"]
            tm_used = tm["used"]
            team_type_dist = Counter()
            team_full, team_bad, team_unread = 0, 0, 0
            for tp, th in iter_pool_objects(mem, base, tm, args.max_teams):
                tvt = struct.unpack_from("<Q", th, 0)[0]
                tv = tvt - base if base <= tvt < base + mod.size else 0
                if tv != 0 and tv != TEAM_VT:
                    team_bad += 1
                    continue
                team_full += 1
                ttype = struct.unpack_from("<I", th, 0x18)[0] if len(th) >= 0x1C else 0
                team_type_dist[ttype] += 1
            checks.append(check("team_pool_vtable_purity",
                                team_bad == 0,
                                {"used": tm_used, "visited": team_full,
                                 "bad_vt": team_bad,
                                 "team_type_distribution": dict(sorted(team_type_dist.items()))}))

            # ---------- CLUB_LINK 池（卫星俱乐部链接，POD 无虚表） ----------
            clink = pool_res["CLUB_LINK"]
            clink_used = clink["used"]
            clink_sampled = 0
            clink_kind_dist = Counter()
            for lp, lh in iter_pool_objects(mem, base, clink, min(clink_used, 500)):
                clink_sampled += 1
                kind = struct.unpack_from("<I", lh, 0)[0]
                clink_kind_dist[kind] += 1
            checks.append(check("club_link_pool",
                                clink_sampled > 0,
                                {"used": clink_used, "slot_size": clink["slot_size"],
                                 "sampled": clink_sampled,
                                 "kind_distribution_top": dict(sorted(clink_kind_dist.items(),
                                                                       key=lambda x: -x[1])[:10])}))

            # ---------- TRANSFER_WINDOW / TRANSFER_DEADLINE_DAY 池 ----------
            tw = pool_res["TRANSFER_WINDOW"]
            tdd = pool_res["TRANSFER_DEADLINE_DAY"]
            checks.append(check("transfer_window_pool",
                                tw is not None and tw["used"] > 0,
                                {"pool": tw, "note": "slot_size=120, 用于窗口期状态机"}))
            checks.append(check("transfer_deadline_day_pool",
                                tdd is not None and tdd["used"] > 0,
                                {"pool": tdd, "note": "slot_size=16, 用于截止日倒计时/压哨状态"}))

            # ---------- 存档日期 ----------
            date_raw = rd(mem, base + 0x58268E0, "<I")
            checks.append(check("save_date",
                                date_raw is not None,
                                {"raw": hex(date_raw) if date_raw else None,
                                 "profile": prof["name"]}))

            samples = club_full[:args.samples]
            result = {
                "tool": "T28 verify_affiliate_squads_live.py",
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "pid": pid, "module_base": hex(base), "profile": prof["name"],
                "elapsed_sec": round(time.time() - t0, 2),
                "scope": {
                    "club_pool_used": cl_used,
                    "club_pool_slot_size": cl["slot_size"],
                    "team_pool_used": tm_used,
                    "team_pool_slot_size": tm["slot_size"],
                    "club_link_pool_used": clink_used,
                    "club_link_pool_slot_size": clink["slot_size"],
                    "transfer_window_pool_used": tw["used"] if tw else 0,
                    "transfer_deadline_day_pool_used": tdd["used"] if tdd else 0,
                    "clubs_visited": len(club_full),
                    "teams_visited": team_full,
                    "club_links_sampled": clink_sampled,
                },
                "checks": checks,
                "all_pass": all(c["pass"] for c in checks),
                "rtti_vtable": vt_res,
                "singletons": sing_res,
                "pools": pool_res,
                "team_type_distribution": dict(sorted(team_type_dist.items())),
                "club_link_kind_distribution": dict(sorted(clink_kind_dist.items())),
                "club_samples": samples,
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
