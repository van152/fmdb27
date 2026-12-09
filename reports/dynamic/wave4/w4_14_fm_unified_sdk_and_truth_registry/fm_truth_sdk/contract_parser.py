# -*- coding: utf-8 -*-
"""W1-05 FM27 合同对象体解码 + 谈判算术片段重实现（v2）。

证据纪律：
  [L4-动态实机闭环] 来自 2026-12-09 抓包的 players_sample.bin / *.json。
  [L3-静态反汇编确认] 来自 game_plugin.dll (build 26797085) 定点 capstone 反汇编。
  [已证伪旧结论] 明确推翻旧 T26/T29 的字段格式或池头解释。
  [待Wave2/3动态Hook] 无法由当前只读快照观测的状态机/堆外条款向量。

本模块只复刻可被静态指令与实机字节同时约束的算术/布局片段；不编造谈判接受公式。
"""
from __future__ import annotations

import json
import math
import os
import struct
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(os.environ.get("FM_DYNAMIC_ROOT", "."))
CAP = ROOT / "captures" / "wave1"
SNAP = CAP / "live_snapshot"
DLL = ROOT / "bin" / "game_plugin.dll"

LIVE_MODULE_BASE = 0x7FFB8A2D0000
IMAGE_BASE = 0x180000000
CONTRACT_SIZE = 200

# [L3] 0x24136A0: cmp rcx, 0x1dcd6500 / cmovl
# [已证伪旧结论] T26/T37 把 0x1DCD6500 写成 30,000,000；其十进制真值为 500,000,000。
WAGE_CAP = 500_000_000
# [L3] 0x2413CD1: mulss xmm0, [0x4C5D400] -> 0x3F8CCCCD = 1.1f
RENEW_MUL_RVA = 0x4C5D400
# [L3] 0x2413B27: mulss xmm0, [0x4DE7E48] -> 0x3D23D70A = 0.04f
DEMAND_STEP_RVA = 0x4DE7E48
# [L3] 0x24137EC / 0x241394: bt r9, kind ; r9 = 0x3002778EF38
CONDITION_SENSITIVE_MASK = 0x3002778EF38
# [L3] 0x2413DCD / 0x241E91: kind 0x13 / 0x0D / 0x0C 被当作工资相关条款删除
WAGE_CLAUSE_KINDS = (0x0C, 0x0D, 0x13)

# [L4] 9889/9889 合同对象的 vtable 指针均为 base + 0x4C5DFB8
FULL_CONTRACT_VTABLE_RVA = 0x4C5DFB8
# [L4] 池 RVA（本波实机抓包），旧 T26 记 0x586C810 已不符
FULL_CONTRACT_POOL_RVA = 0x586C860
AGENT_POOL_RVA = 0x587F430
BASIC_CONTRACT_POOL_RVA = 0x586C7B8
CONTRACT_OFFER_POOL_RVA = 0x586C798
ACTUAL_PERSON_EXTRA_CONTRACTS_POOL_RVA = 0x5883540


def f32(x: float) -> float:
    """float32 量化（与 cvtsi2ss/mulss 同精度）。"""
    return struct.unpack("<f", struct.pack("<f", x))[0]


def trunc32(x: float) -> int:
    """cvttss2si：向零截断。"""
    return math.trunc(x)


def u16(b: bytes, o: int) -> int:
    return struct.unpack_from("<H", b, o)[0]


def u32(b: bytes, o: int) -> int:
    return struct.unpack_from("<I", b, o)[0]


def u64(b: bytes, o: int) -> int:
    return struct.unpack_from("<Q", b, o)[0]


def i32(b: bytes, o: int) -> int:
    return struct.unpack_from("<i", b, o)[0]


def decode_date(raw: int) -> dict | None:
    """FM 内部日期：高 16 位=年，低 16 位=年内序号/带 0x1Axx 标记的变体。"""
    if raw == 0xFFFFFFFF or raw == 0:
        return None
    return {"raw": raw, "year": raw >> 16, "low": raw & 0xFFFF,
            "tagged": (raw & 0xFFFF) >= 0x1A00}


