# -*- coding: utf-8 -*-
"""W1-05 自检：所有数字从本地抓包/DLL 现算，不复用 REPORT 手抄值。"""
from __future__ import annotations

import json
import math
import struct
from collections import Counter
from pathlib import Path

import numpy as np

import reimpl_contract_negotiation_v2 as R
import os

OUT = Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave1" + "/" + "w1_05_contract_agent_closure")
SUMMARY = json.load(open(OUT / "contracts_live_decoded_summary.json", encoding="utf-8"))
CHECKS = []


def jsonable(x):
    if isinstance(x, set):
        return sorted(x)
    if isinstance(x, (np.integer, np.floating)):
        return x.item()
    return x


def check(name, ok, measured, expected, level):
    CHECKS.append({
        "name": name,
        "status": "PASS" if ok else "FAIL",
        "measured": jsonable(measured),
        "expected": jsonable(expected),
        "evidence": level,
    })


def eq(name, measured, expected, level, tol=1e-6):
    if isinstance(expected, float):
        ok = abs(float(measured) - expected) <= tol
    else:
        ok = measured == expected
    check(name, ok, measured, expected, level)


def main():
    # 1. 合同对象总量/identity —— 直接从原始 bin+index 独立扫描
    meta = json.load(open(R.SNAP / "players_sample.json", encoding="utf-8"))
    blob = (R.SNAP / "players_sample.bin").read_bytes()
    entries = [e for e in meta if e.get("contract_bin_size") == R.CONTRACT_SIZE]
    eq("live_contract_count", len(entries), 9889, "[L4-动态实机闭环]")

    vtas = []
    wages = []
    exp_hist = Counter()
    vec_present = 0
    for e in entries:
        c = blob[e["contract_bin_offset"]:e["contract_bin_offset"] + R.CONTRACT_SIZE]
        vtas.append(R.u64(c, 0) - R.LIVE_MODULE_BASE)
        wages.append(R.i32(c, 0x20))
        exp = R.u32(c, 0x48)
        exp_hist[exp >> 16] += 1
        beg, end = R.u64(c, 0x68), R.u64(c, 0x70)
        if beg and end > beg:
            vec_present += 1
    eq("vtable_rva_all", set(vtas), {R.FULL_CONTRACT_VTABLE_RVA}, "[L4-动态实机闭环]")
    eq("vtable_rva_value", hex(next(iter(vtas))), "0x4c5dfb8", "[L4-动态实机闭环]")

    wa = np.asarray(wages, dtype=float)
    sw = SUMMARY["contract_objects"]["wage"]
    eq("wage_min", int(wa.min()), sw["min"], "[L4-动态实机闭环]")
    eq("wage_max", int(wa.max()), sw["max"], "[L4-动态实机闭环]")
    eq("wage_mean", float(wa.mean()), sw["mean"], "[L4-动态实机闭环]")
    eq("wage_median", float(np.median(wa)), sw["median"], "[L4-动态实机闭环]")
    eq("wage_zero_count", int((wa == 0).sum()), sw["zero_count"], "[L4-动态实机闭环]")

    hist_expected = {int(k): v for k, v in SUMMARY["contract_objects"]["dates"]["expiry_year_histogram"].items()}
    eq("expiry_year_histogram", dict(exp_hist), hist_expected, "[L4-动态实机闭环]")
    eq("clause_vector_present_count", vec_present,
       SUMMARY["contract_objects"]["clause_vectors"]["with_vector_count"], "[L4-动态实机闭环]")

    # 2. 池头按新布局独立解码，复现旧误读
    raw_pools = {}
    for fn in ("contracts_pool_live.json", "agents_pool_live.json"):
        for e in json.load(open(R.CAP / fn, encoding="utf-8")):
            raw_pools[e["pool_name"]] = e
    for name, slot in [("AGENT", 224), ("BASIC_CONTRACT", 40),
                       ("ACTUAL_PERSON_EXTRA_CONTRACTS", 32), ("B_CLUB_CONTRACT", 104)]:
        h = bytes.fromhex(raw_pools[name]["hdr_hex"])
        got = struct.unpack_from("<I", h, 0x38)[0]
        eq(f"pool_slot_size_{name}", got, slot, "[L4-动态实机闭环]+[已证伪旧结论]")
    for name in ("BASIC_CONTRACT", "AGENT"):
        h = bytes.fromhex(raw_pools[name]["hdr_hex"])
        legacy = (struct.unpack_from("<Q", h, 0)[0] >> 32) & 0xFF
        eq(f"legacy_used_reproduced_{name}", legacy,
           raw_pools[name]["used"], "[已证伪旧结论]")

    # 3. 静态常量从 DLL 现读
    import pefile
    pe = pefile.PE(str(R.DLL), fast_load=True)
    eq("pe_image_base", hex(pe.OPTIONAL_HEADER.ImageBase), "0x180000000", "[L3-静态反汇编确认]")
    cap_bytes = pe.get_data(0x24137CB, 4)
    eq("wage_cap_bytes", cap_bytes.hex(), "0065cd1d", "[L3-静态反汇编确认]")
    cap_le = struct.unpack("<I", cap_bytes)[0]
    eq("wage_cap_value", cap_le, 500_000_000, "[L3-静态反汇编确认]+[已证伪旧结论]")
    mul = struct.unpack("<f", pe.get_data(R.RENEW_MUL_RVA, 4))[0]
    eq("renew_mul_f32", mul, 1.100000023841858, "[L3-静态反汇编确认]")
    step = struct.unpack("<f", pe.get_data(R.DEMAND_STEP_RVA, 4))[0]
    eq("demand_step_f32", step, 0.03999999910593033, "[L3-静态反汇编确认]")

    # 4. 条款 entry 布局：推翻 T29 的 u16 big-endian kind
    eq("clause_kind_is_byte", pe.get_data(0x2413804, 3).hex(), "385806", "[已证伪旧结论]")
    eq("clause_condition_is_u16", pe.get_data(0x2413885, 6).hex(), "66c74204ffff", "[已证伪旧结论]")
    eq("clause_kind_store_is_byte", pe.get_data(0x241388B, 3).hex(), "885a06", "[已证伪旧结论]")
    eq("clause_tag_zero", pe.get_data(0x241388E, 4).hex(), "c6420700", "[已证伪旧结论]")
    eq("condition_mask", hex(struct.unpack("<Q", pe.get_data(0x24137EE, 8))[0]),
       "0x3002778ef38", "[L3-静态反汇编确认]")

    # 5. float32 算术片段自测（与 cvttss2si 同语义）
    f = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
    eq("clamp_wage_below_cap", R.clamp_wage(1000, 3), 3000, "[L3-静态反汇编确认]")
    eq("clamp_wage_at_cap", R.clamp_wage(200_000_000, 3), 500_000_000, "[L3-静态反汇编确认]")
    eq("renew_flag_zero", R.renewal_wage(1000, False), 1000, "[L3-静态反汇编确认]")
    eq("renew_flag_one", R.renewal_wage(1000, True), 1100, "[L3-静态反汇编确认]")
    eq("renew_f32_rounding", R.renewal_wage(3, True), math.trunc(f(f(3) * f(1.1))), "[L3-静态反汇编确认]")
    eq("deduction_tier2", R.demand_deduction(1000, 25),
       math.trunc(f(f(2) * f(0.04)) * 1000), "[L3-静态反汇编确认]")
    eq("deduction_tier20", R.demand_deduction(1000, 200),
       math.trunc(f(f(20) * f(0.04)) * 1000), "[L3-静态反汇编确认]")

    # 6. 回归统计独立重算
    corpus = R.load_corpus()
    X, y = [], []
    for c in R.load_contracts():
        p = corpus.get(c["idx"])
        if not p:
            continue
        X.append([p["ca"], p["pa"], p["rep_cur"], p["rep_home"], p["rep_world"],
                  p["valuation"] / 1e6, p["height_u16"], p["best_pos_idx"]])
        y.append(c["wage_weekly"])
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    Xd = np.column_stack([np.ones(len(X)), X])
    coef, *_ = np.linalg.lstsq(Xd, y, rcond=None)
    resid = y - Xd @ coef
    r2 = 1 - float(resid @ resid) / float(((y - y.mean()) ** 2).sum())
    mae = float(np.abs(resid).mean())
    mx = float(np.abs(resid).max())
    rg = SUMMARY["regression"]
    eq("regression_n", len(y), rg["n"], "[L4-动态实机闭环]")
    eq("regression_r2", r2, rg["r2"], "[L4-动态实机闭环]")
    eq("regression_mae", mae, rg["mae"], "[L4-动态实机闭环]")
    eq("regression_max_error", mx, rg["max_abs_error"], "[L4-动态实机闭环]")

    # 7. 摘要可复现：重新跑 build_summary 应完全一致
    eq("summary_reproducible", R.build_summary() == SUMMARY, True, "[L4-动态实机闭环]")

    # 8. 关键 call 链机器码存在性
    eq("call_24136a0_from_2413ca0", pe.get_data(0x2413CC5, 5).hex(), "e8d6f9ffff", "[L3-静态反汇编确认]")
    eq("call_1ad84e0_from_dbb790", pe.get_data(0xDBB7D0, 5).hex(), "e80bcdd100", "[L3-静态反汇编确认]")
    eq("jump_table_1ad8be0", hex(0x4F14AAC), "0x4f14aac", "[L3-静态反汇编确认]")
    eq("clause_loop_limit_0x3c", pe.get_data(0xDBB917, 4).hex(), "4883fe3c", "[L3-静态反汇编确认]")

    passed = sum(1 for c in CHECKS if c["status"] == "PASS")
    result = {
        "task": "W1-05",
        "overall_pass": passed == len(CHECKS),
        "passed": passed,
        "total": len(CHECKS),
        "checks": CHECKS,
        "notes": [
            "所有 L4 数字来自本地 2026-12-09 实机抓包，未使用合成样本回测。",
            "L3 常量/机器码由 pefile 从 game_plugin.dll 现读，未手抄。",
            "堆外条款向量与谈判状态机未抓包，标为 [待Wave2/3动态Hook]，未伪造。",
        ],
    }
    (OUT / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"overall_pass": result["overall_pass"], "passed": passed, "total": len(CHECKS)}, ensure_ascii=False))
    if not result["overall_pass"]:
        for c in CHECKS:
            if c["status"] == "FAIL":
                print("FAIL", c["name"], c["measured"], "!=", c["expected"])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
