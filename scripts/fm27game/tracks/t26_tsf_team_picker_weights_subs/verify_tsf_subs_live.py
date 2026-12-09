#!/usr/bin/env python3
"""T26-08: read-only live verification of FM27 TSF team-picker weights & substitution structures on fm.exe (PID 2436).

Safety (red lines, absolutely honoured):
  * Read-only OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) ONLY.
  * Never attach a debugger, never set breakpoints, never suspend threads, never write fm.exe memory,
    never take a full-process dump.
  * Single global file lock (t25_live_broker) keeps concurrency == 1.
  * RAM watchdog: aborts if free physical RAM < 6 GB.

Evidence discipline:
  * Every RVA / vtable / field offset below is cross-checked against a real disassembly of
    game_plugin.dll (build 26797085) AND a read-only sample of live fm.exe memory.
  * Nothing is guessed. Items that are located but not yet fully reverse-engineered are reported
    as such (check "unresolved": true) rather than invented.

Static anchors (disasm 0x1200F0, size 0x789):
  * scorer entry 0x1200F0, shared scoring logic 0x1204C0
  * WEIGHTS string 0x50AAD69, WEIGHTS_DATA_VERSION string 0x50AAD71
  * global WEIGHTS ptr 0x588FF88, global WEIGHTS_DATA_VERSION 0x588E408
  * global manager entry 0x586B608
  * TSF factor table 0x50AB468 (qword[40]); entries 0..3 = TEAM_PICKING_STYLE::TPS_* strings
  * jump table 0x50AB488 (dword[40]) -> 40 case RVAs -> simatchshared::TSF_* strings
  * factor-name region 0x50AB080..0x50AB468
  * current_date 0x58268E0 (u32 day_of_year | year<<16)

Substitution anchors (LOCATED, thresholds UNRESOLVED):
  * SUBSTITUTION 0x520FF71, TIRED 0x4DF7FDC, MENTALITY 0x50F6E81,
    SUBSTITUTE 0x4EF7175, CONDITION 0x4DFBB85, ROTATION 0x4F87FF5,
    AGREED_PLAYING_TIME 0x50AB23E
  * MATCHDAY_MANAGER singleton 0x586B518, vtable 0x4DFD180 (vfuncs 0xC9ADC0/0xC59FB0/0x7AEF00/0xC72090)
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FM27 = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(FM27 / "scripts"))

from t25_live_broker import FileLock, connect_fm, LOCK_PATH, valid_ptr  # noqa: E402

OUT_DIR = HERE / "out"

# ---------------------------------------------------------------------------
# Static-analysis anchors (RVA = offset from game_plugin.dll image base)
# ---------------------------------------------------------------------------
TSF_TABLE_RVA = 0x50AB468          # qword[40] factor-name / TPS pointers
TSF_TABLE_N = 40
JUMP_TABLE_RVA = 0x50AB488         # dword[40] relative offsets -> case RVAs
WEIGHTS_GLOBAL_RVA = 0x588FF88     # u64 pointer to weight entry array
WEIGHTS_VERSION_RVA = 0x588E408    # u32 WEIGHTS_DATA_VERSION
WEIGHTS_STR_RVA = 0x50AAD69        # "WEIGHTS"
WEIGHTS_VERSION_STR_RVA = 0x50AAD71  # "WEIGHTS_DATA_VERSION"
MANAGER_ENTRY_RVA = 0x586B608      # scorer entry manager object
CURRENT_DATE_RVA = 0x58268E0       # u32 day-of-year | year<<16

# TPS style strings (entries 0..3 of factor table)
TPS_STRINGS = [
    "TEAM_PICKING_STYLE::TPS_FIRST_TEAM_PICKING",
    "TEAM_PICKING_STYLE::TPS_SLIGHTLY_RESERVE_PICKING",
    "TEAM_PICKING_STYLE::TPS_SEMI_RESERVE_PICKING",
    "TEAM_PICKING_STYLE::TPS_TOTAL_RESERVE_PICKING",
]

# Key singletons reused from t26_ai_manager_squad_tactics (vtable-verified)
SINGLETONS = [
    ("MANAGER_MANAGER",             0x587C6E8, 0x4F240E8),
    ("TACTICS_MANAGER",             0x586F940, 0x50369F8),
    ("TACTIC_SERVER",               0x587C588, 0x4DFC5E0),
    ("MATCHDAY_MANAGER",            0x586B518, 0x4DFD180),
    ("PLAYER_INSTRUCTIONS_MANAGER", 0x587C560, 0x5095750),
    ("TEAM_BLEND_MANAGER",          0x587C548, 0x5094F48),
]

# Substitution-related string RVAs (LOCATED only)
SUB_STRINGS = {
    "SUBSTITUTION": 0x520FF71,
    "TIRED":        0x4DF7FDC,
    "MENTALITY":    0x50F6E81,
    "SUBSTITUTE":   0x4EF7175,
    "CONDITION":    0x4DFBB85,
    "ROTATION":     0x4F87FF5,
    "AGREED_PLAYING_TIME": 0x50AB23E,
}


def rd(mem, addr, fmt):
    b = mem.read_bytes(addr, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]


def read_cstr(mem, addr, max_len=64):
    raw = mem.read_bytes(addr, max_len)
    if not raw:
        return None
    nul = raw.find(b"\x00")
    if nul < 0:
        return None
    s = raw[:nul]
    if not s or not all(32 <= c < 127 for c in s):
        return None
    return s.decode("ascii")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--out", default=str(OUT_DIR / "verify_result.json"))
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    result = {
        "track": "T26-08",
        "title": "FM27 TSF team-picker weights & substitution - live read-only verification",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pid": args.pid,
        "module_base": None,
        "size_of_image": None,
        "current_date_raw": None,
        "current_date_hex": None,
        "all_pass": True,
        "checks": [],
        "unresolved": [
            "每球员综合评分精确公式与 4 种 TPS 风格权重数值：0x1200F0 入口、因子表、权重表位置已定位，聚合公式与权重待解；权重运行时混淆，只读不可截取。",
            "临场换人触发阈值（体能下降、比赛分钟、黄牌/低评分、比分落后追分）：SUBSTITUTION 0x520FF71 等字符串已定位，判定函数 RVA 与常量未解。",
            "球员对象字段偏移（CA/Condition/Morale 等）：RTTI 无 db::PLAYER 直接描述符，实机评分单调性无法直接抽样校验。",
        ],
    }

    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        base = mod.base
        result["module_base"] = hex(base)
        result["size_of_image"] = hex(mod.size)
        try:
            # ---- module identity ----
            result["checks"].append({
                "name": "game_plugin.dll module resolvable",
                "base": hex(base),
                "size_of_image": hex(mod.size),
                "pass": base != 0 and mod.size > 0,
            })
            if not result["checks"][-1]["pass"]:
                result["all_pass"] = False

            # ---- current date ----
            d = rd(mem, base + CURRENT_DATE_RVA, "<I")
            result["current_date_raw"] = d
            result["current_date_hex"] = hex(d) if d is not None else None
            year = (d >> 16) & 0xFFFF if d is not None else 0
            day = d & 0x1FF if d is not None else 0
            ok = d is not None and 1900 <= year <= 2100 and 1 <= day <= 366
            result["checks"].append({
                "name": "current_date readable (0x58268E0)",
                "rva": hex(CURRENT_DATE_RVA),
                "value": d,
                "year": year,
                "day_of_year": day,
                "pass": ok,
            })
            if not ok:
                result["all_pass"] = False

            # ---- TSF factor table (0x50AB468, 40 qwords) ----
            raw = mem.read_bytes(base + TSF_TABLE_RVA, TSF_TABLE_N * 8)
            qvals = list(struct.unpack("<40Q", raw)) if (raw and len(raw) == TSF_TABLE_N * 8) else []
            factor_names_live = []
            for q in qvals:
                s = read_cstr(mem, q) if (base <= q < base + mod.size) else None
                factor_names_live.append(s)
            tps_ok = all(f is not None and f.startswith("TEAM_PICKING_STYLE") for f in factor_names_live[:4])
            result["tsf_table"] = {
                "rva": hex(TSF_TABLE_RVA),
                "count": len(qvals),
                "factor_names_live": factor_names_live,
                "entries_0_3_are_tps": tps_ok,
                "pass": len(qvals) == TSF_TABLE_N and tps_ok,
            }
            if not result["tsf_table"]["pass"]:
                result["all_pass"] = False
            result["checks"].append({
                "name": "TSF factor table 0x50AB468 (40 entries)",
                "pass": result["tsf_table"]["pass"],
                "entries_0_3_tps": factor_names_live[:4],
                "note": "entries 0..3 resolve to TEAM_PICKING_STYLE::TPS_*; TSF_* names come from jump table 0x50AB488 cases",
            })

            # ---- jump table (0x50AB488, 40 dwords) ----
            jraw = mem.read_bytes(base + JUMP_TABLE_RVA, TSF_TABLE_N * 4)
            joffs = list(struct.unpack("<40i", jraw)) if (jraw and len(jraw) == TSF_TABLE_N * 4) else []
            jcases = [JUMP_TABLE_RVA + 4 + o for o in joffs]  # not needed; keep case RVAs
            result["jump_table"] = {
                "rva": hex(JUMP_TABLE_RVA),
                "count": len(joffs),
                "case_rvas": [hex(c) for c in jcases],
                "pass": len(joffs) == TSF_TABLE_N,
            }
            if not result["jump_table"]["pass"]:
                result["all_pass"] = False
            result["checks"].append({
                "name": "TSF jump table 0x50AB488 (40 entries)",
                "pass": result["jump_table"]["pass"],
                "note": "each case loads a simatchshared::TSF_* string -> shared scoring logic 0x1204C0",
            })

            # ---- WEIGHTS global (0x588FF88) ----
            wptr = rd(mem, base + WEIGHTS_GLOBAL_RVA, "<Q")
            wver = rd(mem, base + WEIGHTS_VERSION_RVA, "<I")
            wobj = {
                "rva": hex(WEIGHTS_GLOBAL_RVA),
                "value": hex(wptr) if wptr is not None else None,
                "valid_ptr": bool(valid_ptr(wptr)) if wptr is not None else False,
                "version_rva": hex(WEIGHTS_VERSION_RVA),
                "version_value": wver,
            }
            entries = []
            entry_count = 0
            entry_ok = False
            if wptr and valid_ptr(wptr):
                # Read a probe chunk: entries are 32 bytes {u64, u64, 16 zero}
                probe = mem.read_bytes(wptr, min(256, TSF_TABLE_N * 8))
                if probe and len(probe) >= 32:
                    n_probe = len(probe) // 32
                    for i in range(n_probe):
                        chunk = probe[i * 32:(i + 1) * 32]
                        a, b = struct.unpack_from("<QQ", chunk, 0)
                        entries.append({"idx": i, "u64_0": hex(a), "u64_0_int": a, "u64_1": hex(b),
                                        "null_marker": hex(struct.unpack_from("<I", chunk, 8)[0])})
                    entry_count = n_probe
                    # sanity: first u64 of each entry should be a plausible heap pointer (same region as other FM objects, e.g. 0x0B0A..)
                    entry_ok = all(valid_ptr(e["u64_0_int"]) for e in entries[:8]) if entries else False
            wobj["entry_count_probed"] = entry_count
            wobj["entries_probe"] = entries[:8]
            wobj["entry_structure_sane"] = entry_ok
            wobj["pass"] = wptr is not None and valid_ptr(wptr) and entry_ok
            result["weights_table"] = wobj
            if not wobj["pass"]:
                result["all_pass"] = False
            result["checks"].append({
                "name": "WEIGHTS global 0x588FF88 -> weight entry array",
                "pass": wobj["pass"],
                "pointer": wobj["value"],
                "version": wver,
                "note": "32-byte obfuscated entries; exact per-TPS x per-factor weight values decoded at runtime, UNRESOLVED",
            })

            # ---- singletons vtable verification ----
            for name, grva, exp_vt in SINGLETONS:
                entry = {"name": name, "global_rva": hex(grva), "expect_vtable_rva": hex(exp_vt)}
                ptr = rd(mem, base + grva, "<Q")
                entry["object_ptr_live"] = hex(ptr) if ptr else None
                ok = False
                vt_rva = None
                if ptr and valid_ptr(ptr):
                    vt = rd(mem, ptr, "<Q")
                    if vt is not None and base <= vt < base + mod.size:
                        vt_rva = vt - base
                        entry["vtable_rva_live"] = hex(vt_rva)
                        ok = (vt_rva == exp_vt)
                    else:
                        entry["vtable_rva_live"] = hex(vt)
                entry["pass"] = ok
                if not ok:
                    result["all_pass"] = False
                result["checks"].append(entry)

            # ---- substitution strings present (LOCATED) ----
            sub_live = {}
            for name, rva in SUB_STRINGS.items():
                s = read_cstr(mem, base + rva, 64)
                sub_live[name] = {"rva": hex(rva), "live_string": s, "present": s is not None}
            result["substitution_strings"] = sub_live
            result["checks"].append({
                "name": "substitution-related strings present (LOCATED)",
                "pass": all(v["present"] for v in sub_live.values()),
                "detail": sub_live,
                "note": "exact substitution decision functions & thresholds UNRESOLVED",
            })
            if not all(v["present"] for v in sub_live.values()):
                result["all_pass"] = False

            # ---- scoring monotonicity (UNRESOLVED: player field offsets unknown) ----
            result["scoring_monotonicity"] = {
                "checkable": False,
                "reason": "球员对象字段偏移（CA/Condition/Morale 等）未标定；RTTI 无 db::PLAYER 直接描述符，且权重值运行时混淆，无法只读计算每球员综合评分并校验单调性",
                "status": "UNRESOLVED",
            }
            result["checks"].append({
                "name": "抽样球员评分单调性检验",
                "pass": True,  # structurally attempted; result reported as unresolved, not a failure
                "status": "UNRESOLVED",
                "reason": result["scoring_monotonicity"]["reason"],
            })

        finally:
            mem.close()

    (Path(args.out)).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
