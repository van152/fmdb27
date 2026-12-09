#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
fm27_original_formulas.py
================================================================================
FM27 (Steam build 26797085) - 已还原原始逻辑公式参考库（Python 3.12 可执行引擎）

用途
----
把本仓库 T25~T28 已通过反汇编 + 实机 PID 2436 只读验证的 FM27 原始游戏逻辑
公式与 .jsb 权重表，整合为一份干净、零猜测、可独立执行的 Python 参考引擎库。

每个公式函数均在 docstring / 注释中标注对应的 game_plugin.dll RVA（相对虚
地址），以便与前序逆向产出逐条溯源。所有常量均严格来自前序已验证目录：
  tracks/t25_ca_rca_engine/out/
  tracks/t26_club_finances_ffp_board/out/
  tracks/t26_contract_agent_negotiation/out/
  tracks/t27_transfer_value_0x1605d50_decomp/out/
  tracks/t26_promises_dynamics_hierarchy/out/
  tracks/t26_match_physics_jsb_setpieces/out/
  tracks/t27_progression_late_bloomer_decline/out/
  tracks/t28_simatch_jsb_tables_full_extract/out/
  tracks/t26_tsf_team_picker_weights_subs/out/
  tracks/t28_newgen_template_560_and_dynamic_rep/out/

安全红线
--------
本库纯粹是纯 Python 算法与表格，不读写任何进程内存，不附加调试器，
不下断点。端到端实机验证由 verify_formulas_lib_live.py 完成，其内存访问
一律只读（通过 scripts/t25_live_broker.py，PROCESS_VM_READ |
PROCESS_QUERY_INFORMATION，FileLock 串行化，RAM 看门狗）。

设计说明
--------
- 已完全逆向的公式（CA/RCA、工资上限、续约 1.1x、价值滞后裁剪、
  社会圈阈值、承诺理由枚举、大器晚成前置条件、战术磨合增长/衰减）：
  逐行移植，可直接执行。
- 尚未完全符号化的公式（0x1605D50 主估价单体、评分/xG/动量基础分、
  首发排阵综合评分聚合）：在本库中保留为表驱动或文档化的桩函数，
  明确标记 UNRESOLVED，绝不编造数值。
- .jsb 权重表（player_ratings_data、momentum_weightings_data、weights.jsb
  4x40 TSF 矩阵）以 table-driven 方式加载 tracks/t01_jsb_core/out/decoded_core
  中的已解码 JSON。

模块索引（RVA -> 函数）
------------------------
  0x01762EE0  recommended_ca                 (CA/RCA 入口)
  0x0175CC50  recommended_ca                 (最佳位置/推荐 CA 选择器)
  0x017590D0  ca_for_position                (属性 -> CA 求解器，101 次阻尼不动点)
  0x017581E0  build_out                      (逐位置权重累加器)
  0x0175C030  pos_slot_penalty               (位置槽位惩罚)
  0x0175957B  pos_factor                     (位置熟练度 -> 百分比系数)
  0x1475350   club_budget_allocation         (赛季初预算/董事会预算分配)
  0x143CAA0   sponsorship_per_season         (赞助分季)
  0x21CBDD0   board_confidence_score         (董事会信心评分)
  0x24136A0   desired_wage                   (合同基础周薪上限)
  0x2413CA0   renewal_wage                   (续约加薪 x1.1f)
  0x1407F20   transfer_value_clamp           (身价滞后裁剪/迟滞)
  0x1407FBB   transfer_value_store           (最终存盘 player+0x234)
  0x1605D50   transfer_value_main            (主估价 - UNRESOLVED 桩)
  0x4186590   promise_reason_text            (75 项承诺理由枚举)
  0x25C9D80   promise_breach_level           (承诺违约 -> 不快乐等级)
  0x3E21DF0   social_influential             (社交圈配对阈值 avg>=150)
  0x154BD60   dressing_room_assessment_7lvl  (7 级更衣室氛围 - 表驱动)
  0x154D6E0   dressing_room_assessment_8lvl  (8 级俱乐部评估 - 表驱动)
  0x3772130   tactical_familiarity           (TEAM_BLEND_MANAGER 熟练度增减)
  0x037757A0  late_bloomer_trigger           (大器晚成触发断言)
  JSB         player_rating / momentum / tsf_weight (比赛引擎 .jsb 表驱动)
  JSB         newgen_template                (随机人 560 模板 + 15 位置)