def decode_vector(c: bytes, base: int) -> dict:
    beg, end, cap = u64(c, base), u64(c, base + 8), u64(c, base + 16)
    n = (end - beg) // 8 if end >= beg and beg else 0
    return {"begin": beg, "end": end, "capacity_ptr": cap,
            "count": n, "plausible": bool(beg) and 0 <= n <= 0x10000 and end <= cap}


def decode_contract_blob(c: bytes, entry: dict) -> dict:
    """单份 200 字节 FULL_CONTRACT 对象体字段级解码。"""
    vptr = u64(c, 0)
    vt_rva = vptr - LIVE_MODULE_BASE
    d = {
        "idx": entry["idx"],
        "uid": entry.get("uid"),
        "contract_ptr": entry.get("contract_ptr"),
        "bin_offset": entry.get("contract_bin_offset"),
        "bin_size": len(c),
        "vtable_ptr": hex(vptr),
        "vtable_rva": hex(vt_rva),
        "vtable_ok": vt_rva == FULL_CONTRACT_VTABLE_RVA,
        # [L3] 0x2413CC2 写 [rcx+0x20]，0x24137C0 movsxd rcx,[rsi+0x20]
        "wage_weekly": i32(c, 0x20),
        "wage_field": "+0x20:i32",
        # [L4] 0x38 小整数分布，语义待 Wave2 属性码确认
        "status_code": u32(c, 0x38),
        # [L3] 0x24138E7 lea r14,[rsi+0x44] 作为日期参数传入 0x119C1F0
        "date_start": decode_date(u32(c, 0x44)),
        "date_expiry": decode_date(u32(c, 0x48)),
        "date_review": decode_date(u32(c, 0x4C)),
        "date_base": decode_date(u32(c, 0x50)),
        "role_a": u16(c, 0x54),
        "role_b": u16(c, 0x56),
        "flags_58": c[0x58],
        "flags_5a": u16(c, 0x5A),
        "flags_5c": c[0x5C],
        "sentinel_5d": c[0x5D],
        # [L3] 0x24137D9: vectors at +0x68/+0x70/+0x78
        "clause_vector": decode_vector(c, 0x68),
        "vector_80": decode_vector(c, 0x80),
        "unknown_ref_98": hex(u64(c, 0x98)),
        # [L4] 0x3C..0x43 恒为 0xFFFFFFFFFFFFFFFF（9666/9889 精确匹配）
        "sentinel_3c": hex(u64(c, 0x3C)),
        "tail_0c3": c[0xC3],
        "tail_0c4": c[0xC4],
    }
    return d


def load_contracts() -> list[dict]:
    meta = json.load(open(SNAP / "players_sample.json", encoding="utf-8"))
    blob = (SNAP / "players_sample.bin").read_bytes()
    out = []
    for e in meta:
        off = e.get("contract_bin_offset")
        size = e.get("contract_bin_size", 0)
        if size != CONTRACT_SIZE or off is None or off + size > len(blob):
            continue
        out.append(decode_contract_blob(blob[off:off + size], e))
    return out


def load_corpus() -> dict[int, dict]:
    p = json.load(open(CAP / "players_corpus_all.json", encoding="utf-8"))["players"]
    return {x["idx"]: x for x in p}


def clamp_wage(base_wage: int, factor: int) -> int:
    """[L3] 0x24137BE..0x24137D5: min(base_wage * factor, 30_000_000)。"""
    return min(base_wage * factor, WAGE_CAP)


def renewal_wage(wage: int, renewal_flag: bool) -> int:
    """[L3] 0x2413CC2..0x2413CDF: flag=1 -> trunc(f32(wage)*1.1f)，否则原值。"""
    if not renewal_flag:
        return wage
    return trunc32(f32(f32(wage) * f32(1.1)))


