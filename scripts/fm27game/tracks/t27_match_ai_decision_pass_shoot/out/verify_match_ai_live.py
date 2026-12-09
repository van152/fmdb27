#!/usr/bin/env python3
"""T27 实机只读验证：FM27 场上 AI 决策与属性映射。

验证目标（只读，不越过安全红线）：
- game_plugin.dll 加载基址与 SizeOfImage（与静态反汇编一致）
- MATCH_COORDINATOR 单例：全局 0x586B690 -> ptr -> vtable RVA 0x4E1D4E0
- TACTICS_MANAGER 单例：全局 0x586F940 -> ptr -> vtable RVA 0x50369F8
- MATCH_PLAYER / TACTICAL_ROLE / XG_SHOT_DATA / MATCH_MANAGER 等 vtable 在 DLL 镜像中可读，首 vfunc 指向执行区
- .rdata 属性名字符串可读（Stamina/Finishing/Passing/Vision/Decisions/Dribbling/Agility/Acceleration/Composure/Technique/Condition/Crossing/Long Shots），真实 RVA 为 0x4E8Cxxx 字符串表
- 核心函数入口指令签名可读（0x1B6640 距离累加、0x34B0E0 动量/战术熟悉度、0x348B00 xG 查表、0x19D0 属性访问器）
- 全局 [0x586B5B8]（xG/动量消费函数读取）可读

安全保证（与 t25_live_broker 一致）：
- 仅 OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)，只读。
- 不附加调试器、不下断点、不挂起线程、不写内存。
- 通过全局文件锁单通道访问，单次读取不超过 16 MB。

输出：tracks/t27_match_ai_decision_pass_shoot/out/verify_result.json
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

FM27_ROOT = Path(r"<fm27game>")
FMRTE_ROOT = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(FMRTE_ROOT))
sys.path.insert(0, str(FMRTE_ROOT / "research"))
sys.path.insert(0, str(FM27_ROOT / "scripts"))

from t25_live_broker import read_live_bytes  # noqa: E402

BASE = 0x7FF9BBE50000
SIZE_OF_IMAGE = 0x1849A000
OUT_DIR = FM27_ROOT / "tracks" / "t27_match_ai_decision_pass_shoot" / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_JSON = OUT_DIR / "verify_result.json"

# 被验证的 vtable（vt_rva）
VTABLE_CHECKS = [
    ("MATCH_COORDINATOR", 0x4E1D4E0),
    ("MATCH_COORDINATOR#2", 0x4E1D4F8),
    ("MATCH_PLAYER", 0x4F9FD08),
    ("TACTICAL_ROLE", 0x4C5E6E8),
    ("XG_SHOT_DATA", 0x4F94388),
    ("MATCH_MANAGER", 0x4F84A98),
    ("MATCH_MOMENTUM_MANAGER", 0x4F81D88),
    ("MATCH_PLAYER_RATINGS_MANAGER", 0x50E0DA8),
    ("MATCH_PLAYER_STATS", 0x4E172F8),
    ("MATCH_SYSTEM", 0x50E1640),
    ("MATCH_MOVEMENT_DIRECTOR", 0x520E138),
    ("FOCAL_POINT_MANAGER", 0x50E9488),
    ("MATCH_TEAM_SELECTOR", 0x5202418),
    ("MATCH_OOP_SCORING_PROVIDER", 0x512E1D0),
    ("MATCH_WEIGHTS_PROVIDER", 0x50AAD60),
]

# 单例全局：(名, global_rva, 期望 vtable_rva)
SINGLETON_CHECKS = [
    ("MATCH_COORDINATOR", 0x586B690, 0x4E1D4E0),
    ("TACTICS_MANAGER", 0x586F940, 0x50369F8),
    ("MATCHDAY_MANAGER", 0x586B518, 0x4DFD180),
    ("PLAY_FIXTURE_MANAGER", 0x586B528, 0x4E0C5B0),
]

# .rdata 属性名字符串：真实 RVA 来自实机扫描（0x4E8Cxxx 字符串表），(名, rva, 期望子串)
RDATA_STRING_CHECKS = [
    ("Conditioning", 0x4E8CC2D, "Condition"),
    ("Acceleration", 0x4E8CD2D, "Acceleration"),
    ("Agility", 0x4E8CD52, "Agility"),
    ("Crossing", 0x4E8CDAD, "Crossing"),
    ("Decisions", 0x4E8CDB6, "Decisions"),
    ("Dribbling", 0x4E8CDC0, "Dribbling"),
    ("Composure", 0x4E8CD95, "Composure"),
    ("Finishing", 0x4E8CDD7, "Finishing"),
    ("First Touch", 0x4E8CDE1, "First Touch"),
    ("Long Shots", 0x4E8CE3C, "Long Shots"),
    ("Stamina", 0x4E8CECC, "Stamina"),
    ("Technique", 0x4E8CEEF, "Technique"),
    ("Vision", 0x4E8CF02, "Vision"),
    ("Passing Style", 0x4E8C835, "Passing"),
]

# 核心函数入口：(名, rva, 期望前若干字节 hex, 长度)
FUNC_ENTRY_CHECKS = [
    ("MATCH_PLAYER::accumulate_position_distance", 0x1B6640, "488b8180020000", 7),   # mov rax,[rcx+0x280]
    ("MATCH_PLAYER::get_dword_field_0x22F0", 0x19D0, "4889d0", 3),                  # mov rax,rdx
    ("momentum/tactical_understanding consumer", 0x34B0E0, "4157", 2),              # push r15
    ("xG table consumer", 0x348B00, "4157", 2),                                    # push r15
]

# 被 xG/动量函数读取的全局
GLOBAL_CHECKS = [
    ("match_engine_global_near_coordinator", 0x586B5B8),
]


def read_u64(addr: int, is_rva: bool = False):
    r = read_live_bytes(addr, 8, is_rva=is_rva)
    if "hex" not in r:
        return None
    return struct.unpack_from("<Q", bytes.fromhex(r["hex"]), 0)[0]


def read_bytes(addr: int, size: int, is_rva: bool = False):
    r = read_live_bytes(addr, size, is_rva=is_rva)
    if "hex" not in r:
        return None
    return bytes.fromhex(r["hex"])


def read_cstr(addr: int, maxlen: int = 64, is_rva: bool = False) -> str | None:
    raw = read_bytes(addr, maxlen, is_rva=is_rva)
    if raw is None:
        return None
    nul = raw.find(b"\x00")
    if nul < 0:
        nul = len(raw)
    return raw[:nul].decode("ascii", errors="replace")


def in_dll_exec(va: int, base: int) -> bool:
    return base <= va < base + SIZE_OF_IMAGE


def main() -> dict:
    result: dict = {
        "track": "t27_match_ai_decision_pass_shoot",
        "pid": 2436,
        "module_base": hex(BASE),
        "size_of_image": hex(SIZE_OF_IMAGE),
        "module_base_live": None,
        "size_of_image_live": None,
        "module_base_match": False,
        "vtable_checks": [],
        "singleton_checks": [],
        "rdata_string_checks": [],
        "func_entry_checks": [],
        "global_checks": [],
        "assertions": [],
    }

    def check(name: str, ok: bool, detail: str = "") -> None:
        result["assertions"].append({"name": name, "ok": bool(ok), "detail": detail})

    # --- 1. 连接并确认模块基址 ---
    sample = read_live_bytes(0x586F940, 8, is_rva=True)
    mod_base = BASE
    if "hex" in sample:
        mod_base = int(sample.get("module_base", hex(BASE)), 16)
        result["module_base_live"] = hex(mod_base)
        result["module_base_match"] = (mod_base == BASE)
        check("dll_base_matches_static", mod_base == BASE,
              f"live base={hex(mod_base)} static={hex(BASE)}")

    def vaddr(rva: int) -> int:
        return mod_base + rva

    # --- 2. vtable 检查（读 DLL 镜像，首 vfunc 必须落在执行区）---
    for name, vt_rva in VTABLE_CHECKS:
        entry = {"name": name, "vt_rva": hex(vt_rva), "ok": False, "detail": ""}
        raw = read_bytes(vaddr(vt_rva), 8, is_rva=False)
        if raw is None:
            entry["detail"] = "vtable unreadable"
            result["vtable_checks"].append(entry)
            check(f"vtable_readable_{name}", False, f"{hex(vt_rva)} unreadable")
            continue
        first_vfunc = struct.unpack_from("<Q", raw, 0)[0]
        entry["first_vfunc_va"] = hex(first_vfunc)
        entry["first_vfunc_rva"] = hex(first_vfunc - mod_base)
        entry["in_dll_exec"] = in_dll_exec(first_vfunc, mod_base)
        entry["ok"] = in_dll_exec(first_vfunc, mod_base)
        entry["detail"] = f"first vfunc {hex(first_vfunc)} (rva {hex(first_vfunc - mod_base)})"
        result["vtable_checks"].append(entry)
        check(f"vtable_{name}_first_vfunc_exec", in_dll_exec(first_vfunc, mod_base), entry["detail"])

    # --- 3. 单例全局：global -> ptr -> vtable -> 期望 vtable_rva ---
    for name, g_rva, expect_vt_rva in SINGLETON_CHECKS:
        entry = {"name": name, "global_rva": hex(g_rva), "ok": False, "detail": ""}
        ptr = read_u64(vaddr(g_rva), is_rva=False)
        entry["ptr"] = hex(ptr) if ptr else None
        if not ptr:
            entry["detail"] = "global unreadable or null ptr"
            result["singleton_checks"].append(entry)
            check(f"singleton_{name}_ptr", False, f"global {hex(g_rva)} unreadable/null")
            continue
        vt = read_u64(ptr, is_rva=False)
        entry["vtable_va"] = hex(vt) if vt else None
        if not vt:
            entry["detail"] = "vtable unreadable or null"
            result["singleton_checks"].append(entry)
            check(f"singleton_{name}_vtable", False, f"ptr {hex(ptr)} vtable null")
            continue
        vt_rva = vt - mod_base if (mod_base <= vt < mod_base + SIZE_OF_IMAGE) else None
        entry["vtable_rva"] = hex(vt_rva) if vt_rva is not None else None
        entry["expect_vtable_rva"] = hex(expect_vt_rva)
        entry["ok"] = (vt_rva == expect_vt_rva)
        entry["detail"] = f"ptr={hex(ptr)} vtable_rva={hex(vt_rva) if vt_rva is not None else None} expect={hex(expect_vt_rva)}"
        result["singleton_checks"].append(entry)
        check(f"singleton_{name}_vtable_rva", vt_rva == expect_vt_rva, entry["detail"])

    # --- 4. .rdata 属性名字符串 ---
    for name, rva, expect_sub in RDATA_STRING_CHECKS:
        entry = {"name": name, "rva": hex(rva), "ok": False, "detail": ""}
        s = read_cstr(vaddr(rva), 64, is_rva=False)
        entry["value"] = s
        ok = s is not None and expect_sub.lower() in s.lower()
        entry["ok"] = ok
        entry["detail"] = f"value={s!r} expect_contains={expect_sub!r}"
        result["rdata_string_checks"].append(entry)
        check(f"rdata_string_{name}", ok, entry["detail"])

    # --- 5. 核心函数入口指令签名（不区分大小写）---
    for name, rva, expect_hex, n in FUNC_ENTRY_CHECKS:
        entry = {"name": name, "rva": hex(rva), "ok": False, "detail": ""}
        raw = read_bytes(vaddr(rva), n, is_rva=False)
        if raw is None:
            entry["detail"] = "unreadable"
            result["func_entry_checks"].append(entry)
            check(f"func_entry_{name}", False, f"{hex(rva)} unreadable")
            continue
        actual = raw.hex()
        entry["actual_hex"] = actual
        entry["expect_hex"] = expect_hex
        entry["ok"] = (actual.lower() == expect_hex.lower())
        entry["detail"] = f"actual={actual} expect={expect_hex}"
        result["func_entry_checks"].append(entry)
        check(f"func_entry_{name}_signature", actual.lower() == expect_hex.lower(), entry["detail"])

    # --- 6. xG/动量全局 [0x586B5B8] ---
    for name, rva in GLOBAL_CHECKS:
        entry = {"name": name, "global_rva": hex(rva), "ok": False, "detail": ""}
        val = read_u64(vaddr(rva), is_rva=False)
        entry["value"] = hex(val) if val else None
        entry["ok"] = val is not None
        entry["detail"] = f"value={hex(val) if val else None}"
        result["global_checks"].append(entry)
        check(f"global_readable_{name}", val is not None, entry["detail"])

    # --- 7. 汇总 ---
    all_ok = all(a["ok"] for a in result["assertions"])
    result["all_assertions_passed"] = bool(all_ok)
    result["assertion_count"] = len(result["assertions"])
    result["passed_count"] = sum(1 for a in result["assertions"] if a["ok"])

    OUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"\nWrote {OUT_JSON}")
    print(f"ALL PASS: {all_ok} ({result['passed_count']}/{result['assertion_count']})")
    return result


if __name__ == "__main__":
    main()
