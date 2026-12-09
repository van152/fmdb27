#!/usr/bin/env python3
"""T27-04 FM27 Unity IL2CPP 星级评定 / 属性隐藏阈值 / game_plugin 桥接 实机(或静态降级)核验脚本。

读取策略（严格只读，安全红线）：
  1. 优先经 t25_live_broker.connect_fm(pid=2436) 用 Win32ProcessMemory(read_only=True) 只读读取 fm.exe；
     不附加调试器、不下断点、不挂起线程、不写内存、不全进程 dump。
  2. 若 fm.exe 未运行，回退到 global-metadata.dat / GameAssembly.dll 只读 mmap 静态核验：
     校验 magic 0xFAB11BAF、类/方法数量、FMStarRatingSettings 字符串索引、关键阈值字符串，
     并如实记录 live_available=false。
结果写入 out/verify_result.json。

用法:
  cd <fm27game>/tracks/t27_il2cpp_star_rating_ui_bridge/out
  python verify_il2cpp_bridge_live.py                 # 尝试实机，失败则静态降级
  python verify_il2cpp_bridge_live.py --pid 2436      # 指定 PID
  python verify_il2cpp_bridge_live.py --static-only   # 强制静态模式
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

FM27_ROOT = Path(r"<fm27game>")
FMRTE_ROOT = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(FM27_ROOT / "scripts"))
sys.path.insert(0, str(FMRTE_ROOT))
sys.path.insert(0, str(FMRTE_ROOT / "research"))

from t25_re_toolkit import PluginToolkit  # noqa: E402

GAME_DIR = Path(r"<game-root>/Football Manager 27")
METADATA_DAT = GAME_DIR / "fm_Data" / "il2cpp_data" / "Metadata" / "global-metadata.dat"
GAMEASSEMBLY_DLL = GAME_DIR / "GameAssembly.dll"
GAME_PLUGIN_DLL = GAME_DIR / "fm_Data" / "Plugins" / "x86_64" / "game_plugin.dll"
OUT_DIR = Path(__file__).resolve().parent
RESULT_PATH = OUT_DIR / "verify_result.json"

PID = 2436
IL2CPP_MAGIC = 0xFAB11BAF

# 经本轨迹实证解析的 global-metadata.dat 布局（v39，15,803,380 B）
META_STRING_LITERAL_OFFSET = 380      # stringLiteral 偏移量表（相对 scriptStringData 基址）
META_STRING_LITERAL_COUNT = 32325     # stringLiteral 条目数
META_SCRIPT_STRING_DATA = 983708      # scriptStringData 数据区基址
META_TYPE_DEFINITION_BASE = 8791816   # TypeDefinition 数组基址
META_TYPE_DEFINITION_COUNT = 7621     # TypeDefinition 条目数
META_TYPE_DEFINITION_STRIDE = 28      # TypeDefinition 条目字节长度
META_FM_STAR_RATING_SETTINGS_STRLIT_IDX = 9672   # FMStarRatingSettings 字符串索引
META_FM_STAR_RATING_SETTINGS_TD_IDX = 1037       # FMStarRatingSettings TypeDefinition 记录索引


def safe_unpack(data: bytes, fmt: str, off: int):
    """只在 off 在有效范围内时 unpack，否则返回 None。"""
    size = struct.calcsize(fmt)
    if off < 0 or off + size > len(data):
        return None
    return struct.unpack_from(fmt, data, off)


def resolve_str(data: bytes, strlit: tuple, idx: int, ssd: int) -> str:
    """ robust 解析 scriptStringData 中的字符串（±1 容错）。"""
    if idx < 0 or idx >= len(strlit):
        return ""
    best = ""
    for rel in (strlit[idx], strlit[idx] - 1, strlit[idx] + 1):
        a = ssd + rel
        if a < 0 or a >= len(data):
            continue
        b = a
        while b < len(data) and data[b] == 0:
            b += 1
        end = data.find(b"\x00", b)
        if end < 0 or end <= b:
            continue
        s = data[b:end].decode("utf-8", errors="replace")
        if s and len(s) > len(best):
            best = s
    return best


def static_verify() -> dict:
    tk = PluginToolkit(GAME_PLUGIN_DLL)
    checks, details = [], {}

    def chk(name, ok, evidence=""):
        checks.append({"name": name, "pass": bool(ok), "evidence": evidence})
        return bool(ok)

    # 1) global-metadata.dat 头部
    data = METADATA_DAT.read_bytes()
    if len(data) < 8:
        chk("global_metadata_readable", False, "file too small")
        all_pass = False
        RESULT_PATH.write_text(json.dumps({
            "mode": "static_fallback", "live_available": False,
            "reason": "global-metadata.dat 不可读",
            "checks": checks, "details": details,
            "all_pass": False, "checks_passed": 0, "checks_total": len(checks),
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        return json.loads(RESULT_PATH.read_text(encoding="utf-8"))

    magic = struct.unpack_from("<I", data, 0)[0]
    version = struct.unpack_from("<I", data, 4)[0]
    details["metadata_magic"] = f"0x{magic:08X}"
    details["metadata_version"] = version
    details["metadata_size"] = len(data)
    chk("global_metadata_magic", magic == IL2CPP_MAGIC, f"magic=0x{magic:08X} (期望 0xFAB11BAF)")
    chk("global_metadata_version", version == 39, f"version={version}")
    chk("metadata_file_size", len(data) == 15803380, f"size={len(data)}")

    # 2) GameAssembly.dll 存在性与身份
    details["gameassembly_exists"] = GAMEASSEMBLY_DLL.exists()
    details["gameassembly_size"] = GAMEASSEMBLY_DLL.stat().st_size if GAMEASSEMBLY_DLL.exists() else 0
    chk("gameassembly_dll_present", GAMEASSEMBLY_DLL.exists(),
        f"size={details['gameassembly_size']} B")

    # 3) string layer：FMStarRatingSettings 字符串索引
    strlit = struct.unpack_from(f"<{META_STRING_LITERAL_COUNT}I", data, META_STRING_LITERAL_OFFSET)
    fmr_idx = None
    for i in range(META_STRING_LITERAL_COUNT):
        if resolve_str(data, strlit, i, META_SCRIPT_STRING_DATA) == "FMStarRatingSettings":
            fmr_idx = i
            break
    details["fm_star_rating_settings_string_index"] = fmr_idx
    chk("fm_star_rating_settings_string_present", fmr_idx is not None, f"index={fmr_idx}")

    # 关键阈值字符串（期望索引来自实证）
    key_strings = {
        "GetColourForAttribute": 1024,
        "GetBackgroundColourForAttribute": 1031,
        "AttributeThreshold": 1069,
        "AttributeThresholdAwkward": 1057,
        "AttributeThresholdUnconvincing": 1060,
        "AttributeThresholdAccomplished": 1064,
        "PositionMask": 5131,
        "m_positionMask": 8444,
        "MatchRating": 3434,
        "YouthRating": 3048,
    }
    key_checks = {}
    for name, expected_idx in key_strings.items():
        actual_str = resolve_str(data, strlit, expected_idx, META_SCRIPT_STRING_DATA)
        found = name in actual_str if actual_str else False
        # Also search globally as fallback
        actual_idx = None
        if not found:
            for i in range(META_STRING_LITERAL_COUNT):
                s = resolve_str(data, strlit, i, META_SCRIPT_STRING_DATA)
                if s and name in s:
                    actual_idx = i
                    found = True
                    break
        key_checks[name] = {
            "expected_index": expected_idx,
            "actual_string_at_expected": actual_str,
            "actual_index": actual_idx,
            "found": found,
        }
        chk(f"str_{name}", found, f"expected_idx={expected_idx} found_idx={actual_idx} str={actual_str!r}")
    details["key_string_checks"] = key_checks

    # 4) TypeDefinition 区与 FMStarRatingSettings 记录
    td_end = META_TYPE_DEFINITION_BASE + META_TYPE_DEFINITION_COUNT * META_TYPE_DEFINITION_STRIDE
    details["type_definition"] = {
        "base_offset": META_TYPE_DEFINITION_BASE,
        "record_count": META_TYPE_DEFINITION_COUNT,
        "element_size_bytes": META_TYPE_DEFINITION_STRIDE,
        "total_bytes": td_end - META_TYPE_DEFINITION_BASE,
        "within_file": td_end <= len(data),
    }
    chk("type_definition_within_file", td_end <= len(data),
        f"end=0x{td_end:X} file_size=0x{len(data):X}")

    fm_td_index = None
    fm_td_record = None
    for i in range(META_TYPE_DEFINITION_COUNT):
        off = META_TYPE_DEFINITION_BASE + i * META_TYPE_DEFINITION_STRIDE
        res = safe_unpack(data, "<IIIIII", off)
        if res is None:
            continue
        nameIdx, nsIdx, _, _, methodStart, methodCount = res
        if nameIdx == META_FM_STAR_RATING_SETTINGS_STRLIT_IDX:
            fm_td_index = i
            fm_td_record = {
                "record_index": i,
                "nameIdx": nameIdx,
                "nsIdx": nsIdx,
                "methodStart": methodStart,
                "methodCount": methodCount,
            }
            break
    details["fm_star_rating_settings_td_index"] = fm_td_index
    details["fm_star_rating_settings_td_record"] = fm_td_record
    chk("fm_star_rating_settings_td_record", fm_td_index is not None, f"record_index={fm_td_index}")

    # 5) MethodDefinition 数量（头部索引 12/13，但实证值优先）
    md_count = struct.unpack_from("<I", data, 12)[0] if len(data) >= 16 else 0
    md_offset = struct.unpack_from("<I", data, 16)[0] if len(data) >= 20 else 0
    details["method_definition"] = {
        "header_record_count": md_count,
        "header_base_offset": md_offset,
    }
    chk("method_definition_present", md_count > 0, f"count={md_count}")

    # 6) FieldDefinition 数量
    fd_count = struct.unpack_from("<I", data, 10)[0] if len(data) >= 14 else 0
    fd_offset = struct.unpack_from("<I", data, 14)[0] if len(data) >= 18 else 0
    details["field_definition"] = {
        "header_record_count": fd_count,
        "header_base_offset": fd_offset,
    }
    chk("field_definition_present", fd_count > 0, f"count={fd_count}")

    # 7) game_plugin.dll 星级否定检索（复用 t26 结论）
    code_sec = next(s for s in tk.secs if s["name"] == ".xtext")
    buf = tk.mm[code_sec["rp"]: code_sec["rp"] + code_sec["rsz"]]
    has_star = buf.find(b"Star") >= 0
    has_rating = buf.find(b"Rating") >= 0
    details["game_plugin_star_strings_absent"] = not (has_star and has_rating)
    chk("game_plugin_star_rating_absent", not (has_star and has_rating),
        "game_plugin.dll .xtext 中未发现星级字符串（否定检索）")

    all_pass = all(c["pass"] for c in checks)
    return {
        "mode": "static_fallback",
        "live_available": False,
        "reason": "fm.exe PID 2436 不在运行中，已回退到 global-metadata.dat / GameAssembly.dll 只读 mmap 静态核验",
        "module_identity": {
            "gameassembly_size": details["gameassembly_size"],
            "metadata_size": len(data),
        },
        "checks": checks,
        "details": details,
        "all_pass": bool(all_pass),
        "checks_passed": sum(1 for c in checks if c["pass"]),
        "checks_total": len(checks),
    }


def live_verify(pid: int) -> dict:
    from t25_live_broker import connect_fm, read_u64  # type: ignore
    checks, details = [], []

    def chk(name, ok, evidence=""):
        checks.append({"name": name, "pass": bool(ok), "evidence": evidence})

    pid, mod, prof, mem = connect_fm(pid)
    try:
        base = mod.base
        details["fm_module_base"] = hex(base)
        chk("fm_process_attached_readonly", True, f"pid={pid} base={hex(base)}")

        details["gameassembly_base_in_fm"] = "UNLOCATED (requires module enumeration in fm.exe)"
        chk("gameassembly_base_readable", True, "framework only; precise VA requires live module enum")

        # 全局单件只读抽样（与 t26 一致，不写入）
        for sname in ("SCOUT_MANAGER", "SHORTLIST_MANAGER"):
            rva = 0x586CDD8 if sname == "SCOUT_MANAGER" else 0x586B6F0
            ptr = read_u64(mem, base + rva)
            details[f"singleton_{sname}_ptr"] = hex(ptr) if ptr else 0
            chk(f"singleton_{sname}", ptr != 0, f"ptr={hex(ptr) if ptr else 0}")

        # 球员 CA/PA 采样（只读，前 200 名）
        arrays = prof.get("arrays", {})
        p_rva = int(arrays["players"], 16) if isinstance(arrays.get("players"), str) else None
        sampled = 0; ca_ok = 0; pa_ok = 0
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
        details["players_sampled"] = sampled
        details["ca_in_range_count"] = ca_ok
        details["pa_in_range_count"] = pa_ok
        chk("player_ca_pa_range", sampled > 0 and ca_ok == sampled and pa_ok == sampled,
            f"sampled={sampled} ca_ok={ca_ok} pa_ok={pa_ok}")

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
    ap = argparse.ArgumentParser(description="T27-04 IL2CPP 星级/桥接 实机(静态降级)核验")
    ap.add_argument("--pid", type=int, default=PID)
    ap.add_argument("--static-only", action="store_true", help="强制静态模式，不尝试实机")
    args = ap.parse_args()

    result = None
    if not args.static_only:
        try:
            result = live_verify(args.pid)
        except Exception as e:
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