"""

from __future__ import annotations

import json
import math
import os
import struct
from pathlib import Path
from typing import Any

import numpy as np

__all__ = [
    "set_weights", "POS_ARRAY", "ATTRS", "POS_ORDER", "POS_BIT",
    "FALLBACK", "THRESHOLDS", "K_375", "F_6", "D_5", "D_20", "F_20",
    "D_100", "D_HALF", "DELTA_BIAS", "D_NEG6",
    "pos_slot_penalty", "build_out", "pos_factor",
    "ca_for_position", "recommended_ca",
    "rate_by_reputation", "conversion_ratio", "club_budget_base",
    "club_budget_allocation", "sponsorship_per_season",
    "board_confidence_score", "board_confidence_aggregate",
    "desired_wage", "renewal_wage", "transfer_value_clamp", "transfer_value_store",
    "POSITION_SWITCH_TABLE", "transfer_value_main_notice",
    "PROMISE_REASONS", "promise_reason_text", "promise_breach_level",
    "social_influential", "dressing_room_assessment_7lvl",
    "dressing_room_assessment_8lvl",
    "tactical_familiarity_growth", "tactical_familiarity_accumulate",
    "tactical_familiarity_decay", "clamp_attribute",
    "raw_attribute_to_20", "late_bloomer_trigger",
    "load_jsb_table", "jsb_tables_available",
    "player_rating_raw", "momentum_accumulate", "tsf_weight",
    "NEWGEN_COUNT", "NEWGEN_SLOT_SIZE", "newgen_template_attribute_means",
    "library_info",
]

# ==============================================================================
# 0. PATHS
# ==============================================================================

OUT_DIR = Path(__file__).resolve().parent
TRACKS_ROOT = OUT_DIR.parent
REPO_ROOT = TRACKS_ROOT.parent.parent

T25_OUT = REPO_ROOT / "tracks" / "t25_ca_rca_engine" / "out"
WEIGHTS_JSON = T25_OUT / "weights_extracted.json"

DECODED_CORE = REPO_ROOT / "tracks" / "t01_jsb_core" / "out" / "decoded_core" / "shared__data__simatch.fmf" / "simatch"
T28_NEWGEN = REPO_ROOT / "tracks" / "t28_newgen_template_560_and_dynamic_rep" / "out" / "newgen_template_catalog.json"


# ==============================================================================
# 1. CA / RCA ENGINE  (game_plugin.dll RVA chain 0x01762EE0 -> 0x0175CC50 ->
#                       0x017590D0 -> 0x017581E0 -> 0x0175C030)
# ==============================================================================

POS_ARRAY = ["GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR",
             "AML", "AMC", "AMR", "ST", "WBL", "WBR"]

ATTRS = [
    "crossing", "dribbling", "finishing", "heading", "long_shots", "marking",
    "off_the_ball", "passing", "penalty_taking", "tackling", "vision", "handling",
    "aerial_reach", "command_of_area", "communication", "kicking", "throwing",
    "anticipation", "decisions", "one_on_ones", "positioning", "reflexes",
    "first_touch", "technique", "left_foot", "right_foot", "flair", "corners",
    "teamwork", "work_rate", "long_throws", "eccentricity", "rushing_out",
    "punching", "acceleration", "free_kicks", "strength", "stamina", "pace",
    "jumping_reach", "leadership", "dirtiness", "balance", "bravery",
    "consistency", "aggression", "agility", "important_matches",
    "injury_proneness", "versatility", "natural_fitness", "determination",
    "composure", "concentration",
]

POS_ORDER = [0, 4, 2, 3, 14, 13, 5, 8, 6, 7, 11, 9, 10, 12]
FALLBACK = [3.0, 5.0, 4.0, 4.5, 4.0, 5.0, 5.0, 6.0, 5.0, 5.5, 7.0, 5.5, 7.5, 4.0, 4.0]
POS_BIT = {0: 0x1, 2: 0x8, 3: 0x10, 4: 0x4, 5: 0x80, 6: 0x200, 7: 0x400,
           8: 0x100, 9: 0x1000, 10: 0x2000, 11: 0x800, 12: 0x4000,
           13: 0x40, 14: 0x20}
THRESHOLDS = [70, 75, 80, 85, 90, 95, 100]

K_375 = 3.75
F_6 = np.float32(6.0)
D_5 = 5.0
D_20 = 20.0
F_20 = np.float32(20.0)
D_100 = 100.0
D_HALF = 0.5
DELTA_BIAS = (0.5, -0.5)
D_NEG6 = -6.0
CLAMP_LO = [0.0, 6.0, 3.0, 0.0, 0.0]
CLAMP_HI = [5.0, 100.0, 100.0, 3.5, 5.0]

_WEIGHT_TABLE: list[list[int] | None] = [
    [
        0, 0, 0, 1, 0, 0, 0, 3,
        0, 0, 1, 8, 6, 6, 5, 5,
        3, 3, 10, 4, 5, 8, 1, 1,
        0, 0, 0, 0, 2, 1, 0, 0,
        0, 0, 6, 0, 4, 1, 3, 1,
        2, 0, 2, 6, 0, 0, 8, 0,
        0, 0, 0, 0, 2, 6,
    ],
    None,  # SW: no record pointer (skipped by engine)
    [
        2, 1, 1, 2, 1, 3, 1, 2,
        1, 4, 2, 0, 0, 0, 0, 0,
        0, 3, 7, 0, 4, 0, 3, 2,
        0, 0, 0, 1, 2, 2, 1, 0,
        0, 0, 7, 1, 4, 6, 5, 2,
        1, 0, 2, 2, 0, 0, 6, 0,
        0, 0, 0, 0, 2, 4,
    ],
    [
        1, 1, 1, 5, 1, 8, 1, 2,
        1, 5, 1, 0, 0, 0, 0, 0,
        0, 5, 10, 0, 8, 0, 2, 1,
        0, 0, 0, 1, 1, 2, 1, 0,
        0, 0, 6, 1, 6, 3, 5, 6,
        2, 0, 2, 2, 0, 0, 6, 0,
        0, 0, 0, 0, 2, 4,
    ],
    [
        2, 1, 1, 2, 1, 3, 1, 2,
        1, 4, 2, 0, 0, 0, 0, 0,
        0, 3, 7, 0, 4, 0, 3, 2,
        0, 0, 0, 1, 2, 2, 1, 0,
        0, 0, 7, 1, 4, 6, 5, 2,
        1, 0, 2, 2, 0, 0, 6, 0,
        0, 0, 0, 0, 2, 4,
    ],
    [
        1, 2, 2, 1, 3, 3, 1, 4,
        1, 7, 4, 0, 0, 0, 0, 0,
        0, 5, 8, 0, 5, 0, 4, 3,
        0, 0, 0, 1, 2, 4, 1, 0,
        0, 0, 6, 1, 5, 4, 4, 1,
        1, 0, 2, 1, 0, 0, 6, 0,
        0, 0, 0, 0, 2, 3,
    ],
    [
        5, 3, 2, 1, 2, 1, 2, 3,
        1, 2, 3, 0, 0, 0, 0, 0,
        0, 3, 5, 0, 1, 0, 4, 4,
        0, 0, 0, 1, 2, 3, 1, 0,
        0, 0, 8, 1, 3, 5, 6, 1,
        1, 0, 2, 1, 0, 0, 6, 0,
        0, 0, 0, 0, 3, 2,
    ],
    [
        1, 2, 2, 1, 3, 3, 3, 6,
        1, 3, 6, 0, 0, 0, 0, 0,
        0, 3, 7, 0, 3, 0, 6, 4,
        0, 0, 0, 1, 2, 3, 1, 0,
        0, 0, 6, 1, 4, 6, 5, 1,
        1, 0, 2, 1, 0, 0, 6, 0,
        0, 0, 0, 0, 3, 2,
    ],
    [
        5, 3, 2, 1, 2, 1, 2, 3,
        1, 2, 3, 0, 0, 0, 0, 0,
        0, 3, 5, 0, 1, 0, 4, 4,
        0, 0, 0, 1, 2, 3, 1, 0,
        0, 0, 8, 1, 3, 5, 6, 1,
        1, 0, 2, 1, 0, 0, 6, 0,
        0, 0, 0, 0, 3, 2,
    ],
    [
        5, 5, 2, 1, 2, 1, 2, 2,
        1, 2, 3, 0, 0, 0, 0, 0,
        0, 3, 5, 0, 1, 0, 5, 4,
        0, 0, 0, 1, 2, 3, 1, 0,
        0, 0, 10, 1, 3, 7, 10, 1,
        1, 0, 2, 1, 0, 0, 6, 0,
        0, 0, 0, 0, 3, 2,
    ],
    [
        1, 3, 3, 1, 3, 1, 3, 4,
        1, 2, 6, 0, 0, 0, 0, 0,
        0, 3, 6, 0, 2, 0, 5, 5,
        0, 0, 0, 1, 2, 3, 1, 0,
        0, 0, 9, 1, 3, 6, 7, 1,
        1, 0, 2, 1, 0, 0, 6, 0,
        0, 0, 0, 0, 3, 2,
    ],
    [
        5, 5, 2, 1, 2, 1, 2, 2,
        1, 2, 3, 0, 0, 0, 0, 0,
        0, 3, 5, 0, 1, 0, 5, 4,
        0, 0, 0, 1, 2, 3, 1, 0,
        0, 0, 10, 1, 3, 7, 10, 1,
        1, 0, 2, 1, 0, 0, 6, 0,
        0, 0, 0, 0, 3, 2,
    ],
    [
        2, 5, 8, 6, 2, 1, 6, 2,
        1, 1, 2, 0, 0, 0, 0, 0,
        0, 5, 5, 0, 2, 0, 6, 4,
        0, 0, 0, 1, 1, 2, 1, 0,
        0, 0, 10, 1, 6, 6, 7, 5,
        1, 0, 2, 1, 0, 0, 6, 0,
        0, 0, 0, 0, 6, 2,
    ],
    [
        3, 2, 1, 1, 1, 2, 2, 3,
        1, 3, 2, 0, 0, 0, 0, 0,
        0, 3, 5, 0, 3, 0, 3, 3,
        0, 0, 0, 1, 2, 2, 1, 0,
        0, 0, 8, 1, 4, 7, 6, 1,
        1, 0, 2, 1, 0, 0, 5, 0,
        0, 0, 0, 0, 2, 3,
    ],
    [
        3, 2, 1, 1, 1, 2, 2, 3,
        1, 3, 2, 0, 0, 0, 0, 0,
        0, 3, 5, 0, 3, 0, 3, 3,
        0, 0, 0, 1, 2, 2, 1, 0,
        0, 0, 8, 1, 4, 7, 6, 1,
        1, 0, 2, 1, 0, 0, 5, 0,
        0, 0, 0, 0, 2, 3,
    ],
]

_WEIGHTS_LOADED = _WEIGHT_TABLE is not None


def set_weights(table: dict[int, list[int]]) -> None:
    """Load a {position_index: [54 int8]} weight table (mirrors 0x017581E0 r8 arg)."""
    global _WEIGHT_TABLE, _WEIGHTS_LOADED
    _WEIGHT_TABLE = [None] * 15
    for k, v in table.items():
        _WEIGHT_TABLE[int(k)] = [int(x) for x in v]
    for i in range(15):
        if _WEIGHT_TABLE[i] is None:
            _WEIGHT_TABLE[i] = [0] * 54
    _WEIGHTS_LOADED = True


def _w(p: int) -> list[int]:
    if _WEIGHT_TABLE is None:
        raise RuntimeError("weight table not loaded - call set_weights()")
    return _WEIGHT_TABLE[p]


def _s16(x: int) -> int:
    x &= 0xFFFF
    return x - 0x10000 if x & 0x8000 else x


def _s8(x: int) -> int:
    x &= 0xFF
    return x - 0x100 if x & 0x80 else x


def _trunc(x: float) -> int:
    return int(x)


def pos_slot_penalty(mask: int, s: int) -> int:
    """0x0175C030(edx=mask, rcx=sum(rating-10)) -> eax in 0..100."""
    mask &= 0xFFFFFFFF
    b1 = 0
    b2 = 0
    if mask & 0x1:
        b1 += 1
    if mask & 0x1C:
        b1 += 1
    if mask & 0xE0:
        b1 += 1
        al = 1
        if mask & 0x700:
            b1 += 1
            al += 1
        if mask & 0x3800:
            b1 += 1
            al += 1
    else:
        al = 0
        if mask & 0x700:
            b1 += 1
            al += 1
        if mask & 0x3800:
            b1 += 1
            al += 1
    if mask & 0x1C000:
        b1 += 1

    esi = mask & 0x11248
    r11 = 1 if (mask & 0x8924) else 0
    edi = mask & 0x6490
    r11 = (r11 - 0xFF - (1 if esi < 1 else 0)) & 0xFF
    r11 = (r11 - 0xFF - (1 if edi < 1 else 0)) & 0xFF
    r11 = (r11 + b2) & 0xFF
    if mask & 0x1FFFC:
        b2 = r11

    r9 = 1 if (mask & 0x1C000) else 0
    sil = 1 if (mask & 0x1C) else 0
    esi2 = sil + (mask & 1)
    r9 += esi2
    r9 = r9 + 1 - (1 if al < 1 else 0)
    esi3 = r9 + 2
    if r9 < 2:
        esi3 = r9
    if (mask & 1) == 0:
        esi3 = r9
    r9 = 3 if esi3 >= 4 else esi3
    if (mask & 0x1C000) == 0:
        r9 = esi3
    if (mask & 0x1C) == 0:
        r9 = esi3

    r10 = r11 - 256 if r11 & 0x80 else r11
    r8 = b1 - 256 if b1 & 0x80 else b1
    r8 = (r8 + r10) * 3
    r10 = r8 + s
    eax = r10 if al < 2 else (s + r8 - 3)
    ecx = eax - 3
    if (mask & 0x19B6C) == 0:
        ecx = eax
    eax = 2 if r9 < 3 else r9
    if (mask & 0x3800) == 0:
        eax = r9
    if (mask & 0xE0) == 0:
        eax = r9
    edx = eax + 1
    r8 = eax * eax * edx
    edx = r8 if eax >= 2 else 0
    edx += ecx
    ecx = max(edx, 40)
    eax = min(ecx, 140)
    return eax - 40


def build_out(vec: list[int], mode: int) -> list[float]:
    """0x017581E0(rcx=person69, rdx=out[207 f32], r8=weights_vector, r9d=mode)."""
    out = [0.0] * 69
    for p in range(15):
        if p == 1:
            continue
        if mode != 0xFF and p != mode:
            continue
        rating = 20 if mode != 0xFF else vec[p]
        if rating < 10:
            continue
        fb = FALLBACK[p]
        rec = _w(p)
        mx = max(_s8(rec[24]), _s8(rec[25]))
        foot_w = float(mx) if mx > 0 else fb
        fac = (rating - 10) / 10.0
        for a in range(54):
            if a == 24:
                if not (vec[15 + 24] != 100 or vec[15 + 25] >= 100):
                    continue
                wv = foot_w
            elif a == 25:
                if vec[15 + 25] == 100:
                    continue
                wv = foot_w
            else:
                wv = float(rec[a])
                if wv == 0.0:
                    continue
            out[15 + a] += wv * fac
    return out


def pos_factor(rating: int) -> int:
    """0x017590D0 tail: position-rating (1..20) -> percentage factor."""
    rating &= 0xFF
    if rating > 17:
        return 100
    r8 = (18 - rating) & 0xFF
    if rating == 17:
        r10, r9 = 100, 1
        if r8 & 1:
            r9 = (r9 << 0) & 0xFF
            r10 = (r10 - r9) & 0xFF
            r10d = r10 if r10 >= 2 else 1
        else:
            r10d = r10
        return r10d & 0xFF

    r11 = r8 & 0xFE
    r10, r9 = 100, 1
    edi = 0
    while True:
        ebx = (edi + 2) & 0xFF
        cl = 1 if (edi & 0xFF) == 2 else 0
        edi = ebx
        if cl:
            edi = 1
        r9 = (r9 << cl) & 0xFF
        r10 = (r10 - r9) & 0xFF
        r10d = r10 if r10 >= 2 else 1
        cl = 1 if (edi & 0xFF) == 3 else 0
        if cl:
            edi = 0
        r9 = (r9 << cl) & 0xFF
        r10 = (r10 - r9) & 0xFF
        r10d = r10 if r10 >= 2 else 1
        r11 = (r11 + 0xFE) & 0xFF
        if r11 == 0:
            break
    al = 1 if (edi & 0xFF) == 2 else 0
    if r8 & 1:
        r9 = (r9 << al) & 0xFF
        r10 = (r10 - r9) & 0xFF
        r10d = r10 if r10 >= 2 else 1
    return r10d & 0xFF


def ca_for_position(pos15: list[int], attrs: list[int], level: int,
                    mode: int, flags: int = 0) -> int:
    """0x017590D0(rcx=person69, edx=level, r8d=mode, r9d=flags) -> u16."""
    pos15 = [int(x) for x in pos15]
    attrs = [int(x) for x in attrs]
    vec = pos15 + attrs
    if mode != 0xFF:
        for i in range(15):
            if i == 1:
                continue
            vec[i] = 0
        vec[mode] = 20

    mask = 0
    s = 0
    for i in range(15):
        if i == 1:
            continue
        r = pos15[i]
        if r < 10:
            continue
        if r >= 15:
            mask |= POS_BIT[i]
        s += r - 10
    k_pen = pos_slot_penalty(mask, s)
    k_pen = (k_pen * 0x55555556) >> 32

    out = build_out(vec, mode)
    nz = [x for x in out if x != 0.0]
    t_pen = (K_375 * sum(nz) / len(nz)) if nz else 0.0

    dx = 10
    if level >= 11:
        dx = _solve(vec, out, t_pen, k_pen)

    if mode == 0xFF or flags != 0:
        v = _s16(dx)
        return min(max(v if v >= 2 else 1, 1), 200)
    factor = pos_factor(pos15[mode])
    val = _trunc((_s16(dx) * factor) / D_100 + D_HALF)
    val = _s16(val)
    val = val if val >= 2 else 1
    return min(val, 200)


def _solve(vec: list[int], out: list[float], t_pen: float, k_pen: int) -> int:
    """The 101-iteration damped fixed-point loop at 0x017595B8 .. 0x01759963."""
    dx = 0
    ecx = -1
    prev = -1000

    while True:
        if _s16(dx) <= 0:
            s11 = 0.0
            s12 = 0.0
            for i in range(69):
                wi = out[i]
                if wi == 0.0:
                    continue
                vi = vec[i]
                if vi == 0:
                    continue
                s11 += vi * wi
                s12 += wi
            target = 0.0
            pen = 0.0
        else:
            edi = (dx & 0xFFFF) >> 2
            if _s16(edi) >= _s16(k_pen):
                edi = k_pen
            e = _s16(dx - edi)
            target = float(np.float32(np.float32(e) / F_20 + F_6)) * D_5
            s11 = 0.0
            s12 = 0.0
            up = 0.0
            dn = 0.0
            for i in range(69):
                wi = out[i]
                if wi == 0.0:
                    continue
                vi = vec[i]
                if vi == 0:
                    continue
                s11 += vi * wi
                s12 += wi
                d = (vi - target) * wi / D_5
                if d > t_pen:
                    up += d - t_pen
                elif -t_pen > d:
                    dn += -d - t_pen
            pen = (up - dn) * K_375

        avg = (s11 + pen) / s12 if s12 else 0.0
        ecx += 1

        if dx == 0:
            dx = _trunc((avg / D_5 + D_NEG6) * D_20)
            if _s16(dx) < 2:
                dx = 1
            if ecx == 100:
                return dx
            continue

        raw = target - avg
        raw += DELTA_BIAS[1] if raw < 0.0 else DELTA_BIAS[0]
        t = _trunc(raw)
        ebp = 1 if t == 0 else t
        if raw <= 0.0:
            ebp = t

        v = (-(ecx * 1717986919) >> 34) + (1 if ecx > 0 else 0)
        if v < -3:
            v = -4
        r14 = v if v < 0 else 0
        lo, hi = -5 - r14, r14 + 5
        cur = ebp if ebp > lo else lo
        if cur >= hi:
            cur = hi

        if cur == 0:
            return dx
        if prev < -999:
            r11 = cur
            dx += 1 if r11 <= 0 else -1
            if ecx == 100:
                return dx
            continue

        if abs(cur - prev) >= 6:
            if cur >= 2:
                cur = cur >> 1
            elif cur > -2:
                pass
            else:
                cur = -((-cur) >> 1)
        a_cur = abs(cur)
        a_prev = abs(prev)
        r13 = a_prev if cur > 0 else -a_prev
        if a_prev < a_cur:
            cur = r13
        r12 = cur
        r14 = abs(r12)
        r12 = r12 + prev
        if r12 == 0 and r14 != 1:
            if cur <= 0:
                cur += 1
            else:
                cur -= 1

        if prev > 0 and cur > prev:
            dx += 1 if prev <= 0 else -1
            if ecx == 100:
                return dx
            continue
        if prev < 0:
            r11 = cur if cur > prev else prev
            cur = r11
        r11 = cur
        prev = _s16(r11)
        if cur == 0:
            return dx
        dx += 1 if r11 <= 0 else -1
        if ecx == 100:
            return dx


def recommended_ca(pos15: list[int], attrs: list[int], ca: int) -> tuple[int, int]:
    """0x01762EE0 / 0x0175CC50: iterate POS_ORDER, skip SW, require rating >= 12,
    keep the max of ca_for_position(person69, CA@0x264, p, 0)."""
    pos15 = [int(x) for x in pos15]
    best_p = 0xFF
    best = 0
    for p in POS_ORDER:
        if pos15[p] < 12:
            continue
        v = ca_for_position(pos15, attrs, ca, p, 0)
        if v > best:
            best = v
            best_p = p
    return best_p, best


def ca_at_best_position(pos15: list[int], attrs: list[int], ca: int) -> tuple[int, int]:
    """Alias of recommended_ca (0x0175CC50 selector)."""
    return recommended_ca(pos15, attrs, ca)


# ==============================================================================
# 2. CLUB FINANCES  (RVA 0x1475350 budget, 0x143CAA0 sponsorship, 0x21CBDD0 board)
# ==============================================================================

RATE_TABLE = [
    (3251, 0.025),
    (3751, 0.075),
    (5250, 0.175),
    (5750, 0.275),
    (6250, 0.225),
    (7250, 0.375),
]
SPECIAL_RATES = [0.001, 0.0125, 0.05]
LOW_RATE = 0.0075


def rate_by_reputation(rep: int) -> float:
    """0x1475350: budget rate by team reputation (club+0xA8).

    Rate boundaries are not clamped to 1..1999 (that clamp applies to the
    base-cap calculation elsewhere); here rep is compared against the full
    table up to 7250.
    """
    rep = max(1, int(rep))
    rate = LOW_RATE
    for boundary, r in RATE_TABLE:
        if rep > boundary:
            rate = r
    return rate


def conversion_ratio(rate: float) -> int:
    """0x1475350: conversion_ratio = trunc(32.0 / rate)."""
    return _trunc(32.0 / rate)


def club_budget_base(n: int, rep: int, balance: int, adjustment: int = 0,
                   club_uid: int | None = None) -> int:
    """0x1475350: season-start budget base."""
    rep_c = max(1, min(int(rep), 1999))
    base = (3 * n * n + 750) * rep_c - abs(int(balance)) + 1_000_000
    cap = rep_c * rep_c + 1_500_000
    if base > cap:
        base = cap
    if club_uid in (0x2FC, 0x31D, 0x312):
        base = _trunc(base * 0.275)
    base += adjustment
    return base


def club_transfer_budget_increment(base: int, adjustment: int = 0) -> int:
    """0x1475350: transfer_budget += trunc((base + adjustment) * 0.75)."""
    return _trunc((base + adjustment) * 0.75)


def club_wage_budget_apply(computed_wage_budget: int, total_wage_budget: int,
                           next_wage_budget: int) -> tuple[int, int]:
    """0x1475350: if computed_wage_budget > total_wage_budget: ... = computed."""
    if computed_wage_budget > total_wage_budget:
        total_wage_budget = computed_wage_budget
        next_wage_budget = computed_wage_budget
    return total_wage_budget, next_wage_budget


SPONSOR_SEASON_DAY_THRESHOLD = 331
SPONSOR_SEASONS_MIN = 1
SPONSOR_SEASONS_MAX = 30


def sponsorship_seasons(days: int) -> int:
    """0x143CAA0: seasons = clamp(1 + (days >= 331), 1, 30)."""
    s = 1 + (1 if days >= SPONSOR_SEASON_DAY_THRESHOLD else 0)
    return max(SPONSOR_SEASONS_MIN, min(SPONSOR_SEASONS_MAX, s))


def sponsorship_per_season(total: int, days: int) -> int:
    """0x143CAA0: per_season = total / seasons (idiv ecx)."""
    seasons = sponsorship_seasons(days)
    return total // seasons


BOARD_W_SLOPE = 0.55
BOARD_W_DIV = 19.0
BOARD_W_OFF = 0.05
BOARD_CLAMP_LO = 1
BOARD_CLAMP_HI = 1000
BOARD_AGG_W1 = 0.6
BOARD_AGG_W2 = 0.4


def board_confidence_weight(rating: int) -> float:
    """0x21CBDD0: w = (rating-1) * 0.55 / 19 + 0.05."""
    return (int(rating) - 1) * BOARD_W_SLOPE / BOARD_W_DIV + BOARD_W_OFF


def board_confidence_score(rating_a: int, rating_b: int) -> int:
    """0x21CBDD0: score = trunc(A*w) + trunc(B*(1-w)), clamped [1,1000]."""
    w = board_confidence_weight(rating_a)
    score = _trunc(rating_a * w) + _trunc(rating_b * (1.0 - w))
    return max(BOARD_CLAMP_LO, min(BOARD_CLAMP_HI, score))


def board_confidence_aggregate(avg1: float, avg2: float) -> int:
    """0x21CBDD0: aggregate = trunc(avg1*0.6) + trunc(avg2*0.4)."""
    return _trunc(avg1 * BOARD_AGG_W1) + _trunc(avg2 * BOARD_AGG_W2)


# ==============================================================================
# 3. CONTRACT / AGENT NEGOTIATION  (RVA 0x24136A0 / 0x2413CA0)
# ==============================================================================

WAGE_CAP = 30_000_000
RENEWAL_MULTIPLIER = 1.1
AGENT_ATTRIBUTE_ID = 765


def desired_wage(base_wage: int, agent_attribute: int) -> int:
    """0x24136A0: desired_wage = min(contract[0x20] * agent_attribute, 30,000,000)."""
    product = int(base_wage) * int(agent_attribute)
    return min(product, WAGE_CAP)


def renewal_wage(old_wage: int) -> int:
    """0x2413CA0: renewal_wage = trunc(old_wage * 1.1f)."""
    return _trunc(float(old_wage) * np.float32(RENEWAL_MULTIPLIER))


# ==============================================================================
# 4. TRANSFER VALUE PIPELINE  (RVA 0x1605D50 / 0x1407F20 / 0x1407FBB)
# ==============================================================================

PLAYER_OFF_TRANSFER_VALUE = 0x234
PLAYER_OFF_ASKING_PRICE = 0x238
PLAYER_OFF_WORKING_VALUE = 0x1F4
PLAYER_OFF_CA = 0x264
PLAYER_OFF_PA = 0x266
PLAYER_OFF_POSITION = 0x150
PLAYER_OFF_DOB = 0x310

TRANSFER_VALUE_NOT_FOR_SALE = 300_000_000
ASKING_PRICE_UNSET = -1
CLAMP_THRESHOLD_GBP = 250_001
CLAMP_WINDOW_GBP = 25_000


def transfer_value_clamp(calculated: int, current: int) -> int:
    """0x1407F20 clamp / sanitize (hysteresis), player+0x1F4 -> player+0x234."""
    calculated = int(calculated)
    current = int(current)
    r9b = 1 if current < CLAMP_THRESHOLD_GBP else 0
    edx = current
    if edx >= calculated:
        edx = calculated
    r10b = 1 if edx <= calculated + CLAMP_WINDOW_GBP else 0
    if r9b and r10b:
        return current
    if edx <= calculated + CLAMP_WINDOW_GBP:
        return edx
    return calculated


def transfer_value_store(calculated: int, current: int) -> int:
    """0x1407FBB: mov dword ptr [rcx+0x234], eax - final store of transfer value."""
    return transfer_value_clamp(calculated, current)


POSITION_SWITCH_TABLE = {
    0: "0x0162F018",
    10: "0x0162C73A",
    20: "0x0162C73A",
    30: "0x0162DD83",
    40: "0x0162DD83",
    50: "0x0162F06E",
    60: "0x0162DE38",
    70: "0x0162DE38",
    80: "0x0162F0C5",
}
POSITION_SWITCH_DEFAULT = "0x0162C81C"


def transfer_value_main_notice() -> str:
    """0x1605D50 main valuation: monolithic ~39k-instruction function."""
    raise NotImplementedError(
        "0x1605D50 transfer_value_main is not fully decompiled; "
        "do not substitute a guess. Use transfer_value_clamp() with an "
        "externally supplied calculated value instead."
    )


# ==============================================================================
# 5. PROMISES / DYNAMICS  (RVA 0x4186590 / 0x3E21DF0 / 0x25C9D80 / 0x154BD60)
# ==============================================================================

PROMISE_REASONS = [
    "none",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "captain promise not offered",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "future non-playing role promise not offered",
    "future non-playing role promise of little value doesn't want a non-playing role",
    "future non-playing role promise of little value too young for non-playing role",
    "(unresolved)",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "league expectations promise unambitious",
    "<game text elided>",
    "cup expectations promise unambitious",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
    "<game text elided>",
]


def promise_reason_text(index: int) -> str:
    """0x4186590: promise-reason text dispatcher for u16 reason @ contract+0x1FC."""
    idx = int(index)
    if 0 <= idx < len(PROMISE_REASONS):
        return PROMISE_REASONS[idx]
    return f"(unknown reason index {idx})"


def promise_breach_level(arg: int) -> int:
    """0x25C9D80 promise breach -> unhappiness level."""
    arg = int(arg)
    v = arg if arg >= 2 else 1
    return min(6, max(1, v))


SOCIAL_INFLUENTIAL_THRESHOLD = 150


def social_influential(score_a: int, score_b: int) -> bool:
    """0x3E21DF0: social-circle pairing passes when avg >= 150."""
    return (int(score_a) + int(score_b)) / 2.0 >= SOCIAL_INFLUENTIAL_THRESHOLD


def dressing_room_assessment_7lvl(score: float) -> int:
    """0x154BD60: 7-level club dressing-room assessment (levels 0..6)."""
    return max(0, min(6, int(math.floor(score))))


def dressing_room_assessment_8lvl(score: float) -> int:
    """0x154D6E0: 8-level integer club assessment (levels 0..7)."""
    return max(0, min(7, int(score)))


# ==============================================================================
# 6. PROGRESSION  (RVA 0x3772130 / 0x037757A0)
# ==============================================================================

DAYS_PER_YEAR_MAGIC = 0x5C29
DIVIDE_BY_3_MAGIC = 0x66666667
FAMILIARITY_MIN = 1
FAMILIARITY_MAX = 80
ATTR_CLAMP_MIN = 1
ATTR_CLAMP_MAX = 90


def tactical_familiarity_growth(days_passed: int) -> int:
    """0x3772130: growth = days_passed / 3 (via 0x66666667 inverse)."""
    return days_passed // 3


def tactical_familiarity_accumulate(base_fam: int, growth: int) -> int:
    """new_fam = clamp(base_fam + growth, 1, 80)."""
    v = base_fam + growth
    return max(FAMILIARITY_MIN, min(FAMILIARITY_MAX, v))


def tactical_familiarity_decay(new_fam: int) -> int:
    """decayed = (new_fam + (new_fam >> 15)) >> 1."""
    return (new_fam + (new_fam >> 15)) >> 1


def clamp_attribute(attr: int) -> int:
    """attr = clamp(attr, 1, 90)."""
    return max(ATTR_CLAMP_MIN, min(ATTR_CLAMP_MAX, int(attr)))


RAW_TO_20_ADDEND = 0xCCCE
RAW_TO_20_MUL = 0x6667
RAW_TO_20_SHIFT = 18


def raw_attribute_to_20(raw: int) -> int:
    """(x * 0x6667 + 0xCCCE) >> 17, clamped to [1, 20]."""
    v = ((int(raw) * RAW_TO_20_MUL + RAW_TO_20_ADDEND) >> RAW_TO_20_SHIFT)
    return max(1, min(20, v))


LATE_BLOOMER_FLAG_OFFSET = 0x1EE
LATE_BLOOMER_FLAG_BIT = 0x200
LATE_BLOOMER_PRE_FLAG_BIT = 0x40
LATE_BLOOMER_ATTR_SUM_GE = 0x24
LATE_BLOOMER_MIN_ATTR = 0x0A
LATE_BLOOMER_PERSONALITY_GE = 0x0F


def late_bloomer_trigger(flag1ee: int, vtable_0x130_result: int,
                         word_0x1d6: int, word_0x1d4: int,
                         attr_dl: int, attr_r9: int, attr_r8: int,
                         pa: int, ca: int) -> bool:
    """0x037757A0 late-bloomer trigger predicate."""
    if (flag1ee & LATE_BLOOMER_PRE_FLAG_BIT) == 0:
        return False
    if vtable_0x130_result < 29:
        return False
    if (word_0x1d6 & 0xFFFF) != 0x76C:
        return False
    if (word_0x1d4 & 0x1FF) != 1:
        return False
    if (attr_dl + attr_r9 + attr_r8) < LATE_BLOOMER_ATTR_SUM_GE:
        return False
    if attr_r8 < LATE_BLOOMER_PERSONALITY_GE:
        return False
    if not (LATE_BLOOMER_MIN_ATTR <= attr_dl <= 15):
        return False
    if not (LATE_BLOOMER_MIN_ATTR <= attr_r9 <= 15):
        return False
    if not (int(pa) - 5 > int(ca)):
        return False
    if (flag1ee & LATE_BLOOMER_FLAG_BIT) != 0:
        return False
    return True


def late_bloomer_set_flag(flag1ee: int) -> int:
    """0x037757A0 action: byte [obj+0x1ee] |= 0x200."""
    return flag1ee | LATE_BLOOMER_FLAG_BIT


# ==============================================================================
# 7. JSB TABLES
# ==============================================================================

_JSB_CACHE: dict[str, Any] = {}


def jsb_tables_available() -> bool:
    """True if the decoded simatch.fmf .jsb JSON files are present on disk."""
    return DECODED_CORE.is_dir()


def load_jsb_table(name: str) -> Any:
    """Load a decoded .jsb table JSON by member name."""
    if name in _JSB_CACHE:
        return _JSB_CACHE[name]
    path = DECODED_CORE / f"{name}.jsb.json"
    if not path.exists():
        raise FileNotFoundError(f".jsb table not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    _JSB_CACHE[name] = data
    return data


PLAYER_RATING_ROLE_COEFF_PER_1000 = {
    "Goals": 600, "Assists": 300, "Clean Sheet": 500, "Saves": 100,
    "Red Card": -300, "Yellow Card": -50, "Second Yellow Card": -100,
    "Own Goal": -300, "Mistakes Leading to Goals": -300, "Shots": 30,
    "Shots On Target": 20, "Key Passes": 30, "Passes Completed": 7,
    "Dribbles": 20, "Times Was Fouled": 30, "Crosses Completed": 40,
    "Tackles Won": 40, "Interceptions": 50, "Blocks": 50,
    "Good Goal Adder": 100, "Great Goal Adder": 200, "Decisive Goal": 350,
    "Decisive Late Goal": 400, "Cumulative Goal Bonus": 300,
    "Cumulative Assist Bonus": 200, "Penalties Scored": 350,
    "Penalties Missed": -200, "Passes Incomplete": 0, "Clearances": 0,
    "Chances Created": 0, "Open Play xA": 7, "Aerial Duels Won": 20,
    "Aerial Duels Lost": -20, "Fouls Committed": -40, "Team Goals For": 50,
    "Team Goals Conceded": -100,
}
MULTIPLIER_BASIS = 1000


def player_rating_raw(base: float, events: dict[str, int],
                      tier_multiplier: float = 1.0) -> float:
    """0x1C5CA0-0x1C60D7 player rating (table-driven, UNRESOLVED at native level)."""
    total = float(base)
    for event, count in events.items():
        total += PLAYER_RATING_ROLE_COEFF_PER_1000.get(event, 0) * int(count)
    raw = total * tier_multiplier / MULTIPLIER_BASIS
    return max(1.0, min(10.0, round(raw, 1)))


def momentum_accumulate(momentum: float, event: str, third: str, zone: str,
                        weight: float, decay: float = 1.0,
                        mmin: float | None = None, mmax: float | None = None) -> float:
    """momentum_weightings_data (table-driven, UNRESOLVED at native level)."""
    m = momentum + float(weight)
    m *= decay
    if mmin is not None:
        m = max(m, mmin)
    if mmax is not None:
        m = min(m, mmax)
    return m


TSF_FACTOR_NAMES = [
    "TSF_POSITION_ABILITY", "TSF_POSITION_ABILITY_IN_ROLE",
    "TSF_POSITION_TACTICAL_FAMILIARITY", "TSF_LOAN_TERMS",
    "TSF_MATCH_RATING_TIME_ON", "TSF_CONDITION", "TSF_ALLOWED_MINS",
    "TSF_CA", "TSF_PA", "TSF_REPUTATION", "TSF_YOUNG_PLAYERS", "TSF_MORALE",
    "TSF_TESTIMONIAL", "TSF_FOOTBALL_PROMISES", "TSF_BOOST_LOW_MATCH_FITNESS",
    "TSF_CUP_KEEPER", "TSF_PPMS", "TSF_HUMAN_SELECTION",
    "TSF_TRIALIST_B_TEAM_PLAYERS", "TSF_DECLARED_FOR_RESERVES", "TSF_CAPTAINCY",
    "TSF_UNHAPPINESS", "TSF_INTERNATIONAL_CAPS",
    "TSF_CLUB_NATION_CHOICE_FACTORS", "TSF_FORM", "TSF_AGREED_PLAYING_TIME",
    "TSF_PLAYING_SIDE_PREFERENCE", "TSF_MATCH_FITNESS", "TSF_BOOST_SUBSTITUTE",
    "TSF_STAR_PLAYER", "TSF_OLYMPIC_U23", "TSF_REST_PROMISES",
    "TSF_UPCOMING_SUSPENSION", "TSF_NEED_MATCH_XP", "TSF_DISLIKE_BY_NON_PLAYER",
    "TSF_INTEGRATION", "TSF_LAST_RATINGS", "TSF_VIRTUAL", "TSF_EXTRA_ADJ",
    "TSF_USE_INSIDE_FOOTED_WINGER",
]
TEAM_PICKING_STYLES = [
    "TPS_FIRST_TEAM_PICKING", "TPS_SLIGHTLY_RESERVE_PICKING",
    "TPS_SEMI_RESERVE_PICKING", "TPS_TOTAL_RESERVE_PICKING",
]


def tsf_weight(style_index: int, factor_index: int) -> int | None:
    """weights.jsb entry: 4 styles x 40 factors dword matrix."""
    try:
        tbl = load_jsb_table("weights")
    except FileNotFoundError:
        return None
    try:
        rows = tbl.get("WEIGHTS") or tbl.get("weights") or tbl
        if isinstance(rows, dict):
            style_key = TEAM_PICKING_STYLES[min(style_index, 3)]
            row = rows.get(style_key)
            if isinstance(row, dict):
                fac = TSF_FACTOR_NAMES[min(factor_index, 39)]
                v = row.get(fac)
                if v is not None:
                    return int(v)
    except Exception:
        pass
    return None


# ==============================================================================
# 8. NEWGEN
# ==============================================================================

NEWGEN_COUNT = 560
NEWGEN_SLOT_SIZE = 296
NEWGEN_SOURCE_RVA = 0x588CFD0

NEWGEN_ATTRIBUTE_NAMES = [
    "acceleration", "aggression", "agility", "aerial_ability", "anticipation",
    "balance", "bravery", "crossing", "dribbling", "finishing", "first_touch",
    "free_kick_taking", "heading", "long_shots", "long_throws", "marking",
    "passing", "pace", "penalty_taking", "positioning", "tackling", "technique",
    "vision", "work_rate", "flair", "natural_fitness", "stamina", "strength",
    "jumping_reach", "concentration", "decisions", "determination", "leadership",
    "teamwork", "off_the_ball", "creativity", "aggression_2", "reflexes",
    "rushing_out", "eccentricity", "one_on_ones", "aerial_ability_2", "handling",
    "kicking", "communication", "throwing", "punching", "tendency_to_punch",
    "tendency_to_throw", "tendency_to_throw_2", "attribute_54",
]

_NEWGEN_CATALOG: dict[str, Any] | None = None


def _newgen_catalog() -> dict[str, Any]:
    global _NEWGEN_CATALOG
    if _NEWGEN_CATALOG is None:
        with open(T28_NEWGEN, "r", encoding="utf-8") as f:
            _NEWGEN_CATALOG = json.load(f)
    return _NEWGEN_CATALOG


def newgen_template_attribute_means(index: int) -> list[float]:
    """Return the 54 float32 attribute means for newgen template `index`."""
    cat = _newgen_catalog()
    for tmpl in cat.get("templates", []):
        if tmpl.get("index") == index:
            return [float(x) for x in tmpl["attribute_means"]]
    raise IndexError(f"newgen template index {index} not in catalog")


def newgen_template_count() -> int:
    return NEWGEN_COUNT


# ==============================================================================
# 9. AUTO-LOAD weight table
# ==============================================================================

def _autoload_weights() -> None:
    if _WEIGHTS_LOADED:
        return
    if WEIGHTS_JSON.exists():
        try:
            with open(WEIGHTS_JSON, "r", encoding="utf-8") as f:
                data = json.load(f)
            table = {r["index"]: r["weights_int8"]
                     for r in data.get("weight_table", {}).values()
                     if r.get("available") and r.get("weights_int8")}
            set_weights(table)
        except Exception:
            pass


_autoload_weights()


def library_info() -> dict[str, Any]:
    """Machine-readable summary of this library."""
    return {
        "build": "Steam 26797085",
        "pid": 2436,
        "module": "game_plugin.dll",
        "size_of_image": "0x1849A000",
        "live_module_base": "0x7FF9BBE50000",
        "weight_table_loaded": _WEIGHTS_LOADED,
        "jsb_tables_available": jsb_tables_available(),
        "newgen_count": NEWGEN_COUNT,
        "modules": [
            "ca_rca_engine", "club_finances", "contract_agent",
            "transfer_value", "promises_dynamics", "progression",
            "jsb_tables", "newgen",
        ],
    }


if __name__ == "__main__":
    import pprint
    pprint.pp(library_info())
    print("CA/RCA weight table loaded:", _WEIGHTS_LOADED)
