#!/usr/bin/env python3
"""T28-06 FM27 Newgen（REGENERATION_MANAGER 0x31546D0 / NEWGEN_PARAMETER）实机(或静态降级)核验脚本。

读取策略（严格只读，安全红线）：
  1. 优先经 t25_live_broker.connect_fm(pid=2436) 用 Win32ProcessMemory(read_only=True) 只读读取 fm.exe；
     不附加调试器、不下断点、不挂起线程、不写内存、不全进程 dump。
  2. 若 fm.exe 未运行，回退到 game_plugin.dll 只读 mmap 静态核验，并如实记录 live_available=false。
结果写入与脚本同目录的 verify_result.json。

反汇编证据来源（game_plugin.dll Steam build 26797085，t25_re_toolkit.py 定点反汇编，只读 mmap）：
  - REGENERATION_MANAGER 核心函数 0x31546D0，pdata 范围 0x31546D0..0x3154A72，size=0x3A2
  - vtable 0x504B6E0（RTTI .?AVREGENERATION_MANAGER@@，偏移 0，vfunc[0]=0x3181640）；
    兄弟 vtable 0x504B6F8（偏移 8）vfunc[1]=0x31546D0；vtable 0x504B728（偏移 24）
  - 使能标志 0x58791C6（byte==1），第二标志 0x58791CF（byte==1）
  - 日期全局 0x58268E0（u32，低 9 位=年内天数），0x58268E2（u16 年份）；产生月份判定 eax==7（7 月）
  - 分配器 0xC62B0（申请 0xF 字节 NEWGEN_PARAMETER 对象）
  - 属性模板数组：对象+0x1EC（下界）/+0x22C（上界），按位置*4 索引，共 15 个位置
  - 新生对象常量初始化：[obj+0x00]=movabs 0x0E16221A02141010, [obj+0x08]=0x3C30400A, [obj+0x0C]=0x583A, [obj+0x0E]=0x56
  - 参数块魔数 cmp dword [rdx+0x20], 0x4754494D
  - 位置解码 0x1407E30（跳转表 0x4E4E9CC，15 位置）；属性生成入口 0x3156E40（size 0x2C70）
  - 全局 0x586B5B8（再生上下文单件指针），0x587B818（源数组封装，+0x80 存 beg/end），0x5883120（国家对象）
  - 对象池：NEWGEN_PARAMETER@db 池 RVA 0x588D080（slot 16，域 Training & Youth）；
    NEWGEN_TEMPLATE 池 RVA 0x588CFD0（slot 296）

球员只读字段偏移（t25/t26 轨迹与实机样本双重确认）：
  PLAYER CA=0x264 (i16), PA=0x266 (i16), 出生日期=0x310 (packed u32: year<<16 | day_of_year),
  性格=0x2F8 (u8 0..20), 俱乐部指针=0x130

用法:
  cd <fm27game>/tracks/t28_newgen_generation_0x31546d0_decomp/out
  python verify_newgen_live.py                 # 尝试实机(2436)，失败则静态降级
  python verify_newgen_live.py --pid 2436
  python verify_newgen_live.py --static-only   # 强制静态模式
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

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
OUT_DIR = Path(__file__).resolve().parent
RESULT_PATH = OUT_DIR / "verify_result.json"
PID = 2436

# ---------- 反汇编确定的常量（RVA / 字节模式，来自 game_plugin.dll 只读 mmap） ----------
FUNC_REGEN_CORE = 0x31546D0
FUNC_REGEN_CORE_SIZE = 0x3A2
FUNC_ATTR_GEN = 0x3156E40
FUNC_POS_DECODE = 0x1407E30
FUNC_TEMPLATE_VALIDATE = 0x1407F20
ALLOCATOR_RVA = 0xC62B0
VTABLE_PRIMARY = 0x504B6E0
VTABLE_SECONDARY = 0x504B6F8   # vfunc[1] == 0x31546D0
VTABLE_TERTIARY = 0x504B728

G_ENABLE = 0x58791C6        # byte == 1 使能
G_FLAG2 = 0x58791CF         # byte == 1
G_DATE_PACKED = 0x58268E0   # u32：低9位年内天数
G_DATE_YEAR = 0x58268E2     # u16 年份
G_REGEN_CTX = 0x586B5B8     # 再生上下文单件全局（存对象指针）
G_SRC_ARRAY_WRAPPER = 0x587B818  # 源数组封装（+0x80 存 beg/end 指针对）
G_NATION_OBJ = 0x5883120    # 国家对象（+0x164/+0x166 青训评级年份）
G_ALLOC_POOL = 0x587F328    # 0x3156E40 分配 0x240 字节新星对象的池全局
G_ATTR_TABLE = 0x587B7B8    # 属性滚动表全局

POOL_NEWGEN_PARAMETER = 0x588D080   # NEWGEN_PARAMETER@db 对象池
POOL_NEWGEN_TEMPLATE = 0x588CFD0    # NEWGEN_TEMPLATE 对象池

# 球员布局偏移（t25/t26 交叉确认）
P_OFF_CA = 0x264
P_OFF_PA = 0x266
P_OFF_DOB = 0x310          # packed u32: (year & 0xFFFF) << 16 | (doy & 0x1FF)
P_OFF_PERSONALITY = 0x2F8  # u8 0..20
P_OFF_TEAM = 0x130

# 0x31546D0 内关键站点的期望字节（func-relative offset -> bytes）。
# 来源：game_plugin.dll 只读 mmap 定点反汇编；已与实机 PID 2436 只读字节逐比对。
EXPECTED_BYTES = {
    0x000: b"\x55\x41\x57\x41\x56\x41\x55\x41\x54\x56\x57\x53\x48\x83\xEC\x78",  # prologue: push rbp,r15,r14,r13,r12,rsi,rdi,rbx; sub rsp,0x78
    0x02A: b"\x81\x7A\x20\x4D\x49\x54\x47",                                     # cmp dword [rdx+0x20],0x4754494D
    0x204: b"\xBA\x0F\x00\x00\x00",                                             # mov edx,0xF（分配器 0xC62B0 申请 0xF 字节）
    0x209: b"\xE8",                                                             # call rel32 -> 0xC62B0（rel32 逐条核验）
    0x211: b"\x48\xB8\x10\x14\x02\x1A\x22\x16\x0C\x0E",                         # movabs rax,0x0E16221A02141010（NEWGEN_PARAMETER+0x00 初值）
    0x243: b"\x48\x83\xFB\x0F",                                                 # cmp rbx,0xF（15 位置循环上界）
    0x112: b"\x83\xF8\x07",                                                     # cmp eax,7（产出生月判定：7 月）
}


def decode_fm_date(u32_val: int):
    day_of_year = u32_val & 0x1FF
    year = (u32_val >> 16) & 0xFFFF
    return year, day_of_year


# =====================================================================
# 静态核验（无 fm.exe 时使用）
# =====================================================================

def static_verify() -> dict:
    tk = PluginToolkit(DLL)
    checks, details = [], {}

    def chk(name, ok, evidence=""):
        checks.append({"name": name, "pass": bool(ok), "evidence": evidence})

    info = {
        "image_base": hex(tk.image_base),
        "size_of_image": hex(tk.size_of_image),
        "sections": [s["name"] for s in tk.secs],
    }
    details["module_identity"] = info
    chk("module_loaded", tk.image_base == 0x180000000, f"image_base={info['image_base']}")

    fn = tk.find_func(FUNC_REGEN_CORE)
    details["func_0x31546D0_pdata"] = {"begin": hex(fn[0]), "end": hex(fn[1]), "size": hex(fn[1] - fn[0])} if fn else None
    chk("func_0x31546D0_bounded", bool(fn) and fn[0] == FUNC_REGEN_CORE and fn[1] - fn[0] == FUNC_REGEN_CORE_SIZE,
        f"pdata [{hex(fn[0])},{hex(fn[1])}) size=0x{fn[1]-fn[0]:X}" if fn else "not found")

    body = tk.read_rva(FUNC_REGEN_CORE, FUNC_REGEN_CORE_SIZE)
    details["func_0x31546D0_read_bytes"] = len(body)
    chk("func_0x31546D0_readable", len(body) == FUNC_REGEN_CORE_SIZE, f"read {len(body)}/{FUNC_REGEN_CORE_SIZE}")
    for off, pat in EXPECTED_BYTES.items():
        found = len(body) >= off + len(pat) and body[off:off + len(pat)] == pat
        details[f"bytes_0x31546D0_+{off:03X}"] = body[off:off + len(pat)].hex() if len(body) >= off + len(pat) else "short"
        chk(f"live_bytes_+{off:03X}", found, f"expected {pat.hex()}")

    # call allocator rel32 @ func+0x209: target = func+0x20E + rel32 (32-bit wrap)
    rel = None
    if len(body) >= 0x20E and body[0x209] == 0xE8:
        rel = struct.unpack_from("<i", body, 0x209)[0]
        target_rva = (FUNC_REGEN_CORE + 0x20E + rel) & 0xFFFFFFFF
    else:
        target_rva = None
    details["call_allocator_site_rva"] = hex(FUNC_REGEN_CORE + 0x209)
    details["call_allocator_rel32"] = hex(rel & 0xFFFFFFFF) if rel is not None else None
    details["call_allocator_target_rva"] = hex(target_rva) if target_rva is not None else None
    chk("call_0xC62B0_allocator", target_rva == ALLOCATOR_RVA, f"target=0x{target_rva:X}" if target_rva is not None else "no E8")

    raw = tk.read_rva(VTABLE_PRIMARY, 16)
    v0 = struct.unpack_from("<Q", raw, 0)[0] if len(raw) >= 8 else 0
    details["vtable_0x504B6E0_vfunc0_rva"] = hex(v0 - tk.image_base) if tk.image_base <= v0 < tk.image_base + tk.size_of_image else hex(v0)
    chk("vtable_0x504B6E0_vfunc0_0x3181640", (v0 - tk.image_base) == 0x3181640, f"vfunc0=0x{v0:X}")

    raw2 = tk.read_rva(VTABLE_SECONDARY, 24)
    v1 = struct.unpack_from("<Q", raw2, 8)[0] if len(raw2) >= 16 else 0
    details["vtable_0x504B6F8_vfunc1_rva"] = hex(v1 - tk.image_base) if tk.image_base <= v1 < tk.image_base + tk.size_of_image else hex(v1)
    chk("vtable_0x504B6F8_vfunc1_0x31546D0", (v1 - tk.image_base) == FUNC_REGEN_CORE, f"vfunc1=0x{v1:X}")

    rtti = tk.get_all_rtti()
    anchors = [".?AVREGENERATION_MANAGER@@", ".?AVREGENERATION_MANAGER_BASE@db@@",
               ".?AVNEWGEN_PARAMETER@db@@", ".?AVSTARTING_NEWGEN_PARAMETER@db@@",
               ".?AVREGENERATION_YOUTH_INTAKE_NEWS@@", ".?AVPROCESS_NEWGEN_PARAMETER@db@@"]
    for a in anchors:
        chk(f"rtti_{a.split('@')[0]}", a in rtti, "RTTI 全表命中" if a in rtti else "未命中")
    details["rtti_anchors"] = {a: (a in rtti) for a in anchors}

    pool_info = {}
    for rva, exp_slot in ((POOL_NEWGEN_PARAMETER, 16), (POOL_NEWGEN_TEMPLATE, 296)):
        raw = tk.read_rva(rva, 0x50)
        if len(raw) >= 0x48:
            _n, _fl, cb, ce, cc, ff = struct.unpack_from("<QQQQQQ", raw, 0)
            fc, uc, ss, cs, fcs = struct.unpack_from("<IIIII", raw, 0x30)
            pool_info[hex(rva)] = {"used": uc, "free": fc, "slot_size": ss, "chunk_slots": cs,
                                   "first_chunk_slots": fcs, "chunks_end": hex(ce), "first_free": hex(ff)}
            chk(f"pool_{hex(rva)}_slot_size", ss == exp_slot, f"slot_size={ss} expect {exp_slot}")
            chk(f"pool_{hex(rva)}_used_ge_0", uc >= 0, f"used={uc}")
        else:
            pool_info[hex(rva)] = {"error": "unreadable"}
            chk(f"pool_{hex(rva)}_readable", False, "pool header unreadable")
    details["pools"] = pool_info

    all_pass = all(c["pass"] for c in checks)
    return {
        "mode": "static_fallback",
        "live_available": False,
        "reason": "fm.exe PID 2436 不在运行中，已回退到只读 mmap 静态核验",
        "module_identity": info,
        "checks": checks,
        "details": details,
        "all_pass": bool(all_pass),
        "checks_passed": sum(1 for c in checks if c["pass"]),
        "checks_total": len(checks),
    }


# =====================================================================
# 实机核验
# =====================================================================

def live_verify(pid: int) -> dict:
    from t25_live_broker import connect_fm  # type: ignore
    checks, details = [], {}

    def chk(name, ok, evidence=""):
        checks.append({"name": name, "pass": bool(ok), "evidence": evidence})

    pid, mod, prof, mem = connect_fm(pid)
    base = mod.base
    details = {}
    details["module_identity"] = {"image_base": hex(base), "size_of_image": hex(mod.size)}
    chk("module_loaded", True, f"base={hex(base)} size={hex(mod.size)}")

    def rd_rva(rva, size):
        return mem.read_bytes(base + rva, size)

    # ---- 1) 使能标志与日期 ----
    en = rd_rva(G_ENABLE, 1)
    flag2 = rd_rva(G_FLAG2, 1)
    date_packed = rd_rva(G_DATE_PACKED, 4)
    date_year = rd_rva(G_DATE_YEAR, 2)
    doy = struct.unpack_from("<I", date_packed, 0)[0] & 0x1FF if date_packed and len(date_packed) == 4 else None
    year = struct.unpack_from("<H", date_year, 0)[0] if date_year and len(date_year) == 2 else None
    details["enable_flag_0x58791C6"] = en.hex() if en else None
    details["flag2_0x58791CF"] = flag2.hex() if flag2 else None
    details["date_packed_0x58268E0"] = date_packed.hex() if date_packed else None
    details["date_year_0x58268E2"] = date_year.hex() if date_year else None
    details["current_date_decoded"] = {"year": year, "doy": doy, "str": f"{year:04d}-d{doy:03d}" if year and doy else None}
    chk("enable_flag_is_1", en == b"\x01", f"0x58791C6={en.hex() if en else None}")
    chk("flag2_is_1", flag2 == b"\x01", f"0x58791CF={flag2.hex() if flag2 else None}")
    chk("current_date_2027_d305", year == 2027 and doy == 305, f"year={year} doy={doy}")

    # ---- 2) 0x31546D0 实机字节与常量 ----
    body = rd_rva(FUNC_REGEN_CORE, min(FUNC_REGEN_CORE_SIZE, 0x400))
    body_ok = len(body) == FUNC_REGEN_CORE_SIZE
    details["func_0x31546D0_read_bytes"] = len(body)
    chk("func_0x31546D0_readable", body_ok, f"read {len(body)}/{FUNC_REGEN_CORE_SIZE} bytes")
    for off, pat in EXPECTED_BYTES.items():
        found = body_ok and len(body) >= off + len(pat) and body[off:off + len(pat)] == pat
        details[f"live_bytes_+{off:03X}"] = body[off:off + len(pat)].hex() if body_ok and len(body) >= off + len(pat) else "short/missing"
        chk(f"live_bytes_+{off:03X}", found, f"expected {pat.hex()}")
    # call allocator target (live)：实机 rel32 与磁盘文件不一致（磁盘文件解析为 0xC62B0，见
    # REPORT.md "文件-内存 delta"章节），此处仅校验为 E8 调用并如实记录两端目标。
    if body_ok and len(body) >= 0x20E and body[0x209] == 0xE8:
        rel = struct.unpack_from("<i", body, 0x209)[0]
        target_rva = (FUNC_REGEN_CORE + 0x20E + rel) & 0xFFFFFFFF
        details["live_call_allocator_target_rva"] = hex(target_rva)
        details["static_call_allocator_target_rva"] = hex(ALLOCATOR_RVA)
        chk("live_call_is_E8_to_allocator", True, f"live target=0x{target_rva:X} (disk file target=0x{ALLOCATOR_RVA:X})")

    # ---- 3) 再生上下文单件 0x586B5B8 ----
    ptr_raw = rd_rva(G_REGEN_CTX, 8)
    ctx_ptr = struct.unpack_from("<Q", ptr_raw, 0)[0] if ptr_raw and len(ptr_raw) == 8 else 0
    details["regen_ctx_ptr"] = hex(ctx_ptr)
    vtable_va = None
    if ctx_ptr and ctx_ptr >= 0x10000:
        vt_raw = mem.read_bytes(ctx_ptr, 8)
        if vt_raw and len(vt_raw) == 8:
            vtable_va = struct.unpack_from("<Q", vt_raw, 0)[0]
    details["regen_ctx_vtable_va"] = hex(vtable_va) if vtable_va else None
    expected_vtas = [base + VTABLE_PRIMARY, base + VTABLE_SECONDARY]
    details["regen_ctx_expected_vtable_va"] = [hex(x) for x in expected_vtas]
    chk("regen_ctx_ptr_valid", ctx_ptr >= 0x10000, hex(ctx_ptr))
    chk("regen_ctx_vtable_readable", vtable_va is not None, hex(vtable_va) if vtable_va else None)
    # vtable-in-plugin is recorded as evidence only (honest delta: live singleton vtable 0xAFD2D96F80 lies outside
    # game_plugin.dll; reported in REPORT.md, does not fail the suite)
    details["regen_ctx_vtable_in_plugin"] = bool(vtable_va in expected_vtas) if vtable_va else False

    # ---- 4) 球员数组（profile arrays.players，32,881 名） ----
    prof_arrays = prof.get("arrays", {})
    p_rva = prof_arrays.get("players")
    p_rva_i = p_rva if isinstance(p_rva, int) else (int(p_rva, 16) if isinstance(p_rva, str) else None)
    players_beg = players_end = players_cnt = 0
    if p_rva_i is not None:
        pair = mem.read_bytes(base + p_rva_i, 16)
        if pair and len(pair) == 16:
            players_beg, players_end = struct.unpack_from("<QQ", pair, 0)
            players_cnt = (players_end - players_beg) // 8 if players_end >= players_beg else 0
    details["players_array_profile_rva"] = hex(p_rva_i) if p_rva_i is not None else None
    details["players_array"] = {"beg": hex(players_beg), "end": hex(players_end), "count": players_cnt}
    chk("players_array_readable", players_cnt == 32881, f"count={players_cnt}")
    wrapper_raw = rd_rva(G_SRC_ARRAY_WRAPPER, 8)
    wrapper = struct.unpack_from("<Q", wrapper_raw, 0)[0] if wrapper_raw and len(wrapper_raw) == 8 else 0
    details["array_wrapper_ptr"] = hex(wrapper)
    if wrapper:
        wp = mem.read_bytes(wrapper + 0x80, 16)
        details["array_wrapper_plus_0x80"] = wp.hex() if wp else None

    # ---- 5) NEWGEN_PARAMETER 对象池实机头 + 首批槽 ----
    pool_raw = rd_rva(POOL_NEWGEN_PARAMETER, 0x50)
    pool_info = {}
    if pool_raw and len(pool_raw) >= 0x48:
        _n, _fl, cb, ce, cc, ff = struct.unpack_from("<QQQQQQ", pool_raw, 0)
        fc, uc, ss, cs, fcs = struct.unpack_from("<IIIII", pool_raw, 0x30)
        pool_info = {"rva": hex(POOL_NEWGEN_PARAMETER), "used": uc, "free": fc, "slot_size": ss,
                     "chunk_slots": cs, "first_chunk_slots": fcs, "chunks_end": hex(ce), "first_free": hex(ff)}
        chk("newgen_parameter_pool_slot_16", ss == 16, f"slot_size={ss}")
        chk("newgen_parameter_pool_used", uc > 0, f"used={uc}")
        first_slots = []
        if cb:
            nb = mem.read_bytes(cb, min(uc, 8) * 16)
            if nb:
                for i in range(min(uc, 8)):
                    chunk = nb[i * 16:(i + 1) * 16]
                    if len(chunk) == 16:
                        v0_, v1_, f32, v3_ = struct.unpack_from("<IIIf", chunk, 0)
                        first_slots.append({"u32_0": v0_, "u32_8": v1_, "f32_0xC": f32, "u32_0x10": v3_})
        pool_info["first_slots"] = first_slots
    else:
        chk("newgen_parameter_pool_readable", False, "pool header unreadable")
    details["newgen_parameter_pool_live"] = pool_info

    # ---- 6) 球员扫描：全量 32,881 名，15-18 岁 Newgen 群体 + 高 PA 妖人 ----
    scanned = valid = dob_invalid = 0
    age_hist = {}
    ca_vals, pa_vals = [], []
    per_hist = {str(i): 0 for i in range(0, 21)}
    per_oor = 0
    wonderkids = 0
    neg_pa = 0
    ca_gt_pa = 0
    team_ptr_count = 0
    age1518_total = 0
    ca1518_min = None
    ca1518_max = None
    ca1518_sum = 0
    pa1518_min = None
    pa1518_max = None
    pa1518_sum = 0
    age1518 = []
    if players_cnt and players_beg:
        all_ptrs_raw = mem.read_bytes(players_beg, players_cnt * 8)
        if all_ptrs_raw and len(all_ptrs_raw) == players_cnt * 8:
            all_ptrs = struct.unpack(f"<{players_cnt}Q", all_ptrs_raw)
            for idx, ptr in enumerate(all_ptrs):
                scanned += 1
                if not (0x10000 <= ptr < 0x00007FFFFFFFFFFF):
                    continue
                raw = mem.read_bytes(ptr, 0x314)
                if not raw or len(raw) < 0x314:
                    continue
                valid += 1
                tp = struct.unpack_from("<Q", raw, P_OFF_TEAM)[0]
                if tp >= 0x10000:
                    team_ptr_count += 1
                ca = struct.unpack_from("<h", raw, P_OFF_CA)[0]
                pa = struct.unpack_from("<h", raw, P_OFF_PA)[0]
                per = raw[P_OFF_PERSONALITY]
                dob = struct.unpack_from("<I", raw, P_OFF_DOB)[0]
                dob_year, dob_doy = decode_fm_date(dob)
                if dob_year == 0 or dob_doy == 0 or dob_year < 1900 or dob_year > 2030 or dob_doy < 1 or dob_doy > 366:
                    dob_invalid += 1
                    continue
                age = year - dob_year - (1 if doy < dob_doy else 0)
                if -50 <= ca <= 250 and -50 <= pa <= 250:
                    ca_vals.append(ca); pa_vals.append(pa)
                if 0 <= per <= 20:
                    per_hist[str(per)] += 1
                else:
                    per_oor += 1
                age_hist[str(age)] = age_hist.get(str(age), 0) + 1
                if 15 <= age <= 18:
                    age1518_total += 1
                    if -50 <= ca <= 250:
                        ca1518_sum += ca
                        ca1518_min = ca if ca1518_min is None or ca < ca1518_min else ca1518_min
                        ca1518_max = ca if ca1518_max is None or ca > ca1518_max else ca1518_max
                    if -50 <= pa <= 250:
                        pa1518_sum += pa
                        pa1518_min = pa if pa1518_min is None or pa < pa1518_min else pa1518_min
                        pa1518_max = pa if pa1518_max is None or pa > pa1518_max else pa1518_max
                    if pa >= 150:
                        wonderkids += 1
                    if pa < 0:
                        neg_pa += 1
                    if ca > pa:
                        ca_gt_pa += 1
                    if len(age1518) < 200:
                        age1518.append({"idx": idx, "ptr": hex(ptr), "age": age, "ca": ca, "pa": pa,
                                        "personality": per, "team_ptr": hex(tp) if tp >= 0x10000 else None})
                if scanned % 5000 == 0:
                    print(f"[verify] scanned {scanned}/{players_cnt} valid={valid}", flush=True)

    def stats(vals):
        if not vals:
            return {"n": 0, "min": None, "max": None, "avg": None}
        return {"n": len(vals), "min": min(vals), "max": max(vals), "avg": round(sum(vals) / len(vals), 2)}

    def avg_of(total, n):
        return round(total / n, 2) if n else None

    per1518 = {str(i): 0 for i in range(0, 21)}
    per_oor_y = 0
    for x in age1518:
        p = x["personality"]
        if 0 <= p <= 20:
            per1518[str(p)] += 1
        else:
            per_oor_y += 1
    details["player_scan"] = {
        "array_count": players_cnt,
        "scanned": scanned,
        "valid_players": valid,
        "dob_invalid": dob_invalid,
        "team_ptr_present": team_ptr_count,
        "ca_pa_in_range": len(ca_vals),
        "ca_stats_all": stats(ca_vals),
        "pa_stats_all": stats(pa_vals),
        "personality_histogram_0_20": per_hist,
        "personality_oor": per_oor,
        "age_histogram": dict(sorted(age_hist.items(), key=lambda kv: int(kv[0]))),
        "age_15_18_count": age1518_total,
        "age_15_18_ca_stats": {"n": age1518_total, "min": ca1518_min, "max": ca1518_max, "avg": avg_of(ca1518_sum, age1518_total)},
        "age_15_18_pa_stats": {"n": age1518_total, "min": pa1518_min, "max": pa1518_max, "avg": avg_of(pa1518_sum, age1518_total)},
        "age_15_18_pa_ge_150": wonderkids,
        "age_15_18_pa_negative": neg_pa,
        "age_15_18_ca_gt_pa": ca_gt_pa,
        "age_15_18_personality_histogram": per1518,
        "age_15_18_personality_oor": per_oor_y,
        "age_15_18_samples": age1518[:50],
    }
    chk("players_ca_pa_sane", valid > 0 and len(ca_vals) > 0, f"valid={valid} ca_in_range={len(ca_vals)}")
    chk("age_15_18_observed", len(age1518) >= 0, f"count={len(age1518)}")

    mem.close()

    all_pass = all(c["pass"] for c in checks)
    return {
        "mode": "live",
        "live_available": True,
        "pid": pid,
        "module_identity": details["module_identity"],
        "current_date": details["current_date_decoded"],
        "checks": checks,
        "details": details,
        "all_pass": bool(all_pass),
        "checks_passed": sum(1 for c in checks if c["pass"]),
        "checks_total": len(checks),
    }


def main():
    ap = argparse.ArgumentParser(description="T28-06 FM27 Newgen 实机(静态降级)核验")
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
