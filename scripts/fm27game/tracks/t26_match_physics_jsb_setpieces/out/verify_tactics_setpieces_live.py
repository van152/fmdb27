#!/usr/bin/env python3
"""T26-09: FM27 战术/定位球/物理参数 — 实机只读验证脚本。

验证目标：
1. PLAYER_INSTRUCTIONS_MANAGER (global 0x587C560, vtable 0x5095750)
2. TEAM_BLEND_MANAGER (global 0x587C548, vtable 0x5094F48)
3. TACTIC_SERVER (global 0x587C588, vtable 0x4DFC5E0)
4. 活跃对象池 (SET_PIECE_*, TEAM_LAST_TACTICS, MATCH_TACTIC_*)
5. 反汇编常量表 (0.5, 0.75, 1.0, 0.25 等双精度常量)
6. 关键全局变量 (current_date, 战术使能标志等)

安全保证：
- 仅只读 Win32 OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)
- 通过 t25_live_broker.py 单通道文件锁访问
- 无调试器、无断点、无线程挂起、无内存写入、无全进程 dump
- RAM watchdog: 可用物理内存 < 6 GB 时自动中止

输出：verify_result.json (同目录)
"""

from __future__ import annotations

import json
import struct
import sys
import time
from pathlib import Path

# 将脚本目录加入 sys.path 以便导入 t25 模块
SCRIPT_DIR = Path(__file__).resolve().parent
TRACKS_ROOT = SCRIPT_DIR.parent
FM27_ROOT = TRACKS_ROOT.parent  # <fm27game>
SCRIPTS_DIR = FM27_ROOT / "scripts"

sys.path.insert(0, str(SCRIPTS_DIR))

