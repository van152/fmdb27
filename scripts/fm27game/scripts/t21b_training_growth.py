#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T21B：FM27 训练记录、课程 ID 与成长权重的离线静态分析。

只读 DLL / JSB；不启动游戏、不附加进程、不解密或修改游戏文件。
用法：py -V:3.12 -B scripts/t21b_training_growth.py --build|--selftest
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tracks" / "t21c_training_growth" / "out"
JSB_PATH = (ROOT / "tracks" / "t01_jsb_core" / "samples" /
            "data__game_simulation__training.fmf" / "training" / "training_sessions.jsb")
INTERNALS_PATH = ROOT / "scripts" / "t21_plugin_internals.py"

sys.path.insert(0, str(ROOT / "lib"))
import jsb_codec  # noqa: E402

# iced-x86/lief/pefile/numpy are provisioned by the workspace helper.
sys.path.insert(0, "<work-root>/tools/python")

FN_RECORD = 0x0172F5E0
FN_SESSION_ID = 0x016F25A0
FN_SCHEDULE_READER = 0x016EF880
FN_SESSION_READER = 0x016ECDE0
FN_TRAINING_PATCH = 0x0174A5A0
FN_INDIVIDUAL_OOP = 0x0170FE50

# The callers were obtained from the prebuilt work/q.py call-xref database.
ID_LOOKUP_CALLERS = [0x016ECDE0, 0x016EF880]
RECORD_MUTATORS = [
    {"rva": 0x0171B140, "call_site": 0x0171B273,
     "role": "写训练记录字段后调用记录序列化"},
    {"rva": 0x0171B2B0, "call_site": 0x0171B3E6,
     "role": "写训练记录字段后调用记录序列化"},
    {"rva": 0x0171C470, "call_site": 0x0171C5CF,
     "role": "更新训练状态后调用记录序列化"},
    {"rva": 0x0172FD30, "call_site": 0x0172FDC9,
     "role": "遍历/更新玩家训练记录后调用记录序列化"},
    {"rva": 0x03F32720, "call_site": 0x03F3284B,
     "role": "更新训练记录集合后调用记录序列化"},
]

ID_SEGMENTS = [
    (1, 10, "1-10"), (100, 109, "100-109"), (200, 203, "200-203"),
    (220, 244, "220-244"), (300, 304, "300-304"), (320, 322, "320-322"),
    (400, 402, "400-402"), (500, 500, "500"), (600, 600, "600"),
]


