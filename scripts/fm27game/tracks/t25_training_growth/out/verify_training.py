#!/usr/bin/env python3
"""T25 Training Growth, Decline & Potential Realization — Live Read-Only Verification & Formula Extractor.

Strictly read-only Win32 memory access (Win32ProcessMemory(pid, read_only=True)) under t25_live_broker.FileLock.
Never attaches a debugger, never sets breakpoints, never writes fm.exe memory, never dumps GBs.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, r"<fm27game>/scripts")
from t25_live_broker import FileLock, LOCK_PATH, connect_fm, decode_fm_date, read_u32, read_u64, valid_ptr
from t25_re_toolkit import PluginToolkit

OUT_DIR = Path(r"<fm27game>/tracks/t25_training_growth/out")
SESSION_IDS_JSON = Path(r"<fm27game>/tracks/t21_plugin_blackbox/out/training_session_ids.json")

# Global RVAs for FM27 Steam build 26797085 (406,938,072 B)
RVA_TRAINING_MANAGER = 0x0586BEE8
RVA_TRAINING_MANAGER_VT0 = 0x04E8C678
RVA_TRAINING_MANAGER_VT1 = 0x04E8C688
RVA_PERSON_PROGRESSION_MANAGER = 0x0587C5D8
RVA_PPM_VT0 = 0x05095118
RVA_PPM_VT1 = 0x05095128
RVA_CAT_ATTR_TABLE = 0x050321B8  # 9 x 19 bytes

UNIT_NAMES = ["goalkeeping", "defending", "midfield", "attacking"]
CAT_NAMES = [
    "cat0_physical",
    "cat1_goalkeeping",
    "cat2_defending_tactical",
    "cat3_defending_technical",
    "cat4_possession_tactical",
    "cat5_possession_technical",
    "cat6_attacking_tactical",
    "cat7_attacking_technical",
    "cat8_set_pieces",
]
SESSION_CAT_NAMES = {
    0: "Tactical Understanding",
    1: "Match Preparation",
    2: "Footballing Development",
    3: "Physical & Recovery",
    4: "Extra-Curricular",
    5: "Match",
}

ATTR_NAMES = {
    0: "pos_GK", 1: "pos_SW", 2: "pos_DL", 3: "pos_DC", 4: "pos_DR",
    5: "pos_DM", 6: "pos_ML", 7: "pos_MC", 8: "pos_MR", 9: "pos_AML",
    10: "pos_AMC", 11: "pos_AMR", 12: "pos_ST", 13: "pos_WBL", 14: "pos_WBR",
    15: "crossing", 16: "dribbling", 17: "finishing", 18: "heading", 19: "long_shots",
    20: "marking", 21: "off_the_ball", 22: "passing", 23: "penalty_taking", 24: "tackling",
    25: "vision", 26: "handling", 27: "aerial_reach", 28: "command_of_area", 29: "communication",
    30: "kicking", 31: "throwing", 32: "anticipation", 33: "decisions", 34: "one_on_ones",
    35: "positioning", 36: "reflexes", 37: "first_touch", 38: "technique", 39: "left_foot",
    40: "right_foot", 41: "flair", 42: "corners", 43: "teamwork", 44: "work_rate",
    45: "long_throws", 46: "eccentricity", 47: "rushing_out", 48: "punching", 49: "acceleration",
    50: "free_kicks", 51: "strength", 52: "stamina", 53: "pace", 54: "jumping_reach",
    55: "leadership", 56: "dirtiness", 57: "balance", 58: "bravery", 59: "consistency",
    60: "aggression", 61: "agility", 62: "important_matches", 63: "injury_proneness",
    64: "versatility", 65: "natural_fitness", 66: "determination", 67: "composure", 68: "concentration",
}


def raw_to_20(raw_u8: int) -> int:
    """Exact FM27 game_plugin scaling: clamp((raw_i8 * 0x6667 + 0xCCCE) >> 17, 1, 20)."""
    v = raw_u8 if raw_u8 < 128 else raw_u8 - 256
    t = v * 0x6667 + 0xCCCE
    # signed arithmetic shift by 17 with C truncation toward zero
    q = int(t / (1 << 17))
    return max(1, min(20, q))


def compute_age_milestones(
    is_gk: bool,
    strength: int,
    nat_fit: int,
    det: int,
    inj_prone: int,
    ambition: int,
    prof: int,
    ca: int,
    uid: int,
    height_cm: int,
) -> dict:
    """Reconstructed 0x0166BF10 age milestone model."""
    peak_start = 26 + (2 if is_gk else 0)
    peak_end = 33 + (det // 10) + (2 if is_gk else 0)
    decline_start = 31 - (inj_prone // 10)
    longevity_extra = (nat_fit + strength + prof) // 22
    if height_cm < 178 and det < 16:
        longevity_extra -= 1

    ratio = strength / (ca / 20.0 + 6.0)
    if det >= 18 and nat_fit >= 18 and prof >= 18 and (det == 20 or nat_fit == 20 or prof == 20):
        delta = (uid % 2) + 1
        decline_start += delta
        peak_start |= 1
        longevity_extra += 1
        peak_end += 1
    elif det <= 15 and prof <= 15 and ratio < 1.15 and not is_gk:
        if prof >= 14 and det >= 14 and ratio >= 0.9:
            decline_start += 1
            longevity_extra += 1
        elif (det < 6 and prof < 6) or ambition < 5:
            peak_end -= 2
            decline_start -= 2
            longevity_extra -= 2
        elif (det < 8 and prof < 8) or ambition < 7 or (det <= 9 and prof <= 9 and ratio <= 0.75):
            peak_end -= 1
            decline_start -= 1
            longevity_extra -= 1
    else:
        decline_start += 1
        longevity_extra += 1
        peak_end += 1

    if strength >= 18:
        longevity_extra += 1
        decline_start += 1

    longevity_extra = max(1, min(4, longevity_extra))
    return {
        "peak_start": peak_start,
        "peak_end": peak_end,
        "decline_start": decline_start,
        "longevity_extra": longevity_extra,
    }


def extract_static_cat_table() -> list[dict]:
    tk = PluginToolkit()
    try:
        raw = tk.read_rva(RVA_CAT_ATTR_TABLE, 9 * 19)
        rows = []
        for cat in range(9):
            chunk = raw[cat * 19 : (cat + 1) * 19]
            cnt = chunk[0]
            idxs = [struct.unpack("b", bytes([b]))[0] for b in chunk[1 : 1 + cnt]]
            rows.append({
                "category_index": cat,
                "category_name": CAT_NAMES[cat],
                "gk_only": cat == 1,
                "count": cnt,
                "attr_indices": idxs,
                "attr_names": [ATTR_NAMES.get(i, f"idx_{i}") for i in idxs],
            })
        return rows
    finally:
        tk.close()


def run_verification(pid: int = 2436, max_players: int = 500):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    id_to_name = json.loads(SESSION_IDS_JSON.read_text(encoding="utf-8"))["table"]
    cat_table = extract_static_cat_table()

    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(pid)
        try:
            base = mod.base
            date_raw = read_u32(mem, base + int(prof["current_date"])) or 0
            cur_year = (date_raw >> 16) & 0xFFFF
            cur_doy = date_raw & 0x1FF

            # 1. Verify TRAINING_MANAGER & PERSON_PROGRESSION_MANAGER singletons
            tm_ptr = read_u64(mem, base + RVA_TRAINING_MANAGER) or 0
            tm_vt0 = (read_u64(mem, tm_ptr) - base) if valid_ptr(tm_ptr) else 0
            tm_vt1 = (read_u64(mem, tm_ptr + 8) - base) if valid_ptr(tm_ptr) else 0
            tm_raw = mem.read_bytes(tm_ptr, 0x110)

            tm_week_counter = struct.unpack_from("<I", tm_raw, 0x18)[0]
            sess_beg, sess_end, sess_cap = struct.unpack_from("<QQQ", tm_raw, 0x68)
            n_sessions = (sess_end - sess_beg) // 8 if sess_end >= sess_beg else 0
            umap_size = struct.unpack_from("<Q", tm_raw, 0xA0)[0]
            umap_mask = struct.unpack_from("<Q", tm_raw, 0xC0)[0]
            vec_e8_beg, vec_e8_end = struct.unpack_from("<QQ", tm_raw, 0xE8)
            n_vec_e8 = (vec_e8_end - vec_e8_beg) // 8 if vec_e8_end >= vec_e8_beg else 0

            ppm_ptr = read_u64(mem, base + RVA_PERSON_PROGRESSION_MANAGER) or 0
            ppm_vt0 = (read_u64(mem, ppm_ptr) - base) if valid_ptr(ppm_ptr) else 0
            ppm_vt1 = (read_u64(mem, ppm_ptr + 8) - base) if valid_ptr(ppm_ptr) else 0

            # 2. Extract all 59 live TRAINING_SESSION structs from TM+0x68
            sessions_live = []
            if n_sessions > 0 and n_sessions <= 128 and valid_ptr(sess_beg):
                sptrs = struct.unpack(f"<{n_sessions}Q", mem.read_bytes(sess_beg, n_sessions * 8))
                for idx, sp in enumerate(sptrs):
                    if not valid_ptr(sp):
                        continue
                    sraw = mem.read_bytes(sp, 0x100)
                    if not sraw or len(sraw) < 0x100:
                        continue
                    f36 = struct.unpack_from("<36f", sraw, 0x00)
                    unit_weights = {}
                    for u_i, uname in enumerate(UNIT_NAMES):
                        w = [round(f36[u_i * 9 + c], 4) for c in range(9)]
                        if any(abs(x) > 1e-6 for x in w):
                            unit_weights[uname] = {CAT_NAMES[c]: w[c] for c in range(9) if abs(w[c]) > 1e-6}

                    # 4 std::vector<uint8> at +0x90, +0xA8, +0xC0, +0xD8
                    unit_attrs = {}
                    for u_i, uname in enumerate(UNIT_NAMES):
                        ab, ae = struct.unpack_from("<QQ", sraw, 0x90 + u_i * 0x18)
                        cnt = ae - ab if (valid_ptr(ab) and ae >= ab and (ae - ab) <= 69) else 0
                        if cnt > 0:
                            abytes = mem.read_bytes(ab, cnt) or b""
                            unit_attrs[uname] = [ATTR_NAMES.get(b, f"idx_{b}") for b in abytes]

                    cond, inj, fat, sharp, happ, ign_lim = struct.unpack_from("<bbbbbB", sraw, 0xF0)
                    sess_id, cat_id, max_per_wk = struct.unpack_from("<HHH", sraw, 0xFA)
                    sessions_live.append({
                        "index": idx,
                        "ptr": hex(sp),
                        "session_id": sess_id,
                        "name": id_to_name.get(str(sess_id), f"Unknown_{sess_id}"),
                        "category_id": cat_id,
                        "category_name": SESSION_CAT_NAMES.get(cat_id, f"Cat_{cat_id}"),
                        "max_sessions_per_week": max_per_wk,
                        "condition": cond,
                        "injuries": inj,
                        "fatigue": fat,
                        "sharpness": sharp,
                        "happiness": happ,
                        "ignores_category_limits": bool(ign_lim),
                        "unit_category_weights": unit_weights,
                        "unit_target_attributes": unit_attrs,
                    })

            # 3. Sample 500 live players and verify training/growth/decline fields
            p_beg, p_end = struct.unpack("<QQ", mem.read_bytes(base + int(prof["arrays"]["players"]), 16))
            p_cnt = (p_end - p_beg) // 8
            all_ptrs = struct.unpack(f"<{p_cnt}Q", mem.read_bytes(p_beg, p_cnt * 8))
            step = max(1, p_cnt // max_players)
            sampled_idxs = list(range(0, p_cnt, step))[:max_players]
            pc_vt = int(prof["class_vtables"]["player_coach"])

            age_buckets = defaultdict(lambda: {"count": 0, "sum_ca_delta_12m": 0, "pos_12m": 0, "neg_12m": 0, "sum_ca": 0, "sum_pa": 0})
            invariants = {
                "sampled": 0,
                "ca_le_pa": 0,
                "peak_ca_ge_ca": 0,
                "has_monthly_deltas": 0,
                "has_nonzero_cats": 0,
                "has_individual_focus_ptr": 0,
                "has_oop_training_ptr": 0,
                "has_fam_ptr_100": 0,
                "week_matches_tm": 0,
                "has_pressure_or_prof_xp": 0,
            }
            sample_players_detail = []
            gk_milestones = []
            outfield_milestones = []

            for idx in sampled_idxs:
                ptr = all_ptrs[idx]
                if not valid_ptr(ptr):
                    continue
                raw = mem.read_bytes(ptr, 0x420)
                if not raw or len(raw) < 0x350:
                    continue
                vt = struct.unpack_from("<Q", raw, 0)[0]
                vt_rva = vt - base if base <= vt < base + mod.size else 0
                is_pc = (vt_rva == pc_vt)
                shift = 0xF8 if is_pc else 0  # person_block shift from layout.toml

                ca = struct.unpack_from("<H", raw, 0x264)[0]
                pa = struct.unpack_from("<h", raw, 0x266)[0]
                peak_ca = raw[0x26A]
                if ca == 0 or pa <= 0 or pa > 200 or ca > 200:
                    continue

                dob_doy = struct.unpack_from("<H", raw, 0x310 + shift)[0] & 0x1FF
                dob_yr = struct.unpack_from("<H", raw, 0x312 + shift)[0]
                if dob_yr < 1960 or dob_yr > cur_year:
                    continue
                age = cur_year - dob_yr - (1 if cur_doy < dob_doy else 0)

                uid = struct.unpack_from("<I", raw, 0x294 + shift)[0]
                height_cm = struct.unpack_from("<H", raw, 0x22E)[0]
                gk_rating = raw[0x150]
                is_gk = gk_rating >= 15

                # Personality (adapt, amb, loy, pres, prof, sport, temp, contr)
                pers = list(raw[0x2F8 + shift : 0x300 + shift])
                ambition, pressure, prof_attr = pers[1], pers[3], pers[4]
                strength = raw_to_20(raw[0x183])
                inj_prone = raw_to_20(raw[0x18F])
                nat_fit = raw_to_20(raw[0x191])
                det = raw_to_20(raw[0x192])

                # Monthly CA delta ring buffer (+0x220..+0x22D)
                delta_cnt = raw[0x220]
                deltas_12 = [struct.unpack("b", bytes([b]))[0] for b in raw[0x221:0x22D]]
                delta_ring_idx = raw[0x22D]
                active_deltas = deltas_12[: min(12, delta_cnt)]
                sum_12m = sum(active_deltas)

                # Training fields
                last_wk = struct.unpack_from("<I", raw, 0x1C8)[0]
                pres_xp = struct.unpack_from("<H", raw, 0x1E6)[0]
                prof_xp = struct.unpack_from("<H", raw, 0x1E8)[0]
                club_int = struct.unpack("b", bytes([raw[0x1F3]]))[0]
                cats_9 = [struct.unpack("b", bytes([b]))[0] for b in raw[0x1F4:0x1FD]]
                nat_int = struct.unpack("b", bytes([raw[0x1FD]]))[0]
                load_cnt = raw[0x1FE]
                ind_focus_ptr = struct.unpack_from("<Q", raw, 0x198)[0]
                oop_ptr = struct.unpack_from("<Q", raw, 0x1A0)[0]
                fam_ptr = struct.unpack_from("<Q", raw, 0x100)[0]

                ind_focus_val = None
                if valid_ptr(ind_focus_ptr):
                    ib = mem.read_bytes(ind_focus_ptr, 8)
                    if ib and len(ib) == 8:
                        ind_focus_val = struct.unpack("b", bytes([ib[6]]))[0]

                invariants["sampled"] += 1
                if ca <= pa:
                    invariants["ca_le_pa"] += 1
                if peak_ca >= ca:
                    invariants["peak_ca_ge_ca"] += 1
                if delta_cnt > 0:
                    invariants["has_monthly_deltas"] += 1
                if any(c != 0 for c in cats_9):
                    invariants["has_nonzero_cats"] += 1
                if valid_ptr(ind_focus_ptr):
                    invariants["has_individual_focus_ptr"] += 1
                if valid_ptr(oop_ptr):
                    invariants["has_oop_training_ptr"] += 1
                if valid_ptr(fam_ptr):
                    invariants["has_fam_ptr_100"] += 1
                if last_wk == tm_week_counter or abs(tm_week_counter - last_wk) <= 5:
                    invariants["week_matches_tm"] += 1
                if pres_xp > 0 or prof_xp > 0:
                    invariants["has_pressure_or_prof_xp"] += 1

                if age <= 20:
                    bname = "15-20"
                elif age <= 25:
                    bname = "21-25"
                elif age <= 29:
                    bname = "26-29"
                elif age <= 33:
                    bname = "30-33"
                else:
                    bname = "34+"
                b = age_buckets[bname]
                b["count"] += 1
                b["sum_ca_delta_12m"] += sum_12m
                b["sum_ca"] += ca
                b["sum_pa"] += pa
                if sum_12m > 0:
                    b["pos_12m"] += 1
                elif sum_12m < 0:
                    b["neg_12m"] += 1

                ms = compute_age_milestones(is_gk, strength, nat_fit, det, inj_prone, ambition, prof_attr, ca, uid, height_cm)
                (gk_milestones if is_gk else outfield_milestones).append(ms)

                if len(sample_players_detail) < 12 and delta_cnt >= 6:
                    sample_players_detail.append({
                        "uid": uid,
                        "ptr": hex(ptr),
                        "age": age,
                        "is_gk": is_gk,
                        "ca": ca,
                        "pa": pa,
                        "peak_ca": peak_ca,
                        "delta_count": delta_cnt,
                        "delta_ring_idx": delta_ring_idx,
                        "monthly_ca_deltas_12m": active_deltas,
                        "sum_12m": sum_12m,
                        "last_processed_week": last_wk,
                        "pressure_xp": pres_xp,
                        "prof_xp": prof_xp,
                        "club_intensity": club_int,
                        "training_categories_9": cats_9,
                        "individual_focus": ind_focus_val,
                        "milestones": ms,
                    })

            age_summary = {}
            for k in ("15-20", "21-25", "26-29", "30-33", "34+"):
                b = age_buckets[k]
                c = max(1, b["count"])
                age_summary[k] = {
                    "count": b["count"],
                    "avg_ca": round(b["sum_ca"] / c, 2),
                    "avg_pa": round(b["sum_pa"] / c, 2),
                    "avg_12m_ca_delta": round(b["sum_ca_delta_12m"] / c, 2),
                    "pct_growing": round(100.0 * b["pos_12m"] / c, 1),
                    "pct_declining": round(100.0 * b["neg_12m"] / c, 1),
                }

            def avg_ms(lst):
                if not lst:
                    return {}
                return {k: round(sum(x[k] for x in lst) / len(lst), 2) for k in lst[0]}

            verify_result = {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "pid": pid,
                "build": prof["name"],
                "module_base": hex(base),
                "current_date": decode_fm_date(date_raw),
                "singletons": {
                    "TRAINING_MANAGER": {
                        "global_rva": hex(RVA_TRAINING_MANAGER),
                        "ptr": hex(tm_ptr),
                        "vt0_rva": hex(tm_vt0),
                        "vt1_rva": hex(tm_vt1),
                        "vt_match": (tm_vt0 == RVA_TRAINING_MANAGER_VT0 and tm_vt1 == RVA_TRAINING_MANAGER_VT1),
                        "week_counter_0x18": tm_week_counter,
                        "sessions_vector_0x68_count": n_sessions,
                        "unordered_map_0xA0_size": umap_size,
                        "unordered_map_0xC0_mask": hex(umap_mask),
                        "schedule_templates_0xE8_count": n_vec_e8,
                    },
                    "PERSON_PROGRESSION_MANAGER": {
                        "global_rva": hex(RVA_PERSON_PROGRESSION_MANAGER),
                        "ptr": hex(ppm_ptr),
                        "vt0_rva": hex(ppm_vt0),
                        "vt1_rva": hex(ppm_vt1),
                        "vt_match": (ppm_vt0 == RVA_PPM_VT0 and ppm_vt1 == RVA_PPM_VT1),
                    },
                },
                "sessions_live_count": len(sessions_live),
                "sessions_nonzero_weight_count": sum(1 for s in sessions_live if s["unit_category_weights"]),
                "player_invariants": invariants,
                "age_curve_empirical_12m": age_summary,
                "age_milestones_model_avg": {
                    "outfield": avg_ms(outfield_milestones),
                    "goalkeeper": avg_ms(gk_milestones),
                },
                "sample_players": sample_players_detail,
                "all_checks_passed": (
                    tm_vt0 == RVA_TRAINING_MANAGER_VT0
                    and ppm_vt0 == RVA_PPM_VT0
                    and n_sessions == 59
                    and invariants["sampled"] >= 400
                    and invariants["ca_le_pa"] == invariants["sampled"]
                    and invariants["peak_ca_ge_ca"] == invariants["sampled"]
                    and age_summary["15-20"]["avg_12m_ca_delta"] > 0
                    and age_summary["34+"]["avg_12m_ca_delta"] < 0
                ),
            }

            # Save verify_result.json
            (OUT_DIR / "verify_result.json").write_text(json.dumps(verify_result, indent=2), encoding="utf-8")

            # Save comprehensive training_formulas.json
            formulas_doc = {
                "build": "FM27 Steam build 26797085 (406,938,072 B)",
                "rva_map": {
                    "TRAINING_MANAGER_global": hex(RVA_TRAINING_MANAGER),
                    "TRAINING_MANAGER_vt0": hex(RVA_TRAINING_MANAGER_VT0),
                    "TRAINING_MANAGER_vt1": hex(RVA_TRAINING_MANAGER_VT1),
                    "TRAINING_MANAGER_ctor": "0x016C2EC0",
                    "TRAINING_MANAGER_dtor": "0x016C4770",
                    "TRAINING_MANAGER_handle_event": "0x016CDA10",
                    "TRAINING_MANAGER_handle_mitg": "0x016CE030",
                    "TRAINING_MANAGER_accumulate_player_training": "0x016DB2A0",
                    "TRAINING_MANAGER_parse_training_sessions_jsb": "0x016ECDE0",
                    "TRAINING_MANAGER_session_name_to_id_62": "0x016F25A0",
                    "TRAINING_MANAGER_record_serializer": "0x0172F5E0",
                    "PERSON_PROGRESSION_MANAGER_global": hex(RVA_PERSON_PROGRESSION_MANAGER),
                    "PERSON_PROGRESSION_MANAGER_vt0": hex(RVA_PPM_VT0),
                    "PERSON_PROGRESSION_MANAGER_vt1": hex(RVA_PPM_VT1),
                    "PERSON_PROGRESSION_MANAGER_handle_event_mitg": "0x03774280",
                    "PERSON_PROGRESSION_MANAGER_dispatch_players": "0x03775200",
                    "PERSON_PROGRESSION_MANAGER_late_bloomer_check": "0x037757A0",
                    "PERSON_PROGRESSION_MANAGER_core_player_progression_69KB": "0x03775D70",
                    "PERSON_PROGRESSION_MANAGER_staff_progression_22KB": "0x0378C0E0",
                    "PLAYER_compute_age_milestones": "0x0166BF10",
                    "PLAYER_aggregate_9cat_training_emphasis": "0x02ECDD80",
                    "STATIC_9cat_attribute_table": hex(RVA_CAT_ATTR_TABLE),
                    "PLAYER_compute_position_attr_weights": "0x017581E0",
                    "PLAYER_compute_rca_delta_cost": "0x0176DD40",
                    "CLUB_get_training_facilities": "0x01130540",
                    "CLUB_get_youth_facilities": "0x0112C500",
                    "T23H_old_0x01407A80_relocated": "0x01450290",
                },
                "age_milestones_formula_0x0166BF10": {
                    "base_peak_start": {"outfield": 26, "goalkeeper": 28},
                    "base_peak_end": "33 + floor(determination / 10) + (2 if is_gk else 0)",
                    "base_decline_start": "31 - floor(injury_proneness / 10)",
                    "base_longevity_extra": "clamp(floor((natural_fitness + strength + professionalism) / 22) + adjustments, 1, 4)",
                    "ironman_bonus": "det>=18 && nat_fit>=18 && prof>=18 && any==20 -> decline_start += (uid%2)+1, peak_end += 1, longevity_extra += 1",
                    "early_decline_penalties": {
                        "severe_minus_2y": "(det < 6 && prof < 6) || ambition < 5",
                        "moderate_minus_1y": "(det < 8 && prof < 8) || ambition < 7 || (det <= 9 && prof <= 9 && strength/(CA/20+6) <= 0.75)",
                    },
                    "late_bloomer_trigger_0x037757A0": "age >= (31 if is_gk else 29) && (amb>14 || prof>14 || det>=15) && amb>=10 && prof>=10 && det>=10 && (amb+prof+det)>=36 && CA < PA - 5",
                },
                "ca_pa_caps_and_attenuation_0x03775D70": {
                    "low_personality_pa_caps": {
                        "prof==1 && amb==1": "0.60 * PA",
                        "prof==1 || amb==1": "0.70 * PA",
                        "prof==2 || amb==2": "0.80 * PA",
                        "prof==3 || amb==3": "0.90 * PA (0x04DFD068 = 0.9f)",
                    },
                    "tier_pa_caps_switch": [0.70, 0.75, 0.85, 0.95],
                    "quadratic_pa_soft_floor": "max(base + 10, min(PA - 80, PA * (1.0 - PA / 900.0)))",
                    "facilities_ca_threshold": "110 + training_facilities; PA>=125 && facilities<17 restricts PA realization",
                    "rca_to_ca_scale": "4.0f * sum(delta[i] * weight[i])",
                    "ca_budget_attr_scaling": "scale = max(0.2f, ca_delta / rca_delta) with stochastic rounding",
                    "final_ca_clamp": "clamp(old_CA + final_delta, 1, PA); peak_CA = max(peak_CA, new_CA)",
                },
                "intensity_and_focus_multipliers": {
                    "club_intensity_0_half": {"flat_add": 3, "mult": 1.5},
                    "club_intensity_1_normal": {"flat_add": 6, "mult": 2.0},
                    "club_intensity_2_double": {"flat_add": 8, "mult": 3.0},
                    "multi_focus_dilution": "eff_mult = 1.0 + (mult - 1.0) * sqrt(3.0 / num_focused_attrs)",
                    "pitch_load_multiplier": "min(2.0f, 0.75f + 0.0625f * player[0x1FE])",
                },
                "personality_xp_thresholds": {
                    "pressure_xp_offset": "0x1E6 (u16)",
                    "pressure_levelup_threshold": "1250 + 50 * current_pressure",
                    "prof_xp_offset": "0x1E8 (u16)",
                    "prof_levelup_threshold": "3750 + (100 or 150) * current_prof",
                },
                "nine_category_attribute_table_0x050321B8": cat_table,
                "training_session_name_to_id_62": id_to_name,
                "live_training_sessions_59": sessions_live,
            }
            (OUT_DIR / "training_formulas.json").write_text(json.dumps(formulas_doc, indent=2), encoding="utf-8")
            print(json.dumps(verify_result, indent=2))
            return 0 if verify_result["all_checks_passed"] else 1
        finally:
            mem.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--max-players", type=int, default=500)
    args = ap.parse_args()
    sys.exit(run_verification(args.pid, args.max_players))
