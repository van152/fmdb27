#!/usr/bin/env python3
"""Generate or check the scripts catalogue without importing research modules.

Reads only this workspace's scripts/*.py with ast; writes scripts/README.md.
No game, editor, IDA, user Documents, or research data is opened.
"""
from __future__ import annotations

import argparse
import ast
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
OUTPUT = SCRIPTS / "README.md"
GROUPS = (
    "入口、回归与仓库维护",
    "XML、字段字典与规则工具",
    "FMF、DBC 与预设格式研究",
    "数据库、语言与关联字段",
    "存档研究",
    "逆向、IDA 与阶段性探针",
    "资源提取与其他研究辅助",
)


def category(name: str) -> str:
    if name in {"fmedit", "run_regression", "repository_inventory",
                "check_thirdparty_absence"}:
        return GROUPS[0]
    if (name.startswith(("b38_", "b42_", "b43_", "b46_", "b47_", "b50_", "b51_",
                         "ida_", "pe_", "scan_", "exe_enum_"))
            or name in {"focus_disasm", "pcrel_refs", "static_scan", "build_enum_extras",
                        "merge_enum_extras", "editor_pe_disasm", "editor_b39_dump",
                        "editor_rule_scan", "editor_resource_roots", "editor_root_archive_map",
                        "probe_editor_payload_cipher"}):
        return GROUPS[5]
    if ("save" in name or name in {"analyze_extra_tables", "extra_tables_verdict",
                                  "game_info_census", "cmt_replay_probe",
                                  "member_prefix_census"}):
        return GROUPS[4]
    if (name.startswith("editor_") or name in {
        "modding_editor_xml", "modding_editor_schema", "modding_editor_schema_doc",
        "modding_rule_templates", "batch_corner_stands", "render_editor_data_report"
    }):
        return GROUPS[1]
    if name in {
        "modding_read_dbdat", "modding_db_names", "modding_club_stadium",
        "modding_people_attrs", "modding_people_fields", "modding_varlen_rows",
        "modding_edt", "modding_hist_dt", "modding_ltf", "modding_read_summary",
        "modding_translation_index", "lang_layer_probe", "lang_update_layer",
    }:
        return GROUPS[3]
    if (name.startswith("modding_editor_fmf") or name in {
        "modding_read_fmf", "modding_decode_dbc", "modding_encode_dbc", "xml2dbc",
        "modding_decode_presets", "modding_editor_presets", "modding_preset_fieldmap",
        "analyze_editor_dbc", "modding_probe_fmf", "modding_merge_semantics",
        "merge_audit", "merge_state", "modding_census_containers", "modding_census_selftest",
    }):
        return GROUPS[2]
    return GROUPS[6]


def inventory() -> list[dict]:
    paths = sorted(SCRIPTS.glob("*.py"), key=lambda p: p.name.lower())
    names = {p.stem for p in paths}
    rows = []
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        doc = ast.get_docstring(tree) or "（无模块说明；按名称与源码判断用途）"
        summary = next((line.strip() for line in doc.splitlines() if line.strip()), "")
        summary = summary.replace("|", "\\|").replace("`", "'")
        if len(summary) > 180:
            summary = summary[:177] + "..."
        dependencies = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                dependencies.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                dependencies.add(node.module.split(".")[0])
        rows.append({"name": path.name, "group": category(path.stem),
                     "description": summary,
                     "dependencies": sorted((dependencies & names) - {path.stem})})
    return rows


def render(rows: list[dict]) -> str:
    counts = Counter(row["group"] for row in rows)
    lines = [
        "# 脚本与模块目录", "",
        "由 `repository_inventory.py` 根据当前源码 AST 自动生成，不导入或执行研究模块。", "",
        f"当前 **{len(rows)} 个顶层 Python 文件**（包含公共模块、一次性探针及依赖 IDA 的脚本，"
        "不是相同数量的可直接使用命令）。分组按名称维护，仅用于导航。", "",
        "- 主入口：[`fmedit.py`](fmedit.py)。XML 读取、静态校验、diff 与格式研究分别看待。",
        "- **FMF 写入/复制链仍是研究能力，不作为当前可靠交付**；参见 [当前状态](../docs/STATUS.md)。",
        "- 常规脚本固定 `py -V:3.12 -I scripts/<name>.py --help`；IDA 驱动脚本须先读源码和证据文档，"
        "不要批量试运行，它们有额外环境要求及 IDB 写入风险。",
        "- 下表依赖仅列源码中可见的本地 import，不包含动态加载、游戏资源、第三方库或文件路径依赖。",
        "- 保留平铺路径以兼容现有导入；新临时输出写 `scratch/<任务>/`。", "",
        "更新：`py -V:3.12 -I scripts/repository_inventory.py`；"
        "只检查：`py -V:3.12 -I scripts/repository_inventory.py --check`。", "",
    ]
    for group in GROUPS:
        lines.extend([f"## {group}（{counts[group]}）", "",
                      "| 文件 | 源码说明 | 本地依赖 |", "|---|---|---|"])
        for row in rows:
            if row["group"] != group:
                continue
            deps = ", ".join(f"`{dep}`" for dep in row["dependencies"]) or "—"
            lines.append(f"| [`{row['name']}`]({row['name']}) | {row['description']} | {deps} |")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="check scripts/README.md is current; do not write")
    args = parser.parse_args()
    try:
        rows = inventory()
        expected = render(rows)
        if args.check:
            if not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf-8") != expected:
                print("STALE: rerun py -V:3.12 -I scripts/repository_inventory.py")
                return 1
            print(f"OK: {len(rows)} Python files, catalogue current (AST-only check).")
        else:
            OUTPUT.write_text(expected, encoding="utf-8")
            print(f"Wrote {OUTPUT}: {len(rows)} Python files.")
        return 0
    except (OSError, SyntaxError, UnicodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
