#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-02: 从静态 + 实机证据生成 scouting_rep_catalog.json。"""
from __future__ import annotations
import json
from pathlib import Path

OUT = Path(r"<fm27game>/tracks/t26_scouting_stars_reputation/out")
WORK = OUT / "work"
st = json.loads((WORK / "scout_static.json").read_text(encoding="utf-8"))
vr = json.loads((OUT / "verify_result.json").read_text(encoding="utf-8"))

catalog = {
  "meta": {
    "track": "T26-02",
    "title": "FM27 球探系统 / 星级评定 / 属性隐藏 / 声望动态 原始逻辑逆向",
    "game_plugin": "<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll",
    "build": "Steam 26797085", "size_of_image": "0x1849A000",
    "pid": vr["pid"], "module_base_live": vr["module_base"],
    "generated": vr["timestamp"],
    "toolchain": ["scripts/t25_re_toolkit.py", "scripts/t25_live_broker.py",
                  "scripts/t26_scout_static.py", "scripts/t26_offset_xref.py",
                  "scripts/t26_star_candidates.py", "scripts/t26_live_scout_singletons.py",
                  "scripts/t26_field_probe.py", "scripts/t26_pool_probe.py",
                  "out/verify_scouting_rep_live.py"],
    "safety": "只读 mmap 静态分析 + Win32ProcessMemory(read_only=True) 实机采样；无调试器/断点/挂起/写入/GB dump",
  },
  "rtti_classes": {name: {"type_descriptor_rva": rec.get("td_rva"),
                          "candidates": rec.get("candidates", []),
                          "vtables": [{"vt_rva": v["vt_rva"], "vfuncs": v["vfuncs"]}
                                      for v in rec.get("vtables", [])]}
                   for name, rec in st["classes"].items()},
  "global_singletons": {
    k: {"global_rva": v["global_rva"], "object_ptr_live": v["ptr"],
        "vtable_rva": v["vt_rva"], "expect_vt": v["expect_vt"], "verified": True}
    for k, v in vr["singletons"].items()
  },
  "object_pools": {
    "KNOWLEDGE_ARRAY": {"rva": "0x586C200", "slot_size": 24,
                        "init_capacity": 256, "init_evidence": "0x290070: mov r8d,0x100 / mov r9d,0x18; call 0x102A3A0(pool_init)",
                        "live": vr["pools"]["KNOWLEDGE_ARRAY"]},
    "KNOWLEDGE": {"rva": "0x586C258", "slot_size": 40,
                  "live": vr["pools"]["KNOWLEDGE"]},
    "SCOUTED_PERSON": {"rva": "0x5887D58", "live": vr["pools"]["SCOUTED_PERSON"]},
    "SCOUTED_PERSON_TAG": {"rva": "0x586FCE0", "live": vr["pools"]["SCOUTED_PERSON_TAG"]},
  },
  "struct_layout": {
    "db::PLAYER": {
      "home_reputation": {"off": "0x25E", "type": "u16", "evidence": "layout.toml:74 + 实机1500样本值域[82,8364]"},
      "current_reputation": {"off": "0x260", "type": "u16", "evidence": "layout.toml:75"},
      "world_reputation": {"off": "0x262", "type": "u16", "evidence": "layout.toml:76"},
      "current_ability": {"off": "0x264", "type": "i16", "evidence": "0x16721F0: movsx edx,[rsi+0x264]; 0x166BABD: movzx ebx,[rsi+0x264]"},
      "potential_ability": {"off": "0x266", "type": "i16", "evidence": "0x1672550: movzx ecx,[rsi+0x266]"},
      "transfer_value": {"off": "0x234", "type": "i32 pounds", "evidence": "layout.toml:72; 300000000 = Not For Sale"},
      "team": {"off": "0x130", "type": "ptr db::TEAM", "evidence": "layout.toml:21"},
      "person_block": {"off": "0x288", "type": "person block begin", "note": "0x264/0x266 在 person_block 之前，player-coach 不位移"},
    },
    "db::TEAM": {"reputation": {"off": "0xA8", "type": "u16 0..10000",
                                "evidence": "0x1170724: movsx r15d,word[r14+0xa8] (str='reputation'); layout.toml:474"}},
    "db::CLUB": {"teams": {"off": "0x18", "type": "ptr -> 首个 qword 为 senior TEAM*",
                           "evidence": "layout.toml:520 + 实机 club+0x18 -> [q] -> team+0xA8 值域验证"}},
    "db::STAFF": {
      "home_reputation": {"off": "0xD4", "type": "u16", "evidence": "layout.toml:235"},
      "current_reputation": {"off": "0xD6", "type": "u16"},
      "world_reputation": {"off": "0xD8", "type": "u16"},
      "current_ability": {"off": "0xDA", "type": "u16"},
      "potential_ability": {"off": "0xDC", "type": "u16"},
      "judging_ability_JPA": {"off": "0x2C", "type": "u8 raw 0..100 -> (raw+2)/5 = 1..20", "evidence": "layout.toml:270 + 实机500样本"},
      "judging_potential_JPP": {"off": "0x2D", "type": "u8 raw 0..100 -> (raw+2)/5 = 1..20", "evidence": "layout.toml:271"},
    },
  },
  "functions": [
    {"rva": "0x290070", "role": "KNOWLEDGE_ARRAY 池访问/惰性创建 (取 r9d=0x18 槽位)",
     "evidence": "lea rdx,[0x4C5AF0A] str='KNOWLEDGE_ARRAY'; call 0x102A3A0"},
    {"rva": "0x290130", "role": "KNOWLEDGE_ARRAY 另一访问器（带 null 分支）",
     "evidence": "同上池全局 0x586C200"},
    {"rva": "0x2901F0", "role": "KNOWLEDGE 数组访问器",
     "evidence": "str='KNOWLEDGE' @0x4C5AF1A, 全局 0x586C250/0x586C258"},
    {"rva": "0x102A3A0", "jump_to": "0xA358E10", "role": "对象池初始化 pool_init",
     "layout": {"+0x38": "slot_size(dword)", "+0x3C": "capacity(dword)", "+0x40/+0x44": "flags/cookie"},
     "evidence": "0xA358ECB mov [r12+0x38],ecx; 0xA358ED0 mov [r12+0x3C],edi"},
    {"rva": "0x1170190", "size": "0xDDC6", "role": "新闻事件数据字段注册/序列化器",
     "fields": {"reputation": {"site": "0x117073D", "source": "word [r14+0xA8]"},
                "world_reputation": {"site": "0x1173B83", "source": "word [rbx+0x166]"}},
     "call": "0x28DB450 (字段序列化助手)"},
    {"rva": "0xC2CD90", "site": "0xC30788", "role": "开局规则 ATTRIBUTE_MASKING 配置分派",
     "switch_table_rva": "0x4DFCF54", "switch_n": 10,
     "switch_targets": ["0xC307D4", "0xC307B6", "0xC307CE", "0xC307B6", "0xC307CE",
                        "0xC30A8C", "0xC30AA8", "0xC307D9", "0xC307C2", "0xC307C2"],
     "evidence": "lea rdx,[0x4DFB003] str='ATTRIBUTE_MASKING'; movzx ecx,[rax+8]; dec ecx; cmp ecx,9; ja default"},
    {"rva": "0xE98050", "site": "0xE98517", "role": "开局动作追踪：last_enable_attribute_masking",
     "evidence": "str='last_enable_attribute_masking' @0x4E191D6; 4字符key 0x656e616d('name')"},
    {"rva": "0x42C6A00", "role": "PLAYER_CURRENT_ABILITY_FILTER_RULE vfunc[0]"},
    {"rva": "0x42C6F10", "role": "PLAYER_POTENTIAL_ABILITY_FILTER_RULE vfunc[0]"},
    {"rva": "0x42C8BC0", "role": "NON_PLAYER_STAR_RATING_FILTER_RULE vfunc[0]"},
    {"rva": "0x42A9600", "role": "PLAYER_RECOMMENDATION_FILTER_RULE vfunc[0]"},
    {"rva": "0x16721F0", "size": "0xD5E", "role": "球员估值/资产评估（CA+PA+声望联合计算）",
     "ca_pa_reads": ["0x1672550 movzx ecx,[rsi+0x266] PA", "0x1672557 movsx edx,[rsi+0x264] CA",
                     "0x16723B2 movzx r15d,[rsi+0x260] current_rep"],
     "constants": {"0x4E216C8": 500.0, "0x4C5D400": 1.1, "0x4DE7E88": 1.05,
                   "0x4C609A4": 0.5, "0x4C58A78": 100.0, "0x4C594D0": 0.75},
     "note": "本函数证明 CA/PA/声望的真实读取与组合方式；不是星级显示函数"},
    {"rva": "0x166B6C0", "size": "0x845", "role": "按球队角色/阵容计算 CA 派生量的函数",
     "ca_read": "0x166BABD movzx ebx,[rsi+0x264]",
     "float_tables": {"0x4E8B5FC": [0.5,0.5,0.5,0.5,0.5,0.5,0.6,0.7,0.85,1.0,1.1],
                      "0x4E8B628": [1.5,1.5,1.5,1.5,1.5,1.8,2.1,2.55,3.0,3.3]},
     "constants": {"0x4C5ECF8": 30.0, "0x4C5ECE4": 3.0, "0x4CA58E0": 0.25,
                   "0x4C5ECF4": 7.0, "0x4C8D854": 12.0, "0x4E89218": -0.416667}},
    {"rva": "0x27A2990", "role": "SCOUT_MANAGER patch 名称注册（含 fix_oop_roles_in_scout_reports 等 7 项）"},
    {"rva": "0xF2B920", "role": "SHORTLIST_MANAGER patch 名称注册（含 player_value_revamp 等 7 项）"},
    {"rva": "0x17D6260", "size": "0x1FC6B", "role": "新闻对象总构造器/派发器",
     "sites": {"0x17DA6F9": "ANNUAL_CLUBS_REPUTATION_CHANGES_NEWS (vtable 0x4EA2E18, 对象大小 0x110)",
               "0x17DB508": "LEAGUE_REPUTATION_POSITION_NEWS (vtable 0x4EBDF28)"}},
    {"rva": "0x2DC3AD0", "size": "0x266", "role": "PLAYER_GOOD_FORM_REPUTATION_NEWS 构造 (vtable 0x500ED48)"},
  ],
  "constants": {
    "float_constants_verified_live": vr["float_constants"],
    "float_tables": {"0x4E8B5FC": [0.5,0.5,0.5,0.5,0.5,0.5,0.6,0.7,0.85,1.0,1.1],
                     "0x4E8B628": [1.5,1.5,1.5,1.5,1.5,1.8,2.1,2.55,3.0,3.3]},
    "strings": {k: v[:12] for k, v in st["strings"].items() if v},
  },
  "live_verification": {
    "all_pass": vr["all_pass"], "checks": {c["name"]: c["pass"] for c in vr["checks"]},
    "scope": {"players_scanned": vr["players_scanned"], "players_sampled": vr["players_sampled"],
              "clubs_scanned": vr["clubs_scanned"], "clubs_sampled": vr["clubs_sampled"],
              "staff_scanned": vr["staff_scanned"], "staff_sampled": vr["staff_sampled"]},
    "player_stats": vr["player_stats"], "player_correlations": vr["player_correlations"],
    "club_reputation_stats": vr["club_reputation_stats"], "staff_stats": vr["staff_stats"],
  },
  "unresolved": [
    "CA/PA -> 0.5~5.0 星的确切显示函数 RVA：在 game_plugin.dll 中对访问 CA(0x264) 的 161 个函数做了浮点密度/常量聚类，未找到唯一带 [0.5,5.0] clamp 的实现；星级 UI 可能在 IL2CPP/GameAssembly 层或由数据表驱动。已定位 filter rule 类与候选函数，未臆测公式。",
    "JPA/JPP 引入估计误差（白星/黑星）的函数与噪声分布：SCOUTED_PERSON 池已定位 (0x5887D58, live used=177)，但池槽对象与 player 的关联指针、估计 CA/PA 字段偏移未完成交叉验证。",
    "球探知识度增长/衰减速率与百分比阈值：仅定位 KNOWLEDGE_ARRAY/KNOWLEDGE 池与惰性创建函数；速率常量与解锁阈值未在反汇编中定位。",
    "属性隐藏精确值 vs 区间显示阈值：仅定位开局规则 ATTRIBUTE_MASKING 的 10 路分派 (0xC2CD90 @0xC30788)；逐属性显示逻辑未定位。",
    "声望逐日/逐月更新与衰减核心函数：已定位声望字段读取与新闻类构造，但未找到带明确更新公式（如 rep += f(form, league)）的函数；ANNUAL_CLUBS_REPUTATION_CHANGES_NEWS 的数据填充函数未解。",
  ],
}
(OUT / "scouting_rep_catalog.json").write_text(
    json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
print("WROTE", OUT / "scouting_rep_catalog.json")