def load_internals():
    spec = importlib.util.spec_from_file_location("t21b_plugin_internals", INTERNALS_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法载入静态分析 helper：{INTERNALS_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def derive_dll(m) -> dict[str, Any]:
    """现场读 DLL 并由 0x016F25A0 重新恢复课程名称->ID。"""
    img = m.load_image()
    funcs, func_meta = m.runtime_functions(img)
    strings = m.scan_strings(img)
    strings_by_rva: dict[int, bytes] = {}
    for s, rvas in strings.items():
        for rva in rvas:
            strings_by_rva.setdefault(rva, s)

    id_rows, id_bounds = m.disasm(img, funcs, FN_SESSION_ID)
    id_pairs = m.name_value_pairs(id_rows, strings_by_rva)
    id_map = {name: int(value) for name, value in id_pairs}
    if len(id_map) != len(id_pairs):
        raise AssertionError("DLL 课程名称出现重复映射")

    record_rows, record_bounds = m.disasm(img, funcs, FN_RECORD)
    record_text = [(rva, text) for rva, _ins, text, _rip in record_rows]

    # The ID->growth-weight table is not established.  Search only the
    # evidence-linked parser/manager functions; report exact limits below.
    candidates = [FN_SESSION_ID, FN_SCHEDULE_READER, FN_SESSION_READER,
                  FN_TRAINING_PATCH, FN_INDIVIDUAL_OOP]
    indexed_float_loads = []
    float_mem = re.compile(r"\[[^\]]*\*\s*(?:4|8)(?:\s*\+|\])")
    float_ops = re.compile(r"^(?:movss|movsd|mulss|mulsd)\b", re.I)
    candidate_bounds = {}
    for fn in candidates:
        rows, bounds = m.disasm(img, funcs, fn)
        candidate_bounds[f"0x{fn:08X}"] = [hex(bounds[0]), hex(bounds[1])]
        for rva, _ins, text, _rip in rows:
            if float_ops.search(text.strip()) and float_mem.search(text):
                indexed_float_loads.append({"rva": f"0x{rva:08X}",
                                            "function": f"0x{fn:08X}",
                                            "instruction": text})

    fields = derive_record_fields(record_text)
    sections = [{"name": s["name"], "rva": hex(s["va"]),
                 "raw_size": s["rawsize"], "virtual_size": s["vsize"]}
                for s in img["secs"]]
    return {
        "img": img,
        "dll": {
            "path": str(img["path"]), "size_bytes": img["size"],
            "functions": len(funcs), "runtime_function_entries": func_meta["entries"],
            "sections": sections,
        },
        "session_ids": {
            "function": f"0x{FN_SESSION_ID:08X}",
            "bounds": [hex(id_bounds[0]), hex(id_bounds[1])],
            "count": len(id_map), "name_to_id": id_map,
        },
        "record": {
            "function": f"0x{FN_RECORD:08X}",
            "bounds": [hex(record_bounds[0]), hex(record_bounds[1])],
            "fields": fields,
        },
        "weight_search": {
            "status": "未定位",
            "array": None,
            "examined_functions": [f"0x{x:08X}" for x in candidates],
            "function_bounds": candidate_bounds,
            "indexed_float_ops_in_examined_functions": indexed_float_loads,
            "note": ("未证明存在按训练课程 ID 索引的浮点权重表；该项是调用链定向检查，"
                     "不是对整个 DLL 所有 4 亿字节做穷尽反汇编。"),
        },
    }


def derive_record_fields(rows: list[tuple[int, str]]) -> dict[str, Any]:
    """把汇编证据转成字段布局；player_id 的偏移是描述符驱动的。"""
    insns = [(rva, text.lower().replace(" ", "")) for rva, text in rows]

    def find(needle: str) -> tuple[int, str]:
        for rva, normalized in insns:
            if needle in normalized:
                original = next(text for r, text in rows if r == rva)
                return rva, original
        raise AssertionError(f"0x{FN_RECORD:08X} 缺少字段访问证据：{needle}")

    # The field descriptor at [object+8] supplies a signed displacement.
    player_id_rva, player_id_asm = find("movr14d,[rbx+rax+14")
    descriptor_rva, descriptor_asm = find("movsxdrax,[rax+4]")
    focus_rva, focus_asm = find("movsxr12d,byteptr[rax+6]")
    club_rva, club_asm = find("movsxr14d,byteptr[rbx+1f3")
    national_rva, national_asm = find("movsxebx,byteptr[rbx+1fd")
    pointer_rva, pointer_asm = find("movrax,[rcx+198")
    return {
        "player_id": {
            "offset": "[object + sign_extend(*(int32*)(*(ptr*)(object+0x8)+0x4)) + 0x14]",
            "type": "32-bit integer / dword read",
            "evidence": [{"rva": f"0x{player_id_rva:08X}", "instruction": player_id_asm},
                         {"rva": f"0x{descriptor_rva:08X}", "instruction": descriptor_asm}],
        },
        "individual_focus": {
            "offset": "object+0x198 -> pointed record+0x6",
            "type": "signed int8",
            "evidence": [{"rva": f"0x{pointer_rva:08X}", "instruction": pointer_asm},
                         {"rva": f"0x{focus_rva:08X}", "instruction": focus_asm}],
        },
        "club_training_intensity": {
            "offset": "object+0x1F3", "type": "signed int8",
            "evidence": [{"rva": f"0x{club_rva:08X}", "instruction": club_asm}],
        },
        "national_training_intensity": {
            "offset": "object+0x1FD", "type": "signed int8",
            "evidence": [{"rva": f"0x{national_rva:08X}", "instruction": national_asm}],
        },
    }


def derive_jsb(id_map: dict[str, int]) -> dict[str, Any]:
    if not JSB_PATH.is_file():
        raise FileNotFoundError(f"找不到 T01 解包的 JSB 样本：{JSB_PATH}")
    raw = JSB_PATH.read_bytes()
    nodes = jsb_codec.decode_jsb(raw)
    flat = jsb_codec.to_plain_json(nodes)["records"]
    array_count = next((int(r["array_count"]) for r in flat
                        if r.get("path") == ["data_array"] and "array_count" in r), None)
    if array_count is None:
        raise AssertionError("JSB 没有 data_array 数量字段")

    names = [r["value"] for r in flat
             if r.get("path", [])[-1:] == ["name"] and "value" in r]
    categories = [r["value"] for r in flat
                  if r.get("path", [])[-1:] == ["category"] and "value" in r]
    if len(names) != array_count or len(categories) != array_count:
        raise AssertionError(f"JSB data_array/name/category 数量不一致："
                             f"{array_count}/{len(names)}/{len(categories)}")

    sessions = []
    for i, (name, category) in enumerate(zip(names, categories)):
        sessions.append({"jsb_index": i, "name": name, "category": category,
                         "dll_id": id_map.get(name)})
    matched = [s for s in sessions if s["dll_id"] is not None]
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for session in sessions:
        groups[session["category"]].append(session)

    category_stats = {}
    for category, items in groups.items():
        ids = [int(x["dll_id"]) for x in items if x["dll_id"] is not None]
        id_segments = {}
        for lo, hi, label in ID_SEGMENTS:
            n = sum(lo <= x <= hi for x in ids)
            if n:
                id_segments[label] = n
        category_stats[category] = {
            "records": len(items),
            "matched_records": sum(x["dll_id"] is not None for x in items),
            "unmatched_names": [x["name"] for x in items if x["dll_id"] is None],
            "dll_ids_in_jsb_order": ids,
            "ids_ascending_in_category": all(a <= b for a, b in zip(ids, ids[1:])),
            "id_segment_counts": id_segments,
        }

    field_counts = defaultdict(int)
    for r in flat:
        path = r.get("path", [])
        if path:
            field_counts[path[-1]] += 1
    # Identify byte offset of the array32 count token from lossless nodes.
    node_offset = 0
    array_token_offset = None
    for node in nodes:
        if node.kind == "array32" and int(node.value) == array_count:
            array_token_offset = node_offset
            break
        node_offset += len(node.raw)

    return {
        "path": str(JSB_PATH.relative_to(ROOT)).replace("\\", "/"),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "byte_length": len(raw), "semantic_node_count": len(nodes),
        "flat_semantic_record_count": len(flat),
        "data_array_count": array_count,
        "data_array_count_token_offset": (hex(array_token_offset)
                                           if array_token_offset is not None else None),
        "name_count": len(names), "category_count": len(categories),
        "field_value_counts": dict(sorted(field_counts.items())),
        "matched_count": len(matched),
        "match_rate_of_jsb_names": len(matched) / len(sessions) if sessions else 0.0,
        "match_rate_of_dll_ids": len(matched) / len(id_map) if id_map else 0.0,
        "unmatched_jsb_names": [s["name"] for s in sessions if s["dll_id"] is None],
        "dll_ids_missing_from_jsb": sorted(name for name in id_map if name not in set(names)),
        "category_stats": category_stats,
        "sessions": sessions,
    }


def assemble(m) -> dict[str, Any]:
    dll = derive_dll(m)
    jsb = derive_jsb(dll["session_ids"]["name_to_id"])
    chain = {
        "task": "T21B",
        "evidence_mode": "offline_static_only",
        "dll": dll["dll"],
        "record": dll["record"],
        "session_ids": dll["session_ids"],
        "training_record_callers": {
            "entry": f"0x{FN_RECORD:08X}",
            "mutators": [{**x, "rva": f"0x{x['rva']:08X}",
                          "call_site": f"0x{x['call_site']:08X}"}
                         for x in RECORD_MUTATORS],
            "direct_caller_xref_sources": "work/q.py callers 0x0172F5E0",
        },
        "course_id_flow": {
            "id_parser": f"0x{FN_SESSION_ID:08X}",
            "direct_callers": [f"0x{x:08X}" for x in ID_LOOKUP_CALLERS],
            "schedule_template_reader": f"0x{FN_SCHEDULE_READER:08X}",
            "session_data_reader": f"0x{FN_SESSION_READER:08X}",
            "manager_patch_dispatcher": f"0x{FN_TRAINING_PATCH:08X}",
            "individual_oop_initializer": f"0x{FN_INDIVIDUAL_OOP:08X}",
        },
        "weight_search": dll["weight_search"],
        "growth_formula": {"status": "未定位",
                            "note": "未找到能与课程 ID 对应的权重表，因此 coaching quality / potential / age 的乘算链未定位。"},
        "jsb_alignment": jsb,
    }
    return chain


def verify(chain: dict[str, Any]) -> list[str]:
    checks = []
    fields = chain["record"]["fields"]
    expected_fields = {
        "player_id": "32-bit integer / dword read",
        "individual_focus": "signed int8",
        "club_training_intensity": "signed int8",
        "national_training_intensity": "signed int8",
    }
    assert set(fields) == set(expected_fields), "记录字段集合不完整"
    for name, expected_type in expected_fields.items():
        assert fields[name]["type"] == expected_type
        assert fields[name]["evidence"]
    assert fields["club_training_intensity"]["offset"] == "object+0x1F3"
    assert fields["national_training_intensity"]["offset"] == "object+0x1FD"
    assert fields["individual_focus"]["offset"] == "object+0x198 -> pointed record+0x6"
    assert "+ 0x14]" in fields["player_id"]["offset"]
    checks.append("0x0172F5E0：四字段偏移/读取宽度现场断言通过")

    ids = chain["session_ids"]["name_to_id"]
    assert chain["session_ids"]["count"] == 62
    assert ids.get("Build Up") == 1
    assert ids.get("Individual Development") == 200
    assert ids.get("Match") == 500
    assert ids.get("Not Available") == 600
    checks.append("0x016F25A0：DLL 现场恢复 62 个课程 ID，抽样 1/200/500/600 正确")

    jsb = chain["jsb_alignment"]
    assert jsb["data_array_count"] == 59
    assert jsb["flat_semantic_record_count"] == 1215
    assert jsb["matched_count"] == 58
    assert jsb["match_rate_of_dll_ids"] > 0.9
    assert jsb["match_rate_of_jsb_names"] > 0.9
    assert len(jsb["category_stats"]) == 6
    assert all(v["ids_ascending_in_category"] for v in jsb["category_stats"].values())
    checks.append("JSB：现场解码 59 项数组/1,215 条扁平语义记录；DLL 名称匹配率 > 0.9")

    weight = chain["weight_search"]
    if weight.get("array"):
        arr = weight["array"]
        assert int(arr["index_upper_bound"]) >= 600
        assert arr.get("sample_elements"), "权重数组缺少抽样元素"
        checks.append("B2：按要求复核权重数组上界与抽样值")
    else:
        assert weight["status"] == "未定位"
        assert weight["indexed_float_ops_in_examined_functions"] == []
        checks.append("B2：定向调用链未发现课程 ID 索引的浮点数组（留空项已标明）")
    return checks


def render_report(chain: dict[str, Any]) -> str:
    ids = chain["session_ids"]["name_to_id"]
    jsb = chain["jsb_alignment"]
    fields = chain["record"]["fields"]
    out = [
        "# T21B：训练成长数值链（课程 → 属性增长 → 写回）",
        "",
        "## 1. 范围与结论状态",
        "",
        "本报告来自 DLL / JSB 的离线静态读取，不启动游戏、不调试进程、不修改外部游戏文件。",
        "- **已证实**：`0x0172F5E0` 序列化字段布局；DLL 的 62 个训练课程名称→ID；JSB 顶层训练项的名称、分类与 DLL ID 对齐。",
        "- **未定位**：按课程 ID 索引的成长权重浮点表及 `coaching quality / player potential / age factor` 乘算公式。没有据此推测公式。",
        "",
        "## 2. B1 — 训练记录序列化字段与调用链",
        "",
        f"入口函数 `0x0172F5E0`，范围 `{chain['record']['bounds'][0]}–{chain['record']['bounds'][1]}`。该函数组装字段名/值并送入通用序列化接口；以下偏移均相对记录对象基址 `RBX`：",
        "",
        "| 字段 | 偏移 / 地址表达式 | 读取类型 | 反汇编证据（RVA） |",
        "|---|---|---|---|",
    ]
    for name in ("player_id", "club_training_intensity", "national_training_intensity", "individual_focus"):
        f = fields[name]
        ev = "; ".join(f"`{e['rva']}` `{e['instruction']}`" for e in f["evidence"])
        out.append(f"| `{name}` | `{f['offset']}` | {f['type']} | {ev} |")
    out += [
        "",
        "`player_id` 的位移不是在此函数内写死：`[object+8]` 指向字段描述，`movsxd` 从描述的 `+4` 读取有符号位移，最终 dword 读取在 `object + displacement + 0x14`。`individual_focus` 经过 `object+0x198` 指针后取偏移 `+6`；另两种训练强度分别从 `+0x1F3` / `+0x1FD` 符号扩展一个字节。",
        "",
        "### 调用图（最多向上 3 层；q.py 预建调用交叉引用）",
        "",
        "```text",
        "状态写回：",
        "  0x0171B140 ─┐  0x0171B2B0 ─┐  0x0171C470 ─┐",
        "  0x0172FD30 ─┼─> 0x0172F5E0（字段序列化/存取点） <─ 0x03F32720",
        "              │",
        "              └─ setters / 群体更新路径；典型上行：0x016CE030 → 0x016DB2A0 → 0x0171B140 → 0x0172F5E0",
        "",
        "课程 ID 消费：",
        "  0x00E9E420 → 0x016EB5F0 → 0x016EF880 → 0x016F25A0（模板课程名→ID）",
        "  0x00E9E420 / 0x016C3E80 → 0x016EC590 → 0x016EF880 → 0x016F25A0",
        "  0x016C3500 / 0x016C4770 → 0x016ECDE0 → 0x016F25A0（训练会话记录解析）", 
        "```",
        "",
        "已核实的写回调用点：`0x0171B140:0x0171B273`、`0x0171B2B0:0x0171B3E6`、`0x0171C470:0x0171C5CF`、`0x0172FD30:0x0172FDC9`、`0x03F32720:0x03F3284B` 均调用 `0x0172F5E0`。`0x016EF880` 是日程模板读取器：它调用 `0x016F25A0`，把返回的 `AX` 写入模板记录槽（反汇编可见 `[rsi+rcx*8+2/+4/+6]` 一类存储）；`0x016ECDE0` 解析 `TRAINING_SESSION` 数据并调用同一名称→ID 映射函数。",
        "",
        "**调用图解释边界：**这些证据确认了记录字段的序列化/变更路径与模板课程 ID 的解析/消费路径；没有静态证据证明这两条路径共同实现了属性成长公式。",
        "",
        "## 3. B2 — 课程 ID → 成长权重表",
        "",
        f"`0x016F25A0` 现场恢复 {len(ids)} 项名称→ID 映射；其调用者为 `0x016ECDE0`、`0x016EF880`。在这两个解析调用者以及目标 `0x016F25A0`、`0x0174A5A0`、`0x0170FE50` 的定向检查中，未发现按课程 ID 索引的 `movss/movsd` 浮点数组访问。`0x016EF880` 命中的是把课程 ID 写入模板的 16-bit 槽，不是浮点权重查表。",
        "",
        "**结论：未定位。**本轮没有足够证据把任何数组认定为“课程 ID→成长权重”，因此不报告数组地址、上界或浮点样本。此结论是对上述 ID 解析/训练管理关联函数的定向分析，不等价于穷尽反汇编 DLL 全部函数或 `.tls$` 全部内容。",
        "",
        "## 4. B3 — JSB 数据侧对齐与分类统计",
        "",
        f"解码文件 `{jsb['path']}`，SHA-256 `{jsb['sha256']}`，{jsb['byte_length']} bytes。顶层 `data_array` 数量字段位于 JSB 字节偏移 `{jsb['data_array_count_token_offset']}`，计数为 **{jsb['data_array_count']}**；扁平 `to_plain_json` 记录数为 **{jsb['flat_semantic_record_count']}**。因此输入标注的 1,215 是扁平语义字段记录数，不是顶层课程对象数。按名称匹配：{jsb['matched_count']}/{jsb['name_count']} 个 JSB 名称（{jsb['match_rate_of_jsb_names']:.2%}），占 DLL 62 个 ID 的 {jsb['matched_count']}/{len(ids)}（{jsb['match_rate_of_dll_ids']:.2%}）。",
        "",
        "| category | JSB 课程条数 | 已匹配 ID | ID 段分布（数量） | 类内 ID 顺序 |",
        "|---|---:|---:|---|---|",
    ]
    for category, stat in jsb["category_stats"].items():
        segs = ", ".join(f"{k}:{v}" for k, v in stat["id_segment_counts"].items()) or "—"
        order = "升序" if stat["ids_ascending_in_category"] else "非升序"
        out.append(f"| {category} | {stat['records']} | {stat['matched_records']} | {segs} | {order} |")
    out += [
        "",
        "类内规律：所有分类的已匹配 ID 均按 JSB 数组顺序非降序排列；分类内使用的 ID 段分别是 Tactical Understanding `1–7`、Match Preparation `100–108`、Footballing Development `200–203/220–244`、Physical & Recovery `300–304/320–322/600`、Extra-Curricular `400–402`、Match `500`。DLL 中另有未出现在该 JSB 的 ID `8,9,10,109`；JSB 的 `Passing Style` 名称在 DLL 62 项表中无匹配。",
        "",
        "## 5. B4 — 成长公式常数",
        "",
        "**未定位。**由于 B2 未定位按 ID 索引的权重表，当前证据不能确认哪个权重会乘上教练质量、球员潜力或年龄因子；不将解析器中的通用浮点边界常量误报为成长常数。",
        "",
        "## 6. 验收与留白",
        "",
        "- 验收：`py -V:3.12 -B scripts/t21b_training_growth.py --selftest`。",
        "- 可复现数据：脚本从 DLL 的 `0x0172F5E0`、`0x016F25A0` 现场重新提取字段与 ID，并现场解码 JSB；不依赖本报告 JSON 作为断言输入。",
        "- 留白：需要继续检查非训练模块中的成长/模拟代码、`.tls$` 全区及候选数据数组交叉引用，才能确定是否有权重表与乘算公式。",
        "",
    ]
    return "\n".join(out)


def render_done(chain: dict[str, Any]) -> str:
    jsb = chain["jsb_alignment"]
    return "\n".join([
        "# T21B 完成",
        "",
        "- 已现场确认 `0x0172F5E0` 的 player_id、club/national intensity、individual_focus 字段读取布局。",
        f"- DLL 课程名→ID 共 {chain['session_ids']['count']} 项；JSB 顶层课程 {jsb['data_array_count']} 项。",
        f"- 名称匹配 {jsb['matched_count']}/{chain['session_ids']['count']} DLL ID（{jsb['match_rate_of_dll_ids']:.2%}）。",
        "- JSB 分类内的已匹配课程 ID 顺序均升序。",
        "- 按课程 ID 索引的浮点成长权重表：未定位。",
        "- 教练质量/潜力/年龄乘算公式：未定位。",
        "- 验收命令：`py -V:3.12 -B scripts/t21b_training_growth.py --selftest`。",
        "- 脚本从 DLL/JSB 现场重推导结论，不依赖 `training_chain.json`。",
        "- 留白：全 DLL / `.tls$` 的穷尽索引数组扫描与成长公式反向追踪。",
        "",
    ])


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in ("--build", "--selftest"):
        print("usage: py -V:3.12 -B scripts/t21b_training_growth.py --build|--selftest")
        return 2
    mode = sys.argv[1]
    try:
        m = load_internals()
        chain = assemble(m)
        checks = verify(chain)
        if mode == "--build":
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT / "training_chain.json").write_text(
                json.dumps(chain, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (OUT / "REPORT.md").write_text(render_report(chain), encoding="utf-8")
            (OUT / "DONE.md").write_text(render_done(chain), encoding="utf-8")
            print(f"[BUILD] wrote {OUT / 'training_chain.json'}")
            print(f"[BUILD] wrote {OUT / 'REPORT.md'}")
            print(f"[BUILD] wrote {OUT / 'DONE.md'}")
        for line in checks:
            print(f"[PASS] {line}")
        if mode == "--selftest":
            print("[SELFTEST_OK] T21B offline evidence checks passed")
        print(f"[DONE] task=T21B rc=0")
        return 0
    except Exception as exc:
        print(f"[FAIL] {type(exc).__name__}: {exc}")
        print("[DONE] task=T21B rc=1")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
