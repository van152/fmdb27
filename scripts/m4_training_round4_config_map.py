#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round 4: map FM27 training configuration data to version-bound static evidence.

Offline/read-only only. Run from repository root with:
  py -V:3.12 -B scripts/m4_training_round4_config_map.py --selftest
  py -V:3.12 -B scripts/m4_training_round4_config_map.py --build
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fm27_config as cfg

ROOT = cfg.ROOT
IN_DIR = ROOT / "tools" / "game_engine" / "data" / "runtime" / "fmf_out"
OUT_DIR = ROOT / "scratch" / "w9_marathon" / "m4_training_vtable_deep_re" / "out"
EXPECTED_DLL_SHA256 = "f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196"
EXPECTED_DLL_SIZE = 398_661_632


def load_records(name: str) -> list[dict]:
    return json.loads((IN_DIR / name).read_text(encoding="utf-8"))["records"]


def value(rec: dict):
    return rec.get("value", rec.get("array_count"))


def extract_sessions() -> list[dict]:
    rows = load_records("training_training_sessions.jsb.json")
    result, cur = [], None
    for rec in rows:
        path = rec.get("path", [])
        if path == ["data_array"]:
            continue
        if path[-1:] == ["category"]:
            if cur:
                result.append(cur)
            cur = {"category": value(rec), "fields": {}}
            if len(path) > 1:
                cur["attribute_path"] = path
        elif cur:
            key = path[-1] if path else None
            if key:
                cur["fields"][key] = value(rec)
                if key == "name":
                    cur["name"] = value(rec)
    if cur:
        result.append(cur)
    return result


def extract_categories() -> list[dict]:
    rows = load_records("training_training_session_categories.jsb.json")
    result, cur = [], None
    for rec in rows:
        path = rec.get("path", [])
        if path == ["data_array"]:
            continue
        if path[-1:] == ["category"]:
            if cur:
                result.append(cur)
            cur = {"category": value(rec)}
        elif cur and path:
            cur[path[-1]] = value(rec)
    if cur:
        result.append(cur)
    return result


def extract_templates(filename: str, fmc: bool) -> list[dict]:
    rows = load_records(filename)
    result, cur, day = [], None, None

    def finish_day():
        nonlocal day
        if cur is not None and day:
            cur["days"].append(day)
        day = None

    def finish_template():
        nonlocal cur
        if cur is not None:
            finish_day()
            result.append(cur)
        cur = None

    for rec in rows:
        path = rec.get("path", [])
        if path == ["data_array"]:
            continue
        if not path:
            continue
        key = path[-1]
        v = value(rec)
        if path == ["days"] and "array_count" in rec:
            finish_template()
            cur = {"days": []}
            day = {}
            continue
        if cur is None:
            continue
        if fmc and key == "day_type":
            finish_day()
            day = {"day_type": v}
        elif key in {"extra", "session1", "session2"}:
            if day is None:
                day = {}
            day[key] = v
            if key == "session2" and not fmc:
                finish_day()
        elif key in {"matches", "name", "version"}:
            finish_day()
            cur[key] = v
    finish_template()
    return result


def get_constants() -> dict:
    rows = load_records("constants_generated_training_constants.jsb.json")
    out = {}
    for rec in rows:
        path = rec.get("path", [])
        if path:
            out[".".join(path)] = value(rec)
    return out


def file_fingerprint(path: Path) -> dict:
    b = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "size_bytes": len(b),
            "sha256": hashlib.sha256(b).hexdigest()}