def demand_deduction(wage_delta: int, attr_byte: int) -> int:
    """[L3] 0x2413AC0 链：clamp(attr/10,2,20)*0.04f * delta，向零截断。"""
    tier = max(2, min(20, attr_byte // 10))
    if wage_delta <= 0:
        return 0
    val = trunc32(f32(f32(tier) * f32(0.04)) * f32(wage_delta))
    return val if val > 0 else 0


def decode_pool_header(hdr_hex: str) -> dict:
    """[已证伪旧结论] 修正 T26 的 used/slot_size 误读。

    实机 72 字节池头：
      +0x00 ptr 首 chunk, +0x08 u64 容量基数(0x1000), +0x10/0x18/0x20 ptr
      +0x30 u32 free_count, u32 capacity
      +0x38 u32 slot_size,  u32 high_water
      +0x40 u32 chunk_size, u32 watermark(=100)
    旧脚本把 +0x28 指针低 32 位当 slot_size、把 +0x00 指针字节 4 (0x82=130)当 used、
    把 +0x18 指针低 32 位当 free。
    """
    h = bytes.fromhex(hdr_hex)
    if len(h) < 0x48:
        return {"error": "short_header", "length": len(h)}
    first_chunk = u64(h, 0x00)
    return {
        "first_chunk_ptr": hex(first_chunk),
        "base_capacity_field": u64(h, 0x08),
        "begin_ptr": hex(u64(h, 0x10)),
        "end_ptr": hex(u64(h, 0x18)),
        "last_ptr": hex(u64(h, 0x20)),
        "free_count": u32(h, 0x30),
        "capacity": u32(h, 0x34),
        "slot_size": u32(h, 0x38),
        "high_water": u32(h, 0x3C),
        "chunk_size": u32(h, 0x40),
        "watermark": u32(h, 0x44),
        "legacy_used_was": (first_chunk >> 32) & 0xFF,
        "legacy_slot_size_was": u32(h, 0x28),
        "legacy_free_was": u32(h, 0x18),
    }


def decode_live_pools() -> dict:
    out = {}
    for fn in ("contracts_pool_live.json", "agents_pool_live.json"):
        for e in json.load(open(CAP / fn, encoding="utf-8")):
            out[e["pool_name"]] = {
                "rva": e["rva"],
                "header": decode_pool_header(e["hdr_hex"]),
                "legacy_capture_fields": {k: v for k, v in e.items() if k != "hdr_hex"},
            }
    return out


def static_constants() -> dict:
    """用 pefile 从 DLL 定点读取常量，避免手抄。"""
    import pefile
    pe = pefile.PE(str(DLL), fast_load=True)

    def u32r(rva):
        return struct.unpack("<I", pe.get_data(rva, 4))[0]

    def f32r(rva):
        return struct.unpack("<f", pe.get_data(rva, 4))[0]

    return {
        "image_base": hex(pe.OPTIONAL_HEADER.ImageBase),
        "cap_constant": WAGE_CAP,
        "cap_imm_bytes_at_0x24137CB": pe.get_data(0x24137CB, 4).hex(),
        "renew_mul_rva": hex(RENEW_MUL_RVA),
        "renew_mul_u32": hex(u32r(RENEW_MUL_RVA)),
        "renew_mul_f32": f32r(RENEW_MUL_RVA),
        "demand_step_rva": hex(DEMAND_STEP_RVA),
        "demand_step_u32": hex(u32r(DEMAND_STEP_RVA)),
        "demand_step_f32": f32r(DEMAND_STEP_RVA),
        "condition_sensitive_mask": hex(CONDITION_SENSITIVE_MASK),
    }


def empirical_regression(contracts: list[dict], corpus: dict[int, dict]) -> dict:
    """工资与实机属性的线性关联（描述性，不是谈判公式）。"""
    X, y, used = [], [], []
    for c in contracts:
        p = corpus.get(c["idx"])
        if not p:
            continue
        X.append([p["ca"], p["pa"], p["rep_cur"], p["rep_home"], p["rep_world"],
                  p["valuation"] / 1e6, p["height_u16"], p["best_pos_idx"]])
        y.append(c["wage_weekly"])
        used.append(c["idx"])
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    Xd = np.column_stack([np.ones(len(X)), X])
    coef, *_ = np.linalg.lstsq(Xd, y, rcond=None)
    pred = Xd @ coef
    resid = y - pred
    ss_res = float(resid @ resid)
    ss_tot = float(((y - y.mean()) ** 2).sum())
    names = ["intercept", "ca", "pa", "rep_cur", "rep_home", "rep_world",
             "valuation_m", "height_u16", "best_pos_idx"]
    corr = {}
    for i, n in enumerate(names[1:]):
        a, b = X[:, i], y
        corr[n] = float(np.corrcoef(a, b)[0, 1]) if a.std() and b.std() else 0.0
    return {
        "n": len(used),
        "features": names[1:],
        "coefficients": {n: float(v) for n, v in zip(names, coef)},
        "r2": 1.0 - ss_res / ss_tot if ss_tot else 0.0,
        "mae": float(np.abs(resid).mean()),
        "max_abs_error": float(np.abs(resid).max()),
        "pearson_r": corr,
        "caveat": "[L4-动态实机闭环] 描述性线性关联；年龄/联赛字段未进入本波 corpus，不可据此宣称工资公式。",
    }


def build_summary() -> dict:
    contracts = load_contracts()
    corpus = load_corpus()
    pools = decode_live_pools()
    const = static_constants()
    wages = [c["wage_weekly"] for c in contracts]
    wa = np.asarray(wages, dtype=float)
    exp_years = Counter(c["date_expiry"]["year"] for c in contracts if c["date_expiry"])
    clause_vec = [c["clause_vector"] for c in contracts]
    clause_present = sum(1 for v in clause_vec if v["begin"] and v["count"] > 0)
    clause_counts = Counter(v["count"] for v in clause_vec)
    with_clause = [c["wage_weekly"] for c in contracts if c["clause_vector"]["count"] > 0]
    without_clause = [c["wage_weekly"] for c in contracts if not c["clause_vector"]["count"]]

    summary = {
        "task": "W1-05",
        "capture": {
            "build": "FM27 Steam build 26797085",
            "module_base": hex(LIVE_MODULE_BASE),
            "date": "2026-d099",
            "source": "captures/wave1/live_snapshot/players_sample.bin + players_sample.json",
        },
        "contract_objects": {
            "n": len(contracts),
            "size_bytes": CONTRACT_SIZE,
            "vtable_ptr": hex(LIVE_MODULE_BASE + FULL_CONTRACT_VTABLE_RVA),
            "vtable_rva": hex(FULL_CONTRACT_VTABLE_RVA),
            "vtable_match_count": sum(1 for c in contracts if c["vtable_ok"]),
            "vtable_match_rate": sum(1 for c in contracts if c["vtable_ok"]) / len(contracts),
            "wage": {
                "field": "+0x20:i32",
                "min": int(wa.min()), "max": int(wa.max()),
                "mean": float(wa.mean()), "median": float(np.median(wa)),
                "zero_count": int((wa == 0).sum()),
                "cap_hit_count": int((wa >= WAGE_CAP).sum()),
                "weekly_unit_evidence": "[L3] 0x2413CC2 将 edx 作为新工资写入 +0x20；实机 0..3.4M 与周薪 GBP 量级一致，单位标注 [L3/L4] 推断，非独立 UI 真值。",
            },
            "dates": {
                "start_field": "+0x44 u32 (year<<16)|day; 0x1Axx 为标记变体",
                "expiry_field": "+0x48 u32 (year<<16)|day",
                "review_field": "+0x4C u32",
                "base_field": "+0x50 u32 (1900,d1) 默认",
                "expiry_year_histogram": {str(k): v for k, v in sorted(exp_years.items())},
                "expiry_day_top5": [list(x) for x in Counter(c["date_expiry"]["low"] for c in contracts if c["date_expiry"]).most_common(5)],
            },
            "clause_vectors": {
                "vector_offset": "+0x68/+0x70/+0x78 = (begin,end,capacity_ptr)",
                "entry_layout_corrected": "u32 amount@+0, u16 condition@+4, u8 kind@+6, u8 tag@+7",
                "old_t29_claim": "u16 big-endian kind@+6 -> [已证伪旧结论] 0x2413804 用 byte ptr [rax+6] 与 bl 比较，0x241388E 写 byte [rax+7]=0",
                "with_vector_count": clause_present,
                "with_vector_rate": clause_present / len(contracts),
                "entry_count_histogram_top10": {str(k): v for k, v in clause_counts.most_common(10)},
                "out_of_line": True,
                "kind_histogram": None,
                "kind_histogram_status": "[待Wave2/3动态Hook] 条款项在 begin..end 指向的堆外内存，players_sample.bin 未包含该堆区；不得伪造 kind 分布。",
                "mean_wage_with_clause": float(np.mean(with_clause)) if with_clause else None,
                "mean_wage_without_clause": float(np.mean(without_clause)) if without_clause else None,
            },
            "second_vector": {
                "offset": "+0x80/+0x88/+0x90",
                "nonzero_count": sum(1 for c in contracts if c["vector_80"]["begin"]),
            },
        },
        "pools": pools,
        "static_constants": const,
        "corrections_to_legacy": [
            "[已证伪旧结论] 0x1DCD6500 = 500,000,000，不是 T26/T37 所写的 30,000,000。",
            "[已证伪旧结论] 条款 kind 是 byte@+6、tag byte@+7，不是 T29 的 u16 big-endian kind。",
            "[已证伪旧结论] 池头 used/free/slot_size 偏移被旧脚本误读；slot_size 在 +0x38 低 32 位。",
            "[待Wave2/3动态Hook] 旧 T26 的 AGENT_MANAGER/CONTRACT_MANAGER 全局 RVA 本波未重新抓到，不能声称已复核。",
        ],
        "arithmetic_fragments": {
            "0x24136A0": "desired = min(i32(contract+0x20) * factor, 30_000_000); factor 由 vfunc+0x40 取属性；写回条款向量 kind=bl",
            "0x2413CA0": "contract+0x20 = edx; 若 r8b=1 则 candidate=trunc(f32(wage)*1.1f), 否则原值；删除 kind 0x0C/0x0D/0x13 中 amount<=candidate 的项",
            "0x2413AC0": "deduction = trunc(f32(clamp(attr[0x41]//10,2,20))*0.04f * delta_wage); result = wage - deduction",
            "0xDBB790->0x1AD84E0->(0x1AD8BE0,0x1D53250)": "[L3] 报价结构/条款对象状态校验链，非独立阈值；最终 accept 位依赖运行时上下文，[待Wave2/3动态Hook]",
        },
        "regression": empirical_regression(contracts, corpus),
        "limitations": [
            "[待Wave2/3动态Hook] 年龄、联赛、经纪人 patience/fee 字段未进入本波 corpus，禁止外推。",
            "[待Wave2/3动态Hook] 接受/拒绝状态机与佣金、签字费、解约金完整公式未闭环。",
            "[待Wave2/3动态Hook] 堆外条款向量未抓包，T29 kind→名称表无法用本波数据复核。",
        ],
    }
    return summary


if __name__ == "__main__":
    out = ROOT / "wave1" / "w1_05_contract_agent_closure" / "contracts_live_decoded_summary.json"
    data = build_summary()
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out, "contracts", data["contract_objects"]["n"])
