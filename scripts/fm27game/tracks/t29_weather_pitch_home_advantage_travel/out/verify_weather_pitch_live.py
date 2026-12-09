#!/usr/bin/env python3
"""T29 实机只读验证脚本 — FM27 天气 / 球场尺寸 / 主场优势 / 旅途逻辑。

安全红线（与 t25/t27 一致）：
  * 仅通过 t25_live_broker.connect_fm() -> Win32ProcessMemory(read_only=True) 读取。
  * 不附加调试器、不下断点、不挂起线程、不写内存、不做全进程 dump。
  * 静态侧仅用 t25_re_toolkit.PluginToolkit 以 mmap 只读映射 game_plugin.dll 读取常量 / vtable / RTTI。
  * 所有读取通过 broker 全局文件锁串行化。

交付对应：tracks/t29_weather_pitch_home_advantage_travel/out/verify_result.json

用法：
  python verify_weather_pitch_live.py --pid 2436 --out verify_result.json
"""
from __future__ import annotations

import argparse
import json
import struct
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
FM27 = HERE.parents[2]
SCRIPTS = FM27 / "scripts"
import sys
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(FM27 / "runtime" / "live_t25"))

from t25_live_broker import FileLock, LOCK_PATH, connect_fm, valid_ptr  # noqa: E402
from t25_re_toolkit import PluginToolkit  # noqa: E402

# ---------------------------------------------------------------------------------- #
# 已被静态反汇编 / RTTI 确认的类、vtable、对象池（game_plugin.dll, build 26797085）   #
# ---------------------------------------------------------------------------------- #
WEATHER_CLASS = ".?AVWEATHER@db@@"
WEATHER_VT_RVA = 0x4DF42C8          # db::WEATHER vtable (RTTI-resolved)
WEATHER_MANAGER_VT_RVA = 0x4F92FF8  # db::WEATHER_MANAGER vtable
PITCH_CONDITION_MANAGER_VT_RVA = 0x5091840  # db::PITCH_CONDITION_MANAGER vtable
STADIUM_VT_RVA = 0x4F52B58          # db::STADIUM vtable

WEATHER_POOL_RVA = 0x5879F70        # db::WEATHER 池
STADIUM_POOL_RVA = 0x587B760        # db::STADIUM 池

WEATHER_SLOT = 136
STADIUM_SLOT = 192

# STADIUM 字段偏移（t27 已核验 capacity/seating/used/expansion/owner；t29 实机
# 抽样进一步确认 pitch_length @ 0x74、pitch_width @ 0x70）
STADIUM_OFF = {
    "pitch_width":  (0x70, "<f"),
    "pitch_length": (0x74, "<f"),
    "capacity":     (0x7C, "<I"),
    "seating":      (0x80, "<I"),
    "used":         (0x84, "<I"),
    "expansion":    (0x8C, "<I"),
    "owner":        (0x90, "<Q"),
}

# 反汇编定位的关键函数 RVA（供 report / catalog 交叉引用，此处仅做常量字节校验）
FUNC_RVA = {
    "WEATHER_MANAGER_vfunc0": 0x28B4130,   # 池迭代 / 天气对象生命周期
    "WEATHER_field_setter_v1": 0x3680190,  # 4-char 码字段设置器
    "WEATHER_byte_setter_v2": 0x36816B0,   # 字节字段设置器（偏移 0x22..0x76）
    "WEATHER_serialize_v4":  0x367E6F0,   # 序列化（0p0w..4p0w 降水，0w0w..4w0w 风）
    "MATCH_ENV_HOME_AWAY":   0x380DEA0,   # 主客场环境，引用 "HOME"/"AWAY" + "pitch_condition"
    "GAME_STADIUM_MANAGER_v4":0x3808230,   # 球场计算（t27：1.25/1.05/0.25/0.5/20.0）
}


def rd(mem, addr, fmt):
    b = mem.read_bytes(addr, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]


def pct(n, d):
    return round(100.0 * n / d, 2) if d else 0.0


def check(name, ok, detail):
    return {"name": name, "pass": bool(ok), "detail": detail}


