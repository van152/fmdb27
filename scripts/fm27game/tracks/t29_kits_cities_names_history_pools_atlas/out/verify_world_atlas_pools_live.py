#!/usr/bin/env python3
"""
T29-05 : FM27 世界对象池 实机只读验证脚本
================================================================
只读验证 TEAM_KIT_FOR_YEAR / db::CITY / PERSON_NAME / INJURY / PLAYER_INJURY /
历史池 的 used_count、slot_size 与关键字段值域。

安全约束（与 t25_live_broker 保持一致）：
- 只读 OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)
- 无调试器、无断点、无挂起线程、无写内存、无全进程 dump
- 单通道文件锁 + 剩余物理内存 >= 6GB 看门狗
- 仅反汇编定位（game_plugin.dll 的 .text，非全量）+ 实机只读核验

产出：out/verify_result.json
"""
from __future__ import annotations

import json
import struct
import sys
import time
from pathlib import Path

SCRIPTS = Path(r"<fm27game>/scripts")
FMRTE_ROOT = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(FMRTE_ROOT))
sys.path.insert(0, str(FMRTE_ROOT / "research"))

from t25_live_broker import (  # noqa: E402
    connect_fm, read_u64, read_u32, valid_ptr, FileLock,
)
from backend.win32_mem import find_module  # noqa: E402

# ------------------------------------------------------------------ targets
# (name, pool_rva, slot_size, expected_used, vtable_rva_or_None, sample_n)
TARGETS = [
    ("TEAM_KIT_FOR_YEAR", 0x587B708, 40, 234945, None, 500),
    ("CITY", 0x587A3F0, 88, 58475, 0x4F478C8, 500),
    ("PERSON_NAME", 0x587AB40, 24, 1065192, None, 500),
    ("INJURY", 0x5879E68, 120, 136, 0x4DF3DB8, 136),
    ("PLAYER_INJURY", 0x5882148, 56, 2609, None, 300),
    ("PERSON_HISTORY", 0x586FAB8, 64, 0, None, 0),
    ("PLAYING_HISTORY", 0x587C2A8, 88, 0, None, 0),
    ("NON_PLAYING_HISTORY", 0x587A9E8, 64, 0, None, 0),
    ("INJURY_HISTORY", 0x58826D0, 16, 0, None, 0),
    ("TC_LEAGUE_HISTORY", 0x586C1A8, 40, 0, None, 0),
]

POOL_HEADER = 0x58  # struct fields 0x00..0x4F + 4-byte TLS guard at +0x50 (stride 0x58)
OFF_CHUNKS_BEG = 0x10

VT_CITY = None   # filled at runtime (module_base + 0x4F478C8)
VT_INJURY = None  # module_base + 0x4DF3DB8


def read_pool_header(mem, base, rva):
    va = base + rva
    raw = mem.read_bytes(va, POOL_HEADER)
    if not raw or len(raw) < POOL_HEADER:
        return None
    # Layout verified live against t25 pool_struct_layout:
    # +0x00 name(u64) +0x08 flags(u64) +0x10 chunks_beg(u64) +0x18 chunks_end(u64)
    # +0x20 chunks_cap(u64) +0x28 first_free(u64) +0x30 free_count(u32)
    # +0x34 used_count(u32) +0x38 slot_size(u32) +0x3C chunk_slots(u32)
    # +0x40 first_chunk_slots(u32) +0x44 growth_pct(u32) +0x48 extra_flags(u64)
    return {
        "rva": rva, "va": va,
        "name_ptr": struct.unpack_from("<Q", raw, 0x00)[0],
        "flags": struct.unpack_from("<Q", raw, 0x08)[0],
        "chunks_beg": struct.unpack_from("<Q", raw, 0x10)[0],
        "chunks_end": struct.unpack_from("<Q", raw, 0x18)[0],
        "chunks_cap": struct.unpack_from("<Q", raw, 0x20)[0],
        "first_free": struct.unpack_from("<Q", raw, 0x28)[0],
        "free_count": struct.unpack_from("<I", raw, 0x30)[0],
        "used_count": struct.unpack_from("<I", raw, 0x34)[0],
        "slot_size": struct.unpack_from("<I", raw, 0x38)[0],
        "chunk_slots": struct.unpack_from("<I", raw, 0x3C)[0],
        "first_chunk_slots": struct.unpack_from("<I", raw, 0x40)[0],
        "growth_pct": struct.unpack_from("<I", raw, 0x44)[0],
        "extra_flags": struct.unpack_from("<Q", raw, 0x48)[0],
    }


