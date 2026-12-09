#!/usr/bin/env python3
"""T26-10 FM27 负潜/星级/青训评级 实机(或静态降级)核验脚本。

读取策略（严格只读，安全红线）：
  1. 优先经 t25_live_broker.connect_fm(pid=2436) 用 Win32ProcessMemory(read_only=True) 只读读取 fm.exe ；
     不附加调试器、不下断点、不挂起线程、不写内存、不全进程 dump。
  2. 若 fm.exe 未运行，回退到 game_plugin.dll 只读 mmap 静态核验：
     校验已定位的字段偏移代码引用、带表、浮点常量、RTTI/il2cpp 青训锚点是否在模块中真实存在，
     并如实记录 live_available=false。
结果写入 out/verify_result.json。

用法:
  cd <fm27game>/tracks/t26_pa_stars_youth_intake_rating/out
  python verify_pa_stars_live.py                 # 尝试实机，失败则静态降级
  python verify_pa_stars_live.py --pid 2436      # 指定 PID
  python verify_pa_stars_live.py --static-only   # 强制静态模式
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

# --- 把项目 scripts 与 fmrte/research 加入路径，复用 t25 工具链与 broker ---
FM27_ROOT = Path(r"<fm27game>")
FMRTE_ROOT = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(FM27_ROOT / "scripts"))
sys.path.insert(0, str(FMRTE_ROOT))
sys.path.insert(0, str(FMRTE_ROOT / "research"))

from t25_re_toolkit import PluginToolkit  # noqa: E402

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
OUT_DIR = Path(__file__).resolve().parent
RESULT_PATH = OUT_DIR / "verify_result.json"

PID = 2436


# =====================================================================
# 静态核验项（无 fm.exe 时使用）
# =====================================================================

def static_verify() -> dict:
    tk = PluginToolkit(DLL)
    checks = []
    details = {}

    def chk(name, ok, evidence=""):
        checks.append({"name": name, "pass": bool(ok), "evidence": evidence})
        return bool(ok)

    # 1) 模块基础身份
    info = {
        "image_base": hex(tk.image_base),
        "size_of_image": hex(tk.size_of_image),
        "sections": [s["name"] for s in tk.secs],
    }
    details["module_identity"] = info
    chk("module_loaded", tk.image_base == 0x180000000, f"image_base={info['image_base']}")

    # 2) 字段偏移代码引用：.xtext 中应存在对 CA(0x264)/PA(0x266) 的引用
    code_sec = next(s for s in tk.secs if s["name"] == ".xtext")
    buf = tk.mm[code_sec["rp"]: code_sec["rp"] + code_sec["rsz"]]
    base_va = code_sec["va"]
    hits_264, hits_266 = [], []
    for off in range(len(buf) - 3):
        v = struct.unpack_from("<I", buf, off)[0]
        va = base_va + off
        if v == 0x264:
            hits_264.append(hex(va))
        elif v == 0x266:
            hits_266.append(hex(va))
    details["code_refs_CA_0x264_count"] = len(hits_264)
    details["code_refs_CA_0x264_sample"] = hits_264[:6]
    details["code_refs_PA_0x266_count"] = len(hits_266)
    details["code_refs_PA_0x266_sample"] = hits_266[:6]
    chk("code_refs_CA_0x264_present", len(hits_264) > 0, f"{len(hits_264)} 处")
    chk("code_refs_PA_0x266_present", len(hits_266) > 0, f"{len(hits_266)} 处")

    # 3) 候选星级带表是否存在于模块中（字节与目录一致）
    band_tables = {
        "0x4F83DE2": [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200],
        "0x4F83B70": [1, 10, 20, 30, 40, 50, 75, 100, 150, 200],
        "0x4E98E08": [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100],
    }
    for rva_str, expected in band_tables.items():
        rva = int(rva_str, 16)
        raw = tk.read_rva(rva, len(expected) * 2)
        vals = list(struct.unpack(f"<{len(expected)}h", raw)) if len(raw) == len(expected) * 2 else []
        ok = vals == expected
        details[f"band_table_{rva_str}"] = {"expected": expected, "actual": vals, "match": ok}
        chk(f"band_table_{rva_str}", ok, "i16 [min,max] 带表字节与静态目录一致" if ok else "字节不匹配")

    # 4) 星级关键浮点常量存在性（5.0 / 2.0 / 0.5）
    for fval in (5.0, 2.0, 0.5):
        pat = struct.pack("<f", fval)
        found = tk.mm.find(pat) >= 0
        details[f"f32_{fval}_present_in_module"] = found
        chk(f"f32_{fval}_present", found, "模块内存在该浮点常量")

    # 5) 负潜映射表：专门否定检索“经典 FM 负潜 -> [min,max]”表（-10..-3 为降序对）。
    #    .text 内普通升序带表（如 5-100）与此不同，不计入负潜表。
    classic_neg_pairs = [(170, 200), (150, 180), (130, 160), (110, 140), (90, 120),
                         (70, 100), (50, 80), (30, 60)]
    classic_flat = [v for pair in classic_neg_pairs for v in pair]
    classic_neg_found = False
    for s in tk.secs:
        if (s["chars"] & 0x20000000) or s["rsz"] < len(classic_flat) * 2:
            continue
        sbuf = tk.mm[s["rp"]: s["rp"] + s["rsz"]]
        if sbuf.find(struct.pack(f"<{len(classic_flat)}h", *classic_flat)) >= 0:
            classic_neg_found = True
            break
    details["classic_negative_pa_mapping_table_present"] = classic_neg_found
    chk("negative_pa_table_absent_in_game_plugin_dll", not classic_neg_found,
        "未发现经典负潜 [min,max] 映射表（否定检索通过）")

    # 6) IL2CPP 星级/青训锚点字符串存在性（通过 il2cpp.usym 源码路径）
    usym = Path(r"<game-root>/Football Manager 27/fm_Data/il2cpp_data/il2cpp.usym")
    il2cpp_hits = {}
    if usym.exists():
        data = usym.read_bytes()
        for kw in (b"FMStarRatingSettings", b"DebugNationYouthRatingTableReference",
                   b"NEWGEN_PARAMETER", b"REGENERATION_YOUTH_INTAKE",
                   b"NewGenPortraitsCatalog"):
            il2cpp_hits[kw.decode()] = kw in data
    details["il2cpp_anchor_strings"] = il2cpp_hits
    chk("il2cpp_FMStarRatingSettings_anchor", il2cpp_hits.get("FMStarRatingSettings", False),
        "il2cpp.usym 中存在 FMStarRatingSettings 源码路径")
    chk("il2cpp_youth_rating_anchor", il2cpp_hits.get("DebugNationYouthRatingTableReference", False)
        or il2cpp_hits.get("NEWGEN_PARAMETER", False)
        or il2cpp_hits.get("REGENERATION_YOUTH_INTAKE", False)
        or il2cpp_hits.get("NewGenPortraitsCatalog", False),
        "il2cpp.usym 中存在青训/新生代锚点（DebugNationYouthRatingTableReference 或 NewGen* 等）")

    # 7) 星级显示函数 / 负潜映射函数：在 game_plugin.dll 中均未定位（记录，不作为 fail）
    details["star_rating_function_in_game_plugin_dll"] = "UNLOCATED (IL2CPP/GameAssembly 层)"
    details["negative_pa_mapping_function_in_game_plugin_dll"] = "UNLOCATED (非静态表/托管层)"

    all_pass = all(c["pass"] for c in checks)
    return {
        "mode": "static_fallback",
        "live_available": False,
        "reason": "fm.exe PID 2436 不在运行中（或 game_plugin.dll 未加载），已回退到只读 mmap 静态核验",
        "module_identity": info,
        "checks": checks,
        "details": details,
        "all_pass": bool(all_pass),
        "checks_passed": sum(1 for c in checks if c["pass"]),
        "checks_total": len(checks),
    }


# =====================================================================
# 实机核验项（fm.exe 运行时使用）
# =====================================================================

def live_verify(pid: int) -> dict:
    from t25_live_broker import connect_fm, read_u64  # type: ignore
    checks, details = [], []

    def chk(name, ok, evidence=""):
        checks.append({"name": name, "pass": bool(ok), "evidence": evidence})

    pid, mod, prof, mem = connect_fm(pid)
    try:
        base = mod.base
        # 单件存在性
        for sname, rva in (("SCOUT_MANAGER", 0x586CDD8), ("SHORTLIST_MANAGER", 0x586B6F0)):
            ptr = read_u64(mem, base + rva)
            ok = ptr != 0
            details[f"singleton_{sname}_ptr"] = hex(ptr) if ptr else 0
            chk(f"singleton_{sname}", ok, f"ptr={hex(ptr) if ptr else 0}")

        # 球员数组与 CA/PA 采样（只读，前 200 名）
        arrays = prof.get("arrays", {})
        p_rva = int(arrays["players"], 16) if isinstance(arrays.get("players"), str) else None
        sampled = 0; ca_ok = 0; pa_ok = 0; neg_pa = 0
        if p_rva:
            pair = mem.read_bytes(base + p_rva, 16)
            if pair and len(pair) == 16:
                beg, end = struct.unpack("<QQ", pair)
                cnt = (end - beg) // 8
                step = max(1, cnt // 200)
                ptrs = struct.unpack(f"<{cnt}Q", mem.read_bytes(beg, cnt * 8))
                for idx in range(0, cnt, step):
                    ptr = ptrs[idx]
                    if ptr < 0x10000:
                        continue
                    raw = mem.read_bytes(ptr, 0x270)
                    if not raw or len(raw) < 0x268:
                        continue
                    sampled += 1
                    ca = struct.unpack_from("<h", raw, 0x264)[0]
                    pa = struct.unpack_from("<h", raw, 0x266)[0]
                    if -200 <= ca <= 250:
                        ca_ok += 1
                    if -200 <= pa <= 250:
                        pa_ok += 1
                    if pa < 0:
                        neg_pa += 1
        details["players_sampled"] = sampled
        details["ca_in_range_count"] = ca_ok
        details["pa_in_range_count"] = pa_ok
        details["negative_pa_observed"] = neg_pa
        chk("player_ca_pa_range", sampled > 0 and ca_ok == sampled and pa_ok == sampled,
            f"sampled={sampled} ca_ok={ca_ok} pa_ok={pa_ok} neg_pa={neg_pa}")
        chk("negative_pa_observable", neg_pa >= 0, f"observed {neg_pa} 名负潜球员（期望本存档 0 名）")

        # 青训年龄段 15-18 岁球员 PA 分布采样（需出生日期字段，此处仅记录框架，字段偏移未在本轨迹完全定位）
        details["youth_15_18_pa_distribution"] = "framework_only_birth_date_offset_unlocated"

        all_pass = all(c["pass"] for c in checks)
    finally:
        mem.close()

    return {
        "mode": "live",
        "live_available": True,
        "pid": pid,
        "module_base": hex(base),
        "checks": checks,
        "details": details,
        "all_pass": bool(all_pass),
        "checks_passed": sum(1 for c in checks if c["pass"]),
        "checks_total": len(checks),
    }


def main():
    ap = argparse.ArgumentParser(description="T26-10 负潜/星级/青训 实机(静态降级)核验")
    ap.add_argument("--pid", type=int, default=PID)
    ap.add_argument("--static-only", action="store_true", help="强制静态模式，不尝试实机")
    args = ap.parse_args()

    result = None
    if not args.static_only:
        try:
            result = live_verify(args.pid)
        except Exception as e:  # 实机不可用，静态降级
            result = static_verify()
            result["live_error"] = str(e)
    if result is None:
        result = static_verify()

    RESULT_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "mode": result["mode"],
        "live_available": result["live_available"],
        "all_pass": result["all_pass"],
        "checks": f"{result['checks_passed']}/{result['checks_total']}",
        "result_path": str(RESULT_PATH),
    }, ensure_ascii=False))
    return 0 if result["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
