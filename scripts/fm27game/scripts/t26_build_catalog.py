#!/usr/bin/env python3
"""T26: assemble finance_board_catalog.json from verified static + live evidence."""
from __future__ import annotations

import json
import sys
from pathlib import Path

OUT = Path(r"<fm27game>/tracks/t26_club_finances_ffp_board/out")
WORK = OUT / "work"
sys.path.insert(0, str(Path(r"<fm27game>/scripts")))
from t25_re_toolkit import PluginToolkit  # noqa: E402

_tk = PluginToolkit()


def s_rva(s: str, lo: int = 0, hi: int | None = None) -> str:
    """实测 DLL 中字符串首次出现的文件偏移 -> RVA（可限定区域）。"""
    raw = s.encode("latin1")
    p = _tk.mm.find(raw, lo, hi) if hi is not None else _tk.mm.find(raw, lo)
    r = _tk.off2rva(p) if p >= 0 else None
    return hex(r) if r is not None else "not-found"


def ffp_rva(s: str) -> str:
    return s_rva(s, 0x4EF5000, 0x4EF6000)


vt = json.loads((WORK / "vtables.json").read_text(encoding="utf-8"))
vr = json.loads((OUT / "verify_result.json").read_text(encoding="utf-8"))
scan = json.loads((WORK / "full_scan.json").read_text(encoding="utf-8"))
full = [r for r in scan if r.get("fin_class") == "CLUB_FINANCE"]