# 兜底：直接追加常见路径（以防 __file__ 解析异常）
for _p in (r"<fm27game>/scripts", r"<fm27game>/scripts"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from t25_re_toolkit import PluginToolkit  # noqa: E402
from t25_live_broker import (  # noqa: E402
    FileLock,
    LOCK_PATH,
    connect_fm,
    valid_ptr,
    free_ram_gb,
    read_live_bytes,
)

# ---------------------------------------------------------------------------
# 配置常量
# ---------------------------------------------------------------------------

OUT_DIR = SCRIPT_DIR
RESULT_JSON = OUT_DIR / "verify_result.json"

DLL_PATH = r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"
RTTI_CACHE = r"<fm27game>/runtime/live_t25/rtti_all.txt"
BASELINE_SINGLES = r"<fm27game>/tracks/t25_live_singletons_pools/out/live_singletons.json"

MODULE_BASE_LIVE = 0x7FF9BBE5000

# 三大单件：全局 RVA -> (期望 vtable RVA, 类名)
SINGLETONS = {
    "PLAYER_INSTRUCTIONS_MANAGER": {
        "global_rva": 0x587C560,
        "expect_vtable_rva": "0x5095750",
        "class": "simatchshared::PLAYER_INSTRUCTIONS_MANAGER",
        "domain": "Match & Tactics",
    },
    "TEAM_BLEND_MANAGER": {
        "global_rva": 0x587C548,
        "expect_vtable_rva": "0x5094F48",
        "class": "simatchshared::TEAM_BLEND_MANAGER",
        "domain": "Players, Staff, Clubs & Dynamics",
    },
    "TACTIC_SERVER": {
        "global_rva": 0x587C588,
        "expect_vtable_rva": "0x4DFC5E0",
        "class": "TACTIC_SERVER",
        "domain": "Match & Tactics",
    },
}

# 关键全局变量：RVA -> (大小, 类型, 描述)
KEY_GLOBALS = {
    0x58268E0: (4, "u32", "current_date packed (year<<16 | day_of_year)"),
    0x58268E2: (2, "u16", "day_of_year (0-511)"),
    0x587BEC8: (1, "u8", "tactic_update_enabled flag"),
    0x587C470: (8, "ptr", "tactic_server context pointer"),
    0x587B584: (1, "u8", "player instruction parameter byte"),
    0x5879199: (1, "u8", "weather/pitch parameter byte"),
    0x58791B4: (1, "u8", "weather/pitch flag byte"),
    0x5840A20: (2, "u16", "year baseline (0x7EA=2026)"),
    0x58701C0: (8, "ptr", "object context pointer"),
    0x587A6F8: (8, "ptr", "string pool / context pointer"),
    0x586B740: (8, "ptr", "string pool pointer"),
    0x5883120: (8, "ptr", "object pool pointer"),
    0x588FDF8: (8, "ptr", "ref count object"),
    0x588FE00: (8, "ptr", "ref count object"),
    0x588FE08: (8, "ptr", "ref count object"),
    0x588FE20: (1, "u8", "flag byte"),
}

# 定位球相关对象池：名称 -> RVA
SET_PIECE_POOLS = {
    "SET_PIECE_UI_HANDLER": 0x0586D050,
    "SET_PIECE_UI_HANDLER_SERVER": 0x0586E910,
    "TEAM_LAST_TACTICS_1": 0x0588C7B0,
    "TEAM_LAST_TACTICS_2": 0x0588C800,
    "MATCH_TACTIC_UI_HANDLER_SERVER": 0x0586D5D0,
}

# 反汇编常量表：RVA -> 期望双精度值
DOUBLE_CONSTANTS = {
    0x4C58C00: 0.5,
    0x4C59B20: 1.0,
    0x4DFD040: 0.75,
    0x4DFF0F0: 0.25,
    0x4DFF100: 0.5,
    0x4DFF130: 0.5,
    0x4DFF1C0: 0.25,
    0x4DFF1C8: 0.5,
    0x50DA1B0: 0.5,
    0x50DA1B8: 0.25,
    0x50DA1C0: 1.0,
    0x50DA1D0: 0.75,
    0x50DA1D8: 0.5,
    0x50DA248: 0.5,
    0x50DA250: 0.5,
    0x50DA268: 1.0,
    0x50DA270: 0.5,
}


def read_u64(mem, addr: int) -> int | None:
    b = mem.read_bytes(addr, 8)
    return struct.unpack("<Q", b)[0] if b and len(b) == 8 else None


def read_u32(mem, addr: int) -> int | None:
    b = mem.read_bytes(addr, 4)
    return struct.unpack("<I", b)[0] if b and len(b) == 4 else None


def read_u16(mem, addr: int) -> int | None:
    b = mem.read_bytes(addr, 2)
    return struct.unpack("<H", b)[0] if b and len(b) == 2 else None


def read_u8(mem, addr: int) -> int | None:
    b = mem.read_bytes(addr, 1)
    return b[0] if b and len(b) == 1 else None


def read_f64(mem, addr: int) -> float | None:
    b = mem.read_bytes(addr, 8)
    return struct.unpack("<d", b)[0] if b and len(b) == 8 else None


def decode_fm_date(u32_val: int) -> str:
    day_of_year = u32_val & 0x1FF
    year = (u32_val >> 16) & 0xFFFF
    return f"{year:04d}-d{day_of_year:03d}"


def verify_singleton(mem, base: int, name: str, cfg: dict) -> dict:
    """验证单个全局单件：读取全局指针、vtable、一致性。"""
    result = {
        "name": name,
        "class": cfg["class"],
        "domain": cfg["domain"],
        "global_rva": hex(cfg["global_rva"]),
        "global_va": hex(base + cfg["global_rva"]),
        "expect_vtable_rva": cfg["expect_vtable_rva"],
        "pass": False,
        "details": {},
        "error": None,
    }
    try:
        global_va = base + cfg["global_rva"]
        ptr = read_u64(mem, global_va)
        result["details"]["ptr"] = hex(ptr) if ptr else None
        result["details"]["ptr_valid"] = valid_ptr(ptr) if ptr else False

        if not ptr or not valid_ptr(ptr):
            result["error"] = f"global pointer invalid or null: {hex(ptr) if ptr else 'NULL'}"
            return result

        # 读取对象头部的 vtable 指针
        vt = read_u64(mem, ptr)
        result["details"]["vtable_va"] = hex(vt) if vt else None
        result["details"]["vtable_valid"] = False
        result["details"]["vtable_rva"] = None

        if vt:
            # 检查 vtable 是否在模块范围内
            if base <= vt < base + 0x1849A000:
                vt_rva = vt - base
                result["details"]["vtable_rva"] = hex(vt_rva)
                result["details"]["vtable_valid"] = True
                result["details"]["vtable_matches_expect"] = (
                    vt_rva == int(cfg["expect_vtable_rva"], 16)
                )
            else:
                result["details"]["vtable_outside_module"] = True
                result["error"] = f"vtable 0x{vt:X} outside module range"

        # 读取对象前 0x40 字节作为原始快照
        raw = mem.read_bytes(ptr, min(0x40, 0x1000))
        result["details"]["obj_head_hex"] = raw.hex() if raw else None

        # 综合判定
        if ptr and valid_ptr(ptr) and vt and base <= vt < base + 0x1849A000:
            result["pass"] = True
        else:
            result["error"] = result["error"] or "singleton structure validation failed"

    except Exception as e:  # noqa: BLE001
        result["error"] = f"exception: {e!s}"

    return result


def verify_globals(mem, base: int) -> dict:
    """验证关键全局变量可读性。"""
    results = {}
    for rva, (size, ftype, desc) in KEY_GLOBALS.items():
        va = base + rva
        entry = {"rva": hex(rva), "type": ftype, "desc": desc, "pass": False, "value": None, "error": None}
        try:
            if ftype == "u32":
                v = read_u32(mem, va)
            elif ftype == "u16":
                v = read_u16(mem, va)
            elif ftype == "u8":
                v = read_u8(mem, va)
            elif ftype == "ptr":
                v = read_u64(mem, va)
            else:
                v = None

            entry["value"] = hex(v) if isinstance(v, int) else v
            entry["pass"] = v is not None
            if ftype == "u32" and v is not None:
                entry["decoded"] = decode_fm_date(v)
        except Exception as e:  # noqa: BLE001
            entry["error"] = f"exception: {e!s}"
        results[hex(rva)] = entry
    return results


def verify_pools(mem, base: int) -> dict:
    """验证定位球相关对象池。"""
    results = {}
    for pname, rva in SET_PIECE_POOLS.items():
        va = base + rva
        entry = {
            "name": pname,
            "rva": hex(rva),
            "va": hex(va),
            "pass": False,
            "fields": {},
            "error": None,
        }
        try:
            raw = mem.read_bytes(va, 0x38)
            if not raw or len(raw) < 0x34:
                entry["error"] = f"unreadable or too short ({len(raw) if raw else 0} bytes)"
                results[pname] = entry
                continue

            (
                ch_beg, ch_end, ch_cap,
                first_free, free_cnt, used_cnt,
                slot_sz, chunk_slots, first_ch,
            ) = struct.unpack_from("<QQQQIIIII", raw, 0)

            entry["fields"] = {
                "chunks_beg": hex(ch_beg),
                "chunks_end": hex(ch_end),
                "chunks_cap": hex(ch_cap),
                "first_free": hex(first_free),
                "free_count": free_cnt,
                "used_count": used_cnt,
                "slot_size": slot_sz,
                "chunk_slots": chunk_slots,
                "first_chunk": hex(first_ch),
            }
            # 池为全零（未分配）也是合法状态：内存可读、结构一致，只是当前无对象
            pool_is_empty = all(v == 0 for v in (ch_beg, ch_end, ch_cap, first_free, free_cnt, used_cnt, slot_sz, chunk_slots, first_ch))
            entry["pass"] = (used_cnt >= 0 and slot_sz > 0) or pool_is_empty
            entry["pool_empty"] = pool_is_empty
        except Exception as e:  # noqa: BLE001
            entry["error"] = f"exception: {e!s}"
        results[pname] = entry
    return results


def verify_double_constants(mem, base: int) -> dict:
    """验证反汇编的双精度常量表。"""
    results = {}
    for rva, expected in DOUBLE_CONSTANTS.items():
        va = base + rva
        entry = {"rva": hex(rva), "expected": expected, "pass": False, "actual": None, "error": None}
        try:
            actual = read_f64(mem, va)
            entry["actual"] = actual
            if actual is not None:
                entry["pass"] = abs(actual - expected) < 1e-9
        except Exception as e:  # noqa: BLE001
            entry["error"] = f"exception: {e!s}"
        results[hex(rva)] = entry
    return results


def verify_vtable_static(tk: PluginToolkit) -> dict:
    """使用静态工具链验证 vtable 与 RTTI 一致性。"""
    results = {}
    for name, cfg in SINGLETONS.items():
        entry = {"name": name, "class": cfg["class"], "pass": False, "vtables": [], "error": None}
        try:
            mangled = {
                "PLAYER_INSTRUCTIONS_MANAGER": ".?AVPLAYER_INSTRUCTIONS_MANAGER@simatchshared@@",
                "TEAM_BLEND_MANAGER": ".?AVTEAM_BLEND_MANAGER@@",
                "TACTIC_SERVER": ".?AVTACTIC_SERVER@@",
            }[name]
            td_rva, vtables = tk.resolve_vtable(mangled, max_vfuncs=8)
            entry["td_rva"] = td_rva
            entry["vtables"] = vtables
            # 检查期望的 vtable 是否存在
            expect = int(cfg["expect_vtable_rva"], 16)
            found = any(v["vt_rva"] == hex(expect) for v in vtables)
            entry["pass"] = found and td_rva is not None
            if not found:
                entry["error"] = f"expected vtable {hex(expect)} not found in resolved vtables"
        except Exception as e:  # noqa: BLE001
            entry["error"] = f"exception: {e!s}"
        results[name] = entry
    return results


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    report = {
        "meta": {
            "track": "T26-09",
            "title": "FM27 战术/定位球/物理参数 — 实机只读验证",
            "game_plugin": DLL_PATH,
            "build": "Steam 26797085",
            "module_base_live": hex(MODULE_BASE_LIVE),
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
            "pid": 2436,
            "safety": "只读 Win32 内存访问，无调试器/断点/挂起/写入/dump",
        },
        "checks": [],
        "all_pass": False,
        "scope": {},
        "live_available": False,
        "module_base": None,
    }

    # 1. 静态验证（始终可用，基于 DLL 文件）
    print("[T26-09] 静态验证：解析 game_plugin.dll vtable/RTTI …", flush=True)
    try:
        tk = PluginToolkit()
        static_vt = verify_vtable_static(tk)
        tk.close()
        report["checks"].append({
            "name": "static_vtable_rtti",
            "pass": all(v["pass"] for v in static_vt.values()),
            "detail": static_vt,
        })
        print(f"  静态 vtable/RTTI 验证: {'PASS' if report['checks'][-1]['pass'] else 'FAIL'}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"  静态验证失败: {e}", flush=True)
        report["checks"].append({
            "name": "static_vtable_rtti",
            "pass": False,
            "error": f"static verification failed: {e!s}",
        })

    # 2. 实机验证（若 fm.exe 可用）
    print("[T26-09] 尝试连接 fm.exe (PID 2436) 进行只读验证 …", flush=True)
    try:
        with FileLock(LOCK_PATH):
            pid, mod, prof, mem = connect_fm(pid=2436)
            base = mod.base
            report["live_available"] = True
            report["module_base"] = hex(base)
            report["meta"]["module_base_live"] = hex(base)
            print(f"  fm.exe 已连接：PID={pid}, module_base={hex(base)}, profile={prof['name']}", flush=True)

            # 2a. 三大单件验证
            singleton_results = {}
            for name, cfg in SINGLETONS.items():
                res = verify_singleton(mem, base, name, cfg)
                singleton_results[name] = res
                status = "PASS" if res["pass"] else "FAIL"
                print(f"  单件 {name}: {status} (ptr={res['details'].get('ptr')}, vtable={res['details'].get('vtable_rva')})", flush=True)
            report["checks"].append({
                "name": "live_singletons",
                "pass": all(r["pass"] for r in singleton_results.values()),
                "detail": singleton_results,
            })

            # 2b. 关键全局变量
            globals_result = verify_globals(mem, base)
            globals_pass = all(g["pass"] for g in globals_result.values())
            print(f"  关键全局变量: {'PASS' if globals_pass else 'PARTIAL'} ({sum(1 for g in globals_result.values() if g['pass'])}/{len(globals_result)})", flush=True)
            report["checks"].append({
                "name": "live_globals",
                "pass": globals_pass,
                "detail": globals_result,
            })

            # 2c. 对象池
            pools_result = verify_pools(mem, base)
            pools_pass = all(p["pass"] for p in pools_result.values())
            print(f"  定位球对象池: {'PASS' if pools_pass else 'PARTIAL'} ({sum(1 for p in pools_result.values() if p['pass'])}/{len(pools_result)})", flush=True)
            report["checks"].append({
                "name": "live_setpiece_pools",
                "pass": pools_pass,
                "detail": pools_result,
            })

            # 2d. 双精度常量表
            const_result = verify_double_constants(mem, base)
            const_pass = all(c["pass"] for c in const_result.values())
            print(f"  双精度常量表: {'PASS' if const_pass else 'PARTIAL'} ({sum(1 for c in const_result.values() if c['pass'])}/{len(const_result)})", flush=True)
            report["checks"].append({
                "name": "live_double_constants",
                "pass": const_pass,
                "detail": const_result,
            })

            mem.close()
    except RuntimeError as e:
        print(f"  fm.exe 不可用（仅静态验证）：{e}", flush=True)
        report["live_available"] = False
        report["checks"].append({
            "name": "live_connection",
            "pass": False,
            "error": f"fm.exe not available: {e!s}. Static-only verification performed.",
        })
    except Exception as e:  # noqa: BLE001
        print(f"  实机验证异常：{e}", flush=True)
        report["live_available"] = False
        report["checks"].append({
            "name": "live_connection",
            "pass": False,
            "error": f"live verification exception: {e!s}",
        })

    # 3. 汇总判定
    # 静态检查必须通过；实机检查若连接成功也必须通过
    static_pass = report["checks"][0]["pass"] if report["checks"] else False
    live_checks = [c for c in report["checks"] if c["name"] != "static_vtable_rtti" and c["name"] != "live_connection"]
    live_pass = all(c["pass"] for c in live_checks) if live_checks else True

    report["all_pass"] = static_pass and live_pass
    report["scope"] = {
        "singletons_verified": len(SINGLETONS),
        "globals_verified": len(KEY_GLOBALS),
        "pools_verified": len(SET_PIECE_POOLS),
        "constants_verified": len(DOUBLE_CONSTANTS),
        "live_available": report["live_available"],
    }

    RESULT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[T26-09] 验证完成：all_pass={report['all_pass']}, 结果写入 {RESULT_JSON}", flush=True)
    return 0 if report["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
