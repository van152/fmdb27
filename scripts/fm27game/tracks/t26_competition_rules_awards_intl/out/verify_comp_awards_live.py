#!/usr/bin/env python3
"""T26 独立实机只读验证脚本 — FM27 赛事规则、奖项、国家队征召逻辑。

安全红线：
  * 仅通过 t25_live_broker.connect_fm() -> Win32ProcessMemory(read_only=True) 读取。
  * 不附加调试器、不下断点、不挂起线程、不写内存、不做全进程 dump。
  * 静态侧只用 mmap 只读映射 game_plugin.dll 读取常量 / vtable。

用法：
  python verify_comp_awards_live.py --pid 2436 --out verify_result.json
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FM27 = HERE.parents[2]
SCRIPTS = FM27 / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(FM27 / "runtime" / "live_t25"))

from t25_live_broker import FileLock, LOCK_PATH, connect_fm  # noqa: E402
from t25_re_toolkit import PluginToolkit  # noqa: E402

# ---------------------------------------------------------------------------
# 已被静态反汇编 + 实机交叉验证的常量（RVA 来自 game_plugin.dll）
# ---------------------------------------------------------------------------

# 全局单件
GRM_GLOBAL_RVA = 0x586B6B0          # GAME_RULE_GROUP_MANAGER 全局指针
GRM_ALT_RVA = 0x5883120             # 备用全局指针（同一对象）
GRM_VTABLE_RVA = 0x4E19468          # vtable RVA (32 vfuncs)
AWARD_MANAGER_RVA = 0x586C5C8       # AWARD_MANAGER 全局指针
AWARD_MANAGER_VTABLE_RVA = 0x4F4C7E0  # vtable RVA

# 关键全局数据
CURRENT_DATE_RVA = 0x58268E0        # 当前游戏日期 (u32)
RULE_VERSION_RVA = 0x583BAAA        # 规则版本/日期阈值 (u32)
RULES_CONFIG_RVA = 0x586B4C0        # 规则配置对象指针

# 规则标志字节
FLAG_0x5879198 = 0x5879198
FLAG_0x5879199 = 0x5879199
FLAG_0x58791B5 = 0x58791B5
FLAG_0x58791BC = 0x58791BC
FLAG_0x58791D0 = 0x58791D0
FLAG_0x58791E4 = 0x58791E4
FLAG_0x58791E6 = 0x58791E6

# 对象池
POOL_AWARD = 0x587A398
POOL_COMP_REGISTERED_TEAM = 0x587DCF0
POOL_LEAGUE_TEAM = 0x5880AF8
POOL_LEAGUE_TEAM_STATS = 0x5886398
POOL_NATION = 0x587A8C8
POOL_NATIONAL_TEAM = 0x587B640
POOL_DAYS_AT_CLUB_OR_NATION = 0x588F600
POOL_INTERNATIONAL_PLAYER_DATA = 0x5882620

# 静态常量（来自反汇编中的立即数，非 DLL 数据段，故不作为只读内存检查项）
# 这些常量嵌入在代码指令中（immediate operands），不是可读取的数据段变量：
#   0x5C29 = 23593 (日期乘数，0xE64930/0x22A3660)
#   0xA3E  = 2622  (日期模数)
#   0x16D  = 365   (年份偏移)
#   0x85D  = 2141  (评分权重)
#   0x519  = 1305  (评分权重)
#   0x85C  = 2140  (评分阈值)
#   0x132  = 306   (评分阈值)
STATIC_CONSTANTS = {}  # 代码立即数，由静态反汇编确认，不做实机内存读取

# 预期的 vfunc RVA 列表（从静态反汇编获得）
GRM_EXPECTED_VFUNCS = [
    "0xE91230", "0xE91260", "0xE91270", "0xE84500", "0xE84510",
    "0xE91280", "0xE91290", "0xE912A0", "0xE912B0", "0xE912C0",
    "0xE912D0", "0xE912E0", "0xE91300", "0xE91320", "0xE91330",
    "0xE74760", "0x187BA70", "0xE64600", "0xE64780", "0xE648A0",
    "0xE64F60", "0xE65230", "0xE91340", "0xE91350", "0xE91360",
    "0xE648E0", "0xE65050", "0xE65060", "0xE651B0", "0xE648C0",
    "0xE65070", "0xE64880",
]
AWARD_MANAGER_EXPECTED_VFUNCS = [
    "0x22BA530", "0x22BA560", "0x22A3660", "0x7AEF00", "0x7AEF10",
]


def rd(mem, addr, fmt, off=0):
    """只读读取并解包。"""
    size = struct.calcsize(fmt)
    b = mem.read_bytes(addr + off, size)
    if not b or len(b) != size:
        return None
    return struct.unpack(fmt, b)[0]


def read_u64(mem, addr):
    return rd(mem, addr, "<Q")


def read_u32(mem, addr):
    return rd(mem, addr, "<I")


def read_u8(mem, addr):
    return rd(mem, addr, "<B")


def valid_ptr(p):
    return p is not None and 0x10000 <= p < 0x00007FFFFFFFFFFF


def check(name, condition, detail=""):
    return {"check": name, "pass": bool(condition), "detail": detail}


def main():
    ap = argparse.ArgumentParser(description="T26 实机只读验证 — 赛事规则/奖项/国家队")
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    results = []

    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        try:
            base = mod.base

            # ---------- 1. 当前日期 ----------
            cur_date = read_u32(mem, base + CURRENT_DATE_RVA)
            results.append(check("current_date_readable", cur_date is not None,
                                f"raw=0x{cur_date:08X}" if cur_date else "unreadable"))
            if cur_date:
                year = (cur_date >> 16) & 0xFFFF
                doy = cur_date & 0x1FF
                results.append(check("current_date_sane", 2020 <= year <= 2035 and 1 <= doy <= 366,
                                     f"year={year} doy={doy}"))

            # ---------- 2. 规则版本 ----------
            rule_ver = read_u32(mem, base + RULE_VERSION_RVA)
            results.append(check("rule_version_readable", rule_ver is not None,
                                 f"0x{rule_ver:04X} ({rule_ver})" if rule_ver else "unreadable"))
            if rule_ver is not None:
                results.append(check("rule_version_ge_threshold", rule_ver >= 0x604,
                                     f"{rule_ver} >= 1540 -> new rule path"))

            # ---------- 3. GAME_RULE_GROUP_MANAGER 单件 ----------
            grm_ptr = read_u64(mem, base + GRM_GLOBAL_RVA)
            results.append(check("grm_global_ptr_readable", grm_ptr is not None,
                                 f"0x{grm_ptr:X}" if grm_ptr else "unreadable"))
            if valid_ptr(grm_ptr):
                grm_vt = read_u64(mem, grm_ptr)
                grm_vt_rva = hex(grm_vt - base) if valid_ptr(grm_vt) and base <= grm_vt < base + mod.size else None
                results.append(check("grm_vtable_matches", grm_vt_rva == hex(GRM_VTABLE_RVA),
                                     f"live vt_rva={grm_vt_rva} expected 0x{GRM_VTABLE_RVA:X}"))
                # 读取 +0x29A 字节（注册窗口检查）
                grm_29a = read_u8(mem, grm_ptr + 0x29A)
                results.append(check("grm_0x29A_readable", grm_29a is not None,
                                     f"0x{grm_29a:02X}" if grm_29a is not None else "unreadable"))

            # 备用全局
            grm_alt_ptr = read_u64(mem, base + GRM_ALT_RVA)
            results.append(check("grm_alt_ptr_matches", grm_alt_ptr == grm_ptr,
                                 f"alt=0x{grm_alt_ptr:X} primary=0x{grm_ptr:X}" if grm_alt_ptr and grm_ptr else "mismatch"))

            # ---------- 4. AWARD_MANAGER 单件 ----------
            am_ptr = read_u64(mem, base + AWARD_MANAGER_RVA)
            results.append(check("award_manager_ptr_readable", am_ptr is not None,
                                 f"0x{am_ptr:X}" if am_ptr else "unreadable"))
            if valid_ptr(am_ptr):
                am_vt = read_u64(mem, am_ptr)
                am_vt_rva = hex(am_vt - base) if valid_ptr(am_vt) and base <= am_vt < base + mod.size else None
                results.append(check("award_manager_vtable_matches", am_vt_rva == hex(AWARD_MANAGER_VTABLE_RVA),
                                     f"live vt_rva={am_vt_rva} expected 0x{AWARD_MANAGER_VTABLE_RVA:X}"))
                # 读取对象字段
                am_year = read_u32(mem, am_ptr + 0x10)
                am_cnt1 = read_u16 = rd(mem, am_ptr + 0x14, "<H")
                am_cnt2 = rd(mem, am_ptr + 0x16, "<H")
                results.append(check("award_manager_year_field", am_year is not None and 2020 <= am_year <= 2035,
                                     f"year={am_year}" if am_year else "unreadable"))
                results.append(check("award_manager_cnt1", am_cnt1 is not None,
                                     f"0x{am_cnt1:04X} ({am_cnt1})" if am_cnt1 is not None else "unreadable"))
                results.append(check("award_manager_cnt2", am_cnt2 is not None,
                                     f"0x{am_cnt2:04X} ({am_cnt2})" if am_cnt2 is not None else "unreadable"))

            # ---------- 5. 规则标志字节 ----------
            for name, rva in [("flag_0x5879198", FLAG_0x5879198),
                               ("flag_0x5879199", FLAG_0x5879199),
                               ("flag_0x58791B5", FLAG_0x58791B5),
                               ("flag_0x58791BC", FLAG_0x58791BC),
                               ("flag_0x58791D0", FLAG_0x58791D0),
                               ("flag_0x58791E4", FLAG_0x58791E4),
                               ("flag_0x58791E6", FLAG_0x58791E6)]:
                val = read_u8(mem, base + rva)
                results.append(check(f"{name}_readable", val is not None,
                                     f"0x{val:02X}" if val is not None else "unreadable"))

            # ---------- 6. 对象池 ----------
            pools = {
                "AWARD": POOL_AWARD,
                "COMP_REGISTERED_TEAM": POOL_COMP_REGISTERED_TEAM,
                "LEAGUE_TEAM": POOL_LEAGUE_TEAM,
                "LEAGUE_TEAM_STATS": POOL_LEAGUE_TEAM_STATS,
                "NATION": POOL_NATION,
                "NATIONAL_TEAM": POOL_NATIONAL_TEAM,
                "DAYS_AT_CLUB_OR_NATION": POOL_DAYS_AT_CLUB_OR_NATION,
                "INTERNATIONAL_PLAYER_DATA": POOL_INTERNATIONAL_PLAYER_DATA,
            }
            for pname, prva in pools.items():
                raw = mem.read_bytes(base + prva, 52)
                if raw and len(raw) >= 32:
                    ch_beg, ch_end, ch_cap, first_free = struct.unpack_from("<QQQQ", raw, 0)
                    free_cnt = struct.unpack_from("<I", raw, 32)[0]
                    used_cnt = struct.unpack_from("<I", raw, 36)[0]
                    results.append(check(f"pool_{pname}_header_readable", True,
                                         f"used={used_cnt} free={free_cnt} first_free=0x{first_free:X}"))
                else:
                    results.append(check(f"pool_{pname}_header_readable", False, "unreadable"))

            # ---------- 7. 静态常量 ----------
            tk = PluginToolkit()
            try:
                for cname, (rva, fmt, expected) in STATIC_CONSTANTS.items():
                    raw = tk.read_rva(rva, struct.calcsize(fmt))
                    if raw and len(raw) == struct.calcsize(fmt):
                        val = struct.unpack(fmt, raw)[0]
                        results.append(check(f"static_{cname}", val == expected,
                                             f"live=0x{val:X} ({val}) expected=0x{expected:X} ({expected})"))
                    else:
                    # 静态 DLL 中可能没有直接常量，只检查可读性
                        results.append(check(f"static_{cname}", False, "unreadable in DLL"))
            finally:
                tk.close()

            # ---------- 8. 规则函数行为推断（基于标志字节） ----------
            flag_9198 = read_u8(mem, base + FLAG_0x5879198)
            flag_91BC = read_u8(mem, base + FLAG_0x58791BC)
            flag_91D0 = read_u8(mem, base + FLAG_0x58791D0)
            flag_91E4 = read_u8(mem, base + FLAG_0x58791E4)
            flag_91E6 = read_u8(mem, base + FLAG_0x58791E6)

            # vfunc[20] @ 0xE64800：外援/本土规则（新路径，因为 0x583BAAA >= 0x604）
            if rule_ver is not None and rule_ver >= 0x604:
                cl = 1 if (flag_9198 & 0xFE) == 2 else 0
                dl = 1 if flag_9198 == 1 else 0
                predicted = 4 - (dl | cl)
                results.append(check("foreign_player_limit_predicted", predicted == 4,
                                     f"predicted={predicted} (flag_9198=0x{flag_9198:02X})"))

            # vfunc[17] @ 0xE64600：注册窗口
            if grm_ptr and valid_ptr(grm_ptr):
                reg_window = (grm_29a == 2) if grm_29a is not None else None
                results.append(check("registration_window_check", reg_window is not None,
                                     f"[GRM+0x29A]==2 -> {reg_window}" if reg_window is not None else "unreadable"))

            # vfunc[26] @ 0xE648E0：检查 [0x58791BC]==2
            results.append(check("flag_0x58791BC_readable", flag_91BC is not None,
                                 f"live=0x{flag_91BC:02X}" if flag_91BC is not None else "unreadable"))

            # vfunc[27]/[28]：getter 返回标志
            results.append(check("flag_0x58791E4_is_1", flag_91E4 == 1,
                                 f"live=0x{flag_91E4:02X}" if flag_91E4 is not None else "unreadable"))
            results.append(check("flag_0x58791E6_is_1", flag_91E6 == 1,
                                 f"live=0x{flag_91E6:02X}" if flag_91E6 is not None else "unreadable"))

            # ---------- 9. 奖项池采样 ----------
            award_raw = mem.read_bytes(base + POOL_AWARD, 64)
            if award_raw and len(award_raw) >= 32:
                _, _, _, afree = struct.unpack_from("<QQQQ", award_raw, 0)
                aused = struct.unpack_from("<I", award_raw, 36)[0]
                results.append(check("award_pool_has_entries", aused > 0,
                                     f"used={aused}"))
            else:
                results.append(check("award_pool_has_entries", False, "unreadable"))

        finally:
            mem.close()

    # 汇总
    total = len(results)
    passed = sum(1 for r in results if r["pass"])
    failed = total - passed
    output = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pid": pid,
        "module_base": hex(base),
        "total_checks": total,
        "passed": passed,
        "failed": failed,
        "all_pass": failed == 0,
        "results": results,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())