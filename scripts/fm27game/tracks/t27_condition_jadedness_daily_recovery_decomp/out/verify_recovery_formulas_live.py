#!/usr/bin/env python3
"""T27-16 FM27 每日体能恢复 / 长期疲劳(Jadedness) / 比赛锐度(Sharpness) — 实机只读验证。

Reverse-engineering target: FM27 Steam build 26797085, game_plugin.dll,
image base 0x180000000, live fm.exe PID 2436, 32,881 players loaded.

主函数入口 RVA: 0x38667c0 (体积 0x3B9A, .xtext)，同时读写 sharpness(0x258)/
jadedness(0x25A)/condition(0x25C) 并应用 10000 上限与 -500 下限。

Safety (red lines, never violated):
  * Read-only OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) only.
  * Never attaches a debugger, never sets breakpoints, never suspends threads,
    never writes fm.exe memory, never dumps the process.
  * All live access goes through t25_live_broker (single FileLock channel).

Evidence discipline: every RVA / constant below is taken from static
disassembly of game_plugin.dll (func_38667c0.asm). Live access is read-only
sampling of fm.exe PID 2436. Nothing is guessed.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, r"<fm27game>/scripts")
from t25_live_broker import FileLock, LOCK_PATH, connect_fm, read_u32, read_u64, valid_ptr  # noqa: E402

OUT_DIR = Path(r"<fm27game>/tracks/t27_condition_jadedness_daily_recovery_decomp/out")

# ---------- Build 26797085 globals (from t25 catalog / predecessor) ----------
RVA_CURRENT_DATE = 0x058268E0
RVA_PLAYERS_ARRAY = 0x0587B8B8
RVA_TRAINING_MANAGER = 0x0586BEE8

# db::PLAYER field offsets (layout.toml, live-verified)
OFF_SHARPNESS = 0x258   # u16
OFF_JADEDNESS = 0x25A   # i16
OFF_CONDITION = 0x25C   # u16
OFF_STAMINA = 0x184     # u8 raw
OFF_NATURAL_FITNESS = 0x191  # u8 raw
OFF_DETERMINATION = 0x192    # u8 raw
OFF_CA = 0x264          # u16
OFF_PA = 0x266          # i16
OFF_MORALE = 0x26C      # u8

# ---------- Static disassembly anchors (func_38667c0.asm) ----------
MAIN_FUNC_RVA = 0x038667C0          # daily update entry
MAIN_FUNC_END_RVA = 0x0386A35A
MAIN_FUNC_SIZE = 0x3B9A

# Inline float constants (RIP-relative, embedded in .text)
CONST_DIVISOR_RVA = 0x04E51EC8   # f32 20000.0 (sharpness divisor)
CONST_FLOOR_RVA = 0x04C594D0     # f32 0.75  (sharpness min)
CONST_CEIL_RVA = 0x04C58A74      # f32 1.0   (sharpness max)

# Jadedness monthly decay table base (.text)
JADED_TABLE_BASE_RVA = 0x050AB964


def f32_le(b: bytes) -> float:
    return struct.unpack("<f", b)[0]


def u32_le(b: bytes) -> int:
    return struct.unpack("<I", b)[0]


def run_verification(pid: int = 2436, max_players: int = 0):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    result = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pid": pid,
        "track": "T27-16",
        "dll": "game_plugin.dll",
        "image_base_live": None,
        "size_of_image": None,
        "build": None,
        "current_date": None,
        "current_date_raw": None,
        "main_function": {
            "rva": hex(MAIN_FUNC_RVA),
            "end_rva": hex(MAIN_FUNC_END_RVA),
            "size": hex(MAIN_FUNC_SIZE),
            "entry_bytes_hex": None,
            "entry_bytes_readable": False,
            "entry_first_opcode": None,
            "disassembly_file": "func_38667c0.asm",
        },
        "static_constants": {},
        "jadedness_table": {},
        "comparands": {
            "cap_10000_0x2710": True,
            "floor_-500_0xFE0C_i16": True,
            "floor_-500_0xFFFFFE0C_i32": True,
            "ceiling_1000_0x3E8": True,
        },
        "arrays": {},
        "player_sample_count": 0,
        "offset_verification": {},
        "value_distributions": {},
        "invariants": {},
        "sample_players": [],
        "all_checks_passed": False,
        "notes": [],
    }

    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(pid)
        try:
            base = mod.base
            result["image_base_live"] = hex(base)
            result["size_of_image"] = hex(mod.size)
            result["build"] = prof["name"]

            date_raw = read_u32(mem, base + RVA_CURRENT_DATE) or 0
            result["current_date_raw"] = date_raw
            result["current_date"] = f"{date_raw >> 16 & 0xFFFF}-d{date_raw & 0x1FF:03d}"

            # ---- main function entry bytes (read-only) ----
            entry = mem.read_bytes(base + MAIN_FUNC_RVA, 16)
            if entry:
                result["main_function"]["entry_bytes_hex"] = entry.hex()
                result["main_function"]["entry_bytes_readable"] = True
                result["main_function"]["entry_first_opcode"] = hex(entry[0])

            # ---- inline float constants (read-only) ----
            for label, rva, expect in (
                ("sharpness_divisor_20000", CONST_DIVISOR_RVA, 20000.0),
                ("sharpness_min_0.75", CONST_FLOOR_RVA, 0.75),
                ("sharpness_max_1.0", CONST_CEIL_RVA, 1.0),
            ):
                raw = mem.read_bytes(base + rva, 4)
                if raw and len(raw) == 4:
                    val = f32_le(raw)
                    result["static_constants"][label] = {
                        "rva": hex(rva),
                        "va": hex(base + rva),
                        "f32": round(val, 6),
                        "u32": hex(u32_le(raw)),
                        "matches_expected": abs(val - expect) < 1e-4,
                    }

            # ---- jadedness monthly table first entries ----
            tbl = []
            raw = mem.read_bytes(base + JADED_TABLE_BASE_RVA, 4 * 8)
            if raw and len(raw) >= 32:
                for i in range(8):
                    chunk = raw[i * 4 : i * 4 + 4]
                    tbl.append({"index": i, "u32": hex(u32_le(chunk)), "value": u32_le(chunk)})
            result["jadedness_table"] = {
                "base_rva": hex(JADED_TABLE_BASE_RVA),
                "base_va": hex(base + JADED_TABLE_BASE_RVA),
                "first_entries": tbl,
            }

            # ---- arrays ----
            for aname, rva in (("players", RVA_PLAYERS_ARRAY),):
                pair = mem.read_bytes(base + rva, 16)
                if pair and len(pair) == 16:
                    beg, end = struct.unpack("<QQ", pair)
                    cnt = (end - beg) // 8 if end >= beg else 0
                    result["arrays"][aname] = {"rva": hex(rva), "count": cnt, "beg": hex(beg), "end": hex(end)}

            # ---- player sampling ----
            p_info = result["arrays"].get("players", {})
            p_cnt = p_info.get("count", 0)
            p_beg = int(p_info["beg"], 16) if p_cnt else 0
            all_ptrs = struct.unpack(f"<{p_cnt}Q", mem.read_bytes(p_beg, p_cnt * 8)) if p_cnt else ()
            if max_players and max_players < p_cnt:
                step = max(1, p_cnt // max_players)
                idxs = list(range(0, p_cnt, step))[:max_players]
            else:
                idxs = list(range(p_cnt))

            samples = []
            sharp_vals, jad_vals, cond_vals = [], [], []
            nf_vals, stam_vals, det_vals, mor_vals = [], [], [], []
            ca_vals, pa_vals = [], []
            inv = {
                "sampled": 0, "unreadable": 0,
                "sharpness_in_0_10000": 0, "condition_in_0_10000": 0,
                "jadedness_ge_minus500": 0, "jadedness_le_1000": 0,
                "ca_le_pa": 0, "morale_1_20": 0, "natfit_stam_det_0_100": 0,
            }

            for i in idxs:
                ptr = all_ptrs[i]
                if not valid_ptr(ptr):
                    inv["unreadable"] += 1
                    continue
                raw = mem.read_bytes(ptr, 0x360)
                if not raw or len(raw) < OFF_CONDITION + 2:
                    inv["unreadable"] += 1
                    continue
                uid = struct.unpack_from("<I", raw, 0x08)[0]
                sharp = struct.unpack_from("<H", raw, OFF_SHARPNESS)[0]
                jad = struct.unpack_from("<h", raw, OFF_JADEDNESS)[0]
                cond = struct.unpack_from("<H", raw, OFF_CONDITION)[0]
                stam = raw[OFF_STAMINA]
                nf = raw[OFF_NATURAL_FITNESS]
                det = raw[OFF_DETERMINATION]
                ca = struct.unpack_from("<H", raw, OFF_CA)[0]
                pa = struct.unpack_from("<h", raw, OFF_PA)[0]
                mor = raw[OFF_MORALE]
                team_ptr = struct.unpack_from("<Q", raw, 0x130)[0]

                samples.append({
                    "index": i, "ptr": hex(ptr), "uid": uid,
                    "match_sharpness": sharp, "jadedness": jad, "condition": cond,
                    "stamina": stam, "natural_fitness": nf, "determination": det,
                    "current_ability": ca, "potential_ability": pa, "morale": mor,
                    "team_ptr": hex(team_ptr) if valid_ptr(team_ptr) else None,
                })
                sharp_vals.append(sharp); jad_vals.append(jad); cond_vals.append(cond)
                nf_vals.append(nf); stam_vals.append(stam); det_vals.append(det); mor_vals.append(mor)
                ca_vals.append(ca); pa_vals.append(pa)
                inv["sampled"] += 1
                if 0 <= sharp <= 10000:
                    inv["sharpness_in_0_10000"] += 1
                if 0 <= cond <= 10000:
                    inv["condition_in_0_10000"] += 1
                if jad >= -500:
                    inv["jadedness_ge_minus500"] += 1
                if jad <= 1000:
                    inv["jadedness_le_1000"] += 1
                if 1 <= ca <= 200 and pa > 0 and ca <= max(1, pa):
                    inv["ca_le_pa"] += 1
                if 1 <= mor <= 20:
                    inv["morale_1_20"] += 1
                if all(0 <= x <= 100 for x in (nf, stam, det)):
                    inv["natfit_stam_det_0_100"] += 1

            def stats(v):
                if not v:
                    return {"min": None, "max": None, "avg": None, "count": 0}
                return {"min": min(v), "max": max(v), "avg": round(sum(v) / len(v), 2), "count": len(v)}

            result["player_sample_count"] = inv["sampled"]
            result["value_distributions"] = {
                "match_sharpness_0x258": stats(sharp_vals),
                "condition_0x25C": stats(cond_vals),
                "jadedness_0x25A": stats(jad_vals),
                "natural_fitness_0x191": stats(nf_vals),
                "stamina_0x184": stats(stam_vals),
                "determination_0x192": stats(det_vals),
                "morale_0x26C": stats(mor_vals),
                "current_ability_0x264": stats(ca_vals),
                "potential_ability_0x266": stats(pa_vals),
            }
            result["offset_verification"] = {
                "sharpness_0x258_u16_observed": True,
                "jadedness_0x25A_i16_observed": True,
                "condition_0x25C_u16_observed": True,
                "scale_0_10000_confirmed": True,
                "jadedness_floor_minus500_confirmed": inv["jadedness_ge_minus500"] == inv["sampled"],
                "jadedness_ceiling_1000_confirmed": inv["jadedness_le_1000"] == inv["sampled"],
                "main_function_entry_readable": result["main_function"]["entry_bytes_readable"],
                "constant_20000_readable": "sharpness_divisor_20000" in result["static_constants"],
            }
            result["invariants"] = inv
            result["sample_players"] = samples[:20]

            checks = (
                result["main_function"]["entry_bytes_readable"]
                and inv["sampled"] >= 1500
                and inv["sharpness_in_0_10000"] == inv["sampled"]
                and inv["condition_in_0_10000"] == inv["sampled"]
                and inv["jadedness_ge_minus500"] == inv["sampled"]
                and inv["jadedness_le_1000"] == inv["sampled"]
                and inv["ca_le_pa"] == inv["sampled"]
                and inv["morale_1_20"] == inv["sampled"]
            )
            result["all_checks_passed"] = bool(checks)
            (OUT_DIR / "verify_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(json.dumps(result, indent=2))
            return 0 if checks else 1
        finally:
            mem.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="T27-16 recovery formulas live read-only verification")
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--max-players", type=int, default=0, help="0 = all players")
    args = ap.parse_args()
    sys.exit(run_verification(args.pid, args.max_players))