def config_map() -> dict:
    sessions = extract_sessions()
    categories = extract_categories()
    standard = extract_templates("training_training_schedule_templates.jsb.json", False)
    fmc = extract_templates("training_training_schedule_templates_fmc.jsb.json", True)
    constants = get_constants()
    session_names = {s.get("name") for s in sessions if s.get("name")}
    all_templates = standard + fmc
    references = Counter(
        d[k] for t in all_templates for d in t["days"]
        for k in ("session1", "session2", "extra") if d.get(k) is not None
    )
    category_counts = Counter(s.get("category") for s in sessions)
    categories_by_name = {x["category"]: x for x in categories if x.get("category")}
    unknown_refs = sorted(set(references) - session_names)

    # Version binding: never transfer old T21/T22 addresses to the current 2700.1 DLL.
    dll = cfg.GAME_PLUGIN_DLL
    dll_bytes = dll.read_bytes()
    dll_sha = hashlib.sha256(dll_bytes).hexdigest()
    pe = struct.unpack_from("<I", dll_bytes, 0x3C)[0]
    image_base = struct.unpack_from("<Q", dll_bytes, pe + 24 + 24)[0]
    current_binary = {"path": str(dll), "size_bytes": len(dll_bytes),
                      "sha256": dll_sha, "image_base": f"0x{image_base:X}",
                      "matches_m4_v2701_identity": len(dll_bytes) == EXPECTED_DLL_SIZE and dll_sha == EXPECTED_DLL_SHA256}
    legacy = {
        "source": "tools/game_engine/scripts/t22c_training_w.py + tracks/t21c_training_growth/out/REPORT.md",
        "legacy_reported_dll_size_bytes": 406_938_072,
        "current_dll_size_bytes": len(dll_bytes),
        "status": "stale_build_do_not_transfer_addresses_or_numeric_tables",
        "legacy_anchors_not_accepted_for_current_binary": [
            "0x4E8C700 course string pool", "0x4E93820 course ID order",
            "0x176DD40 effect aggregate", "0x16CC5E0 age factor",
            "0x16CD550 course-level conversion", "0x17581E0 apply", "0x3775D70 simulation loop",
            "0x4E98ED8 intensity table", "0x4E8B65C base-weight table"],
        "reason": "legacy artifact declares 406,938,072-byte image; current FM27 v27.0.1 target is 398,661,632 bytes / SHA-256 " + EXPECTED_DLL_SHA256 + ". Similar function names or constants do not establish RVA migration."
    }

    files = ["training_training_sessions.jsb.json", "training_training_session_categories.jsb.json",
             "training_training_schedule_templates.jsb.json", "training_training_schedule_templates_fmc.jsb.json",
             "constants_generated_training_constants.jsb.json"]
    fingerprint = [file_fingerprint(IN_DIR / f) for f in files]

    return {
        "task": "M4 round 4",
        "evidence_mode": "offline_static_only",
        "input_config": {"directory": "tools/game_engine/data/runtime/fmf_out", "files": fingerprint,
                         "counts": {"sessions": len(sessions), "categories": len(categories),
                                    "standard_templates": len(standard), "fmc_templates": len(fmc),
                                    "training_constants": len(constants)},
                         "session_categories": dict(sorted(category_counts.items())),
                         "category_limits": categories_by_name,
                         "sessions": [{"index": i, "name": s.get("name"), "category": s.get("category"),
                                       "attribute_path": s.get("attribute_path"),
                                       "fields": s.get("fields", {})} for i, s in enumerate(sessions)],
                         "template_summary": {
                             "standard": [{"name": t.get("name"), "matches": t.get("matches"),
                                           "version": t.get("version"), "day_count": len(t["days"]),
                                           "days": t["days"]} for t in standard],
                             "fmc": [{"name": t.get("name"), "matches": t.get("matches"),
                                      "version": t.get("version"), "day_count": len(t["days"]),
                                      "days": t["days"]} for t in fmc],
                             "session_reference_frequency": dict(sorted(references.items())),
                             "unmatched_reference_names": unknown_refs},
                         "constants": constants},
        "current_binary_identity": current_binary,
        "static_evidence_map": {
            "training_field_registration": {
                "rva": "0x01702100", "evidence": "Current M4 round-2/O4 precise-string xrefs contain condition, fatigue, sharpness, happiness, attributes, training/training_sessions, training/training_schedule_templates, max_sessions_per_week, days, session1/session2/extra/day_type.",
                "classification": "field/schema registration or configuration handling; not proof of numeric update or settlement"
            },
            "training_session_data": {
                "config_fields": ["category", "attributes", "condition", "fatigue", "happiness", "injuries", "sharpness", "ignores_category_limits", "max_sessions_per_week"],
                "code_relation": "field-name/schema-level correspondence only; no current-build ID/weight array linkage established"
            },
            "weekly_schedule_data": {
                "config_fields": ["seven-day session1/session2/extra schedule", "day_type (FMC)", "matches", "name", "version"],
                "code_relation": "0x01702100 references schedule/template field labels; no proven daily/weekly settlement caller or writeback from M4 rounds 1-3"
            },
            "numeric_growth_candidate": {
                "rva": "0x01407A80", "evidence": "M4 round-3 static inspection: 7,778 instructions; course-selector-like [RBX+0xB9], object table [RAX+index*8+0x108], attribute-code switch region; 0x25/0x35 coefficients, 2.21 and age-related branches/constants.",
                "classification": "strong numeric lead only; training-growth attribution, input/output semantics, and writeback are held"
            },
            "unsupported_prior_growth_chain": legacy,
            "other_current_evidence": [
                {"rva": "0x030D4D60", "finding": "eight named personality handler branches read/write offsets RSI-0x30..RSI-0x29; temporary-handler object-relative only, not player-object offsets"},
                {"rva": "0x014087D1", "finding": "cmp dl,0x16 age gate, but DL identity and downstream indirect-call semantics not closed"},
                {"rva": "0x04C04408", "finding": "[-0.5,+0.5] f32 pair observed in round 3; semantic linkage is incomplete"}
            ]
        },
        "dataflow_graph": [
            {"from": "FMF/JSB training session records", "to": "named session/category/effect metadata", "status": "config-confirmed", "evidence": "59 entries reconstructed from flattened JSB JSON"},
            {"from": "FMF/JSB category records", "to": "category weekly caps", "status": "config-confirmed", "evidence": "6 category objects; limits are serialized values, enforcement code not proven"},
            {"from": "FMF/JSB schedule templates", "to": "seven day slots: session1/session2/extra; optional FMC day_type", "status": "config-confirmed", "evidence": "99 standard and 56 FMC records"},
            {"from": "FMF/JSB generated training constants", "to": "schedule/match/selection threshold constants", "status": "config-confirmed", "evidence": "13 scalar constants; DLL use-site mapping not proven"},
            {"from": "configuration field labels", "to": "DLL RVA 0x01702100", "status": "string-xref / schema-level", "evidence": "M4 round 2; no formula semantics"},
            {"from": "course/attribute numeric processing", "to": "DLL RVA 0x01407A80", "status": "held", "evidence": "candidate branches/constants, but no closed schedule-to-player writeback chain"},
            {"from": "training load to condition/fatigue/sharpness/happiness or attribute growth", "to": "player-state writeback", "status": "unknown", "evidence": "not proven in rounds 1-3"}
        ],
        "formula_status": {"course_to_attribute_effect_profile": "unknown", "condition_fatigue_injury_sharpness_happiness_equations": "unknown", "daily_weekly_settlement_entry": "not located; absence not asserted", "CA_PA_budget_and_clamp": "unknown", "age_factor": "partial branches/constants only; no closed formula", "coach_facility_personality_multipliers": "unknown"},
        "validation": {"expected_config_counts": {"sessions": 59, "categories": 6, "standard_templates": 99, "fmc_templates": 56, "training_constants": 13},
                       "actual_config_counts": {"sessions": len(sessions), "categories": len(categories),
                                                "standard_templates": len(standard), "fmc_templates": len(fmc),
                                                "training_constants": len(constants)},
                       "all_template_days_seven": all(len(t["days"]) == 7 for t in all_templates),
                       "session_names_unique": len(session_names) == len(sessions),
                       "current_dll_identity_matches": current_binary["matches_m4_v2701_identity"],
                       "unknown_template_references": unknown_refs,
                       "status": "PASS" if (len(sessions) == 59 and len(categories) == 6 and len(standard) == 99 and len(fmc) == 56 and len(constants) == 13 and all(len(t["days"]) == 7 for t in all_templates) and current_binary["matches_m4_v2701_identity"]) else "FAIL"}
    }


