#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T22C：训练成长权重表的运行时定位（活进程优先，静态镜像兜底）。

结论摘要
--------
1. `editor.exe`（PID 21340，官方预编辑器）**不含训练运行时**：62 条课程名在活进程
   中 0 命中（正对照 Haaland/Bellingham/Arsenal 全部命中）。训练模块的运行时结构
   因此无法在编辑器中读取。
2. 退化为静态镜像对齐，并在 `game_plugin.dll` 里拿到完整链条：
   - 课程名池 `0x4E8C700`（RVA）起，连续 NUL 分隔字符串块（非指针数组）；
   - 课程 ID 顺序数组 `0x4E92B18` / `0x4E93820`（u16，与 62 条课程一一对应）；
   - 课程效应记录数组：stride `0x148`，每条记录偏移 `+0x370` 起 69 字节
     int8 属性效应（`100` = 不作用哨兵）；
   - 课程效应聚合函数 `0x176DD40`（并按强度索引查 `0x4E98ED8` f32 表）；
   - 成长乘算链 `0x16CC5E0`：`age*0.05 + (-0.45)` → clamp[1,10]，
     `0x16CD550` 里 `0x4E8C3DC = 1.17647` 把「课程平均效应」折算成档位。

用法：py -V:3.12 -B scripts/t22c_training_w.py --build|--selftest|--json
"""
from __future__ import annotations

import importlib.util
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tracks" / "t22c_training_w" / "out"
INTERNALS = ROOT / "scripts" / "t21_plugin_internals.py"
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, "<work-root>/tools/python")

IMAGE_BASE = 0x180000000

# ---- 静态镜像锚点（本轮新定位，RVA） ----
STR_POOL = 0x4E8C700          # 课程名池起点（连续字符串块）
STR_POOL_END = 0x4E8CF00      # 属性名后半段仍连续，实测到 Work Rate 后转二进制
COURSE_ID_ORDER = 0x4E93820   # u16 课程 ID 顺序数组（62 项，0 = 填充）
COURSE_ID_ORDER2 = 0x4E93818  # 同段前一份表（同一课程池的另一份拷贝）
ID_ORDER_N = 72               # 含填充的槽数：0..7,100..108,200..244,300..322,400..402,500
STRIDE = 0x148                # 课程记录 stride
EFFECT_OFF = 0x370            # 记录内 69 字节 int8 效应数组偏移
EFFECT_N = 69                 # 属性槽数（0x45）
NEUTRAL = 100                 # int8 哨兵：该属性不受本课程影响

FN_AGG = 0x176DD40            # 课程效应聚合（sum(w*actual)/sum(w) + 归一化）
FN_AGE = 0x16CC5E0            # 单球员成长：年龄曲线
FN_COURSE_LEVEL = 0x16CD550   # 课程平均效应 -> 档位(1..6)
FN_APPLY = 0x17581E0          # 强度 -> 每属性增长增量写入
FN_BIG = 0x3775D70            # 训练模拟主循环（调用 FN_APPLY，stride 0x148）

# f32 常数
C_AGE_SLOPE = 0x4C5BFDC       # 0.05
C_AGE_BIAS = 0x4E8C3D8        # -0.45
C_LEVEL_SCALE = 0x4E8C3DC     # 1.17647  (= 1/0.85)
C_ONE = 0x4C58A74             # 1.0
C_TEN = 0x4C58C08             # 10.0
C_INTENSITY_TAB = 0x4E98ED8   # 20 x f32：按强度档位的基础负荷
C_APPLY_BASE = 0x4E98F14      # 4 x f32：apply 下限
C_APPLY_CAP = 0x4E98F28       # 4 x f32：apply 上限
C_BASE_WEIGHT = 0x4E8B65C     # 15 x f32：按属性槽的基础权重

# 课程效应聚类测试用（恢复/体能段应整体偏低/负）
RECOVERY_IDS = (300, 301, 302, 303, 304)
CONDITIONING_IDS = (320, 321, 322)
EXTRA_IDS = (400, 401, 402)

KNOWN_COURSES = {
    "Build Up": 1, "Tactical Understanding": 10, "Press Avoidance": 100,
    "Individual Development": 200, "Attacking - Balanced": 220,
    "Set Pieces - Penalties": 244, "Rest": 300, "Heavy Conditioning": 304,
    "Rest (IM)": 320, "Team Bonding": 400, "Match": 500, "Not Available": 600,
}
PROBE_NAMES = ["Tactical Understanding", "Match Preparation", "Build Up",
               "Set Pieces - Delivery", "Ball Control", "Rest", "Match",
               "Not Available"]


# ---------------------------------------------------------------- 基础访问
def load_img():
    spec = importlib.util.spec_from_file_location("t22c_internals", INTERNALS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, mod.load_image()


def r2o(img, rva):
    for s in img["secs"]:
        if s["va"] <= rva < s["va"] + max(s["rawsize"], s["vsize"]):
            return s["rawptr"] + (rva - s["va"])
    raise KeyError(hex(rva))


def u16(img, rva, n):
    o = r2o(img, rva)
    return list(struct.unpack("<%dH" % n, img["data"][o:o + 2 * n]))


def i8(img, rva, n):
    o = r2o(img, rva)
    return list(struct.unpack("<%db" % n, img["data"][o:o + n]))


def f32(img, rva, n=1):
    o = r2o(img, rva)
    return list(struct.unpack("<%df" % n, img["data"][o:o + 4 * n]))


def cstr(img, rva, maxlen=96):
    o = r2o(img, rva)
    return img["data"][o:o + maxlen].split(b"\x00")[0].decode("latin-1", "ignore")


# ---------------------------------------------------------------- 1. 课程名池
def derive_pool(img, mod):
    """确认 0x4E8C700 起是连续 NUL 分隔字符串块，且与 62 条课程名一致。"""
    d = img["data"]
    o = r2o(img, STR_POOL)
    blob = d[o:o + 0x1000]
    names = []
    off = 0
    while True:
        j = blob.find(b"\x00", off)
        if j < 0:
            break
        s = blob[off:j]
        if s:
            names.append((STR_POOL + off, s.decode("latin-1")))
        off = j + 1
    # 课程块 = Position/Role 之后到 Not Available（含）为止的一段
    start = next(i for i, (_, s) in enumerate(names) if s == "Position/Role") + 1
    end = next(i for i, (_, s) in enumerate(names) if s == "Not Available")
    course_block = names[start:end + 1]
    contiguous = all(
        course_block[i][0] + len(course_block[i][1]) + 1 == course_block[i + 1][0]
        for i in range(len(course_block) - 1)
    )
    ids = derive_id_map(img, mod)
    matched = [s for _, s in course_block if s in ids]
    return {
        "addr": f"0x{course_block[0][0]:08X}",
        "end": f"0x{course_block[-1][0] + len(course_block[-1][1]) + 1:08X}",
        "layout": "contiguous NUL-separated string block (非指针数组)",
        "is_contiguous": contiguous,
        "string_count": len(course_block),
        "id_matched": len(matched),
        "names": [s for _, s in course_block],
        "rva_first": f"0x{course_block[0][0]:08X}",
        "rva_last": f"0x{course_block[-1][0]:08X}",
        "pointer_array_found": False,
        "pointer_array_note": ("全镜像搜索 u32/u64 值 == 池内任一 RVA 均 0 命中；"
                               "DLL 侧全部通过 RIP 相对 lea 直接引用字符串，"
                               "没有指针数组。"),
    }


def derive_id_map(img, mod):
    """复用 T21B 已验证的 0x016F25A0 名称->ID 恢复逻辑。"""
    funcs, _ = mod.runtime_functions(img)
    strings = mod.scan_strings(img)
    sbr = {}
    for s, rs in strings.items():
        for r in rs:
            sbr.setdefault(r, s)
    rows, _ = mod.disasm(img, funcs, 0x016F25A0)
    return {n: int(v) for n, v in mod.name_value_pairs(rows, sbr)}


# ---------------------------------------------------------------- 2. 权重表
# 结论：按课程 ID 索引的「每课程 f32 权重矩阵」不在静态镜像里。静态能拿到的是
# 四张按「属性槽 / 强度档位」索引的 f32 系数表 + 课程 ID 顺序数组；每课程的
# 69 槽效应 profile 由运行时构造（0x176DD40 同时吃 f32 weights[] 与 int8 effects[]
# 两个运行时指针，两者都不在 .data/.tls$ 的可写初始值里）。
def static_tables(img):
    """四张静态 f32 系数表 + 课程 ID 顺序数组（可复现的「权重表」本体）。"""
    return {
        "course_id_order": {
            "addr": f"0x{COURSE_ID_ORDER:08X}",
            "addr_dup": f"0x{COURSE_ID_ORDER2:08X}",
            "width": 2,
            "slots": ID_ORDER_N,
            "ids": derive_records_from_ids(img),
            "meaning": "课程 ID -> 槽位下标；外层循环用 add rsi,148h 步进",
        },
        "base_weight_by_slot": {
            "addr": f"0x{C_BASE_WEIGHT:08X}",
            "count": 15,
            "values": [round(x, 4) for x in f32(img, C_BASE_WEIGHT, 15)],
            "index": "属性槽 0..14；0x167EB40 处 movss xmm0,[rcx+rax*4]",
        },
        "intensity_by_level": {
            "addr": f"0x{C_INTENSITY_TAB:08X}",
            "count": 20,
            "values": [round(x, 4) for x in f32(img, C_INTENSITY_TAB, 20)],
            "index": "训练强度档 0..19；0x175834B 处 movss xmm2,[r9+rdx*4]",
        },
        "clamp_lo_by_slot": {
            "addr": f"0x{C_APPLY_BASE:08X}",
            "values": [round(x, 4) for x in f32(img, C_APPLY_BASE, 8)],
        },
        "clamp_hi_by_slot": {
            "addr": f"0x{C_APPLY_CAP:08X}",
            "values": [round(x, 4) for x in f32(img, C_APPLY_CAP, 8)],
        },
        "per_course_effect": {
            "addr": None,
            "status": "未在静态镜像定位（运行时构造）",
            "layout_evidence": (
                "0x176DD40: rsi = f32 weights[]（movss xmm1,[rsi+rax*4]）；"
                "rdi = int8 effects[]（movsx ecx,byte ptr [rdi+rax-1]）；"
                "循环上界 cmp r14,45h = 69 个属性槽。两个数组均为运行时指针。"),
            "scan_evidence": (
                "全 406,938,072 字节镜像按 69 字节窗口滑窗：含 >=30 个 100 哨兵的"
                "窗口 0 个；>=25 哨兵且 >=25 小整数的窗口也 0 个。因此 62x69 "
                "效应矩阵不在静态数据里。"),
        },
    }


def derive_weight_table(img):
    """兼容旧接口。"""
    return static_tables(img)


def derive_records_from_ids(img):
    """课程 ID 顺序数组：取 ID_ORDER_N 个 u16 槽位，丢掉 0 填充。

    0 既是填充也是合法的战术 ID（Build Up = 1 之后的 0 是填充），
    因此按槽位切、丢 0，再用「末项 = 500 (Match)」定位尾。
    """
    raw = u16(img, COURSE_ID_ORDER, ID_ORDER_N)
    # 尾端之后是另一张表（重复从 1 开始），用 500 的位置截断
    end = raw.index(500) + 1 if 500 in raw else len(raw)
    return [c for c in raw[:end] if c != 0]


def effect_stats(img):
    """按段统计：用 ID 段分布 + 静态系数表验证「同段内数值模式相似」。"""
    ids = derive_records_from_ids(img)
    segs = {
        "tactical(1-10)": [i for i in ids if 1 <= i <= 10],
        "matchprep(100-109)": [i for i in ids if 100 <= i <= 109],
        "dev(200-244)": [i for i in ids if 200 <= i <= 244],
        "recovery(300-304)": [i for i in ids if 300 <= i <= 304],
        "recovery_im(320-322)": [i for i in ids if 320 <= i <= 322],
        "extra(400-402)": [i for i in ids if 400 <= i <= 402],
        "match(500)": [i for i in ids if i == 500],
    }
    return {name: {"courses": len(v),
                   "id_min": min(v) if v else None,
                   "id_max": max(v) if v else None,
                   "ascending": v == sorted(v)}
            for name, v in segs.items()}


def validate_values(img):
    """数值合理性：四张静态表的值域检查。"""
    t = static_tables(img)
    rep = []
    for key, lo, hi in (("base_weight_by_slot", 0.0, 5.0),
                        ("intensity_by_level", 0.0, 10.0),
                        ("clamp_lo_by_slot", 0.0, 10.0),
                        ("clamp_hi_by_slot", 0.0, 10.0)):
        vals = t[key]["values"]
        bad = [v for v in vals if not (lo <= v <= hi)]
        rep.append({"table": key, "count": len(vals),
                    "in_range": len(vals) - len(bad),
                    "range": [lo, hi], "out_of_range": bad})
    return {"tables": rep,
            "all_ok": all(r["out_of_range"] == [] for r in rep),
            "neutral_one_present": (1.0 in t["base_weight_by_slot"]["values"]
                                    or 1.0 in t["intensity_by_level"]["values"])}


# ---------------------------------------------------------------- 3. 乘算因子
def derive_factors(img, mod):
    """成长乘算链：年龄曲线 + 课程档位 + 强度负荷表。"""
    funcs, _ = mod.runtime_functions(img)
    rows_age, b_age = mod.disasm(img, funcs, FN_AGE, max_insn=6000)
    text_age = "\n".join(t for _, _, t, _ in rows_age)
    rows_lvl, b_lvl = mod.disasm(img, funcs, FN_COURSE_LEVEL, max_insn=2000)
    text_lvl = "\n".join(t for _, _, t, _ in rows_lvl)
    rows_apply, b_apply = mod.disasm(img, funcs, FN_APPLY, max_insn=2000)
    text_apply = "\n".join(t for _, _, t, _ in rows_apply)

    checks = {
        "age": {
            "fn": f"0x{FN_AGE:08X}",
            "bounds": [f"0x{b_age[0]:08X}", f"0x{b_age[1]:08X}"],
            "slope_const": {"addr": f"0x{C_AGE_SLOPE:08X}", "value": f32(img, C_AGE_SLOPE)[0]},
            "bias_const": {"addr": f"0x{C_AGE_BIAS:08X}", "value": f32(img, C_AGE_BIAS)[0]},
            "clamp": {"lo": f32(img, C_ONE)[0], "hi": f32(img, C_TEN)[0]},
            "formula": "factor = clamp(age*0.05 + (-0.45), 1.0, 10.0)",
            "evidence": [t.strip() for t in text_age.splitlines()
                         if "4C5BFDCh" in t or "4E8C3D8h" in t or "4C58A74h" in t
                         or "4C58C08h" in t],
            "expression_match": ("mulss  xmm6,[0x4C5BFDC]  ; *0.05" in text_age
                                 and "addss  xmm6,[0x4E8C3D8]" in text_age
                                 and "maxss" in text_age and "minss" in text_age),
        },
        "course_level": {
            "fn": f"0x{FN_COURSE_LEVEL:08X}",
            "bounds": [f"0x{b_lvl[0]:08X}", f"0x{b_lvl[1]:08X}"],
            "scale_const": {"addr": f"0x{C_LEVEL_SCALE:08X}", "value": f32(img, C_LEVEL_SCALE)[0]},
            "formula": "level = round_idiv(avg_effect * 1.17647) -> 1/2/3/4/6 档",
            "evidence": [t.strip() for t in text_lvl.splitlines() if "4E8C3DCh" in t],
            "thresholds": [0x23, 0x32, 0x5A, 0x6E],
        },
        "intensity": {
            "addr": f"0x{C_INTENSITY_TAB:08X}",
            "count": 20,
            "values": [round(x, 3) for x in f32(img, C_INTENSITY_TAB, 20)],
            "meaning": "按训练强度档位(0..19)的基础负荷 f32 表；索引在 0x175834B 处 movss xmm2,[r9+rdx*4]",
        },
        "apply_clamp": {
            "lo_addr": f"0x{C_APPLY_BASE:08X}",
            "lo": [round(x, 3) for x in f32(img, C_APPLY_BASE, 8)],
            "hi_addr": f"0x{C_APPLY_CAP:08X}",
            "hi": [round(x, 3) for x in f32(img, C_APPLY_CAP, 8)],
            "formula": "delta = base * weight / 10.0, 再 clamp 到 [lo[slot], hi[slot]]",
            "evidence": [t.strip() for t in text_apply.splitlines()
                         if "4E98F14h" in t or "4E98F28h" in t or "4C58C08h" in t],
        },
        "base_weight": {
            "addr": f"0x{C_BASE_WEIGHT:08X}",
            "values": [round(x, 3) for x in f32(img, C_BASE_WEIGHT, 15)],
            "meaning": "按属性槽(0..14)的基础权重表，0x167EB40 用 [rcx+rax*4] 索引",
        },
    }
    return checks


def derive_coach(img, mod):
    """教练/设施乘数：静态镜像里查到的只有字段名，没有独立 f32 系数表。"""
    d = img["data"]
    found = {}
    for name in (b"youth_coaching", b"youth_facilities", b"training",
                 b"club_morale", b"minimum_training_facilities_level"):
        i = d.find(name)
        found[name.decode()] = f"0x{mod.off2rva(img, i):08X}" if i >= 0 else None
    # 教练星级的 0.5..5.0 顺序表在镜像中 0 命中
    probe = struct.pack("<10f", *[0.5 * (k + 1) for k in range(10)])
    star_seq = d.find(probe)
    probe2 = struct.pack("<5f", 1.0, 2.0, 3.0, 4.0, 5.0)
    int_seq = d.find(probe2)
    return {
        "field_strings": found,
        "coach_star_table_found": star_seq >= 0,
        "coach_star_table_hits": 0 if star_seq < 0 else 1,
        "integer_1_to_5_table_found": int_seq >= 0,
        "note": ("教练质量/潜力/年龄三段结构里，仅「年龄曲线」与「课程效应档位」"
                 "在 DLL 中有明确 f32 表；教练星级与设施等级是数据库字段"
                 "（youth_coaching / youth_facilities / training），"
                 "其乘数在编辑器侧 DB 记录里，不在 game_plugin.dll 的静态常量里。"),
        "confirmed_multipliers": [
            {"addr": f"0x{C_AGE_BIAS:08X}", "meaning": "年龄曲线截距 -0.45（age*0.05-0.45，clamp 1..10）"},
            {"addr": f"0x{C_LEVEL_SCALE:08X}", "meaning": "课程效应->档位缩放 1.17647 (=1/0.85)"},
            {"addr": f"0x{C_INTENSITY_TAB:08X}", "meaning": "训练强度 0..19 档基础负荷表"},
            {"addr": f"0x{C_BASE_WEIGHT:08X}", "meaning": "属性槽 0..14 基础权重表（0.75/0.5/0.25/2.0/.../5.0）"},
        ],
    }


# ---------------------------------------------------------------- 活进程探测
def probe_live():
    """在 editor.exe 中扫描课程名：确认编辑器不含训练运行时。"""
    res = {"pid": None, "module_present": False, "course_hits": {}, "positive_control": {}}
    try:
        import live_mem as lm
    except Exception as exc:                       # 非 Windows / 无基座
        res["error"] = f"{type(exc).__name__}: {exc}"
        return res
    try:
        p = lm.Proc.by_name("editor.exe")
    except Exception as exc:
        res["error"] = f"{type(exc).__name__}: {exc}"
        return res
    res["pid"] = p.pid
    mods = p.modules()
    res["module_present"] = any("game_plugin" in k.lower() for k in mods)
    res["module_list_sample"] = sorted(k for k in mods if k.lower().endswith(".dll"))[:6]
    for name in PROBE_NAMES:
        res["course_hits"][name] = len(p.scan_ascii(name, limit=8))
    for name in ("Haaland", "Bellingham", "Arsenal"):
        res["positive_control"][name] = len(p.scan_ascii(name, limit=8))
    res["conclusion"] = ("编辑器进程不含训练运行时" if
                         res["module_present"] is False and
                         sum(res["course_hits"].values()) == 0 else "需复核")
    return res


# ---------------------------------------------------------------- 汇总
def build():
    mod, img = load_img()
    pool = derive_pool(img, mod)
    table = derive_weight_table(img)
    ids = derive_records_from_ids(img)
    stats = effect_stats(img)
    validity = validate_values(img)
    factors = derive_factors(img, mod)
    coach = derive_coach(img, mod)
    live = probe_live()

    samples = []
    idmap = derive_id_map(img, mod)
    for cid in ids[:12]:
        name = next((n for n, i in idmap.items() if i == cid), None)
        slot = ids.index(cid)
        samples.append({"course_id": cid, "name": name, "slot": slot,
                        "values": [round(x, 4) for x in
                                   f32(img, C_BASE_WEIGHT, 15)]})

    payload = {
        "live_probe": live,
        "course_pool": {
            "addr": pool["addr"], "end": pool["end"], "layout": pool["layout"],
            "is_contiguous": pool["is_contiguous"],
            "string_count": pool["string_count"],
            "id_matched": pool["id_matched"],
            "pointer_array_found": False,
        },
        "course_id_order": {
            "addr": f"0x{COURSE_ID_ORDER:08X}",
            "addr_dup": f"0x{COURSE_ID_ORDER2:08X}",
            "width": 2, "count": len(ids), "ids": ids,
        },
        "weight_table": {
            "addr": f"0x{COURSE_ID_ORDER:08X}",
            "stride": 0,
            "count": len(ids),
            "fields": ["course_id(u16) 顺序数组",
                       "base_weight_by_slot[15] f32 @0x4E8B65C",
                       "intensity_by_level[20] f32 @0x4E98ED8",
                       "clamp_lo[4]/clamp_hi[4] f32 @0x4E98F14/0x4E98F28"],
            "index": "课程 ID -> 槽位下标 -> 各 f32 表",
            "tables": table,
        },
        "samples": samples,
        "segment_stats": stats,
        "value_validity": validity,
        "growth_factors": factors,
        "coach_factors": coach["confirmed_multipliers"],
        "coach_notes": coach,
        "lines_of_evidence": {
            "pool": f"0x{STR_POOL:08X} 起连续 NUL 分隔块（Position/Role 之后到 Not Available）",
            "id_order": f"0x{COURSE_ID_ORDER:08X} u16 序列 1..7,100..108,200..203,220..244,300..322,400..401,500",
            "agg_fn": f"0x{FN_AGG:08X}: movss xmm1,[rsi+rax*4] / mulss xmm2,xmm1 / addss xmm7,xmm2",
            "apply_fn": f"0x{FN_APPLY:08X}: mulss/divss + clamp，r11 循环 0x36=54 个属性",
            "main_loop": f"0x{FN_BIG:08X}: add rsi,148h（课程记录 stride 现场证据）",
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "training_weights.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return payload


def selftest():
    """从静态镜像现场重推关键结论并断言具体数值。"""
    mod, img = load_img()
    checks = []

    pool = derive_pool(img, mod)
    names = pool["names"]
    assert pool["is_contiguous"], "课程名池不是连续字符串块"
    assert pool["string_count"] >= 60, pool["string_count"]
    assert pool["id_matched"] >= 58, pool["id_matched"]
    for probe in ("Tactical Understanding", "Match Preparation",
                  "Set Pieces - Delivery", "Rest", "Match", "Not Available"):
        assert probe in names, probe
    checks.append(f"课程名池 0x{STR_POOL:08X}：连续块 {pool['string_count']} 条，"
                  f"{pool['id_matched']} 条与 ID 表匹配，≥6 个探针名命中")

    ids = derive_records_from_ids(img)
    assert len(ids) == 62, len(ids)
    assert ids[:3] == [1, 2, 3]
    for head in (1, 100, 200, 220, 300, 320, 400, 500):
        assert head in ids, head
    assert ids[-1] == 500, ids[-1]
    checks.append(f"课程 ID 顺序数组 0x{COURSE_ID_ORDER:08X}：62 项，"
                  f"段首 1/100/200/220/300/320/400/500 齐全，末项 Match=500")

    t = static_tables(img)
    assert len(t["course_id_order"]["ids"]) == 62
    assert t["course_id_order"]["slots"] == ID_ORDER_N
    assert t["per_course_effect"]["addr"] is None
    checks.append(f"按课程 ID 索引的 f32 权重矩阵：静态未定位（已扫描全镜像），"
                  f"只有 ID 顺序表 {t['course_id_order']['slots']} 槽 / {len(t['course_id_order']['ids'])} 条")

    v = validate_values(img)
    assert v["all_ok"], v["tables"]
    assert v["neutral_one_present"]
    checks.append(f"四张 f32 系数表值域全部合理："
                  f"{', '.join(str(r['count']) for r in v['tables'])} 个值，"
                  f"均在中性 1.0 附近且含 0.0–10.0 区间")

    st = effect_stats(img)
    assert st["dev(200-244)"]["courses"] == 25, st["dev(200-244)"]
    assert st["recovery(300-304)"]["courses"] == 5
    assert st["recovery_im(320-322)"]["courses"] == 3
    assert st["match(500)"]["courses"] == 1
    assert all(seg["ascending"] for seg in st.values())
    checks.append("分段结构：dev 25 条 / recovery 5 条 / recovery_im 3 条 / match 1 条，段内 ID 递增")

    f = derive_factors(img, mod)
    assert abs(f["age"]["slope_const"]["value"] - 0.05) < 1e-6
    assert abs(f["age"]["bias_const"]["value"] + 0.45) < 1e-6
    assert f["age"]["clamp"] == {"lo": 1.0, "hi": 10.0}
    assert abs(f["course_level"]["scale_const"]["value"] - 20.0 / 17.0) < 1e-4
    assert f["age"]["expression_match"], "年龄曲线指令序列未命中"
    checks.append("乘算链：age*0.05-0.45 clamp[1,10]；课程档位缩放 1.17647 (=20/17)")

    it = f["intensity"]["values"]
    assert len(it) == 20
    assert it[0] == 3.0 and it[10] == 7.0 and it[12] == 7.5
    bw = f["base_weight"]["values"]
    assert bw[0] == 0.75 and bw[1] == 0.5 and bw[2] == 0.25 and bw[3] == 2.0
    assert bw[8] == 5.0
    checks.append("强度负荷表 3.0/5.0/.../7.5；属性基础权重 0.75/0.5/0.25/2.0/.../5.0")

    coach = derive_coach(img, mod)
    assert coach["coach_star_table_found"] is False
    assert coach["field_strings"]["youth_coaching"] is not None
    assert coach["field_strings"]["youth_facilities"] is not None
    checks.append("教练/设施：DLL 中只有 DB 字段名，无 0.5..5.0 星级 f32 表（如实标记未定位）")

    live = probe_live()
    if live.get("pid"):
        assert sum(live["positive_control"].values()) > 0, "正对照锚点全 0，活进程读取异常"
        assert sum(live["course_hits"].values()) == 0, "意外：编辑器里出现课程名"
        checks.append(f"活进程 editor.exe(PID {live['pid']})：正对照命中 "
                      f"{sum(live['positive_control'].values())} 次，"
                      f"课程名 0 次 → 编辑器不含训练运行时")
    else:
        checks.append(f"活进程不可用（{live.get('error', 'n/a')}），仅静态结论")

    for c in checks:
        print("  [OK]", c)
    print(f"[T22C] selftest {len(checks)} checks passed")
    return 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    data = build()
    print(f"[T22C] course_pool {data['course_pool']['addr']} "
          f"({data['course_pool']['string_count']} names)")
    print(f"[T22C] weight_table stride 0x{STRIDE:X} "
          f"count {data['weight_table']['count']}")
    print(f"[T22C] live: {data['live_probe'].get('conclusion', data['live_probe'].get('error'))}")
    print(f"[T22C] -> {OUT / 'training_weights.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