catalog = {
    "meta": {
        "track": "T26-01",
        "title": "FM27 俱乐部财务 / 预算 / 赞助奖金 / FFP / 董事会信心 原始逻辑逆向",
        "game_plugin": "<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll",
        "build": "Steam 26797085",
        "size_of_image": "0x1849A000",
        "pid": 2436,
        "module_base_live": vr["module_base"],
        "generated": vr["timestamp"],
        "toolchain": ["scripts/t25_re_toolkit.py", "scripts/t25_live_broker.py",
                      "scripts/t26_finance_static.py", "scripts/t26_live_probe.py",
                      "scripts/t26_live_singletons.py", "out/verify_club_finances_live.py"],
        "safety": "只读 mmap + Win32ProcessMemory(read_only=True)；无调试器/断点/挂起/写入/GB dump",
    },
    "rtti_classes": {},
    "vtables": {},
    "global_singletons": {
        k: {"global_rva": v["global_rva"], "object_ptr_live": v["obj"],
            "vtable_rva": v["expect"], "verified": v["pass"]}
        for k, v in next(c["detail"] for c in vr["checks"] if c["name"] == "global_managers").items()
    },
    "object_pools": {
        "CLUB_FINANCE": {"rva": "0x587FD38", "used_at_snapshot": 177,
                         "note": "池槽位数与完整财务记录数不同：含已释放/复用槽；pool 的 free 字段解析未解"},
        "CLUB_FINANCE_BASE": {"rva": "0x587FCE0", "used_at_snapshot": 175},
        "FINANCE_TOTALS": {"rva": "0x5880DB8", "used_at_snapshot": 177},
        "CLUB_FFP_SANCTION_INFO": {"rva": "0x587DC48", "used_at_snapshot": 0},
        "BASE_FINANCE_RECORD": {"rva": "0x5880E60", "used_at_snapshot": 0},
        "MLS_FINANCE_BASE": {"rva": "0x587FD90", "used_at_snapshot": 0},
        "STARTING_CONFIDENCE": {"rva": "0x587A020", "used_at_snapshot": 0},
        "STARTING_CLUB_DEBT": {"rva": "0x587A078", "used_at_snapshot": 0},
        "CLUB_BUDGET_ADJUSTMENT_UI_HANDLER_SERVER": {"rva": "0x586E5A0", "used_at_snapshot": 0},
    },
    "struct_layout": {
        "db::CLUB": {
            "vtable_rva": "0x4E3C1C8",
            "derived_vtable_rva": "0x5085808",
            "derived_class": "db::LEAGUE_BODY_CLUB",
            "fields": {
                "uid": {"off": "0x0C", "type": "u32"},
                "name": {"off": "0xC0", "type": "FM string", "format": "u32 byte_len + UTF-8 bytes"},
                "nation": {"off": "0xE8", "type": "ptr db::NATION"},
                "info": {"off": "0x100", "type": "ptr club info"},
                "sponsorship_list": {"off": "0x130", "type": "(begin,end,capacity) of ptr"},
                "finance": {"off": "0x150", "type": "ptr db::CLUB_FINANCE(_BASE)"},
            },
        },
        "db::CLUB_FINANCE": {
            "class_vtable": "0x4E52C38",
            "full_record_count_live": len(full),
            "fields": {
                "balance": {"off": "0x0C", "type": "i32 pounds",
                            "evidence": "0x143CAA1 mov r8d,[rcx+0xc]; call 0x143F000; mov [rsi+0xc],eax"},
                "transfer_budget": {"off": "0x7C4", "type": "i32 pounds",
                                    "evidence": ["0x143C7A3 mov r14d,[rsi+0x7c4]",
                                                 "0x143C8CD..0x143C917 mov [rsi+0x7c4],eax"]},
                "next_seasons_transfer_budget": {"off": "0x7CC", "type": "i32 pounds",
                                                 "evidence": "0x143C7ED mov [rsi+0x7cc],eax"},
                "total_wage_budget": {"off": "0x808", "type": "i32 pounds/week",
                                      "evidence": "0x143C80E mov r14d,[rsi+0x808]; 0x143C858 mov [rsi+0x808],eax"},
                "wage_budget": {"off": "0x814", "type": "i32 pounds/week",
                                "evidence": "0x143941F lea rdx,[rdi+0x814]"},
                "next_seasons_wage_budget": {"off": "0x834", "type": "i32 pounds/week; -1 sentinel",
                                             "evidence": "0x143C8C5 mov [rsi+0x834],eax"},
                "ticket_price": {"off": "0x864", "type": "f32 pounds"},
                "corporate": {"off": "0x8AD", "type": "u8 1..20",
                              "note": "build 26797085 覆盖 layout.toml 的 0x8A9；实机 112/112 在 [1,20]，0x8A9 全为 0"},
                "next_seasons_transfer_budget_alt": {"off": "0x840", "type": "i32",
                                                     "evidence": "0x143CB7D cmp [rsi+0x840],0; 0x143CBC5 div ecx; mov [rsi+0x840],eax"},
                "finance_totals_link": {"off": "0x88C", "type": "i32",
                                        "evidence": "0x143CAEF mov eax,[rbx+0x164]; mov [rsi+0x88c],eax"},
            },
        },
        "sponsorship_entry": {
            "club_list": "0x130", "entry_size": 24,
            "fields": {"start": "0x00 (u16 day + u16 year)", "end": "0x04",
                       "total": "0x08 (u32 pounds)", "per_season": "0x0C (u32 pounds)",
                       "percent": "0x10 (u16)", "reputation": "0x12 (u16)", "kind": "0x14 (u8)"},
            "kinds_observed_live": [1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 19, 22],
        },
    },
    "functions": [
        {"rva": "0x143C760", "size": "0x1CA", "class": "db::CLUB_FINANCE vfunc[3]",
         "role": "编辑器字段Setter：按 4 字符字段名写回预算",
         "branches": {"0x43746662": ("transfer_budget", "0x7C4"),
                      "0x436E7462": ("next_seasons_transfer_budget", "0x7CC"),
                      "0x43777762": ("wage_budget", "0x808"),
                      "0x436E7362": ("next_seasons_wage_budget", "0x834")}},
        {"rva": "0x143CAA0", "size": "0x246A", "class": "db::CLUB_FINANCE vfunc[1]",
         "role": "赞助 / 财务周期处理：遍历 club+0x130 的 24 字节交易，年化金额并处理日期滚动",
         "formulas": [
             "seasons = clamp(1 + [days>=331], 1, 30)",
             "per_season = total / seasons  (0x143D0A9..0x143D057 idiv ecx)",
             "kind==5 时按合同年限与名气修正并调用 0x147C240 做资格校验",
         ],
         "constants": ["0x140=320", "0x2EE=750", "0x5C29 (16-bit magic division)", "0x76C=1900"]},
        {"rva": "0x1475350", "size": "0xC11", "class": "FINANCE_MANAGER 调用的下属计算函数",
         "caller": "0x1966F70 (FINANCE_MANAGER::finance_regulation) @ 0x19692C7",
         "role": "赛季初预算计算 / 董事会预算分配",
         "rate_table_by_team_reputation_at_team_plus_0xA8": {
             ">0x1C52 (7250)": 0.375, ">0x186A (6250)": 0.225, ">0x1676 (5750)": 0.275,
             ">0x1482 (5250)": 0.175, ">0xEA7 (3751)": 0.075, ">=0xCB3 (3251)": 0.025,
             "low": 0.0075, "special": [0.001, 0.0125, 0.05]},
         "formulas": [
             "conversion_ratio = trunc(32.0 / rate)   ; 0x14756EF divsd / 0x14756FB cvttsd2si",
             "base = (3*n*n + 750) * rep - abs(balance) + 1,000,000   ; 0x147582B..0x1475841",
             "base = min(base, rep*rep + 1,500,000) with rep clamp 1..1999  ; 0x1475859..0x1475873",
             "base *= 0.275 or 0.333 for specific club uids (0x2FC/0x31D/0x312)  ; 0x14758A1/0x14758CB",
             "transfer_budget += trunc((base + adjustment) * 0.75)  ; 0x14758E0..0x14758EC",
             "if computed_wage_budget > total_wage_budget: total_wage_budget = next_wage_budget = computed_wage_budget  ; 0x1475947..0x1475955",
         ],
         "rng": "PCG state multiplier 0x5851F42D4C957F2D @ 0x14756B9",
         "constants_rva": {"0x4E526C0": 0.375, "0x4E52490": 0.225, "0x4E526C8": 0.275,
                           "0x4E524E0": 0.175, "0x4DFF0B8": 0.075, "0x4E526B0": 0.025,
                           "0x4E526D0": 32.0, "0x4DFD040": 0.75}},
        {"rva": "0x1966F70", "size": "0x428A", "class": "FINANCE_MANAGER::finance_regulation",
         "evidence": "字符串 'FINANCE_MANAGER::finance_regulation' xref -> 0x196A316/0x196A53C",
         "calls": ["0x1475350 (预算计算)", "0x1476090 (预算辅助)", "0x3A262E0"]},
        {"rva": "0x21CBDD0", "size": "0x1067", "class": "combined_confidence_score 评分/展示",
         "evidence": "字符串 'combined_confidence_score' xref -> 0x21CC76B",
         "formulas": [
             "w = (rating-1)*0.55/19 + 0.05   ; 0x21CC046/04B/050",
             "score = trunc(A*w) + trunc(B*(1-w))  ; 0x21CC32A/345/34E",
             "clamp score to [1,1000]  ; 0x21CC350..0x21CC369",
             "aggregate = trunc(avg1*0.6) + trunc(avg2*0.4)  ; 0x21CC5D1/5E2/5EB",
             "news token 'board_score' = w*100  ; 0x21CCAEA",
         ],
         "constants": {"0x4DFD140": 0.55, "0x4DDA248": 19.0, "0x4C5BFDC": 0.05,
                       "0x4C58A78": 100.0, "0x4CBDC80": 0.6, "0x4DDA288": 0.4,
                       "0x4E216C8": 500.0}},
        {"rva": "0x1D27CF0", "size": "0x7068", "class": "BOARD_CONFIDENCE_UPDATE_NEWS 生成",
         "evidence": "xref 'board_confidence' 0x1D2CE55, 'supporter_confidence' 0x1D2CF68, 'total_confidence' 0x1D2D091",
         "fields_in_news_tokens": ["board_confidence", "supporter_confidence", "total_confidence", "managerial_support"]},
        {"rva": "0x197CF50", "size": "0xDA", "class": "补丁注册",
         "evidence": "注册 'FINANCE_MANAGER_RECALCULATE_FFP_RUNNING_TOTAL_STATUS_patch_fm27'",
         "note": "FFP 重算逻辑的真实入口由补丁系统改写；本次仅定位注册点，未解补丁目标函数"},
    ],
    "ffp": {
        "rule_category_strings_rva": {
            s: ffp_rva(s) for s in [
                "month_to_month", "2_seasons", "3_seasons", "4_seasons", "calender",
                "financial_year", "season_tickets", "tv_revenue", "merchandising",
                "players_sold", "investments", "interest", "sponsorship", "matchday",
                "grants", "fundraising", "affiliate_clubs", "other",
                "players_sold_net_income", "player_wages", "bonuses", "loyalty_bonuses",
                "football_staff_wages", "non_football_staff_wages", "players_bought",
                "agent_and_intermediary_fees", "ground_maintenance", "league_fines",
                "youth_scheme", "scouting_costs", "dividends", "travel_costs",
                "director_emoluments", "loan_fee", "embargo", "point_deduction",
                "max_player_rules_changes", "salary_cap_reduction", "1_year",
                "current_window", "next_window", "if_promoted", "if_same_division",
                "if_relegated", "if_fail_wage_rise_rule", "if_expenditure_cap",
                "if_bonus_cap", "if_large_breach", "ongoing", "ongoing_monthly",
                "1_season", "2_divisions", "6_months",
            ]
        },
        "rule_setting_strings_rva": {
            **{s: s_rva(s, 0x4DF1000, 0x4DF3000) for s in [
                "income_percentage", "fine_percentage_overspend", "breach_allowance_percentage",
                "yearly_threshold_increase_percentage", "lowest_percentage_of_income",
            ]},
            "intermediary_fee_percentage": s_rva("intermediary_fee_percentage"),
            "percentage_of_pool_money_per_team": s_rva("percentage_of_pool_money_per_team"),
        },
        "registration_strings": {
            s: s_rva(s) for s in [
                "FFP_STARTING_AMOUNT_TO_INCLUDE", "FFP_CONTINENTAL_FINE",
                "FFP_BOARD_TAKEOVER", "FFP_EMBARGO", "FINANCE_MANAGER::finance_regulation",
                "FINANCE_MANAGER_RECALCULATE_FFP_RUNNING_TOTAL_STATUS_patch_fm27",
            ]
        },
    },
    "live_verification": {
        "all_pass": vr["all_pass"],
        "checks": {c["name"]: c["pass"] for c in vr["checks"]},
        "scope": vr["scope"],
        "field_stats": vr["field_stats"],
        "samples": vr["samples"],
    },
    "unresolved": [
        "FFP 重算补丁 (FINANCE_MANAGER_RECALCULATE_FFP_RUNNING_TOTAL_STATUS_patch_fm27) 的目标函数地址与逐条规则阈值未解",
        "转会收入留成百分比 (% transfer revenue retained) 的字段偏移未找到可交叉验证的读写指令；只定位到规则类 CLUB_HAS_REDUCED_TRANSFER_INCOME_PERCENTAGE",
        "对象池 free/used 字段的语义与 112 条完整记录的关系未完全对齐（池含已释放槽）",
        "董事会信心在实机 MANAGER 对象中的精确字段偏移未解；已验证评分公式常量与区间",
    ],
}

for name, data in vt.items():
    catalog["rtti_classes"][name] = {"type_descriptor_rva": data["td_rva"]}
    for v in data["vtables"]:
        catalog["vtables"][v["vt_rva"]] = {"class": name, "vfuncs": v["vfuncs"]}

(OUT / "finance_board_catalog.json").write_text(
    json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
print("Wrote", OUT / "finance_board_catalog.json")
