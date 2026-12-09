"""Extract the complete FM24 Comp Editor field schema from the extracted
`comp editor` resource pack (format/*.xml).

Outputs:
  reports/editor_schema/master.json      -- full machine-readable schema index
  reports/editor_schema/<group>.json     -- per-file detailed dumps
  reports/EDITOR_SCHEMA.md               -- human-readable summary

Read-only; parses only workspace copies.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "resources_modding" / "comp editor" / "comp editor" / "format"
OUT = ROOT / "reports" / "editor_schema"
sys.stdout.reconfigure(encoding="utf-8")

COMMENT_RE = re.compile(r"\[COMMENT[^\]]*\]")

def clean_text(value):
    """Strip [COMMENT:...] blocks from translation values."""
    if not isinstance(value, str):
        return value
    return COMMENT_RE.sub("", value).strip()

def node_to_dict(elem):
    d = {"_tag": elem.tag}
    d.update(elem.attrib)
    children = [node_to_dict(c) for c in elem]
    if children:
        d["_children"] = children
    text = (elem.text or "").strip()
    if text:
        d["_text"] = text
    return d

def kids(d, tag=None, id_=None):
    out = [c for c in d.get("_children", []) if (tag is None or c["_tag"] == tag)]
    if id_ is not None:
        out = [c for c in out if c.get("id") == id_]
    return out

def first(d, tag=None, id_=None):
    items = kids(d, tag, id_)
    return items[0] if items else None

def flag_value(d, id_):
    """Look up child <flags id="X" value="Y"/> or <flags id="X" value="Y"/>-style."""
    f = first(d, "flags", id_)
    if f is not None:
        return f.get("value")
    return None

def attr_value(d, tag, id_):
    """Look up child <tag id="X" value="Y"/> (string/integer/boolean/...)."""
    e = first(d, tag, id_)
    if e is not None:
        return e.get("value")
    return None

def parse_field(d):
    """Parse one <record> containing a field definition (flags id=field)."""
    code = flag_value(d, "field")
    if code is None:
        return None
    name_raw = attr_value(d, "translation", "name") or attr_value(d, "string", "name")
    hint_raw = attr_value(d, "translation", "hint")
    f = {
        "field": code,
        "name": clean_text(name_raw),
        "type": flag_value(d, "type") or flag_value(d, "fields"),
        "raw_name": name_raw,
    }
    if hint_raw:
        f["hint"] = clean_text(hint_raw)
    # scalar attributes kept verbatim
    keep = ("max_length", "min_value", "max_value", "width", "sort_ascending",
            "default_value", "allow_column_sorting", "is_read_only", "is_optional",
            "is_client_field", "is_language_field", "is_not_copyable",
            "enabled_by_default", "hide_section", "is_section", "is_file",
            "multi_line", "editor_title", "record_info")
    for k in keep:
        v = attr_value(d, "boolean", k) or attr_value(d, "integer", k)
        if v is not None:
            f[k] = v
    # generic capture of ALL boolean policy flags (allow_add/allow_remove/
    # allow_move/debug_only/...). These gate what the editor will actually
    # apply, so none may be dropped.
    for b in kids(d, "boolean"):
        bid = b.get("id")
        if bid and bid not in f:
            f[bid] = b.get("value")
    table_type = flag_value(d, "database_table_type")
    if table_type:
        f["database_table_type"] = table_type
    enum_ref = flag_value(d, "enum_values")
    if enum_ref:
        f["enum_ref"] = enum_ref
    # nested list-item schema
    li = first(d, "record", "list_item")
    if li is not None:
        item_fields = []
        fl = first(li, "list", "fields")
        if fl is not None:
            for sub in kids(fl, "record"):
                sub_f = parse_field(sub)
                if sub_f:
                    item_fields.append(sub_f)
        if item_fields:
            f["list_item_fields"] = item_fields
    # dependencies
    for dep_kind in ("dependencies", "hidden_dependencies"):
        dl = first(d, "list", dep_kind)
        if dl is not None:
            deps = []
            for rec in kids(dl):
                dep = {k: v for k, v in rec.items() if not k.startswith("_")}
                if rec.get("_tag") != "record":
                    dep["_tag"] = rec["_tag"]
                deps.append(dep)
            if deps:
                f[dep_kind] = deps
    return f

def parse_properties_file(path):
    """Parse a format XML -> (top_records, parse_notes)."""
    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        return None, f"parse error: {exc}"
    props = node_to_dict(tree.getroot())
    tops = []
    for rec in kids(props, "record"):
        entry = {"id": rec.get("id"), "fields": []}
        for other in kids(rec):
            if other["_tag"] != "list" or other.get("id") != "fields":
                continue
            for sub in kids(other):
                f = parse_field(sub)
                if f:
                    entry["fields"].append(f)
                else:
                    # nested records that are not field defs (e.g. sub-schemas)
                    entry.setdefault("other_records", []).append(
                        {k: v for k, v in sub.items() if not k.startswith("_")})
        tops.append(entry)
    return tops, None

def parse_enums(path):
    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        return None, f"parse error: {exc}"
    props = node_to_dict(tree.getroot())
    enums = {}
    for rec in kids(props, "record"):
        code = rec.get("id")
        values = []
        ev = first(rec, "list", "enum_values")
        if ev is None:
            continue
        for v in kids(ev, "record"):
            values.append({
                "enum": v.get("enum"),
                "enum_id": v.get("enum_id"),
                "name": clean_text(attr_value(v, "translation", "name") or ""),
            })
        enums[code] = {"file": path.name, "values": values}
    return enums, None

def collect_group(src_dir, recursive=False):
    """Parse every XML in src_dir; return {filename: tops} and error list."""
    result, errors = {}, []
    pattern = src_dir.rglob("*.xml") if recursive else src_dir.glob("*.xml")
    for path in sorted(pattern):
        tops, err = parse_properties_file(path)
        if err:
            errors.append({"file": str(path.relative_to(src_dir)), "error": err})
            continue
        rel = str(path.relative_to(src_dir))
        result[rel] = tops
    return result, errors

def collect_inline_enums(paths):
    """Parse each XML afresh and collect enum tables from the raw element tree.
    A table is a <record> (with id, or a field flag) holding <list id="enum_values">.
    Returns {code: {file, values}}."""
    enums = {}
    for path in paths:
        try:
            root = node_to_dict(ET.parse(path).getroot())
        except ET.ParseError:
            continue
        rel = str(path.relative_to(PACK.parent))
        _scan_enum_records(root, rel, enums)
    return enums

def _scan_enum_records(node, filename, enums):
    """Depth-first scan for records holding enum_values lists."""
    for child in node.get("_children", []):
        if child["_tag"] == "record":
            ev = first(child, "list", "enum_values")
            if ev is not None:
                code = child.get("id") or flag_value(child, "field")
                if code and code not in enums:
                    values = []
                    for v in kids(ev, "record"):
                        values.append({
                            "enum": v.get("enum"),
                            "enum_id": v.get("enum_id"),
                            "name": clean_text(attr_value(v, "translation", "name") or ""),
                        })
                    enums[code] = {"file": filename, "values": values}
        _scan_enum_records(child, filename, enums)

def index_field_codes(groups, category):
    """Build global field-code index: code -> {name,type,locations}."""
    index = {}
    for filename, tops in groups.items():
        for top in tops:
            walk_fields(top.get("fields", []), top.get("id"), filename,
                        category, top.get("id"), index)
    return index

def walk_fields(fields, top_id, filename, category, path, index):
    for f in fields:
        entry = index.setdefault(f["field"], {"name": f.get("name"), "type": f.get("type"),
                                              "locations": set(), "variants": Counter()})
        entry["locations"].add(f"{category}/{filename}#{path}")
        entry["variants"][f.get("type")] += 1
        sub_path = f"{path}.{f['field']}"
        if f.get("list_item_fields"):
            walk_fields(f["list_item_fields"], top_id, filename, category, sub_path, index)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    errors_all = []

    # 1. entity field definitions (format/database/*.xml)
    entities, err = collect_group(PACK / "database")
    errors_all += [{"group": "database", **e} for e in err]
    # 2. entity UI groupings
    database_ui, err = collect_group(PACK / "database ui")
    errors_all += [{"group": "database ui", **e} for e in err]
    # 3. rule group definitions (recursive: includes advanced/, add advanced feature/, database test/)
    rule_files, err = collect_group(PACK / "rule group", recursive=True)
    errors_all += [{"group": "rule group", **e} for e in err]
    # 4. top-level file structure
    fmt_tops, err = parse_properties_file(PACK / "format.xml")
    errors_all += [{"group": "format.xml", **e} for e in ([err] if err else [])]
    # 5. columns / filters / extractor: index which field codes they reference
    aux_categories = {}
    for cat in ("columns", "filters", "extractor"):
        aux, err = collect_group(PACK / cat)
        errors_all += [{"group": cat, **e} for e in err]
        aux_categories[cat] = aux

    # 6. enums: dedicated enums.xml plus every inline enum table in the format tree
    enums, err = parse_enums(PACK / "rule group" / "enums.xml")
    errors_all += [{"group": "enums", **e} for e in ([err] if err else [])]
    inline_enums = collect_inline_enums(sorted((PACK.parent).rglob("*.xml")))
    inline_count = 0
    for code, info in inline_enums.items():
        if code not in enums:
            enums[code] = info
            inline_count += 1

    # 7. resolve enum references used by field definitions
    def collect_enum_refs(fields, refs):
        for f in fields:
            if f.get("enum_ref"):
                refs.add(f["enum_ref"])
            if f.get("list_item_fields"):
                collect_enum_refs(f["list_item_fields"], refs)
    enum_refs = set()
    for _, tops in {**{f"database/{k}": v for k, v in entities.items()},
                    **{f"rule group/{k}": v for k, v in rule_files.items()}}.items():
        for top in tops:
            collect_enum_refs(top.get("fields", []), enum_refs)
    unresolved_enums = sorted(r for r in enum_refs if r not in enums)

    # field index across everything
    field_codes = {}
    field_codes.update(index_field_codes({f"database/{k}": v for k, v in entities.items()}, "database"))
    field_codes.update(index_field_codes({f"rule group/{k}": v for k, v in rule_files.items()}, "rule_group"))
    field_codes.update(index_field_codes({"format.xml": fmt_tops}, "format"))
    for cat, groups in aux_categories.items():
        field_codes.update(index_field_codes({f"{cat}/{k}": v for k, v in groups.items()}, cat))
    for code, entry in field_codes.items():
        entry["locations"] = sorted(entry["locations"])
        entry["variants"] = dict(entry["variants"])

    # entity -> field code list for quick lookup
    entity_summary = {}
    for name, tops in entities.items():
        for top in tops:
            entity_summary[f"{name}#{top['id']}"] = {
                "field_count": len(top.get("fields", [])),
                "codes": [f["field"] for f in top.get("fields", [])],
            }

    master = {
        "meta": {
            "source_pack": "comp editor.fmf (format/ subtree)",
            "game_version": "24.4.2",
            "entities": len(entities),
            "database_ui_files": len(database_ui),
            "rule_group_files": len(rule_files),
            "enum_tables": len(enums or {}),
            "inline_enum_tables": inline_count,
            "enum_refs_total": len(enum_refs),
            "enum_refs_unresolved": unresolved_enums,
            "distinct_field_codes": len(field_codes),
            "parse_errors": errors_all,
        },
        "entities": {k: v for k, v in entities.items()},
        "database_ui": {k: v for k, v in database_ui.items()},
        "rule_groups": {k: v for k, v in rule_files.items()},
        "format_sections": fmt_tops,
        "enums": enums,
        "auxiliary": aux_categories,
        "entity_summary": entity_summary,
        "field_codes": field_codes,
    }
    master_file = OUT / "master.json"
    master_file.write_text(json.dumps(master, indent=1, ensure_ascii=False), encoding="utf-8")

    # per-category dumps for readability
    for key in ("entities", "database_ui", "rule_groups", "enums"):
        if master.get(key):
            (OUT / f"{key.replace(' ', '_')}.json").write_text(
                json.dumps(master[key], indent=1, ensure_ascii=False), encoding="utf-8")

    # markdown summary
    lines = ["# FM24 编辑器字段 Schema 提取报告", "",
             f"- 实体定义文件：{len(entities)} 个（format/database/）",
             f"- 规则组定义文件：{len(rule_files)} 个（format/rule group/）",
             f"- 枚举表：{len(enums or {})} 个",
             f"- 全局去重字段代码：{len(field_codes)} 个",
             f"- 解析错误：{len(errors_all)}", ""]
    lines += ["## 实体字段统计", "",
              "| 文件 | 顶层记录 | 字段数 |", "|---|---|---|"]
    for name, tops in sorted(entities.items()):
        for top in tops:
            lines.append(f"| {name} | `{top['id']}` | {len(top.get('fields', []))} |")
    lines += ["", "## 规则组字段统计", "",
              "| 文件 | 顶层记录 | 字段数 |", "|---|---|---|"]
    for name, tops in sorted(rule_files.items()):
        for top in tops:
            lines.append(f"| {name} | `{top['id']}` | {len(top.get('fields', []))} |")
    lines += ["", "## 枚举表", "", "| 代码 | 值数量 | 示例 |", "|---|---|---|"]
    for code, info in sorted((enums or {}).items()):
        vals = info["values"]
        sample = "; ".join(f"{v['enum']}={v['name']}" for v in vals[:3])
        lines.append(f"| `{code}` | {len(vals)} | {sample} |")
    (ROOT / "reports" / "EDITOR_SCHEMA.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"[done] entities={len(entities)} rule_files={len(rule_files)} "
          f"enums={len(enums or {})} field_codes={len(field_codes)} errors={len(errors_all)}")
    print(f"  master -> {master_file}")

if __name__ == "__main__":
    main()