def render_report(data: dict) -> str:
    c = data["validation"]["actual_config_counts"]
    cats = data["input_config"]["session_categories"]
    refs = data["input_config"]["template_summary"]
    graph = data["dataflow_graph"]
    legacy = data["static_evidence_map"]["unsupported_prior_growth_chain"]
    lines = [
        "# M4 训练系统配置—代码数据流图谱（Round 4）", "",
        "## 证据范围与二进制身份", "",
        "纯离线只读：读取已解码 FMF/JSB JSON 与静态反汇编结论；未启动游戏/编辑器、未附加进程、未访问运行时内存、未写入外部游戏目录（L3 静态，L4=0）。",
        f"当前 DLL：`{data['current_binary_identity']['path']}`；{data['current_binary_identity']['size_bytes']:,} B；SHA-256 `{data['current_binary_identity']['sha256']}`；ImageBase `{data['current_binary_identity']['image_base']}`。",
        "", "## 配置数据核验", "",
        f"确认输入对象数：训练 session **{c['sessions']}**、类别 **{c['categories']}**、标准 schedule template **{c['standard_templates']}**、FMC template **{c['fmc_templates']}**、generated constants **{c['training_constants']}**。计数按 JSB JSON `data_array` 内容重建（模板日程各 7 天）；各源文件 SHA-256 记录于 `training_round4_dataflow.json`。",
        "", "Session 类别计数：" + ", ".join(f"{k}: {v}" for k,v in cats.items()) + ".",
        "", "Session 配置字段包含 category、attributes、condition、fatigue、happiness、injuries、sharpness、ignores_category_limits、max_sessions_per_week。模板包含七日 `session1/session2/extra`；FMC 还含 `day_type`。常量的完整名称和值保存在 JSON `input_config.constants`。",
        "", "模板到 session 名称引用未闭合项：" + (", ".join(refs['unmatched_reference_names']) if refs['unmatched_reference_names'] else "无") + "。该差异仅说明模板字符串未能与 59 个 session 名完全匹配，不自行解释为错误。",
        "", "## 配置→代码映射", "",
        "- `0x01702100`：M4 Round 2 精确字符串引用包含训练属性/负荷与 schedule 模式字段名，支持字段注册/配置消费层对应；不证明其完成数值更新。",
        "- `0x01407A80`：Round 3 numeric lead，存在课程选择器样式读取、attribute-code switch 及年龄/浮点分支；训练成长归属与写回链仍 **held**。",
        "- Round 1-3 未找到可证明的 daily/weekly settlement、课程→属性成长权重、condition/fatigue/injury/sharpness/happiness 更新公式或 CA/PA 预算限制。详见 JSON `formula_status`。",
        "", "### 旧成长脚本不可迁移", "",
        f"`T21/T22C` 旧报告所指镜像为 {legacy['legacy_reported_dll_size_bytes']:,} B，当前目标为 {legacy['current_dll_size_bytes']:,} B。其旧 RVA（含所谓课程效应表/年龄因子/训练循环）不纳入本次当前 DLL 结论；相同符号或常数不构成迁移证据。旧 T21 中 62 个 session ID 映射也未在当前 DLL 独立复核。",
        "", "## 数据流分层图", "", "```text",
        "FMF/JSB: 59 sessions + 6 categories + 99 standard templates + 56 FMC templates + 13 constants",
        "  ├─ session metadata / category caps / seven-day schedule definitions (config-confirmed)",
        "  └─ named field strings ──> 0x01702100 (schema/config handling; formula unproven)",
        "                                  │",
        "                                  └── ?──> per-player daily/weekly settlement/writeback (unknown)",
        "                                               ├─ condition/fatigue/injuries/sharpness/happiness (unknown)",
        "                                               └─ attributes / CA-PA growth (unknown)",
        "0x01407A80 numeric candidate ── held: no closed link from schedule/session inputs to player writeback",
        "```", "",
        "## 自检", "",
        f"验证状态：**{data['validation']['status']}**。命令：`py -V:3.12 -B scripts/m4_training_round4_config_map.py --selftest`。",
        "", "证据分级：配置数量/字段为数据侧直接证据；RVA 关联为当前 DLL 的 M4 静态反汇编与字符串 xref（L3）；没有 L4 运行时证据。",
        ""
    ]
    return "\n".join(lines)


def main() -> int:
    if "--help" in sys.argv or "-h" in sys.argv:
        print("Usage: py -V:3.12 -B scripts/m4_training_round4_config_map.py [--selftest|--build]")
        print("Offline/read-only validation and generation of Round 4 JSON and REPORT.md.")
        return 0
    data = config_map()
    if data["validation"]["status"] != "PASS":
        print("[FAIL] config counts or binary identity mismatch", data["validation"])
        return 1
    if "--selftest" in sys.argv or "--build" in sys.argv:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "training_round4_dataflow.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        (OUT_DIR / "REPORT.md").write_text(render_report(data), encoding="utf-8")
        (OUT_DIR / "ROUND4_DONE.md").write_text("M4 Round 4 config-to-code mapping generated. Offline/static only; see REPORT.md and training_round4_dataflow.json.\n", encoding="utf-8")
        print(f"[PASS] counts={data['validation']['actual_config_counts']}; DLL identity verified")
        print(f"[OUT] {OUT_DIR / 'training_round4_dataflow.json'}")
        print(f"[OUT] {OUT_DIR / 'REPORT.md'}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
