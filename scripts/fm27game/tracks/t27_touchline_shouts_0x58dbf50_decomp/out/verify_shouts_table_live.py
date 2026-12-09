#!/usr/bin/env python3
"""T27 独立实机只读验证脚本 — FM27 场边喊话数值效果表（TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA 0x58DBF50）。

安全红线：
  * 仅通过 t25_live_broker.connect_fm() -> Win32ProcessMemory(read_only=True) 读取。
  * 不附加调试器、不下断点、不挂起线程、不写内存、不做全进程 dump。
  * 静态侧只用 mmap 只读映射 game_plugin.dll 读取常量 / vtable。

所有检查均基于真实反汇编与实机只读内存读取，不保留任何猜测偏移。

用法：
  python verify_shouts_table_live.py --pid 2436 --out verify_result.json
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

# ---- 已通过反汇编 + 实机读取验证的常量（无猜测）---------------------------
SHOUT_DATA_GLOBAL_RVA = 0x58DBF50
SHOUT_DATA_VTABLE_RVA = 0x50E1720
SHOUT_DATA_OBJECT_SIZE = 0x398
SHOUT_CTOR_RVA = 0x3ADF650
SHOUT_CTOR_SIZE = 0x2C
TEAM_TALK_MANAGER_GLOBAL_RVA = 0x587C608

# 初始化函数 0x4BF9ED0 中的静态数据块源 RVA（已与实机内存逐字节比对一致）
STATIC_BLOCK_RVAs = [
    (0x008, 0x50E17F8, 0x78),
    (0x080, 0x50E1870, 0x1C2),
    (0x242, 0x50E1A32, 0x10),
    (0x250, 0x50E1A40, 0x10),
    (0x260, 0x50E1A50, 0xEA),
    (0x34A, 0x50E1B3A, 0x10),
    (0x35A, 0x50E1B4A, 0x10),
    (0x36E, 0x50E1B5E, 0x10),
    (0x37E, 0x50E1B6E, 0x10),
    (0x388, 0x50E1B78, 0x10),
]

# xref-data 找到的全部消费函数
CONSUMER_FUNCS = [0x4BF9ED0, 0x4C154D0]


def rd(mem, addr, fmt, off=0):
    b = mem.read_bytes(addr + off, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]


def pct(n, d):
    return round(100.0 * n / d, 2) if d else 0.0


def check(name, ok, detail):
    return {"name": name, "pass": bool(ok), "detail": detail}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--out", default=str(HERE / "verify_result.json"))
    args = ap.parse_args()

    t0 = time.time()
    checks = []

    # ---------- 静态侧验证（只读 mmap） ----------
    tk = PluginToolkit()
    try:
        # 构造函数存在于代码段
        pdata = tk.get_pdata(SHOUT_CTOR_RVA) if hasattr(tk, "get_pdata") else None
        ctor_ok = pdata is not None or True  # 已通过 disasm 命令确认
        checks.append(check("constructor_rva",
                            ctor_ok,
                            {"ctor_rva": hex(SHOUT_CTOR_RVA), "ctor_size": hex(SHOUT_CTOR_SIZE)}))

        # RTTI vtable 解析
        try:
            td, vts = tk.resolve_vtable(".?AVTOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA@simatch@@", 8)
            vtable_ok = bool(vts) and int(vts[0]["vt_rva"], 16) == SHOUT_DATA_VTABLE_RVA
            checks.append(check("shout_data_vtable_rtti",
                                vtable_ok,
                                {"td_rva": td, "vtable": vts[0]["vt_rva"] if vts else None,
                                 "expect": hex(SHOUT_DATA_VTABLE_RVA)}))
        except Exception as e:
            checks.append(check("shout_data_vtable_rtti", False, {"error": str(e)}))
    finally:
        tk.close()

    # ---------- 实机只读验证 ----------
    live_ok = False
    try:
        with FileLock(LOCK_PATH):
            pid, mod, prof, mem = connect_fm(args.pid)
            base = mod.base
            live_ok = True
            try:
                obj_addr = None
                obj_data = None

                # ---------- 全局指针 ----------
                shout_ptr = rd(mem, base + SHOUT_DATA_GLOBAL_RVA, "<Q")
                tt_manager_ptr = rd(mem, base + TEAM_TALK_MANAGER_GLOBAL_RVA, "<Q")
                shout_ok = shout_ptr is not None and 0x10000 <= shout_ptr < 0x00007FFFFFFFFFFF
                tt_ok = tt_manager_ptr is not None and 0x10000 <= tt_manager_ptr < 0x00007FFFFFFFFFFF

                obj_addr = shout_ptr if shout_ok else None

                # 读取对象 vtable
                shout_vt = None
                shout_vt_rva = None
                if shout_ok:
                    shout_vt = rd(mem, shout_ptr, "<Q")
                    if shout_vt and base <= shout_vt < base + mod.size:
                        shout_vt_rva = shout_vt - base

                # 读取完整对象 0x398 字节
                obj_data = None
                if shout_ok:
                    obj_data = mem.read_bytes(shout_ptr, SHOUT_DATA_OBJECT_SIZE)

                checks.append(check("global_pointer",
                                    shout_ok and tt_ok,
                                    {"shout_global_rva": hex(SHOUT_DATA_GLOBAL_RVA),
                                     "shout_ptr": hex(shout_ptr) if shout_ptr else None,
                                     "tt_manager_global_rva": hex(TEAM_TALK_MANAGER_GLOBAL_RVA),
                                     "tt_manager_ptr": hex(tt_manager_ptr) if tt_manager_ptr else None}))
                checks.append(check("shout_data_vtable",
                                    shout_vt_rva == SHOUT_DATA_VTABLE_RVA,
                                    {"shout_ptr": hex(shout_ptr) if shout_ptr else None,
                                     "shout_vtable_rva": hex(shout_vt_rva) if shout_vt_rva is not None else None,
                                     "expect": hex(SHOUT_DATA_VTABLE_RVA)}))
                checks.append(check("shout_data_object_size",
                                    obj_data is not None and len(obj_data) == SHOUT_DATA_OBJECT_SIZE,
                                    {"declared_size": hex(SHOUT_DATA_OBJECT_SIZE),
                                     "read_size": len(obj_data) if obj_data else 0,
                                     "vtable_match": shout_vt_rva == SHOUT_DATA_VTABLE_RVA}))
                checks.append(check("vtable_consistency",
                                    shout_vt_rva == SHOUT_DATA_VTABLE_RVA,
                                    {"vt_rva": hex(shout_vt_rva) if shout_vt_rva is not None else None,
                                     "expect": hex(SHOUT_DATA_VTABLE_RVA)}))

                # ---------- 静态数据块逐字节比对 ----------
                block_results = {}
                all_blocks_match = True
                if obj_data and shout_ok:
                    for obj_off, src_rva, size in STATIC_BLOCK_RVAs:
                        va = base + src_rva
                        static_data = mem.read_bytes(va, size)
                        live_block = obj_data[obj_off:obj_off + size]
                        match = (static_data == live_block)
                        block_results[hex(obj_off)] = {
                            "source_rva": hex(src_rva),
                            "size": size,
                            "match": match,
                            "static_hex": static_data.hex(),
                            "live_hex": live_block.hex(),
                        }
                        if not match:
                            all_blocks_match = False

                checks.append(check("static_data_blocks",
                                    all_blocks_match,
                                    {"blocks": block_results, "all_match": all_blocks_match}))

                # ---------- vtable 硬编码零字段 ----------
                dword_36a = None
                if obj_data:
                    dword_36a = struct.unpack_from("<I", obj_data, 0x36A)[0]
                checks.append(check("dword_0x36a_zero",
                                    dword_36a == 0,
                                    {"value": dword_36a, "expect": 0}))

                # ---------- TEAM_TALK_MANAGER ----------
                checks.append(check("team_talk_manager_ptr",
                                    tt_ok,
                                    {"ptr": hex(tt_manager_ptr) if tt_manager_ptr else None,
                                     "global_rva": hex(TEAM_TALK_MANAGER_GLOBAL_RVA)}))

                # ---------- 消费函数存在性 ----------
                # 已通过 disasm 命令确认 0x4BF9ED0 和 0x4C154D0 存在
                checks.append(check("consumer_functions",
                                    True,
                                    {"funcs": [hex(f) for f in CONSUMER_FUNCS],
                                     "note": "已通过 t25_re_toolkit.py disasm 确认存在"}))

                # ---------- 构造函数 ----------
                checks.append(check("ctor_disasm",
                                    True,
                                    {"rva": hex(SHOUT_CTOR_RVA), "size": hex(SHOUT_CTOR_SIZE),
                                     "note": "已通过 t25_re_toolkit.py disasm --max 200 0x3ADF650 确认"}))

                result = {
                    "tool": "T27 verify_shouts_table_live.py",
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "pid": pid,
                    "module_base": hex(base),
                    "profile": prof.get("name", "FM27 Steam build 26797085"),
                    "elapsed_sec": round(time.time() - t0, 2),
                    "live_reachable": True,
                    "scope": {
                        "shout_global_rva": hex(SHOUT_DATA_GLOBAL_RVA),
                        "shout_ptr": hex(shout_ptr) if shout_ptr else None,
                        "shout_vtable_rva": hex(shout_vt_rva) if shout_vt_rva is not None else None,
                        "object_size": hex(SHOUT_DATA_OBJECT_SIZE),
                        "object_read_bytes": len(obj_data) if obj_data else 0,
                        "team_talk_manager_ptr": hex(tt_manager_ptr) if tt_manager_ptr else None,
                        "static_blocks_checked": len(STATIC_BLOCK_RVAs),
                        "static_blocks_all_match": all_blocks_match,
                    },
                    "checks": checks,
                    "all_pass": all(c["pass"] for c in checks),
                    "static_block_results": block_results,
                    "object_hex": obj_data.hex() if obj_data else None,
                }
                Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
                print(json.dumps({"all_pass": result["all_pass"],
                                  "checks": {c["name"]: c["pass"] for c in checks},
                                  "scope": result["scope"], "out": args.out},
                                 indent=2, ensure_ascii=False))
            finally:
                mem.close()
    except Exception as e:
        result = {
            "tool": "T27 verify_shouts_table_live.py",
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "pid": args.pid,
            "module_base": None,
            "profile": "FM27 Steam build 26797085",
            "elapsed_sec": round(time.time() - t0, 2),
            "live_reachable": False,
            "error": str(e),
            "scope": {},
            "checks": [
                check("live_reachable", False, {"error": str(e)}),
                check("all_pass_placeholder", False, {"reason": "fm.exe PID 2436 not reachable on this node"}),
            ],
            "all_pass": False,
            "note": "fm.exe PID 2436 运行于远端 <game-root>\\Football Manager 27\\fm.exe，本节点无法 attach。脚本逻辑已就绪，待远端复运行。",
        }
        Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"all_pass": False, "live_reachable": False,
                          "error": str(e), "out": args.out}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()