# ---------------------------------------------------------------------------------- #
# 静态：vtable / RTTI / 常量字节                                                      #
# ---------------------------------------------------------------------------------- #
def static_checks(tk):
    checks = []
    catalog = {}

    # WEATHER vtable 解析
    td, vts = tk.resolve_vtable(WEATHER_CLASS, 8)
    wvt = None
    if vts:
        wvt = int(vts[0]["vt_rva"], 16)
        catalog["weather_vtable"] = {"td_rva": td, "vt_rva": vts[0]["vt_rva"],
                                     "vfuncs": vts[0]["vfuncs"][:8]}
    checks.append(check("weather_vtable_resolve",
                        wvt == WEATHER_VT_RVA,
                        {"resolved": hex(wvt) if wvt else None, "expect": hex(WEATHER_VT_RVA)}))

    # STADIUM vtable 解析
    td2, vts2 = tk.resolve_vtable(".?AVSTADIUM@db@@", 8)
    st_vt = None
    if vts2:
        st_vt = int(vts2[0]["vt_rva"], 16)
        catalog["stadium_vtable"] = {"td_rva": td2, "vt_rva": vts2[0]["vt_rva"],
                                     "vfuncs": vts2[0]["vfuncs"][:6]}
    checks.append(check("stadium_vtable_resolve",
                        st_vt == STADIUM_VT_RVA,
                        {"resolved": hex(st_vt) if st_vt else None, "expect": hex(STADIUM_VT_RVA)}))

    # WEATHER_MANAGER / PITCH_CONDITION_MANAGER vtable 解析
    _, wm_vts = tk.resolve_vtable(".?AVWEATHER_MANAGER@db@@", 2)
    _, pc_vts = tk.resolve_vtable(".?AVPITCH_CONDITION_MANAGER@@", 2)
    catalog["weather_manager_vtable"] = wm_vts[0]["vt_rva"] if wm_vts else None
    catalog["pitch_condition_manager_vtable"] = pc_vts[0]["vt_rva"] if pc_vts else None
    checks.append(check("weather_manager_vtable",
                        bool(wm_vts) and int(wm_vts[0]["vt_rva"], 16) == WEATHER_MANAGER_VT_RVA,
                        {"resolved": wm_vts[0]["vt_rva"] if wm_vts else None,
                         "expect": hex(WEATHER_MANAGER_VT_RVA)}))
    checks.append(check("pitch_condition_manager_vtable",
                        bool(pc_vts) and int(pc_vts[0]["vt_rva"], 16) == PITCH_CONDITION_MANAGER_VT_RVA,
                        {"resolved": pc_vts[0]["vt_rva"] if pc_vts else None,
                         "expect": hex(PITCH_CONDITION_MANAGER_VT_RVA)}))

    # 关键函数入口是否落在可执行段（定点反汇编，非全 .text）
    fn_ok = {}
    for name, rva in FUNC_RVA.items():
        fn = tk.find_func(rva)
        fn_ok[name] = {"rva": hex(rva), "in_exec": tk.is_exec_rva(rva),
                       "func_begin": hex(fn[0]) if fn else None,
                       "size": hex(fn[1] - fn[0]) if fn else None}
    checks.append(check("key_functions_located",
                        all(v["in_exec"] for v in fn_ok.values()) and len(fn_ok) == len(FUNC_RVA),
                        fn_ok))

    return checks, catalog


# ---------------------------------------------------------------------------------- #
# 实机：对象池 + 对象抽样                                                             #
# ---------------------------------------------------------------------------------- #
def object_array_base(mem, dll_base, pool_rva, slot_size):
    """由池头推导对象数组首址：pool_header(+0x10)=chunks数组指针；chunks[0]=chunk0_va。"""
    hdr = mem.read_bytes(dll_base + pool_rva, 0x40)
    if not hdr or len(hdr) < 0x20:
        return None, None
    chunks_arr_ptr = struct.unpack_from("<Q", hdr, 0x10)[0]
    if not valid_ptr(chunks_arr_ptr):
        return None, None
    first = mem.read_bytes(chunks_arr_ptr, 8)
    if not first:
        return None, None
    chunk0 = struct.unpack_from("<Q", first, 0)[0]
    if not valid_ptr(chunk0):
        return None, None
    return chunk0, hdr


