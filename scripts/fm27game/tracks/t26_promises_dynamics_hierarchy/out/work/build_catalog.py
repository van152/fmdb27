#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 dynamics_promises_catalog.json（所有条目均来自已记录的反汇编/实机证据）。"""
import json
from pathlib import Path

out = Path(__file__).resolve().parent.parent
enum = json.loads((out / "work/promise_enum.json").read_text(encoding="utf-8"))

catalog = {
    "meta": {
        "track": "T26-06",
        "title": "FM27 更衣室层级 / 社交圈 / 球员承诺违约 / 凝聚力 / 主帅支持度 原始逻辑逆向",
        "game_plugin": "<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll",
        "build": "Steam 26797085",
        "size_of_image": "0x1849A000",
        "timestamp": "0x6AFF57A2",
        "size_bytes": 406938072,
        "pid": 2436,
        "module_base_live": "0x7FF9BBE50000",
        "toolchain": ["scripts/t25_re_toolkit.py", "scripts/t25_live_broker.py", "out/verify_dynamics_live.py"],
        "safety": "只读 mmap 静态反汇编 + Win32ProcessMemory(read_only=True) 实机只读；无调试器/断点/挂起/写入/全量dump",
    },
    "global_singletons": {
        "MORALE_MANAGER": {"global_rva": "0x587C6D8", "vtable_rva": "0x4F6CBB8", "td_rva": "0x5845760"},
        "PLAYER_BUYIN_MANAGER": {"global_rva": "0x587C550", "vtable_rva": "0x506BD18"},
        "DYNAMICS_PIVOTAL_MOMENTS_MANAGER": {"global_rva": "0x586FB80", "vtable_rva": "0x504B148", "td_rva": "0x584F904"},
        "INTERACTION_MANAGER": {"global_rva": "0x586BE58", "vtable_rva": "0x4E6D2F0"},
    },
    "rtti_rule_classes": {
        "PLAYER_IS_TEAM_LEADER_IN_SQUAD": {"td": "0x582CDD0", "vt": "0x4E7A288", "vfunc0": "0x15F6410", "eval": "0x3E21680"},
        "PLAYER_IS_INFLUENTIAL_MEMBER_OF_SQUAD": {"td": "0x582CE10", "vt": "0x4E7A308", "vfunc0": "0x15F6440", "eval": "0x15C1E380", "thunk": "0x3E21830"},
        "PLAYER_IS_UNINFLUENTIAL_MEMBER_OF_SQUAD": {"td": "0x582CE50", "vt": "0x4E7A388", "vfunc0": "0x15F6470", "eval": "0x3E219E0"},
        "PLAYER_SOCIAL_GROUP_IS_INFLUENTIAL": {"td": "0x582CE90", "vt": "0x4E7A408", "vfunc0": "0x15F64A0", "eval": "0x3E21DF0"},
        "PLAYER_IS_INFLUENTIAL_MEMBER_OF_SOCIAL_GROUP": {"td": "0x582CED0", "vt": "0x4E7A488", "vfunc0": "0x15F64D0", "eval": "0x15C1EF30", "thunk": "0x3E21B90"},
        "PLAYER_IN_MAIN_SOCIAL_GROUP": {"td": "0x582CF20", "vt": "0x4E7A508", "vfunc0": "0x15F6500", "eval": "0x3E22070"},
    },
    "object_pools": {
        "PLAYER_HAPPINESS": {"global_rva": "0x5881D68", "name_rva": "0x4E57D58", "slot_size": 28,
            "initial_capacity": 512, "live_used": 2783, "live_flags": "0x0", "create_rva": "0x2F4EC10",
            "extra_init_rvas": ["0x154CA2D", "0x154CE1D"]},
        "INTERACTION_PROMISE": {"global_rva": "0x586C8C0", "name_rva": "0x4C5EB10", "slot_size": 96,
            "initial_capacity": 1024, "live_used": 1002, "live_flags": "0x1000",
            "create_rva": "0x25C6F60", "free_rva": "0x328EF0"},
        "PLAYER_CONFIDENCE": {"global_rva": "0x58871D0", "slot_size": 112, "live_used": 12},
        "INTERACTION_COMMENT": {"global_rva": "0x586C868", "slot_size": 200, "live_used": 4458},
        "INTERNATIONAL_PLAYER_HAPPINESS": {"global_rva": "0x586F968", "slot_size": 32, "live_used": 24738},
    },
    "pool_struct_layout": {"0x00": "name ptr", "0x08": "flags", "0x10": "chunks_beg", "0x18": "chunks_end",
        "0x20": "chunks_cap", "0x28": "first_free", "0x30": "free", "0x34": "used", "0x38": "slot_size",
        "0x3C": "chunk_slots", "0x40": "first_chunk_slots"},
    "struct_layout": {
        "PLAYER_HAPPINESS_28B": {
            "0x00": {"type": "u32", "role": "start FM date", "evidence": "live 0x7EB1202 = 2027-d290"},
            "0x04": {"type": "u32", "role": "end FM date / 0x76C0001 sentinel"},
            "0x08": {"type": "i32", "role": "id1", "evidence": "0x1AF62AA mov [rsi+8],r12d"},
            "0x0C": {"type": "i32", "role": "id2", "evidence": "0x1AF62AE mov [rsi+0xC],r13d"},
            "0x10": {"type": "u64", "role": "reserved", "evidence": "0x1AF627E mov qword [rsi+0x10],0"},
            "0x14": {"type": "u16", "role": "promise reason enum", "evidence": "0x25C9F62 mov [rax+0x14],cx"},
            "0x16": {"type": "u16", "role": "source/category (0x450 / 0x44C)", "evidence": "0x1AF62A3 mov [rsi+0x16],bx"},
            "0x18": {"type": "u8", "role": "level 1..6", "evidence": "0x1AF628A clamp; live values 1,2,3,5"},
            "0x19": {"type": "u8", "role": "flag/arg4", "evidence": "0x1AF6286 mov [rsi+0x19],r15b"},
            "0x1B": {"type": "u8", "role": "flags", "evidence": "0x25C9F66 or byte [rax+0x1B],0xC"},
        },
        "CONTRACT": {"0x1FC": {"type": "u16", "role": "promise_reason enum (0..74)",
            "evidence": "0x25C9E3E movzx edi,word [rdx+0x1FC]; 0x4186590 cmp rax,0x4A"}},
        "PERSON": {"0xB0": {"type": "u8", "role": "in main social group == 1", "evidence": "0x3E221C9 cmp byte [r15+0xB0],1"}},
    },
    "promise_reason_enum": {"field": "u16 [contract+0x1FC]", "count": 75, "jump_table_rva": "0x51D8AC0",
        "dispatch_func": "0x4186590", "entries": enum, "unresolved_indices": [44]},
    "promise_breach": {
        "dispatch_func": "0x25C9D80", "jump_table_rva": "0x4F72F60", "case_count": 19,
        "create_unhappiness_func": "0x1AF61F0",
        "cases": [
            {"reason": 0x33, "site": "0x25C9F50", "level_arg": 30, "source": "0x450", "flags": "0xC", "result_level": 6},
            {"reason": 0x3F, "site": "0x25C9F94", "level_arg": 30, "source": "0x450", "flags": "0xC", "result_level": 6},
            {"reason": 0x45, "site": "0x25CA04D", "level_arg": 12, "source": "0x44C", "flags": "0xC", "result_level": 6},
            {"reason": 0x3D, "site": "0x25C9FB7", "action": "recursive 0x25C9D80"},
        ],
        "level_formula": "min(6, max(1, arg>=2 ? arg : 1))",
    },
    "functions": {
        "0x1539840": {"role": "pairwise influence/relationship score", "size": "0x1393",
            "constants": ["-50", "200", "360", "1", "10", "0.75", "3", "5", "-10", "100", "21-age"]},
        "0x1539150": {"role": "group share ratio = ratio1 + ratio2", "size": "0x2F6"},
        "0x154BD60": {"role": "7-level club dressing-room assessment with float scaling", "size": "0x12FF",
            "token_table": "0x50ECB88", "levels": "0..6"},
        "0x154D6E0": {"role": "8-level integer club assessment", "size": "0x252",
            "token_table": "0x50ECB96", "levels": "0..7"},
        "0x3E21DF0": {"role": "social group influential rule", "threshold": 150},
        "0x3E22070": {"role": "main social group membership rule", "field": "person+0xB0"},
        "0x3BD60C0": {"role": "interaction summary aggregator", "call_sites": ["0x3BDD1B4", "0x3BDD171"]},
        "0x4186590": {"role": "promise reason text dispatcher", "size": "0x4A2"},
        "0x25C9D80": {"role": "promise breach -> unhappiness", "size": "0x200E"},
        "0x111CEE0": {"role": "news field serializer (club_morale @ +0x121)"},
        "0x1D27CF0": {"role": "save serializer (managerial_support @ 0x1D2D264)"},
    },
    "constants": {
        "f32": {"0x4DE54C8": 360.0, "0x4C58C08": 10.0, "0x4E216B0": -10.0, "0x4C58A78": 100.0,
                "0x4C594D0": 0.75, "0x4C5ECE4": 3.0, "0x4C5ECEC": 5.0, "0x4C609A4": 0.5},
        "i32": {"jump_table_entries": 75, "breach_table_entries": 19, "age_base": 21,
                "impact_clamp": [-100, 100], "happiness_level_clamp": [1, 6],
                "leaders_level_clamp": [1, 7], "social_influential_threshold": 150},
    },
    "social_groups": [
        {"rva": "0x4E57C66", "token": "core", "category": "Core"},
        {"rva": "0x4E57C86", "token": "2a", "category": "Secondary"},
        {"rva": "0x4E57CA4", "token": "2", "category": "Secondary"},
        {"rva": "0x4E57CC1", "token": "2b", "category": "Secondary"},
        {"rva": "0x4E57CDF", "token": "other", "category": "Other"},
    ],
    "field_strings": {
        "managerial_support": "0x4F241AB", "supporter_confidence": "0x4F24185", "club_morale": "0x4E3C1A1",
        "promise_id": "0x4E84318", "promise_condition_id": "0x4E6D7D0",
        "broken_promises": "0x4F97B05", "new_promises": "0x4F97B15", "promise_time_frame": "0x4F97B22",
        "promise_condition": "0x4F97B35", "happiness_reason": "0x4F97B47", "happiness_category": "0x4F97B58",
        "actual_playing_time": "0x4F6CBE8", "proposed_playing_time": "0x4F6CBFC",
        "expected_playing_time": "0x4F6CC12", "playing_time": "0x4F6CC28",
        "new_playing_time": "0x4F6CC35", "requested_playing_time": "0x4F6CDF4", "playing_time_id": "0x4C9D75D",
    },
    "playing_time_tokens": ["KEY_PLAYER", "FIRST_TEAM", "ROTATION", "FRINGE",
                            "EMERGENCY BACKUP", "HOT_PROSPECT", "END_OF_CONTRACT"],
    "unresolved": [
        "7级/8级函数与更衣室氛围/主帅支持度 UI 文案的最终映射（token 表需本地化 bank 解码）",
        "团队凝聚力 cohesion 标量的更新公式与字段偏移",
        "每日/赛后更新调度入口 RVA",
        "承诺进度计数字段与到期/时间帧阈值",
        "出场时间期望各档位对应百分比区间",
        "配对关系分全部虚调用输入语义",
        "INTERACTION_PROMISE 96B 槽逐字段语义",
    ],
}
(out / "dynamics_promises_catalog.json").write_text(
    json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
print("catalog written:", len(json.dumps(catalog)))