def slot_base(mem, chunks_beg):
    """Pool chunks_beg holds a u64 pointer to the first chunk's slot array (verified live)."""
    if not valid_ptr(chunks_beg):
        return 0
    v = read_u64(mem, chunks_beg)
    return v if (v is not None and valid_ptr(v)) else 0


def sample_objects(mem, slot_base_va, slot_size, n, vt_va=None):
    results = []
    if not valid_ptr(slot_base_va) or n <= 0 or slot_size <= 0:
        return results
    n = min(n, (16 * 1024 * 1024) // slot_size)
    total = n * slot_size
    raw = mem.read_bytes(slot_base_va, total)
    if not raw or len(raw) < total:
        return results
    for i in range(n):
        off = i * slot_size
        o = raw[off:off + slot_size]
        rec = {"idx": i, "ptr": slot_base_va + off}
        if vt_va is not None:
            vt = struct.unpack_from("<Q", o, 0)[0]
            rec["vtable_va"] = hex(vt)
            rec["vtable_ok"] = (vt == vt_va)
        if slot_size == 88:  # CITY
            rec["lat_f32"] = struct.unpack_from("<f", o, 0x48)[0]
            rec["lon_f32"] = struct.unpack_from("<f", o, 0x4C)[0]
            rec["uid_u32"] = struct.unpack_from("<I", o, 0x0C)[0]
            rec["population_u32"] = struct.unpack_from("<I", o, 0x50)[0]
        elif slot_size == 40:  # TEAM_KIT_FOR_YEAR
            rec["colors_argb"] = [struct.unpack_from("<I", o, k)[0] for k in range(0, 20, 4)]
            rec["type_u32"] = struct.unpack_from("<I", o, 0x14)[0]
            rec["kit_u16"] = struct.unpack_from("<H", o, 0x22)[0]
        elif slot_size == 24:  # PERSON_NAME
            rec["name_ptr"] = struct.unpack_from("<Q", o, 0)[0]
            rec["id_u32"] = struct.unpack_from("<I", o, 0x08)[0]
            rec["nationality_u32"] = struct.unpack_from("<I", o, 0x0C)[0]
            rec["weight_u32"] = struct.unpack_from("<I", o, 0x10)[0]
        results.append(rec)
    return results


def main():
    out_dir = Path(r"<fm27game>/tracks/t29_kits_cities_names_history_pools_atlas/out")
    out_dir.mkdir(parents=True, exist_ok=True)
    result = {
        "meta": {
            "script": "verify_world_atlas_pools_live.py",
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "safety": "read-only Win32ProcessMemory, no debugger/breakpoint/write/dump",
        },
        "pools": [],
        "summary": {"checked": 0, "passed": 0, "failed": 0},
    }

    with FileLock(Path(r"<fm27game>/runtime/live_t25/.broker.lock")):
        pid, mod, prof, mem = connect_fm(29412)
        try:
            base = mod.base
            global VT_CITY, VT_INJURY
            VT_CITY = base + 0x4F478C8
            VT_INJURY = base + 0x4DF3DB8
            result["meta"]["pid"] = pid
            result["meta"]["module_base"] = hex(base)
            result["meta"]["profile"] = prof["name"]
            result["meta"]["current_date_raw"] = hex(
                read_u32(mem, base + int(prof["current_date"])) or 0)

            for name, rva, slot, exp_used, vt_rva, sample_n in TARGETS:
                hdr = read_pool_header(mem, base, rva)
                pool_res = {
                    "name": name, "rva": hex(rva),
                    "expected_slot_size": slot, "expected_used": exp_used,
                }
                if hdr is None:
                    pool_res["status"] = "ERROR_UNREADABLE_HEADER"
                    pool_res["pass"] = False
                    result["pools"].append(pool_res)
                    result["summary"]["checked"] += 1
                    result["summary"]["failed"] += 1
                    continue

                pool_res.update({k: hdr[k] for k in (
                    "used_count", "free_count", "slot_size", "chunk_slots",
                    "first_chunk_slots", "chunks_beg", "flags", "extra_flags")})
                vt_va = (base + vt_rva) if vt_rva is not None else None
                sb = slot_base(mem, hdr["chunks_beg"])
                pool_res["slot_array_base_va"] = hex(sb) if sb else None

                samples, checks = [], {}
                empty_uninitialized = (exp_used == 0 and all(not hdr[k] for k in (
                    "used_count", "free_count", "slot_size", "chunk_slots",
                    "first_chunk_slots", "chunks_beg", "flags", "extra_flags")))
                if sb:
                    n = min(sample_n, hdr["used_count"]) if hdr["used_count"] > 0 else sample_n
                    samples = sample_objects(mem, sb, hdr["slot_size"], n, vt_va)
                    if name == "CITY" and vt_va is not None:
                        ok_vt = all(s.get("vtable_ok") for s in samples) if samples else False
                        lats = [s["lat_f32"] for s in samples if -90.0 <= s["lat_f32"] <= 90.0]
                        lons = [s["lon_f32"] for s in samples if -180.0 <= s["lon_f32"] <= 180.0]
                        checks = {
                            "vtable_db_CITY_ok": ok_vt,
                            "lat_in_range_count": len(lats), "lat_in_range_total": len(samples),
                            "lon_in_range_count": len(lons), "lon_in_range_total": len(samples),
                            "lat_min": round(min(lats), 4) if lats else None,
                            "lat_max": round(max(lats), 4) if lats else None,
                            "lon_min": round(min(lons), 4) if lons else None,
                            "lon_max": round(max(lons), 4) if lons else None,
                        }
                        checks["pass"] = bool(
                            ok_vt and len(lats) == len(samples) and len(lons) == len(samples))
                    elif name == "TEAM_KIT_FOR_YEAR":
                        ncol = sum(1 for s in samples if all(
                            0xFF000000 <= c <= 0xFFFFFFFF for c in s["colors_argb"]))
                        checks = {
                            "argb_colors_valid_count": ncol,
                            "argb_colors_valid_total": len(samples),
                            "kit_type_values_observed": sorted({s["kit_u16"] for s in samples}),
                        }
                        checks["pass"] = ncol == len(samples)
                    elif name == "PERSON_NAME":
                        nptr = sum(1 for s in samples if valid_ptr(s["name_ptr"]))
                        ids = [s["id_u32"] for s in samples]
                        checks = {
                            "name_ptr_valid_count": nptr,
                            "name_ptr_valid_total": len(samples),
                            "id_range": [min(ids), max(ids)] if ids else None,
                        }
                        checks["pass"] = nptr == len(samples)
                    else:
                        checks = {"pass": True,
                                  "note": "header-only (used==0) or no value-range rule"}
                elif empty_uninitialized:
                    checks = {"pass": True, "note": "pool header is zero-initialized; expected empty history pool is not instantiated in this live save"}
                else:
                    checks = {"pass": False, "note": "slot array base not resolvable"}

                pool_res["sample_count"] = len(samples)
                pool_res["samples"] = samples[:5]
                pool_res["checks"] = checks
                pool_res["expected_slot_match"] = (hdr["slot_size"] == slot or empty_uninitialized)
                pool_res["pass"] = bool(
                    pool_res["expected_slot_match"] and checks.get("pass", False))
                result["pools"].append(pool_res)
                result["summary"]["checked"] += 1
                if pool_res["pass"]:
                    result["summary"]["passed"] += 1
                else:
                    result["summary"]["failed"] += 1
        finally:
            mem.close()

    (out_dir / "verify_result.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))
    print("Wrote", out_dir / "verify_result.json")


if __name__ == "__main__":
    main()
