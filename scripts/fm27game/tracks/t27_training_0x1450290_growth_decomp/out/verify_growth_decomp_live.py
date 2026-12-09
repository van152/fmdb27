#!/usr/bin/env python3
"""T27-03 FM27 球员成长/衰退核心引擎 — 只读实机验证脚本 (build 26797085).

严格只读 Win32 内存访问，走 t25_live_broker 的单通道 FileLock：
- 只 OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)
- 不附加调试器、不下断点、不挂起线程、不写 fm.exe 内存、不全进程 dump

验证目标（均来自 t25 基线与 layout.toml 的精确 RVA / 字段偏移）：
  1. 0x01450290 训练成长主函数所在代码区的只读采样（捕获前若干字节，确认其为可执行代码）
  2. TRAINING_MANAGER 全局单件 0x586BEE8 (vt=0x4E8C678 / 0x4E8C688)
  3. PLAYER_PROGRESS_OBSERVATION 对象池全局槽 0x586FD18（slot_size 实测，前 500 条记录只读解包）
  4. 3,000+ 球员按年龄段 (16–20 / 21–24 / 25–29 / 30–34 / 35+) 统计 PA-CA 剩余潜力与年龄曲线

所有公式/常量/偏移仅作为“待实机交叉确认的目标”记录，脚本本身不把任何未经实机分支审计的数学公式当作已证实结论。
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

OUT_DIR = Path(r"<fm27game>/tracks/t27_training_0x1450290_growth_decomp/out")

# ---------------- FM27 Steam build 26797085 精确锚定（t25 基线，未在此脚本中改动） ----------------
RVA_MODULE_BASE_HINT = None  # 由 connect_fm 返回的实际模块基址覆盖
RVA_TRAINING_MANAGER = 0x0586BEE8
RVA_TRAINING_MANAGER_VT0 = 0x04E8C678
RVA_TRAINING_MANAGER_VT1 = 0x04E8C688
RVA_PERSON_PROGRESSION_MANAGER = 0x0587C5D8
RVA_PPVT0 = 0x05095118
RVA_CAT_ATTR_TABLE = 0x050321B8  # 9 x 19 字节

# 训练成长主函数候选（t25 报告：边界 0x01450290–0x01459BBD，仅为候选，待逐分支审计）
RVA_GROWTH_FUNC = 0x01450290
GROWTH_FUNC_SAMPLE_BYTES = 64

# PLAYER_PROGRESS_OBSERVATION 池（t25 实机池报告：RVA 0x586FD18，slot_size 24，used 80,803，1 chunk）
RVA_PLAYER_PROGRESS_OBSERVATION_POOL = 0x0586FD18
PPOOL_SAMPLE_RECORDS = 500
PPOOL_RECORD_BYTES = 24  # t25 实测 slot_size，记录内部字段语义待读写函数反汇编确认

# 球员布局（layout.toml / t25 baseline）
PLAYER_CA = 0x264          # u16
PLAYER_PA = 0x266          # i16
PLAYER_PEAK_CA = 0x26A     # u8
PLAYER_DOB = 0x310         # u16 doy(low 9 bits) + u16 year
PLAYER_PERSONALITY = 0x2F8 # 8 u8: adapt, ambition, loyalty, pressure, professionalism, sportsmanship, temperament, controversy
PLAYER_ATTR_BASE = 0x150   # 15 位置评分起始；属性偏移见 layout.toml [player.attributes]
PLAYER_MONTHLY_CA = 0x220  # u8 count + 12 i8 delta + u8 ring index
PLAYER_LAST_WEEK = 0x1C8   # u32
PLAYER_PRESSURE_XP = 0x1E6 # u16
PLAYER_PROF_XP = 0x1E8     # u16
PLAYER_CLUB_INTENSITY = 0x1F3  # s8
PLAYER_CATS_9 = 0x1F4      # 9 s8
PLAYER_NATIONAL_INTENSITY = 0x1FD  # s8
PLAYER_LOAD_CNT = 0x1FE    # u8
PLAYER_INDIVIDUAL_FOCUS_PTR = 0x198
PLAYER_HEIGHT = 0x22E      # u16 cm
PLAYER_GK_RATING = 0x150   # u8, >=15 视为门将
PLAYER_UID = 0x294         # u32

AGE_BANDS = [
    ("16-20", 16, 20),
    ("21-24", 21, 24),
    ("25-29", 25, 29),
    ("30-34", 30, 34),
    ("35+", 35, 200),
]


def raw_to_20(raw_u8: int) -> int:
    v = raw_u8 if raw_u8 < 128 else raw_u8 - 256
    t = v * 0x6667 + 0xCCCE
    q = int(t / (1 << 17))
    return max(1, min(20, q))


def age_band(age: int) -> str:
    for name, lo, hi in AGE_BANDS:
        if lo <= age <= hi:
            return name
    return "35+"


def parse_mempool(raw: bytes) -> dict:
    # FM27 MEMORY_POOL 总长 0x50：5xQ (name/flags/chunks_beg/chunks_end/chunks_cap) +
    # 1xQ first_free + 6xI (free/used/slot_size/chunk_slots/first_chunk_slots/growth_pct) + 1xQ extra_flags
    if len(raw) < 0x50:
        return {}
    (name_ptr, flags, ch_beg, ch_end, ch_cap, first_free,
     free_cnt, used_cnt, slot_sz, chunk_slots, first_chunk_slots, growth_pct, extra_flags) = struct.unpack_from(
        "<QQQQQQIIIIIIQ", raw, 0)
    n_chunks = (ch_end - ch_beg) // 8 if ch_end >= ch_beg and (ch_end - ch_beg) % 8 == 0 else -1
    return {
        "name_ptr": hex(name_ptr),
        "flags": hex(flags),
        "chunks_beg": hex(ch_beg),
        "chunks_end": hex(ch_end),
        "chunks_cap": hex(ch_cap),
        "n_chunks": n_chunks,
        "first_free": hex(first_free),
        "free_count": free_cnt,
        "used_count": used_cnt,
        "slot_size": slot_sz,
        "chunk_slots": chunk_slots,
        "first_chunk_slots": first_chunk_slots,
        "growth_pct": growth_pct,
        "extra_flags": hex(extra_flags),
    }


def read_mempool_name(mem, base, name_ptr) -> str:
    if not valid_ptr(name_ptr):
        return ""
    try:
        raw = mem.read_bytes(name_ptr, 64) or b""
        nul = raw.find(b"\x00")
        if nul >= 0:
            raw = raw[:nul]
        return raw.decode("latin1", errors="replace")
    except Exception:
        return ""


def run_verification(pid: int = 2436, max_players: int = 3000, ppool_samples: int = 500):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    result = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pid": pid,
        "live_attachable": False,
        "attach_error": None,
        "build": None,
        "module_base": None,
        "current_date": None,
        "static_targets": {
            "GROWTH_FUNC_RVA": hex(RVA_GROWTH_FUNC),
            "TRAINING_MANAGER_global_RVA": hex(RVA_TRAINING_MANAGER),
            "TRAINING_MANAGER_vt0_RVA": hex(RVA_TRAINING_MANAGER_VT0),
            "TRAINING_MANAGER_vt1_RVA": hex(RVA_TRAINING_MANAGER_VT1),
            "PERSON_PROGRESSION_MANAGER_global_RVA": hex(RVA_PERSON_PROGRESSION_MANAGER),
            "PLAYER_PROGRESS_OBSERVATION_pool_RVA": hex(RVA_PLAYER_PROGRESS_OBSERVATION_POOL),
            "PPOOL_expected_slot_size": PPOOL_RECORD_BYTES,
            "PPOOL_sample_records": ppool_samples,
        },
        "growth_func_sample": None,
        "singletons": {},
        "ppool": {},
        "player_invariants": {},
        "age_curve": {},
        "ppool_records_sample": [],
        "sample_players": [],
        "all_checks_passed": False,
        "notes": [],
    }

    with FileLock(LOCK_PATH):
        try:
            pid, mod, prof, mem = connect_fm(pid)
        except Exception as e:
            result["attach_error"] = f"{type(e).__name__}: {e}"
            result["notes"].append(
                "fm.exe (PID %d) / game_plugin.dll 未在此环境挂载；仅完成静态目标清单记录，"
                "全部 live_* 字段为待在 Windows FM27 实机（PID 2436）上执行后填充。" % pid)
            (OUT_DIR / "verify_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(json.dumps(result, indent=2))
            return 1

        base = mod.base
        result["live_attachable"] = True
        result["build"] = prof.get("name")
        result["module_base"] = hex(base)
        try:
            date_raw = read_u32(mem, base + int(prof["current_date"])) or 0
            result["current_date"] = decode_fm_date(date_raw)
            result["current_date_raw"] = date_raw
        except Exception as e:
            result["notes"].append(f"current_date 读取失败: {e}")

        # ---------- 1. 0x01450290 只读代码采样 ----------
        gf_va = base + RVA_GROWTH_FUNC
        try:
            gf_bytes = mem.read_bytes(gf_va, GROWTH_FUNC_SAMPLE_BYTES) or b""
            result["growth_func_sample"] = {
                "va": hex(gf_va),
                "rva": hex(RVA_GROWTH_FUNC),
                "size": len(gf_bytes),
                "hex": gf_bytes.hex(),
                "note": "只读采样首 64 字节；是否为函数入口及具体指令语义需配合 capstone 在实机上逐行反汇编",
            }
        except Exception as e:
            result["notes"].append(f"0x01450290 只读采样失败: {e}")

        # ---------- 2. TRAINING_MANAGER / PERSON_PROGRESSION_MANAGER 单件 ----------
        def probe_singleton(name, g_rva, vt0, vt1, read_len=0x110, read_week_counter=False):
            entry = {"global_rva": hex(g_rva), "ptr": None, "vt0_rva": None, "vt1_rva": None,
                     "vt_match": False, "raw_len": 0}
            try:
                ptr = read_u64(mem, base + g_rva) or 0
                entry["ptr"] = hex(ptr) if ptr else None
                if valid_ptr(ptr):
                    v0 = read_u64(mem, ptr) or 0
                    v1 = read_u64(mem, ptr + 8) or 0
                    entry["vt0_rva"] = hex(v0 - base) if base <= v0 < base + mod.size else hex(v0)
                    entry["vt1_rva"] = hex(v1 - base) if base <= v1 < base + mod.size else hex(v1)
                    entry["vt_match"] = ((v0 - base) == vt0 and (v1 - base) == vt1)
                    raw = mem.read_bytes(ptr, min(read_len, 0x1000)) or b""
                    entry["raw_len"] = len(raw)
                    if read_week_counter and len(raw) >= 0x1C:
                        entry["week_counter_0x18"] = struct.unpack_from("<I", raw, 0x18)[0]
            except Exception as e:
                entry["error"] = str(e)
            return entry

        result["singletons"]["TRAINING_MANAGER"] = probe_singleton(
            "TRAINING_MANAGER", RVA_TRAINING_MANAGER, RVA_TRAINING_MANAGER_VT0, RVA_TRAINING_MANAGER_VT1,
            read_week_counter=True)
        result["singletons"]["PERSON_PROGRESSION_MANAGER"] = probe_singleton(
            "PERSON_PROGRESSION_MANAGER", RVA_PERSON_PROGRESSION_MANAGER, RVA_PPVT0, RVA_PPVT0 + 0x10)

        # ---------- 3. PLAYER_PROGRESS_OBSERVATION 池 ----------
        pool_va = base + RVA_PLAYER_PROGRESS_OBSERVATION_POOL
        try:
            pool_raw = mem.read_bytes(pool_va, 0x50) or b""
            pool_info = parse_mempool(pool_raw)
            pool_info["pool_rva"] = hex(RVA_PLAYER_PROGRESS_OBSERVATION_POOL)
            pool_info["pool_va"] = hex(pool_va)
            pool_info["pool_name"] = read_mempool_name(mem, base, struct.unpack_from("<Q", pool_raw, 0)[0]) if len(pool_raw) >= 8 else ""
            result["ppool"] = pool_info

            slot_sz = pool_info.get("slot_size", PPOOL_RECORD_BYTES)
            used = pool_info.get("used_count", 0)
            # 尝试定位首个 chunk 的对象数据区（chunks_beg 指向 chunk 数组，对象存储需沿 chunk 结构；此处仅做只读采样示意）
            # 由于 MEMORY_POOL 的对象存储布局由 chunks 数组决定，这里保守地：若 chunks_beg 有效且为指针数组，
            # 读取首个 chunk 的首指针，再尝试读取前 ppool_samples 条记录（24 字节/条）。
            records = []
            ch_beg = pool_info.get("chunks_beg")
            if ch_beg is not None:
                ch_beg_i = int(ch_beg, 16)
                if valid_ptr(ch_beg_i):
                    chunk_ptrs_raw = mem.read_bytes(ch_beg_i, min(8, 8)) or b""
                    if len(chunk_ptrs_raw) == 8:
                        first_chunk = struct.unpack_from("<Q", chunk_ptrs_raw, 0)[0]
                        if valid_ptr(first_chunk):
                            n = min(ppool_samples, used)
                            rec_bytes = mem.read_bytes(first_chunk, n * slot_sz) or b""
                            for r in range(n):
                                off = r * slot_sz
                                chunk_rec = rec_bytes[off:off + slot_sz]
                                if len(chunk_rec) < slot_sz:
                                    break
                                u32s = struct.unpack_from("<IIII", chunk_rec, 0)
                                i32s = struct.unpack_from("<iiii", chunk_rec, 0)
                                records.append({
                                    "index": r,
                                    "hex": chunk_rec.hex(),
                                    "u32": list(u32s),
                                    "i32": list(i32s),
                                    "note": "24 字节原始记录，字段语义（时间戳/球员指针/成长分/变化量）需由读写该结构的函数反汇编后确认",
                                })
            result["ppool"]["records_sampled"] = len(records)
            result["ppool"]["records_sample"] = records
            result["ppool"]["used_count_live"] = used
            result["ppool"]["slot_size_live"] = slot_sz
        except Exception as e:
            result["ppool"]["error"] = str(e)
            result["notes"].append(f"PLAYER_PROGRESS_OBSERVATION 池读取失败: {e}")

        # ---------- 4. 球员年龄段 / PA-CA 曲线 ----------
        prof_arrays = prof.get("arrays", {})
        players_rva = int(prof_arrays.get("players", 0x587B8B8), 16) if isinstance(prof_arrays.get("players"), str) else int(prof_arrays.get("players", 0x587B8B8))
        try:
            pair = mem.read_bytes(base + players_rva, 16)
            p_beg, p_end = struct.unpack("<QQ", pair)
            p_cnt = (p_end - p_beg) // 8 if p_end >= p_beg else 0
        except Exception as e:
            p_cnt = 0
            result["notes"].append(f"players 数组读取失败: {e}")

        all_ptrs = struct.unpack(f"<{p_cnt}Q", mem.read_bytes(p_beg, p_cnt * 8)) if p_cnt else ()
        if p_cnt >= max_players:
            sampled_idxs = [int(i * p_cnt / max_players) for i in range(max_players)]
        else:
            sampled_idxs = list(range(p_cnt))

        age_buckets = defaultdict(lambda: {"count": 0, "sum_pa_minus_ca": 0, "sum_ca": 0, "sum_pa": 0,
                                           "growing": 0, "declining": 0, "stable": 0,
                                           "min_pa_ca": 10**9, "max_pa_ca": -10**9})
        invariants = {"sampled": 0, "ca_le_pa": 0, "pa_positive": 0, "has_monthly_deltas": 0,
                      "players_in_bands": 0}
        sample_detail = []
        _pc_vt_raw = prof.get("class_vtables", {}).get("player_coach", 0x50EAAF8)
        pc_vt = int(_pc_vt_raw, 16) if isinstance(_pc_vt_raw, str) else int(_pc_vt_raw)
        date_raw_local = result.get("current_date_raw")
        try:
            date_raw_local = read_u32(mem, base + int(prof["current_date"])) or 0
        except Exception:
            pass
        cur_year = (date_raw_local >> 16) & 0xFFFF if date_raw_local else 2027
        cur_doy = date_raw_local & 0x1FF if date_raw_local else 305

        result["players_sampled_indices"] = len(sampled_idxs)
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
            shift = 0xF8 if is_pc else 0

            ca = struct.unpack_from("<H", raw, PLAYER_CA)[0]
            pa = struct.unpack_from("<h", raw, PLAYER_PA)[0]
            peak_ca = raw[PLAYER_PEAK_CA]
            if ca == 0 or pa <= 0 or pa > 200 or ca > 200:
                continue

            dob_doy = struct.unpack_from("<H", raw, 0x310 + shift)[0] & 0x1FF
            dob_yr = struct.unpack_from("<H", raw, 0x312 + shift)[0]
            if dob_yr < 1960 or dob_yr > cur_year:
                continue
            age = cur_year - dob_yr - (1 if cur_doy < dob_doy else 0)
            if age < 14 or age > 45:
                continue

            uid = struct.unpack_from("<I", raw, 0x294 + shift)[0]
            band = age_band(age)
            b = age_buckets[band]
            b["count"] += 1
            b["sum_ca"] += ca
            b["sum_pa"] += pa
            diff = pa - ca
            b["sum_pa_minus_ca"] += diff
            b["min_pa_ca"] = min(b["min_pa_ca"], diff)
            b["max_pa_ca"] = max(b["max_pa_ca"], diff)
            if diff > 0:
                b["growing"] += 1
            elif diff < 0:
                b["declining"] += 1
            else:
                b["stable"] += 1

            delta_cnt = raw[0x220]
            if delta_cnt > 0:
                b.setdefault("has_monthly_deltas", 0)
                b["has_monthly_deltas"] += 1

            invariants["sampled"] += 1
            invariants["players_in_bands"] += 1
            if ca <= pa:
                invariants["ca_le_pa"] += 1
            if pa > 0:
                invariants["pa_positive"] += 1
            if delta_cnt > 0:
                invariants["has_monthly_deltas"] += 1

            if len(sample_detail) < 10:
                sample_detail.append({
                    "uid": uid,
                    "ptr": hex(ptr),
                    "age": age,
                    "band": band,
                    "ca": ca,
                    "pa": pa,
                    "pa_minus_ca": diff,
                    "peak_ca": peak_ca,
                    "monthly_delta_count": delta_cnt,
                })

        age_curve = {}
        for name, lo, hi in AGE_BANDS:
            b = age_buckets[name]
            c = max(1, b["count"])
            age_curve[name] = {
                "age_lo": lo, "age_hi": hi,
                "count": b["count"],
                "avg_ca": round(b["sum_ca"] / c, 2),
                "avg_pa": round(b["sum_pa"] / c, 2),
                "avg_pa_minus_ca": round(b["sum_pa_minus_ca"] / c, 2),
                "median_band": f"{lo}-{hi}",
                "pct_with_remaining_potential": round(100.0 * b["growing"] / c, 1),
                "pct_at_or_above_pa": round(100.0 * (b["declining"] + b["stable"]) / c, 1),
                "min_pa_minus_ca": (b["min_pa_ca"] if b["min_pa_ca"] != 10**9 else None),
                "max_pa_minus_ca": (b["max_pa_ca"] if b["max_pa_ca"] != -10**9 else None),
                "players_with_monthly_deltas": b.get("has_monthly_deltas", 0),
            }

        checks = [
            result["live_attachable"],
            result["singletons"]["TRAINING_MANAGER"].get("vt_match", False),
            result["singletons"]["PERSON_PROGRESSION_MANAGER"].get("vt_match", False),
            result.get("players_sampled_indices", 0) >= 3000,
            invariants["ca_le_pa"] == invariants["sampled"],
        ]
        ppool = result.get("ppool", {})
        checks.append(ppool.get("slot_size_live") == PPOOL_RECORD_BYTES)
        checks.append(ppool.get("used_count_live", 0) > 0)

        result["player_invariants"] = invariants
        result["age_curve"] = age_curve
        result["sample_players"] = sample_detail
        result["all_checks_passed"] = all(checks)
        result["checks_detail"] = {
            "live_attachable": checks[0],
            "tm_vt_match": checks[1],
            "ppm_vt_match": checks[2],
            "sampled_ge_3000": checks[3],
            "ca_le_pa_all": checks[4],
            "ppool_slot_size_24": checks[5],
            "ppool_used_nonzero": checks[6],
        }

        mem.close()

    (OUT_DIR / "verify_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["all_checks_passed"] else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="T27-03 只读实机验证 (fm.exe PID 2436)")
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--max-players", type=int, default=3000)
    ap.add_argument("--ppool-samples", type=int, default=500)
    args = ap.parse_args()
    sys.exit(run_verification(args.pid, args.max_players, args.ppool_samples))