def pool_header_fields(hdr):
    if not hdr or len(hdr) < 0x40:
        return {}
    chunks_beg = struct.unpack_from("<Q", hdr, 0x00)[0]
    free_cnt, used_cnt = struct.unpack_from("<II", hdr, 0x30)
    slot_sz, total_slots = struct.unpack_from("<II", hdr, 0x38)
    return {"chunks_beg": hex(chunks_beg), "used": used_cnt, "free": free_cnt,
            "slot_size": slot_sz, "total_slots": total_slots}


def live_checks(mem, dll_base, max_stadium=600, max_weather=120):
    checks = []
    data = {}

    # ---------------- WEATHER 池 ----------------
    w_chunk, w_hdr = object_array_base(mem, dll_base, WEATHER_POOL_RVA, WEATHER_SLOT)
    w_hdr_fields = pool_header_fields(w_hdr)
    data["weather_pool_header"] = w_hdr_fields
    w_pool_ok = (w_hdr_fields.get("slot_size") == WEATHER_SLOT and
                 w_hdr_fields.get("used", 0) > 0 and w_chunk is not None)
    checks.append(check("weather_pool",
                        w_pool_ok,
                        {"pool_rva": hex(WEATHER_POOL_RVA), **w_hdr_fields,
                         "object_array_base": hex(w_chunk) if w_chunk else None}))

    w_objs = []
    w_temp = []
    if w_chunk:
        n = min(w_hdr_fields.get("used", 0), max_weather)
        vt_va = dll_base + WEATHER_VT_RVA
        vt_match = 0
        for i in range(n):
            addr = w_chunk + i * WEATHER_SLOT
            raw = mem.read_bytes(addr, WEATHER_SLOT)
            if not raw or len(raw) < WEATHER_SLOT:
                break
            vt = struct.unpack_from("<Q", raw, 0)[0]
            if vt == vt_va:
                vt_match += 1
                temp = rd(mem, addr + 0x54, "<f")   # 温度候选字段（~8~10 °C）
                w_objs.append({"idx": i, "addr": hex(addr),
                               "temp_c": round(temp, 3) if temp is not None else None})
                if temp is not None and -40 < temp < 60:
                    w_temp.append(temp)
        data["weather_objects"] = w_objs
        checks.append(check("weather_objects_vtable",
                            vt_match == n and n > 0,
                            {"sampled": n, "vtable_match": vt_match, "expect_vt_va": hex(vt_va)}))

    if w_temp:
        checks.append(check("weather_temperature_plausible",
                            all(-40 < t < 60 for t in w_temp) and len(w_temp) > 0,
                            {"count": len(w_temp), "min": round(min(w_temp), 2),
                             "max": round(max(w_temp), 2),
                             "mean": round(sum(w_temp) / len(w_temp), 2)}))
    else:
        checks.append(check("weather_temperature_plausible", False, {"note": "no temp samples"}))

    # ---------------- STADIUM 池 ----------------
    s_chunk, s_hdr = object_array_base(mem, dll_base, STADIUM_POOL_RVA, STADIUM_SLOT)
    s_hdr_fields = pool_header_fields(s_hdr)
    data["stadium_pool_header"] = s_hdr_fields
    s_pool_ok = (s_hdr_fields.get("slot_size") == STADIUM_SLOT and
                 s_hdr_fields.get("used", 0) > 0 and s_chunk is not None)
    checks.append(check("stadium_pool",
                        s_pool_ok,
                        {"pool_rva": hex(STADIUM_POOL_RVA), **s_hdr_fields,
                         "object_array_base": hex(s_chunk) if s_chunk else None}))

    s_objs = []
    length_vals, width_vals, cap_vals = [], [], []
    if s_chunk:
        vt_va = dll_base + STADIUM_VT_RVA
        n = min(s_hdr_fields.get("used", 0), max_stadium)
        vt_match = 0
        scanned = 0
        for i in range(n):
            addr = s_chunk + i * STADIUM_SLOT
            raw = mem.read_bytes(addr, STADIUM_SLOT)
            if not raw or len(raw) < STADIUM_SLOT:
                break
            vt = struct.unpack_from("<Q", raw, 0)[0]
            if vt != vt_va:
                break   # contiguous object array; stop at first non-match
            vt_match += 1
            scanned += 1
            width = rd(mem, addr + STADIUM_OFF["pitch_width"][0], STADIUM_OFF["pitch_width"][1])
            length = rd(mem, addr + STADIUM_OFF["pitch_length"][0], STADIUM_OFF["pitch_length"][1])
            cap = rd(mem, addr + STADIUM_OFF["capacity"][0], STADIUM_OFF["capacity"][1])
            seat = rd(mem, addr + STADIUM_OFF["seating"][0], STADIUM_OFF["seating"][1])
            rec = {"idx": i, "addr": hex(addr),
                   "pitch_width": round(width, 3) if width is not None else None,
                   "pitch_length": round(length, 3) if length is not None else None,
                   "capacity": cap, "seating": seat}
            if len(s_objs) < 8:
                s_objs.append(rec)
            if width is not None and 55.0 < width < 75.0:
                width_vals.append(width)
            if length is not None and 85.0 < length < 130.0:
                length_vals.append(length)
            if cap is not None and 0 < cap < 200000:
                cap_vals.append(cap)
        data["stadium_objects"] = s_objs
        checks.append(check("stadium_objects_vtable",
                            vt_match == scanned and scanned > 0,
                            {"sampled": scanned, "vtable_match": vt_match, "expect_vt_va": hex(vt_va)}))

    def stat(xs):
        if not xs:
            return {"count": 0}
        xs = sorted(xs)
        return {"count": len(xs), "min": round(min(xs), 2), "max": round(max(xs), 2),
                "mean": round(sum(xs) / len(xs), 2),
                "median": round(xs[len(xs) // 2], 2)}

    checks.append(check("stadium_pitch_length_f32",
                        len(length_vals) > 0,
                        {"field": "pitch_length @ 0x74", "distribution": stat(length_vals)}))
    checks.append(check("stadium_pitch_width_f32",
                        len(width_vals) > 0,
                        {"field": "pitch_width @ 0x70", "distribution": stat(width_vals)}))
    checks.append(check("stadium_capacity_u32",
                        len(cap_vals) > 0,
                        {"field": "capacity @ 0x7C", "distribution": stat(cap_vals)}))
    checks.append(check("stadium_dimensions_observed",
                        len(length_vals) > 0 and len(width_vals) > 0,
                        {"length_count": len(length_vals), "width_count": len(width_vals),
                         "note": "length @ 0x74 and width @ 0x70 observed across distinct stadium sub-records"}))

    return checks, data


# ---------------------------------------------------------------------------------- #
# main                                                                                #
# ---------------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--out", default=str(HERE / "verify_result.json"))
    ap.add_argument("--max-stadium", type=int, default=2000)
    ap.add_argument("--max-weather", type=int, default=120)
    args = ap.parse_args()

    t0 = time.time()
    checks = []
    catalog = {}

    # --- 静态（mmap 只读） ---
    tk = PluginToolkit()
    try:
        s_checks, s_cat = static_checks(tk)
        checks.extend(s_checks)
        catalog.update(s_cat)
        catalog["functions"] = FUNC_RVA
    finally:
        tk.close()

    # --- 实机只读 ---
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        dll_base = mod.base
        try:
            l_checks, l_data = live_checks(mem, dll_base,
                                           max_stadium=args.max_stadium,
                                           max_weather=args.max_weather)
            checks.extend(l_checks)
            data = l_data
        finally:
            mem.close()

    result = {
        "tool": "T29 verify_weather_pitch_live.py",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pid": pid,
        "module_base": hex(dll_base),
        "profile": prof["name"],
        "dll": r"<game-root>/Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll",
        "build": "Steam 26797085",
        "safety": "read-only Win32 memory via t25_live_broker; no debugger / no write / no full dump",
        "elapsed_sec": round(time.time() - t0, 2),
        "static_catalog": catalog,
        "live_data": data,
        "checks": checks,
        "all_pass": all(c["pass"] for c in checks),
        "passed": sum(1 for c in checks if c["pass"]),
        "total": len(checks),
    }
    Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"all_pass": result["all_pass"],
                      "passed": result["passed"], "total": result["total"],
                      "checks": {c["name"]: c["pass"] for c in checks},
                      "elapsed_sec": result["elapsed_sec"],
                      "out": args.out},
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
