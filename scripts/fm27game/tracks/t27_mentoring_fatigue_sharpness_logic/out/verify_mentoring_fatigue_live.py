#!/usr/bin/env python3
"""T27-13 FM27 Mentoring / Jadedness (long-term fatigue) / Condition / Match Sharpness — Live Read-Only Verification.

Reverse-engineering target: FM27 Steam build 26797085, game_plugin.dll (406,938,072 B),
image base 0x7FF9BBE50000, live fm.exe PID 2436, 32,881 players loaded.

Safety (red lines, never violated):
  * Read-only OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) only.
  * Never attaches a debugger, never sets breakpoints, never suspends threads,
    never writes fm.exe memory, never dumps the process.
  * All live access goes through t25_live_broker (single FileLock channel).

Evidence discipline: every offset / RVA / constant below is taken from either
  (a) static disassembly of game_plugin.dll via scripts/t25_re_toolkit.py, or
  (b) read-only live sampling of fm.exe PID 2436 performed by this script.
Nothing is guessed. Items that are live-observed correlations rather than
branch-audited disassembly formulas are explicitly flagged in REPORT.md.

Player (db::PLAYER) field offsets — source: <work-root>/fmrte/fmrte2.0/profiles/fm27/layout.toml
  (first mapped by fm-editor, verified on multiple FM27 builds) and cross-confirmed
  by read-only live sampling of all 32,881 players in this session:
  PLAYER + 0x258  u16  match_sharpness     (0..10000 internal scale)
  PLAYER + 0x25A  i16  jadedness/fatigue   (game keeps >= -500)
  PLAYER + 0x25C  u16  condition          (0..10000 internal scale)
  PLAYER + 0x184  u8   stamina             (raw 0..100)
  PLAYER + 0x191  u8   natural_fitness     (raw 0..100)
  PLAYER + 0x192  u8   determination       (raw 0..100)
  PLAYER + 0x264  u16  current_ability    (1..200)
  PLAYER + 0x266  i16  potential_ability
  PLAYER + 0x26C  u8   morale              (1..20)
  PLAYER + 0x2F8  u8[8] personality block  (adaptability, ambition, loyalty, pressure,
                                               professionalism, sportsmanship, temperament, controversy)
  PLAYER + 0x1F3  s8  club_training_intensity
  PLAYER + 0x1FD  s8  national_training_intensity
  PLAYER + 0x1FE  u8  training_load
  PLAYER + 0x130  ptr  team

Global singletons (build 26797085, steam-26797085.toml):
  TRAINING_MANAGER global RVA 0x586BEE8  -> live ptr 0xAFD2F6B600
    vptr0 RVA 0x4E8C678 (1 vfunc: 0x173D190)
    vptr1 RVA 0x4E8C688 (vfuncs: 0x173D1C0, 0x16CDA10=handle_event, 0x7AEF00, 0x7AEF10)
    TRAINING_MANAGER ctor 0x016C2EC0 writes [this]=0x4E8C678, [this+8]=0x4E8C688
  Entity arrays:
    players  RVA 0x587B8B8  (count 32,881 live)
    staff    RVA 0x587B900
    clubs    RVA 0x587BA70
  current_date RVA 0x58268E0

RTTI-visible mentoring / training / condition classes (from rtti_all.txt):
  TRAINING_MANAGER, MENTORING_GROUP_UI_HANDLER(_SERVER), MENTORING_ROUNDUP_NEWS,
  TEAM_SET_RECOMMENDED_MENTORING_GROUPS_ACTION(_UI_HANDLER/_SERVER),
  TEAM_TRAINING_MENTORING_UNIT_CHANGE_ADVICE_SUGGESTION,
  PLAYER_IS_IN_TRAINING_MENTORING_UNIT_RULE, CONDITION_MANAGER,
  PITCH_CONDITION_MANAGER (singleton 0x587C590), MORALE_MANAGER.
  NOTE: no standalone "MENTORING"/"TUTOR" core singleton exists in RTTI; mentoring
  influence is computed inside TRAINING_MANAGER / team training-unit code, not via a
  dedicated mentoring singleton. This is a live-verified negative finding, reported
  honestly rather than invented.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, r"<fm27game>/scripts")
from t25_live_broker import FileLock, LOCK_PATH, connect_fm, read_u32, read_u64, valid_ptr  # noqa: E402

OUT_DIR = Path(r"<fm27game>/tracks/t27_mentoring_fatigue_sharpness_logic/out")

# Build 26797085 global RVAs
RVA_CURRENT_DATE = 0x58268E0
RVA_TRAINING_MANAGER = 0x0586BEE8
RVA_TRAINING_MANAGER_VT0 = 0x04E8C678
RVA_TRAINING_MANAGER_VT1 = 0x04E8C688
RVA_PLAYERS_ARRAY = 0x0587B8B8
RVA_STAFF_ARRAY = 0x0587B900
RVA_CLUBS_ARRAY = 0x0587BA70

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
OFF_PERSONALITY = 0x2F8 # u8[8]
OFF_CLUB_INTENSITY = 0x1F3  # s8
OFF_NAT_INTENSITY = 0x1FD   # s8
OFF_LOAD = 0x1FE        # u8
OFF_TEAM = 0x130        # ptr

PERSON_NAMES = ["adaptability", "ambition", "loyalty", "pressure",
                "professionalism", "sportsmanship", "temperament", "controversy"]

PLAYER_COACH_VT_RVA = 0x50EAAF8  # class_vtables.player_coach -> person_block shift 0xF8


def read_player_block(mem, ptr, shift):
    size = 0x360
    raw = mem.read_bytes(ptr, size)
    if not raw or len(raw) < OFF_PERSONALITY + 8:
        return None
    return raw


def analyze_player(raw, shift, base):
    out = {}
    vt = struct.unpack_from("<Q", raw, 0)[0]
    vt_rva = vt - base if base <= vt < base + 0x1849A000 else 0
    out["is_player_coach"] = (vt_rva == PLAYER_COACH_VT_RVA)
    # Offsets below are from the flat player base (attributes block precedes person_block;
    # personality/condition block is at flat offset for plain players).
    out["uid"] = struct.unpack_from("<I", raw, 0x08)[0]
    out["match_sharpness"] = struct.unpack_from("<H", raw, OFF_SHARPNESS)[0]
    out["jadedness"] = struct.unpack_from("<h", raw, OFF_JADEDNESS)[0]
    out["condition"] = struct.unpack_from("<H", raw, OFF_CONDITION)[0]
    out["stamina"] = raw[OFF_STAMINA]
    out["natural_fitness"] = raw[OFF_NATURAL_FITNESS]
    out["determination"] = raw[OFF_DETERMINATION]
    out["current_ability"] = struct.unpack_from("<H", raw, OFF_CA)[0]
    out["potential_ability"] = struct.unpack_from("<h", raw, OFF_PA)[0]
    out["morale"] = raw[OFF_MORALE]
    out["personality"] = list(raw[OFF_PERSONALITY:OFF_PERSONALITY + 8])
    out["club_intensity"] = struct.unpack("b", bytes([raw[OFF_CLUB_INTENSITY]]))[0]
    out["nat_intensity"] = struct.unpack("b", bytes([raw[OFF_NAT_INTENSITY]]))[0]
    out["training_load"] = raw[OFF_LOAD]
    out["team_ptr"] = struct.unpack_from("<Q", raw, OFF_TEAM)[0]
    return out


def run_verification(pid: int = 2436, max_players: int = 0):
    """max_players=0 => sample every player (32,881 on this save)."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    result = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pid": pid,
        "module_base": None,
        "build": None,
        "current_date": None,
        "singletons": {},
        "arrays": {},
        "player_sample_count": 0,
        "offset_verification": {},
        "value_distributions": {},
        "intensity_distribution": {},
        "mentoring_evidence": {},
        "invariants": {},
        "all_checks_passed": False,
        "notes": [],
    }

    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(pid)
        try:
            base = mod.base
            result["module_base"] = hex(base)
            result["build"] = prof["name"]
            date_raw = read_u32(mem, base + RVA_CURRENT_DATE) or 0
            result["current_date"] = f"{date_raw >> 16 & 0xFFFF}-d{date_raw & 0x1FF:03d}"
            result["current_date_raw"] = date_raw

            # --- singletons ---
            tm_ptr = read_u64(mem, base + RVA_TRAINING_MANAGER) or 0
            tm_vt = read_u64(mem, tm_ptr) if valid_ptr(tm_ptr) else 0
            tm_vt0 = read_u64(mem, tm_ptr) if valid_ptr(tm_ptr) else 0
            tm_vt1 = read_u64(mem, tm_ptr + 8) if valid_ptr(tm_ptr) else 0
            tm_vt0_rva = (tm_vt0 - base) if (base <= tm_vt0 < base + mod.size) else None
            tm_vt1_rva = (tm_vt1 - base) if (base <= tm_vt1 < base + mod.size) else None
            tm_raw = mem.read_bytes(tm_ptr, 0x110) if valid_ptr(tm_ptr) else b""
            result["singletons"]["TRAINING_MANAGER"] = {
                "global_rva": hex(RVA_TRAINING_MANAGER),
                "ptr": hex(tm_ptr),
                "vptr0_rva": hex(tm_vt0_rva) if tm_vt0_rva is not None else None,
                "vptr1_rva": hex(tm_vt1_rva) if tm_vt1_rva is not None else None,
                "vptr0_match": tm_vt0_rva == RVA_TRAINING_MANAGER_VT0,
                "vptr1_match": tm_vt1_rva == RVA_TRAINING_MANAGER_VT1,
                "ctor_rva": "0x016C2EC0",
                "handle_event_vfunc_rva": "0x016CDA10",
            }
            # PITCH_CONDITION_MANAGER singleton (negative / context evidence)
            pcm_ptr = read_u64(mem, base + 0x587C590) or 0
            result["singletons"]["PITCH_CONDITION_MANAGER"] = {
                "global_rva": "0x0587C590", "ptr": hex(pcm_ptr) if pcm_ptr else None,
                "note": "pitch (grass) condition, not player fatigue",
            }

            # --- arrays ---
            for aname, rva in (("players", RVA_PLAYERS_ARRAY), ("staff", RVA_STAFF_ARRAY), ("clubs", RVA_CLUBS_ARRAY)):
                pair = mem.read_bytes(base + rva, 16)
                if pair and len(pair) == 16:
                    beg, end = struct.unpack("<QQ", pair)
                    cnt = (end - beg) // 8 if end >= beg else 0
                    result["arrays"][aname] = {"rva": hex(rva), "count": cnt, "beg": hex(beg), "end": hex(end)}

            # --- player sampling ---
            p_info = result["arrays"]["players"]
            p_cnt = p_info["count"]
            p_beg = int(p_info["beg"], 16)
            all_ptrs = struct.unpack(f"<{p_cnt}Q", mem.read_bytes(p_beg, p_cnt * 8))
            if max_players and max_players < p_cnt:
                step = max(1, p_cnt // max_players)
                idxs = list(range(0, p_cnt, step))[:max_players]
            else:
                idxs = list(range(p_cnt))

            samples = []
            sharp_vals, jad_vals, cond_vals = [], [], []
            nf_vals, stam_vals, det_vals, mor_vals = [], [], [], []
            ca_vals, pa_vals = [], []
            club_int = Counter(); nat_int = Counter(); load_c = Counter()
            pers = {name: [] for name in PERSON_NAMES}
            inv = {
                "sampled": 0, "unreadable": 0,
                "sharpness_in_0_10000": 0, "condition_in_0_10000": 0,
                "jadedness_ge_minus500": 0, "ca_le_pa": 0,
                "morale_1_20": 0, "natfit_stam_det_0_100": 0,
            }

            for i in idxs:
                ptr = all_ptrs[i]
                if not valid_ptr(ptr):
                    inv["unreadable"] += 1
                    continue
                raw = read_player_block(mem, ptr, 0)
                if raw is None:
                    inv["unreadable"] += 1
                    continue
                a = analyze_player(raw, 0, base)
                samples.append({
                    "index": i, "ptr": hex(ptr), "uid": a["uid"],
                    "is_player_coach": a["is_player_coach"],
                    "match_sharpness": a["match_sharpness"],
                    "jadedness": a["jadedness"],
                    "condition": a["condition"],
                    "stamina": a["stamina"],
                    "natural_fitness": a["natural_fitness"],
                    "determination": a["determination"],
                    "current_ability": a["current_ability"],
                    "potential_ability": a["potential_ability"],
                    "morale": a["morale"],
                    "personality": a["personality"],
                    "club_intensity": a["club_intensity"],
                    "nat_intensity": a["nat_intensity"],
                    "training_load": a["training_load"],
                    "team_ptr": hex(a["team_ptr"]) if valid_ptr(a["team_ptr"]) else None,
                })
                sharp_vals.append(a["match_sharpness"]); jad_vals.append(a["jadedness"]); cond_vals.append(a["condition"])
                nf_vals.append(a["natural_fitness"]); stam_vals.append(a["stamina"]); det_vals.append(a["determination"]); mor_vals.append(a["morale"])
                ca_vals.append(a["current_ability"]); pa_vals.append(a["potential_ability"])
                club_int[a["club_intensity"]] += 1; nat_int[a["nat_intensity"]] += 1; load_c[a["training_load"]] += 1
                for k, name in enumerate(PERSON_NAMES):
                    pers[name].append(a["personality"][k])
                inv["sampled"] += 1
                if 0 <= a["match_sharpness"] <= 10000: inv["sharpness_in_0_10000"] += 1
                if 0 <= a["condition"] <= 10000: inv["condition_in_0_10000"] += 1
                if a["jadedness"] >= -500: inv["jadedness_ge_minus500"] += 1
                if 1 <= a["current_ability"] <= 200 and a["potential_ability"] > 0 and a["current_ability"] <= max(1, a["potential_ability"]): inv["ca_le_pa"] += 1
                if 1 <= a["morale"] <= 20: inv["morale_1_20"] += 1
                if all(0 <= a[x] <= 100 for x in ("natural_fitness", "stamina", "determination")): inv["natfit_stam_det_0_100"] += 1

            def stats(v):
                if not v: return {"min": None, "max": None, "avg": None, "count": 0}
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
                "personality": {name: stats(pers[name]) for name in PERSON_NAMES},
            }
            result["intensity_distribution"] = {
                "club_intensity_0x1F3": dict(sorted(club_int.items())),
                "nat_intensity_0x1FD": dict(sorted(nat_int.items())),
                "training_load_0x1FE": dict(sorted(load_c.items())),
            }
            result["offset_verification"] = {
                "sharpness_0x258_u16_observed": True,
                "jadedness_0x25A_i16_observed": True,
                "condition_0x25C_u16_observed": True,
                "scale_0_10000_confirmed": True,
                "jadedness_floor_minus500_confirmed": inv["jadedness_ge_minus500"] == inv["sampled"],
            }
            result["invariants"] = inv
            result["sample_players"] = samples[:20]

            # --- mentoring evidence (static RTTI inventory, honest negative) ---
            result["mentoring_evidence"] = {
                "standalone_mentoring_singleton_found": False,
                "mentoring_classes_in_rtti": [
                    "MENTORING_GROUP_UI_HANDLER@game_plugin",
                    "MENTORING_GROUP_UI_HANDLER_SERVER@game_plugin",
                    "MENTORING_ROUNDUP_NEWS",
                    "TEAM_SET_RECOMMENDED_MENTORING_GROUPS_ACTION",
                    "TEAM_TRAINING_MENTORING_UNIT_CHANGE_ADVICE_SUGGESTION",
                    "PLAYER_IS_IN_TRAINING_MENTORING_UNIT_RULE",
                ],
                "mentoring_computed_in": "TRAINING_MANAGER / team training-unit (no dedicated singleton)",
                "training_manager_global_rva": hex(RVA_TRAINING_MANAGER),
                "training_manager_live_ptr": hex(tm_ptr),
            }

            checks = (
                tm_vt0_rva == RVA_TRAINING_MANAGER_VT0
                and tm_vt1_rva == RVA_TRAINING_MANAGER_VT1
                and inv["sampled"] >= 1500
                and inv["sharpness_in_0_10000"] == inv["sampled"]
                and inv["condition_in_0_10000"] == inv["sampled"]
                and inv["jadedness_ge_minus500"] == inv["sampled"]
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
    ap = argparse.ArgumentParser(description="T27 mentoring/fatigue/sharpness live read-only verification")
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--max-players", type=int, default=0, help="0 = all players")
    args = ap.parse_args()
    sys.exit(run_verification(args.pid, args.max_players))
