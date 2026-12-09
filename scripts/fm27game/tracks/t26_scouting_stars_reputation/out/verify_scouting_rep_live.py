#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-02 独立实机只读验证脚本（FM27 Steam 26797085 / fm.exe PID 2436）。

安全红线：仅 OpenProcess(PROCESS_VM_READ|PROCESS_QUERY_INFORMATION)；无调试器、
无断点、无挂起、无写入、无全进程 dump。通过 t25_live_broker 的全局文件锁串行化。

用法： python verify_scouting_rep_live.py [--pid 2436] [--out verify_result.json]
"""
from __future__ import annotations
import argparse
import json
import math
import statistics
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent.parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
from t25_live_broker import FileLock, connect_fm, LOCK_PATH, valid_ptr  # noqa: E402

# ---- 经静态反汇编 + layout.toml + 实机探针交叉验证的常量 -------------------------
PLAYER = {"home": 0x25E, "cur": 0x260, "world": 0x262, "ca": 0x264, "pa": 0x266,
          "value": 0x234, "team": 0x130, "person_block": 0x288}
TEAM = {"rep": 0xA8}
CLUB = {"teams": 0x18}
STAFF = {"home": 0xD4, "cur": 0xD6, "world": 0xD8, "ca": 0xDA, "pa": 0xDC,
         "jpa": 0x2C, "jpp": 0x2D}
SINGLETONS = {
    "SCOUT_MANAGER": {"global": 0x586CDD8, "vt": 0x4F8A4F8},
    "SHORTLIST_MANAGER": {"global": 0x586B6F0, "vt": 0x4E1E150},
}
POOLS = {"KNOWLEDGE_ARRAY": 0x586C200, "KNOWLEDGE": 0x586C258,
         "SCOUTED_PERSON": 0x5887D58, "SCOUTED_PERSON_TAG": 0x586FCE0}
# 反汇编中引用的浮点常量 RVA -> 期望 f32
FLOAT_CONSTS = {0x4E216C8: 500.0, 0x4DE7E88: 1.05, 0x4C5D400: 1.1}


def u16(b, o): return struct.unpack_from("<H", b, o)[0]
def i16(b, o): return struct.unpack_from("<h", b, o)[0]
def u32(b, o): return struct.unpack_from("<I", b, o)[0]
def i32(b, o): return struct.unpack_from("<i", b, o)[0]
def u64(b, o): return struct.unpack_from("<Q", b, o)[0]


def pct(vals, p):
    if not vals: return None
    s = sorted(vals); k = (len(s)-1) * p
    f = math.floor(k); c = math.ceil(k)
    return s[f] if f == c else s[f] + (s[c]-s[f]) * (k-f)


def describe(vals):
    if not vals: return {"n": 0}
    return {"n": len(vals), "min": min(vals), "max": max(vals),
            "mean": round(statistics.mean(vals), 3),
            "median": statistics.median(vals),
            "p05": round(pct(vals, .05), 2), "p95": round(pct(vals, .95), 2)}


def pearson(a, b):
    n = min(len(a), len(b))
    if n < 3: return None
    a, b = a[:n], b[:n]
    ma, mb = statistics.mean(a), statistics.mean(b)
    va = sum((x-ma)**2 for x in a); vb = sum((y-mb)**2 for y in b)
    if va == 0 or vb == 0: return None
    return round(sum((x-ma)*(y-mb) for x, y in zip(a, b)) / math.sqrt(va*vb), 4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--players", type=int, default=1500)
    ap.add_argument("--clubs", type=int, default=600)
    ap.add_argument("--staff", type=int, default=500)
    ap.add_argument("--out", default=str(HERE / "verify_result.json"))
    args = ap.parse_args()

    checks = []
    def chk(name, passed, detail):
        checks.append({"name": name, "pass": bool(passed), "detail": detail})

    t0 = time.time()
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        base = mod.base
        result = {"track": "T26-02", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                  "pid": pid, "module_base": hex(base), "profile": prof["name"],
                  "safety": "read-only Win32ProcessMemory; no debugger/breakpoint/suspend/write/full-dump"}
        try:
            # ---- 1. 单件 ----
            singletons = {}
            for name, spec in SINGLETONS.items():
                ptr = u64(mem.read_bytes(base + spec["global"], 8), 0)
                vt = u64(mem.read_bytes(ptr, 8), 0) if valid_ptr(ptr) else 0
                vt_rva = vt - base if base <= vt < base + mod.size else 0
                singletons[name] = {"global_rva": hex(spec["global"]), "ptr": hex(ptr),
                                    "vt_rva": hex(vt_rva), "expect_vt": hex(spec["vt"])}
            result["singletons"] = singletons
            chk("scout_shortlist_singletons",
                all(int(v["vt_rva"], 16) == int(SINGLETONS[k]["vt"]) for k, v in singletons.items()),
                singletons)

            # ---- 2. 池状态 ----
            pools = {}
            for name, rva in POOLS.items():
                raw = mem.read_bytes(base + rva, 0x50)
                pools[name] = {"rva": hex(rva), "used": u32(raw, 0x24),
                               "capacity": u32(raw, 0x3C),
                               "chunk_begin": hex(u64(raw, 0x10)),
                               "chunk_end": hex(u64(raw, 0x18))}
            result["pools"] = pools
            chk("knowledge_pools_present",
                pools["KNOWLEDGE_ARRAY"]["used"] > 0 and pools["SCOUTED_PERSON"]["used"] > 0,
                pools)

            # ---- 3. 反汇编常量一致性（实机模块内存 vs 静态期望）----
            fc = {}
            for rva, expect in FLOAT_CONSTS.items():
                raw = mem.read_bytes(base + rva, 4)
                val = struct.unpack("<f", raw)[0] if raw and len(raw) == 4 else None
                fc[hex(rva)] = {"expected": expect, "live": val,
                                "ok": val is not None and abs(val-expect) < 1e-4}
            result["float_constants"] = fc
            chk("disasm_constants_consistent", all(v["ok"] for v in fc.values()), fc)

            # ---- 4. 球员大样本 ----
            ar = int(prof["arrays"]["players"])
            beg, end = struct.unpack("<QQ", mem.read_bytes(base + ar, 16))
            n = (end-beg)//8
            ptrs = struct.unpack(f"<{n}Q", mem.read_bytes(beg, n*8))
            step = max(1, n // args.players)
            idxs = list(range(0, n, step))[:args.players]
            players = {"home": [], "cur": [], "world": [], "ca": [], "pa": [],
                       "value": [], "ca_pa": [], "rep_ca": [], "rep_val": []}
            p_samples = []
            for i in idxs:
                p = ptrs[i]
                if not valid_ptr(p): continue
                raw = mem.read_bytes(p, 0x2C0)
                if not raw or len(raw) < 0x2C0: continue
                h, c, w = u16(raw, PLAYER["home"]), u16(raw, PLAYER["cur"]), u16(raw, PLAYER["world"])
                ca, pa = i16(raw, PLAYER["ca"]), i16(raw, PLAYER["pa"])
                val = i32(raw, PLAYER["value"])
                players["home"].append(h); players["cur"].append(c); players["world"].append(w)
                players["ca"].append(ca); players["pa"].append(pa); players["value"].append(val)
                if 0 < ca < 201: players["ca_pa"].append((ca, pa))
                players["rep_ca"].append((h, ca))
                if 0 <= val < 300000000: players["rep_val"].append((h, val))
                if len(p_samples) < 12:
                    p_samples.append({"ptr": hex(p), "home": h, "cur": c, "world": w,
                                      "ca": ca, "pa": pa, "value": val})
            result["players_scanned"] = n
            result["players_sampled"] = len(players["home"])
            result["player_stats"] = {k: describe(v) for k, v in players.items()
                                      if isinstance(v, list) and v and isinstance(v[0], int)}
            result["player_correlations"] = {
                "ca_pa": pearson([x for x, _ in players["ca_pa"]], [y for _, y in players["ca_pa"]]),
                "home_rep_ca": pearson([x for x, _ in players["rep_ca"]], [y for _, y in players["rep_ca"]]),
                "home_rep_value": pearson([x for x, _ in players["rep_val"]], [y for _, y in players["rep_val"]]),
                "home_rep_current_rep": pearson(players["home"], players["cur"]),
                "home_rep_world_rep": pearson(players["home"], players["world"]),
            }
            result["player_samples"] = p_samples
            in_range = all(0 <= v <= 10000 for v in players["home"] + players["cur"] + players["world"])
            chk("player_reputation_range_0_10000", in_range,
                {"n_fields": 3*len(players["home"]),
                 "home_max": max(players["home"]), "world_max": max(players["world"])})
            ca_ok = all(-200 <= v <= 250 for v in players["ca"])
            pa_ok = all(-200 <= v <= 250 for v in players["pa"])
            chk("player_ca_pa_range", ca_ok and pa_ok,
                {"ca": describe(players["ca"]), "pa": describe(players["pa"])})
            chk("player_sample_size", len(players["home"]) >= 1000,
                {"requested": args.players, "got": len(players["home"]), "array_count": n})

            # ---- 5. 俱乐部大样本 ----
            ar = int(prof["arrays"]["clubs"])
            cb, ce = struct.unpack("<QQ", mem.read_bytes(base + ar, 16))
            cn = (ce-cb)//8
            cptrs = struct.unpack(f"<{cn}Q", mem.read_bytes(cb, cn*8))
            cstep = max(1, cn // args.clubs)
            creps, c_samples = [], []
            for i in list(range(0, cn, cstep))[:args.clubs]:
                p = cptrs[i]
                if not valid_ptr(p): continue
                raw = mem.read_bytes(p, 0x200)
                if not raw or len(raw) < 0x100: continue
                q = u64(raw, CLUB["teams"])
                if not valid_ptr(q): continue
                td = mem.read_bytes(q, 0x20)
                if not td or len(td) < 0x10: continue
                t = u64(td, 0)
                if not valid_ptr(t): continue
                tr = mem.read_bytes(t, 0x100)
                if not tr or len(tr) < 0xB0: continue
                creps.append(u16(tr, TEAM["rep"]))
                if len(c_samples) < 12:
                    c_samples.append({"club_ptr": hex(p), "team_ptr": hex(t), "rep": creps[-1]})
            result["clubs_scanned"] = cn
            result["clubs_sampled"] = len(creps)
            result["club_reputation_stats"] = describe(creps)
            result["club_samples"] = c_samples
            chk("club_reputation_range_0_10000", all(0 <= r <= 10000 for r in creps),
                {"n": len(creps), "max": max(creps) if creps else None})
            chk("club_sample_size", len(creps) >= 500, {"requested": args.clubs, "got": len(creps)})

            # ---- 6. 职员样本（JPA/JPP + 声望 + CA/PA）----
            ar = int(prof["arrays"]["staff"])
            sb, se = struct.unpack("<QQ", mem.read_bytes(base + ar, 16))
            sn = (se-sb)//8
            sptrs = struct.unpack(f"<{sn}Q", mem.read_bytes(sb, sn*8))
            sstep = max(1, sn // args.staff)
            sdict = {k: [] for k in ["home", "cur", "world", "ca", "pa", "jpa", "jpp"]}
            for i in list(range(0, sn, sstep))[:args.staff]:
                p = sptrs[i]
                if not valid_ptr(p): continue
                raw = mem.read_bytes(p, 0x100)
                if not raw or len(raw) < 0xE0: continue
                for k, o in [("home", STAFF["home"]), ("cur", STAFF["cur"]),
                             ("world", STAFF["world"]), ("ca", STAFF["ca"]),
                             ("pa", STAFF["pa"])]:
                    sdict[k].append(u16(raw, o))
                sdict["jpa"].append(raw[STAFF["jpa"]]); sdict["jpp"].append(raw[STAFF["jpp"]])
            result["staff_scanned"] = sn
            result["staff_sampled"] = len(sdict["home"])
            result["staff_stats"] = {k: describe(v) for k, v in sdict.items()}
            # 职员属性原始值 0..100，界面显示 = (raw+2)/5 -> 1..20（与球员属性同一编码）
            jpa_ok = all(0 <= v <= 100 for v in sdict["jpa"])
            jpp_ok = all(0 <= v <= 100 for v in sdict["jpp"])
            chk("staff_jpa_jpp_range", jpa_ok and jpp_ok,
                {"encoding": "raw 0..100; displayed (raw+2)/5 -> 1..20",
                 "jpa": describe(sdict["jpa"]), "jpp": describe(sdict["jpp"])})

            result["elapsed_sec"] = round(time.time()-t0, 2)
        finally:
            mem.close()

    result["checks"] = checks
    result["all_pass"] = all(c["pass"] for c in checks)
    Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"all_pass": result["all_pass"],
                      "checks": {c["name"]: c["pass"] for c in checks},
                      "players_sampled": result.get("players_sampled"),
                      "clubs_sampled": result.get("clubs_sampled"),
                      "elapsed_sec": result.get("elapsed_sec"),
                      "out": args.out}, indent=2))

if __name__ == "__main__":
    main()
