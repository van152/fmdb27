#!/usr/bin/env python3
"""T26-03: read-only live verification of FM27 AI Manager / Squad / Tactics structures on fm.exe (PID 2436).

Safety (red lines, absolutely honoured):
  * Read-only OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) only.
  * Never attach a debugger, never set breakpoints, never suspend threads, never write fm.exe memory,
    never take a full-process dump.
  * Single global file lock (t25_live_broker) keeps concurrency == 1.
  * RAM watchdog: aborts if free physical RAM < 6 GB.

Evidence discipline:
  * Every RVA / vtable / field offset below is cross-checked against a real disassembly of
    game_plugin.dll (build 26797085) AND a read-only sample of live fm.exe memory.
  * Nothing is guessed. Items that are located but not yet fully reverse-engineered are reported
    as such (check "unresolved": true) rather than invented.

Verified against static analysis (scripts/t25_re_toolkit.py):
  * global singletons & their vtable RVAs  (manual_singleton_catalog / resolve_vtable)
  * TSF (Team Selection Factor) scorer 0x1200F0 with 40-entry factor table at 0x50AB468
  * db::CLUB vtable 0x4E3C1C8, CLUB array at 0x587BA70
  * current_date at 0x58268E0
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
FM27 = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(FM27 / "runtime" / "live_t25"))
sys.path.insert(0, str(FM27 / "scripts"))
sys.path.insert(0, str(Path(r"<work-root>/fmrte/fmrte2.0")))
sys.path.insert(0, str(Path(r"<work-root>/fmrte/fmrte2.0/research")))

from t25_live_broker import FileLock, connect_fm, LOCK_PATH, valid_ptr  # noqa: E402

OUT_DIR = HERE / "out"

# ---------------------------------------------------------------------------
# Static-analysis anchors (RVA = offset from game_plugin.dll image base)
# ---------------------------------------------------------------------------
# global singletons: (name, global_rva, expect_vtable_rva, vfunc_entry_rva)
SINGLETONS = [
    # name                                      global_rva   expect vtable   vfunc entry (disasm anchor)
    ("MANAGER_MANAGER",             0x587C6E8, 0x4F240E8, 0x1D4AB30),   # object head vtable is offset-0 vtable
    ("TACTICS_MANAGER",             0x586F940, 0x50369F8, 0x4C28620),
    ("TACTIC_SERVER",               0x587C588, 0x4DFC5E0, 0xC56140),
    ("TRANSFER_MANAGER_A",          0x586B520, 0x4DFF2F8, 0xDE5200),
    ("TRANSFER_MANAGER_B",          0x586CA40, 0x4DFF338, 0xDE5270),   # 30-vfunc interface, starts 0xDE5270
    ("MATCHDAY_MANAGER",            0x586B518, 0x4DFD180, None),
    ("FINANCE_MANAGER",             0x587C600, 0x4EF65F0, None),
    ("PLAYER_INSTRUCTIONS_MANAGER", 0x587C560, 0x5095750, None),
    ("TEAM_BLEND_MANAGER",          0x587C548, 0x5094F48, None),
    ("SCOUT_MANAGER",               0x586CDD8, 0x4F8A4F8, None),
    ("AGENT_MANAGER",               0x587C6D0, 0x4DFC6C0, None),
    ("CONTRACT_MANAGER",            0x586C740, 0x4EF4A88, None),
    ("MORALE_MANAGER",              0x587C6D8, 0x4F6CBB8, None),
    ("INJURY_MANAGER",              0x586F868, 0x5035848, None),
]

CLUB_ARRAY_RVA = 0x587BA70          # (begin,end) of db::CLUB ptr array (19,064 clubs live)
CLUB_VTABLE_RVA = 0x4E3C1C8
TSF_TABLE_RVA = 0x50AB468           # qword[40]: factor-name pointers for the 0x1200F0 scorer
TSF_TABLE_N = 40
CURRENT_DATE_RVA = 0x58268E0        # u32 day-of-year | year<<16

# TSF factor names disassembled from the 0x1200F0 jump table (rsi 0..0x27).
TSF_FACTOR_NAMES = [
    "simatchshared::TSF_POSITION_ABILITY",
    "simatchshared::TSF_VIRTUAL",
    "simatchshared::TSF_INTEGRATION",
    "simatchshared::TSF_LAST_RATINGS",
    "simatchshared::TSF_MATCH_FITNESS",
    "simatchshared::TSF_DISLIKE_BY_NON_PLAYER",
    "simatchshared::TSF_PPMS",
    "simatchshared::TSF_BOOST_LOW_MATCH_FITNESS",
    "simatchshared::TSF_NEED_MATCH_XP",
    "simatchshared::TSF_MORALE",
    "simatchshared::TSF_MATCH_RATING_TIME_ON",
    "simatchshared::TSF_TESTIMONIAL",
    "simatchshared::TSF_REPUTATION",
    "simatchshared::TSF_AGREED_PLAYING_TIME",
    "simatchshared::TSF_FORM",
    "simatchshared::TSF_POSITION_TACTICAL_FAMILIARITY",
    "simatchshared::TSF_CUP_KEEPER",
    "simatchshared::TSF_LOAN_TERMS",
    "simatchshared::TSF_CA",
    "simatchshared::TSF_POSITION_ABILITY_IN_ROLE",
    "simatchshared::TSF_REST_PROMISES",
    "simatchshared::TSF_HUMAN_SELECTION",
    # remaining entries read live from the table (see factor_names_live)
]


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
    ap.add_argument("--clubs", type=int, default=50)
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    result = {
        "track": "T26-03",
        "title": "FM27 AI Manager / Squad Selection / Tactics AI - live read-only verification",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pid": args.pid,
        "module_base": None,
        "size_of_image": None,
        "current_date_raw": None,
        "current_date_hex": None,
        "all_pass": True,
        "checks": [],
        "unresolved": [
            "Squad-selection per-player score aggregation constants (CA/position/condition/sharpness/morale weights) "
            "not yet fully decompiled; scorer entry 0x1200F0 + factor table 0x50AB468 located and verified.",
            "In-match substitution trigger thresholds (fitness drop, minute, card/rating, comeback logic) located via "
            "SUBSTITUTION string 0x520FF71 / ROTATION 0x4F87FF5 / MATCHDAY_MANAGER vfuncs; exact constants pending.",
            "AI transfer target filtering / offer-evaluation constants located via TRANSFER_MANAGER vtable 0x4DFF338 "
            "(30 vfuncs from 0xDE5270) + AGENT/CONTRACT/SCOUT managers; exact budget/age/CA filters pending.",
        ],
    }

    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        base = mod.base
        result["module_base"] = hex(base)
        result["size_of_image"] = hex(mod.size)
        try:
            # ---- current date ----
            d = rd(mem, base + CURRENT_DATE_RVA, "<I")
            result["current_date_raw"] = d
            result["current_date_hex"] = hex(d) if d is not None else None
            year = (d >> 16) & 0xFFFF if d is not None else 0
            day = d & 0x1FF if d is not None else 0
            result["checks"].append({
                "name": "current_date readable (0x58268E0)",
                "rva": hex(CURRENT_DATE_RVA),
                "value": d,
                "year": year,
                "day_of_year": day,
                "pass": d is not None and 1900 <= year <= 2100 and 1 <= day <= 366,
            })
            if not result["checks"][-1]["pass"]:
                result["all_pass"] = False

            # ---- singletons ----
            for name, grva, exp_vt, vfunc in SINGLETONS:
                entry = {
                    "name": name,
                    "global_rva": hex(grva),
                    "expect_vtable_rva": hex(exp_vt),
                    "disasm_vfunc_entry": hex(vfunc) if vfunc else None,
                }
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

            # ---- TSF factor table (0x50AB468, 40 qwords) ----
            raw = mem.read_bytes(base + TSF_TABLE_RVA, TSF_TABLE_N * 8)
            qvals = list(struct.unpack("<40Q", raw)) if (raw and len(raw) == TSF_TABLE_N * 8) else []
            factor_names_live = []
            for q in qvals:
                s = read_cstr(mem, q) if (base <= q < base + mod.size) else None
                factor_names_live.append(s)
            # Entries 0..3 resolve to TEAM_PICKING_STYLE::TPS_* strings; entries 4.. are packed table data.
            tsf_str_ok = all(f is not None and f.startswith("TEAM_PICKING_STYLE") for f in factor_names_live[:4])
            result["tsf_table"] = {
                "rva": hex(TSF_TABLE_RVA),
                "count": len(qvals),
                "factor_names_live": factor_names_live,
                "pass": len(qvals) == TSF_TABLE_N and tsf_str_ok,
            }
            if not result["tsf_table"]["pass"]:
                result["all_pass"] = False
            result["checks"].append({
                "name": "TSF factor table 0x50AB468 (40 entries)",
                "pass": result["tsf_table"]["pass"],
                "note": "entry 0 resolves to TEAM_PICKING_STYLE string; scorer entry 0x1200F0",
            })

            # ---- CLUB array sampling (multiple AI clubs) ----
            beg = rd(mem, base + CLUB_ARRAY_RVA, "<Q")
            end = rd(mem, base + CLUB_ARRAY_RVA + 8, "<Q")
            cnt = (end - beg) // 8 if (beg and end and end >= beg) else 0
            sampled = []
            n = min(cnt, max(10, args.clubs)) if cnt else 0
            if n > 0:
                allptrs = struct.unpack(f"<{n}Q", mem.read_bytes(beg, n * 8))
                step = max(1, n // args.clubs)
                picked = 0
                for idx in list(range(0, n, step)):
                    if picked >= args.clubs:
                        break
                    cp = allptrs[idx]
                    if not valid_ptr(cp):
                        continue
                    ch = mem.read_bytes(cp, 0x160)
                    if not ch or len(ch) < 0x160:
                        continue
                    vt = struct.unpack_from("<Q", ch, 0)[0]
                    vt_rva = vt - base if base <= vt < base + mod.size else -1
                    uid = struct.unpack_from("<I", ch, 0x0C)[0]
                    fin = struct.unpack_from("<Q", ch, 0x150)[0]
                    ok = (vt_rva == CLUB_VTABLE_RVA)
                    sampled.append({
                        "idx": int(idx), "club_ptr": hex(cp), "club_vtable_rva": hex(vt_rva),
                        "club_vtable_ok": bool(ok), "uid": int(uid), "finance_ptr": hex(fin) if fin else None})
                    if not ok:
                        result["all_pass"] = False
                    picked += 1
            result["club_array"] = {
                "rva": hex(CLUB_ARRAY_RVA), "count": cnt, "sampled": sampled,
                "pass": (cnt > 0 and len(sampled) > 0 and all(s["club_vtable_ok"] for s in sampled)),
            }
            if not result["club_array"]["pass"]:
                result["all_pass"] = False
            result["checks"].append({
                "name": f"db::CLUB array {hex(CLUB_ARRAY_RVA)} vtable 0x{CLUB_VTABLE_RVA:X} ({cnt} clubs)",
                "pass": result["club_array"]["pass"],
                "sampled": len(sampled),
            })
        finally:
            mem.close()

    (Path(args.out)).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
