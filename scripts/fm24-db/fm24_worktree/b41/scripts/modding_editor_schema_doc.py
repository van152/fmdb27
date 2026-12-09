"""Generate a browsable all-fields document from reports/editor_schema/master.json.

Output: reports/EDITOR_SCHEMA_FIELDS.md with per-entity field tables
(code, name, type, constraints), rule-group sections, and the enum tables.
Read-only input; markdown written to workspace only.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "reports" / "editor_schema" / "master.json"
sys.stdout.reconfigure(encoding="utf-8")

def field_row(f, depth=0):
    indent = "　" * depth
    name = f.get("name") or "—"
    code = f"`{f['field']}`"
    typ = f.get("type") or "—"
    extra = []
    if f.get("max_length"):
        extra.append(f"max_len={f['max_length']}")
    if f.get("is_read_only") == "true":
        extra.append("只读")
    if f.get("is_optional") == "true":
        extra.append("可选")
    if f.get("enum_ref"):
        extra.append(f"枚举:{f['enum_ref']}")
    if f.get("database_table_type"):
        extra.append(f"表:{f['database_table_type']}")
    extra_s = f"（{'；'.join(extra)}）" if extra else ""
    return f"| {indent}{code} | {name} | {typ} |{extra_s} |"

def emit_fields(lines, fields, depth=0):
    for f in fields:
        lines.append(field_row(f, depth))
        if f.get("list_item_fields"):
            lines.append(f"| 　　↳ 列表项字段（{f['field']}） | | | |")
            emit_fields(lines, f["list_item_fields"], depth + 2)

def main():
    m = json.loads(MASTER.read_text(encoding="utf-8"))
    out = []
    out += ["# FM24 编辑器全字段手册（机器提取）", "",
            "> 来源：comp editor.fmf 的 format/ 定义树，24.4.2 版本。",
            "> 与编辑器 UI 对应：`字段代码` 是 XML/数据库里的真实标识，名称为编辑器显示名。",
            ""]
    out += ["## 一、数据库实体字段（format/database/）", ""]
    for fname, tops in sorted(m["entities"].items()):
        for top in tops:
            fields = top.get("fields", [])
            out += [f"### {fname.replace('.xml','')}（记录标识 `{top['id']}`，{len(fields)} 个字段）", "",
                    "| 字段代码 | 名称 | 类型 | 约束 |", "|---|---|---|---|"]
            emit_fields(out, fields)
            out.append("")
    out += ["## 二、顶级文件结构（format.xml）", ""]
    for top in m.get("format_sections") or []:
        out += [f"### 顶级记录 `{top['id']}`", "", "| 字段代码 | 名称 | 类型 | 约束 |", "|---|---|---|---|"]
        emit_fields(out, top.get("fields", []))
        out.append("")
    out += ["## 三、规则组字段（format/rule group/）", ""]
    for fname, tops in sorted(m["rule_groups"].items()):
        for top in tops:
            fields = top.get("fields", [])
            out += [f"### {fname.replace('.xml','')}（记录标识 `{top['id']}`，{len(fields)} 个字段）", "",
                    "| 字段代码 | 名称 | 类型 | 约束 |", "|---|---|---|---|"]
            emit_fields(out, fields)
            out.append("")
    out += ["## 四、枚举表", "",
            "> 值为编辑器资源里定义的显示名；未在此列出的被引用枚举见 master.json meta.enum_refs_unresolved。", ""]
    for code, info in sorted(m["enums"].items()):
        vals = info["values"]
        out.append(f"### `{code}`（{len(vals)} 个值，定义于 {info['file']}）")
        out.append("")
        for v in vals:
            key = v.get("enum") if v.get("enum") is not None else v.get("enum_id")
            name = v.get("name") or "（名称未还原，见 EXE_ENUMS.md）"
            out.append(f"- `{key}` → {name}")
        if not vals:
            out.append("- （无值集：见 EXE_ENUMS.md 的 UNRESOLVED 标注）")
        out.append("")
    doc = ROOT / "reports" / "EDITOR_SCHEMA_FIELDS.md"
    doc.write_text("\n".join(out), encoding="utf-8")
    print(f"[done] {doc} ({len(out)} lines)")

if __name__ == "__main__":
    main()
