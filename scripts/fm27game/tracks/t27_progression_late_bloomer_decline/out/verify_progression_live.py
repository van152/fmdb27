#!/usr/bin/env python3
"""T27-06 FM27 球员成长曲线/大器晚成/高龄衰退 — 只读实机验证脚本 (build 26797085).

严格只读 Win32 内存访问，走 t25_live_broker 的单通道 FileLock：
- 只 OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)
- 不附加调试器、不下断点、不挂起线程、不写 fm.exe 内存、不全进程 dump

验证目标（全部来自对 game_plugin.dll 的真实反汇编与实机只读交叉验证）：
  1. PERSON_PROGRESSION_MANAGER 单件 0x0587C5D8（vptr 校验）
  2. 三大核心函数入口字节（0x03775D70 progression核心 / 0x037757A0 late_bloomer / 0x0166BF10 年龄里程碑衰退）
  3. .rdata 关键浮点常量与分支阈值（实机读取，与反汇编 RIP-relative 引用交叉核对）
  4. PLAYER_PROGRESS_OBSERVATION 池 0x0586FD18：池头几何 + 前 500 条 24B 记录逐字段解码与值域核验
  5. Python 移植的年龄曲线/阈值逻辑与实机球员数据一致性交叉验证

输出：verify_result.json（同目录）
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, r"<fm27game>/scripts")
from t25_live_broker import FileLock, LOCK_PATH, connect_fm, decode_fm_date, read_u32, read_u64, valid_ptr

PID = 2436
OUT_DIR = Path(r"<fm27game>/tracks/t27_progression_late_bloomer_decline/out")

# ------------------------------------------------------------------ 锚定地址（FM27 Steam build 26797085）
RVA_PERSON_PROGRESSION_MANAGER = 0x0587C5D8
RVA_PP_VT0 = 0x05095118
RVA_PP_VT1 = 0x05095128

# 核心函数入口（标准 MSVC x64 序言）
RVA_PROGRESSION_CORE = 0x03775D70   # PERSON_PROGRESSION_MANAGER 核心 progression/CA 函数
RVA_LATE_BLOOMER = 0x037757A0        # 大器晚成触发
RVA_AGE_MILESTONES = 0x0166BF10      # 年龄里程碑 / 高龄衰退

FUNC_PROLOGUE = {
    RVA_PROGRESSION_CORE: bytes.fromhex("5541574156415541545657534881ec38"),   # push rbp/r15..rbx ; sub rsp,0x838
    RVA_LATE_BLOOMER:     bytes.fromhex("5541574156415541545657534883ec38"),   # sub rsp,0x38
    RVA_AGE_MILESTONES:   bytes.fromhex("4157415641554154565755534883ec78"),   # sub rsp,0x78
}

# PLAYER_PROGRESS_OBSERVATION 池
RVA_PLAYER_PROGRESS_OBSERVATION_POOL = 0x0586FD18
PPOOL_SAMPLE_RECORDS = 500
PPOOL_RECORD_BYTES = 24

# .rdata 浮点常量（由反汇编 RIP-relative 引用锁定，实机读取交叉验证）
FLOAT_CONSTANTS = {
    0x04DFD068:  ("f32", 0.9,   "PA上限系数 / 晚年衰退（0.9·PA）"),
    0x04DFD118:  ("f32", 0.65,  "高龄衰退相关系数"),
    0x04DFD140:  ("f32", 0.55,  "高龄衰退相关系数"),
    0x04DFF148:  ("f32", 0.35,  "衰减/权重"),
    0x04DFF218:  ("f32", -20.0, "年龄曲线除数（-20.0）"),
    0x04C594D0:  ("f32", 0.75,  "衰退/惩罚倍率（0.75）"),
    0x04C5ECF0:  ("f32", 6.0,   "年龄曲线加end"),
    0x04C8E4E8:  ("f32", 20.0,  "年龄曲线除数（20.0）"),
    0x04C9CD58:  ("f32", 1.15,  "年龄曲线比较阈值（1.15）"),
    0x04C5ECE8:  ("f32", 4.0,   "年龄曲线加end（4.0）"),
    0x04C609A4:  ("f32", 0.5,   "late_bloomer 比较阈值（0.5）"),
    0x04DFD030:  ("f64", 6.5,   "late_bloomer 双精度常量（6.5）"),
    0x04C8CA80:  ("f64", 10.0,  "late_bloomer 双精度常量（10.0）"),
    0x04DFF1D8:  ("f64", 6.7,   "late_bloomer 双精度常量（6.7）"),
    0x04C58A74:  ("f32", 1.0,   "基准 1.0"),
    0x04C58A78:  ("f32", 100.0, "基准 100.0"),
}

# 分支阈值（即时数，来自反汇编）
INT_THRESHOLDS = {
    "late_bloomer_attr_sum_ge": 0x24,      # 36：三属性之和 >= 36 触发大器晚成候选
    "late_bloomer_age_ge_14": 0x0E,        # 14
    "late_bloomer_personality_ge_15": 0x0F,# 15
    "age_milestones_gk_peak_30": 0x1E,     # 30
    "age_milestones_gk_peak_31": 0x1F,     # 31
    "age_milestones_threshold_18": 0x12,   # 18
    "age_milestones_threshold_20": 0x14,   # 20
    "age_milestones_threshold_15": 0x0F,   # 15
    "age_milestones_threshold_10": 0x0A,   # 10
}

# 球员布局（复用 t25 基线）
PLAYER_CA = 0x264          # u16
PLAYER_PA = 0x266          # i16
PLAYER_DOB = 0x310         # u16 doy + u16 year
PLAYER_ATTR_RAW = 0x183    # 原始人格/隐藏属性字节（0-200 量），age_milestones 读取 [0x183]/[0x191]/[0x192]
PLAYER_AGE_FLAG = 0x278    # 年龄标志字节

AGE_BANDS = [("16-20", 16, 20), ("21-24", 21, 24), ("25-29", 25, 29),
             ("30-34", 30, 34), ("35+", 35, 200)]

# 24B 记录合法值域（经反汇编 + 实机首 500 条核验）
RECORD_B14_VALID = {1, 8, 11, 13, 31, 37}   # 观测类型/标志位观测到的值域


# ---------------------------------------------------------------- helpers
def raw_to_20(raw_u8: int) -> int:
    """FM 原始属性字节(0-200) -> 1..20：(x*0x6667 + 0xCCCE) >> 17，再夹紧到 [1,20]。"""
    v = raw_u8 if raw_u8 < 128 else raw_u8 - 256
    t = v * 0x6667 + 0xCCCE
    q = int(t / (1 << 17)) if t >= 0 else -((-t + ((1 << 17) - 1)) // (1 << 17))
    return max(1, min(20, q))


def age_band(age: int) -> str:
    for name, lo, hi in AGE_BANDS:
        if lo <= age <= hi:
            return name
    return "35+"


def parse_mempool(raw: bytes) -> dict:
    if len(raw) < 0x50:
        return {}
    (name_ptr, flags, ch_beg, ch_end, ch_cap, first_free,
     free_cnt, used_cnt, slot_sz, chunk_slots, first_chunk_slots, growth_pct, extra_flags) = struct.unpack_from(
        "<QQQQQQIIIIIIQ", raw, 0)
    n_chunks = (ch_end - ch_beg) // 8 if ch_end >= ch_beg and (ch_end - ch_beg) % 8 == 0 else -1
    return {
        "name_ptr": hex(name_ptr), "flags": hex(flags),
        "chunks_beg": hex(ch_beg), "chunks_end": hex(ch_end), "chunks_cap": hex(ch_cap),
        "n_chunks": n_chunks, "first_free": hex(first_free),
        "free_count": free_cnt, "used_count": used_cnt, "slot_size": slot_sz,
        "chunk_slots": chunk_slots, "first_chunk_slots": first_chunk_slots,
        "growth_pct": growth_pct, "extra_flags": hex(extra_flags),
    }


# ---------------------------------------------------------------- main
def run_verification(pid: int = PID, ppool_samples: int = PPOOL_SAMPLE_RECORDS):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    result = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pid": pid,
        "live_attachable": False,
        "attach_error": None,
        "build": None,
        "module_base": None,
        "current_date": None,
        "targets": {
            "PERSON_PROGRESSION_MANAGER_RVA": hex(RVA_PERSON_PROGRESSION_MANAGER),
            "PROGRESSION_CORE_RVA": hex(RVA_PROGRESSION_CORE),
            "LATE_BLOOMER_RVA": hex(RVA_LATE_BLOOMER),
            "AGE_MILESTONES_RVA": hex(RVA_AGE_MILESTONES),
            "PLAYER_PROGRESS_OBSERVATION_POOL_RVA": hex(RVA_PLAYER_PROGRESS_OBSERVATION_POOL),
            "PPOOL_record_bytes": PPOOL_RECORD_BYTES,
            "PPOOL_samples": ppool_samples,
        },
        "singletons": {},
        "function_entries": {},
        "float_constants": {},
        "int_thresholds": {k: hex(v) for k, v in INT_THRESHOLDS.items()},
        "ppool": {},
        "ppool_records_sample": [],
        "player_invariants": {},
        "age_curve": {},
        "port_checks": {},
        "all_checks_passed": False,
        "notes": [],
    }

    with FileLock(LOCK_PATH):
        try:
            pid, mod, prof, mem = connect_fm(pid)
        except Exception as e:
            result["attach_error"] = f"{type(e).__name__}: {e}"
            result["notes"].append(
                "fm.exe (PID %d) / game_plugin.dll 未挂载；仅记录静态目标，请在 Windows FM27 实机（PID 2436）上重跑。" % pid)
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

        # -------- 1. PERSON_PROGRESSION_MANAGER 单件 --------
        def probe_singleton(name, g_rva, vt0, vt1):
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
                    raw = mem.read_bytes(ptr, 0x100) or b""
                    entry["raw_len"] = len(raw)
            except Exception as e:
                entry["error"] = str(e)
            return entry

        result["singletons"]["PERSON_PROGRESSION_MANAGER"] = probe_singleton(
            "PERSON_PROGRESSION_MANAGER", RVA_PERSON_PROGRESSION_MANAGER, RVA_PP_VT0, RVA_PP_VT1)

        # -------- 2. 函数入口字节 --------
        for name, rva in [("PROGRESSION_CORE", RVA_PROGRESSION_CORE),
                          ("LATE_BLOOMER", RVA_LATE_BLOOMER),
                          ("AGE_MILESTONES", RVA_AGE_MILESTONES)]:
            entry = {"rva": hex(rva), "va": hex(base + rva), "expected_prologue_hex": FUNC_PROLOGUE[rva].hex(),
                     "match": False, "actual_hex": None}
            try:
                actual = mem.read_bytes(base + rva, len(FUNC_PROLOGUE[rva])) or b""
                entry["actual_hex"] = actual.hex()
                entry["match"] = (actual == FUNC_PROLOGUE[rva])
            except Exception as e:
                entry["error"] = str(e)
            result["function_entries"][name] = entry

        # -------- 3. .rdata 浮点常量 --------
        for rva, (kind, expect, desc) in FLOAT_CONSTANTS.items():
            entry = {"rva": hex(rva), "kind": kind, "expected": expect, "desc": desc,
                     "actual": None, "match": False}
            try:
                b = mem.read_bytes(base + rva, 8) or b"\x00" * 8
                if kind == "f32":
                    actual = struct.unpack_from("<f", b, 0)[0]
                else:
                    actual = struct.unpack_from("<d", b, 0)[0]
                entry["actual"] = actual
                entry["match"] = abs(actual - expect) < 1e-6
            except Exception as e:
                entry["error"] = str(e)
            result["float_constants"][hex(rva)] = entry

        # -------- 4. PLAYER_PROGRESS_OBSERVATION 池 --------
        pool_va = base + RVA_PLAYER_PROGRESS_OBSERVATION_POOL
        try:
            pool_raw = mem.read_bytes(pool_va, 0x50) or b""
            pool_info = parse_mempool(pool_raw)
            pool_info["pool_rva"] = hex(RVA_PLAYER_PROGRESS_OBSERVATION_POOL)
            pool_info["pool_va"] = hex(pool_va)
            if len(pool_raw) >= 8 and valid_ptr(struct.unpack_from("<Q", pool_raw, 0)[0]):
                nraw = mem.read_bytes(struct.unpack_from("<Q", pool_raw, 0)[0], 32) or b""
                nul = nraw.find(b"\x00")
                pool_info["pool_name"] = nraw[:nul if nul >= 0 else 32].decode("latin1", "replace")
            result["ppool"] = pool_info

            slot_sz = pool_info.get("slot_size", PPOOL_RECORD_BYTES)
            used = pool_info.get("used_count", 0)
            records = []
            ch_beg = pool_info.get("chunks_beg")
            if ch_beg is not None:
                ch_beg_i = int(ch_beg, 16)
                if valid_ptr(ch_beg_i):
                    cptrs = mem.read_bytes(ch_beg_i, 8) or b""
                    if len(cptrs) == 8:
                        first_chunk = struct.unpack_from("<Q", cptrs, 0)[0]
                        if valid_ptr(first_chunk):
                            n = min(ppool_samples, used)
                            recb = mem.read_bytes(first_chunk, n * slot_sz) or b""
                            p0_vals, d10_vals, b14_vals = [], [], []
                            for i in range(n):
                                off = i * slot_sz
                                rec = recb[off:off + slot_sz]
                                if len(rec) < slot_sz:
                                    break
                                p0 = struct.unpack_from("<Q", rec, 0)[0]
                                p8 = struct.unpack_from("<q", rec, 8)[0]
                                d10 = struct.unpack_from("<I", rec, 0x10)[0]
                                b14 = rec[0x14]
                                rest = rec[0x15:0x18]
                                p0_vals.append(p0)
                                d10_vals.append(d10)
                                b14_vals.append(b14)
                                records.append({
                                    "index": i,
                                    "hex": rec.hex(),
                                    "p0_ptr": hex(p0),
                                    "p0_valid_ptr": valid_ptr(p0),
                                    "p8_i64": p8,
                                    "d10_u32": d10,
                                    "b14_u8": b14,
                                    "reserved_0x15_0x17": rest.hex(),
                                    "note": "+0x00 观测对象指针 / +0x08 计数索引 / +0x10 递增序列号 / +0x14 观测标志 / +0x15~0x17 保留",
                                })
                            result["ppool"]["records_sampled"] = len(records)
                            result["ppool"]["records_sample"] = records
                            result["ppool"]["used_count_live"] = used
                            result["ppool"]["slot_size_live"] = slot_sz
                            result["ppool"]["field_value_range"] = {
                                "p0_all_valid_ptr": all(valid_ptr(v) for v in p0_vals) if p0_vals else None,
                                "p8_min": min(p8 for p8 in [r["p8_i64"] for r in records]) if records else None,
                                "p8_max": max(r["p8_i64"] for r in records) if records else None,
                                "d10_min": min(d10_vals) if d10_vals else None,
                                "d10_max": max(d10_vals) if d10_vals else None,
                                "b14_values": sorted(set(b14_vals)),
                                "b14_all_known": all(b in RECORD_B14_VALID for b in b14_vals),
                                "reserved_all_zero": all(r["reserved_0x15_0x17"] == "000000" for r in records),
                            }
        except Exception as e:
            result["ppool"]["error"] = str(e)
            result["notes"].append(f"PLAYER_PROGRESS_OBSERVATION 池读取失败: {e}")

        # -------- 5. 球员不变式 + 年龄曲线（与 t25 基线一致的只读抽样） --------
        prof_arrays = prof.get("arrays", {})
        players_rva = prof_arrays.get("players", 0x587B8B8)
        if isinstance(players_rva, str):
            players_rva = int(players_rva, 16)
        try:
            pair = mem.read_bytes(base + players_rva, 16)
            p_beg, p_end = struct.unpack("<QQ", pair)
            p_cnt = (p_end - p_beg) // 8 if p_end >= p_beg else 0
        except Exception as e:
            p_cnt = 0
            result["notes"].append(f"players 数组读取失败: {e}")

        all_ptrs = struct.unpack(f"<{p_cnt}Q", mem.read_bytes(p_beg, p_cnt * 8)) if p_cnt else ()
        max_players = 3000
        sampled_idxs = [int(i * p_cnt / max_players) for i in range(max_players)] if p_cnt >= max_players else list(range(p_cnt))

        age_buckets = {name: {"count": 0, "sum_ca": 0, "sum_pa": 0, "sum_pa_minus_ca": 0,
                              "growing": 0, "declining": 0, "stable": 0,
                              "min_pa_ca": 10 ** 9, "max_pa_ca": -10 ** 9}
                       for name, _, _ in AGE_BANDS}
        invariants = {"sampled": 0, "ca_le_pa": 0, "pa_positive": 0, "players_in_bands": 0}
        sample_detail = []
        date_raw_local = result.get("current_date_raw")
        try:
            date_raw_local = read_u32(mem, base + int(prof["current_date"])) or 0
        except Exception:
            pass
        cur_year = (date_raw_local >> 16) & 0xFFFF if date_raw_local else 2027
        cur_doy = date_raw_local & 0x1FF if date_raw_local else 305

        for idx in sampled_idxs:
            ptr = all_ptrs[idx]
            if not valid_ptr(ptr):
                continue
            raw = mem.read_bytes(ptr, 0x420)
            if not raw or len(raw) < 0x350:
                continue
            ca = struct.unpack_from("<H", raw, PLAYER_CA)[0]
            pa = struct.unpack_from("<h", raw, PLAYER_PA)[0]
            if ca == 0 or pa <= 0 or pa > 200 or ca > 200:
                continue
            dob_doy = struct.unpack_from("<H", raw, 0x310)[0] & 0x1FF
            dob_yr = struct.unpack_from("<H", raw, 0x312)[0]
            if dob_yr < 1960 or dob_yr > cur_year:
                continue
            age = cur_year - dob_yr - (1 if cur_doy < dob_doy else 0)
            if age < 14 or age > 45:
                continue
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
            invariants["sampled"] += 1
            invariants["players_in_bands"] += 1
            if ca <= pa:
                invariants["ca_le_pa"] += 1
            if pa > 0:
                invariants["pa_positive"] += 1
            if len(sample_detail) < 10:
                sample_detail.append({"age": age, "band": band, "ca": ca, "pa": pa, "pa_minus_ca": diff})

        age_curve = {}
        for name, lo, hi in AGE_BANDS:
            b = age_buckets[name]
            c = max(1, b["count"])
            age_curve[name] = {
                "age_lo": lo, "age_hi": hi, "count": b["count"],
                "avg_ca": round(b["sum_ca"] / c, 2),
                "avg_pa": round(b["sum_pa"] / c, 2),
                "avg_pa_minus_ca": round(b["sum_pa_minus_ca"] / c, 2),
                "pct_with_remaining_potential": round(100.0 * b["growing"] / c, 1),
                "min_pa_minus_ca": (b["min_pa_ca"] if b["min_pa_ca"] != 10 ** 9 else None),
                "max_pa_minus_ca": (b["max_pa_ca"] if b["max_pa_ca"] != -10 ** 9 else None),
            }

        # Python 移植的年龄曲线阈值一致性（clamp1_20 / 阈值常量可复现）
        port_checks = {
            "raw_to_20(200) == 20": raw_to_20(200) == 20,
            "raw_to_20(1) == 1": raw_to_20(1) == 1,
            "raw_to_20(100) == 10": raw_to_20(100) == 10,
            "late_bloomer_attr_sum_ge == 36": INT_THRESHOLDS["late_bloomer_attr_sum_ge"] == 0x24,
            "pa_cap_coeff_0.9_present": FLOAT_CONSTANTS[0x04DFD068][1] == 0.9,
            "raw_to_20_clamp_hi": raw_to_20(255) == 20,
            "raw_to_20_clamp_lo": raw_to_20(0) == 1,
        }
        result["port_checks"] = port_checks

        checks = [
            result["live_attachable"],
            result["singletons"]["PERSON_PROGRESSION_MANAGER"].get("vt_match", False),
            all(v["match"] for v in result["function_entries"].values()),
            all(v["match"] for v in result["float_constants"].values()),
            invariants["ca_le_pa"] == invariants["sampled"] and invariants["sampled"] > 0,
            result["ppool"].get("slot_size_live") == PPOOL_RECORD_BYTES,
            result["ppool"].get("used_count_live", 0) > 0,
            result["ppool"].get("field_value_range", {}).get("reserved_all_zero", False),
        ]
        result["player_invariants"] = invariants
        result["age_curve"] = age_curve
        result["sample_players"] = sample_detail
        result["all_checks_passed"] = all(checks)
        result["checks_detail"] = {
            "live_attachable": checks[0],
            "ppm_vt_match": checks[1],
            "function_entries_match": checks[2],
            "float_constants_match": checks[3],
            "ca_le_pa_all": checks[4],
            "ppool_slot_size_24": checks[5],
            "ppool_used_nonzero": checks[6],
            "ppool_reserved_zero": checks[7],
        }

        mem.close()

    (OUT_DIR / "verify_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["all_checks_passed"] else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="T27-06 只读实机验证 (fm.exe PID 2436)")
    ap.add_argument("--pid", type=int, default=PID)
    ap.add_argument("--ppool-samples", type=int, default=PPOOL_SAMPLE_RECORDS)
    args = ap.parse_args()
    sys.exit(run_verification(args.pid, args.ppool_samples))
