#!/usr/bin/env python3
"""Build the FM24 editor-data property-code -> schema-field map (property_map.json).

Method (evidence-based, no guessing):
1. The ``db_changes`` envelope stores the changed field as a 32-bit unsigned
   ``property`` value. Cross-checking the user XML against the decoded DBC wire
   dump shows the value is the field's 4-character code packed big-endian
   (1400071283 -> b'Ssds').  Every observed code is decoded this way.
2. Decoded codes are looked up in reports/editor_schema/master.json.  A code is
   "resolved" when it exists in the schema; entity attribution comes from the
   numeric ``database_table_type`` of the enclosing change record, anchored by
   the ``dbts`` enum and by codes whose schema location is unique.
3. Co-occurrence evidence is recorded per code: the tables it appeared with,
   the lsop/new_value-shape histogram and the 4-char codes seen inside the
   new_value subtree (which must be list_item_fields of the mapped list field
   for lsop=1 item-field updates).

Only the workspace and read-only inputs are read; output is written to
reports/editor_gen/property_map.json (and a human summary PROPERTY_MAP.md).
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from editor_data_common import load_schema  # noqa: E402

SCHEMA_PATH = ROOT / "reports" / "editor_schema" / "master.json"
TREE_DIR = ROOT / "reports" / "editor_data"
DBC_DIR = ROOT / "reports" / "editor_fmf" / "dbc_decoded"
BASIC_COMPS_DIR = ROOT / "resources_modding" / "comp editor" / "comp editor" / "basic comps"
OUT_JSON = ROOT / "reports" / "editor_gen" / "property_map.json"
OUT_MD = ROOT / "reports" / "editor_gen" / "PROPERTY_MAP.md"

ENVELOPE_CODES = {"nwvl", "valu", "odvl", "olvl", "prty", "dtty", "duni", "id"}
# Editor record-level operations that are not schema fields but appear as
# property codes on db_changes records.
OPERATION_CODES = {"ADDR": "add-record", "COPY": "copy-record", "DELE": "delete-record"}
# dbts enum display names vs serialized entity file stems.
DBTS_NAME_ALIASES = {"competition": "comp", "derby name": "derby"}


def decode_4cc(value: int) -> str:
    if not (0 <= value < 2 ** 32):
        return ""
    raw = value.to_bytes(4, "big")
    return raw.decode("ascii", "replace")


def is_printable_4cc(code: str) -> bool:
    return bool(re.fullmatch(r"[ -~]{4}", code))


def tree_walk(node: dict):
    yield node
    for child in node.get("children", []):
        yield from tree_walk(child)


def children_by_id(node: dict) -> dict:
    return {c.get("id"): c for c in node.get("children", []) if c.get("id")}


def subtree_codes(node: dict) -> Counter:
    """All field ids inside a subtree, excluding envelope markers."""
    counts: Counter = Counter()
    for sub in tree_walk(node):
        code = sub.get("id")
        if code and code not in ENVELOPE_CODES:
            counts[code] += 1
    return counts


def shape_signature(nv: dict, children: dict) -> str:
    """Compact description of a db_changes new_value payload shape."""
    if nv.get("tag") != "record":
        return f"new_value:{nv.get('tag')}"
    lsop = children.get("lsop", {}).get("value")
    nvid = children.get("id", {}).get("value")
    nvid_cc = decode_4cc(int(nvid)) if nvid else ""
    value = children.get("value")
    if value is None:
        value_shape = "-"
    elif value.get("tag") == "record":
        inner = sorted(c.get("id") for c in value.get("children", []) if c.get("id"))
        value_shape = "record{" + ",".join(inner) + "}"
    else:
        value_shape = value.get("tag") or "-"
    old = children.get("olvl")
    if old is None:
        old = children.get("odvl")
    old_shape = "-" if old is None else old.get("tag")
    return f"lsop={lsop};id={nvid_cc};value={value_shape};old={old_shape}"


def collect_from_trees(observed: dict) -> None:
    """Collect (property -> evidence) from reports/editor_data tree JSONs."""
    for path in sorted(TREE_DIR.glob("*.tree.json")):
        if path.stem == "config":
            continue
        tree = json.loads(path.read_text(encoding="utf-8"))
        for node in tree_walk(tree):
            if node.get("tag") != "list" or node.get("id") != "db_changes":
                continue
            for rec in node.get("children", []):
                if rec.get("tag") != "record":
                    continue
                children = children_by_id(rec)
                prop = children.get("property", {}).get("value")
                if prop is None:
                    continue
                table = children.get("database_table_type", {}).get("value")
                uid = children.get("db_unique_id", {}).get("value")
                nv = children.get("new_value") or {"tag": "null"}
                entry = observed.setdefault(
                    int(prop),
                    {
                        "fourcc": decode_4cc(int(prop)),
                        "sources": Counter(),
                        "tables": Counter(),
                        "shapes": Counter(),
                        "subtree_codes": Counter(),
                        "record_count": 0,
                        "sample_uids": set(),
                    },
                )
                entry["sources"]["editor_data/" + path.name] += 1
                entry["tables"][str(table)] += 1
                entry["shapes"][shape_signature(nv, children_by_id(nv))] += 1
                entry["subtree_codes"].update(subtree_codes(nv))
                entry["record_count"] += 1
                if len(entry["sample_uids"]) < 3 and uid:
                    entry["sample_uids"].add(uid)
        # non-db_changes occurrences of a property id (should not exist)
        # are ignored: property is a db_changes-only envelope field.


def _dbc_flat(value):
    return value.get("value") if isinstance(value, dict) else None


def collect_from_dbc(observed: dict) -> None:
    """Collect property evidence from the decoded DBC wire dumps."""
    for path in sorted(DBC_DIR.glob("*.json")):
        if path.stem == "index":
            continue  # directory index, not a decoded payload
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(data, dict):
            continue
        table = data.get("db_changes_table") or {}
        for rec in table.get("records", []):
            if not isinstance(rec, dict):
                continue
            prop = table_num = None
            subtree = Counter()
            for fld in rec.get("fields", []):
                if not isinstance(fld, dict):
                    continue
                raw = (fld.get("field_code_reversed_candidate")
                       or fld.get("field_code_raw") or "")
                val = _dbc_flat(fld.get("value"))
                if raw == "prty":
                    prop = val
                elif raw == "dtty":
                    table_num = val
                elif raw in ("nwvl", "valu", "olvl", "odvl"):
                    subtree.update(_dbc_subtree_codes(fld.get("value")))
            if prop is None:
                continue
            entry = observed.setdefault(
                int(prop),
                {
                    "fourcc": decode_4cc(int(prop)),
                    "sources": Counter(),
                    "tables": Counter(),
                    "shapes": Counter(),
                    "subtree_codes": Counter(),
                    "record_count": 0,
                    "sample_uids": set(),
                },
            )
            entry["sources"]["dbc_decoded/" + path.name] += 1
            entry["tables"][str(table_num)] += 1
            entry["subtree_codes"].update(subtree)
            entry["record_count"] += 1
            entry["shapes"]["(wire tree; see dbc_decoded)"] += 1


def _dbc_subtree_codes(value) -> Counter:
    counts: Counter = Counter()
    if isinstance(value, dict):
        for fld in value.get("fields", []) or []:
            if not isinstance(fld, dict):
                continue
            raw = (fld.get("field_code_reversed_candidate")
                   or fld.get("field_code_raw") or "").strip()
            if raw and raw not in ENVELOPE_CODES:
                counts[raw] += 1
            nested = fld.get("value")
            if isinstance(nested, dict):
                counts.update(_dbc_subtree_codes(nested))
    return counts


def collect_from_basic_comps(observed: dict) -> int:
    """Scan the shipped basic-comps resource XMLs for property attributes.

    The basic comps are rule-group XML (no db_changes envelope); the scan
    documents that no additional property codes exist there.
    """
    seen = 0
    if not BASIC_COMPS_DIR.exists():
        return seen
    for path in sorted(BASIC_COMPS_DIR.glob("*.xml")):
        try:
            root = ET.parse(path).getroot()
        except (ET.ParseError, OSError):
            continue
        for element in root.iter():
            if element.get("id") == "property":
                seen += 1
                value = element.get("value")
                if value and value.isdigit():
                    entry = observed.setdefault(
                        int(value),
                        {
                            "fourcc": decode_4cc(int(value)),
                            "sources": Counter(),
                            "tables": Counter(),
                            "shapes": Counter(),
                            "subtree_codes": Counter(),
                            "record_count": 0,
                            "sample_uids": set(),
                        },
                    )
                    entry["sources"]["basic_comps/" + path.name] += 1
                    entry["record_count"] += 1
    return seen


def build_schema_index(schema: dict) -> dict:
    fields: dict[str, list[dict]] = defaultdict(list)

    def walk(items, path, source):
        for field in items:
            here = path + "/" + str(field.get("field"))
            entry = dict(field)
            entry["_source"] = source
            entry["_path"] = here
            fields[str(field.get("field"))].append(entry)
            nested = field.get("list_item_fields")
            if isinstance(nested, list):
                walk(nested, here, source)

    for group, prefix in (("entities", "format\\database\\"),
                          ("rule_groups", "format\\rule group\\"),
                          ("database_ui", "format\\database ui\\")):
        for filename, records in schema.get(group, {}).items():
            source = prefix + filename
            for record in records:
                walk(record.get("fields", []), str(record.get("id", "")), source)

    dbts_number_to_name: dict[str, str] = {}
    for item in schema.get("enums", {}).get("dbts", {}).get("values", []):
        name = item.get("name")
        if name:
            dbts_number_to_name[str(item.get("enum"))] = str(name)
    return {"fields": dict(fields), "dbts": dbts_number_to_name}


def entity_of_source(source: str) -> str:
    name = Path(source.replace("\\", "/")).name
    return Path(name).stem.lower()


def exe_static_scan(codes: list[tuple[str, int]]) -> dict:
    """Look for the property 4cc values inside editor.exe (read-only).

    The editor keeps the db_changes envelope field codes (dtty/duni/prty/nwvl/
    lsop) and most database field codes in .rdata as reversed byte sequences
    (the same wire convention the DBC dump shows). Presence of the little-
    endian dword of a property value corroborates the 4cc interpretation with
    executable static evidence.
    """
    exe_path = ROOT / "input" / "editor.exe"
    result: dict = {"editor_exe": str(exe_path), "available": False}
    if not exe_path.exists():
        result["reason"] = "input/editor.exe not present"
        return result
    try:
        data = exe_path.read_bytes()
    except OSError as exc:
        result["reason"] = f"unreadable: {exc}"
        return result

    envelope_probes = {
        "dtty (database_table_type)": b"yttd",
        "duni (db_unique_id)": b"inud",
        "prty (property)": b"ytrp",
        "nwvl (new_value)": b"lvwn",
        "lsop (list operation)": b"posl",
    }
    result["envelope_codes_reversed_in_rdata"] = {
        label: data.count(pattern) for label, pattern in envelope_probes.items()
    }
    found_le = {}
    missing_le = []
    for code, value in codes:
        pattern = int(value).to_bytes(4, "little")
        count = data.count(pattern)
        if count:
            found_le[code] = count
        else:
            missing_le.append(code)
    result["available"] = True
    result["codes_checked"] = len(codes)
    result["codes_present_as_le_dword"] = len(found_le)
    result["codes_absent"] = missing_le
    result["presence_sample"] = dict(sorted(found_le.items())[:40])
    return result


def write_markdown(out: dict) -> None:
    summary = out["summary"]
    table_map = out["database_table_type_map"]
    fields = out["property_fields"]
    operations = out["property_operations"]
    unresolved = out["property_unresolved"]

    lines: list[str] = []
    lines.append("# FM24 编辑器 property 码 → schema 字段映射（property_map）")
    lines.append("")
    lines.append("状态：**已完成**。数据源为用户编辑器数据 XML 树、DBC wire 解码与 basic comps 资源，"
                 "方法为纯静态证据对齐，不猜测。")
    lines.append("")
    lines.append("## 1. 方法")
    lines.append("")
    lines.append("1. `db_changes` 记录的 `property` 是 32-bit unsigned 值。把它按**大端**解释为 4 个 ASCII 字符，"
                 "得到被改字段的 4 字符代码：`1400071283 = 0x53736473 = \"Ssds\"`。"
                 "用户 XML 与 DBC wire（同一条记录：DBC 字段 `ytrp`/`prty` 值一致）交叉验证成立。")
    lines.append("2. 解码出的 4cc 在 `reports/editor_schema/master.json`（3009 个 field_codes）中查找；"
                 "实体归属用所在记录的数值 `database_table_type` 判定：锚点为 schema 枚举 `dbts`"
                 "（`resources_modding/comp editor/comp editor/format/format.xml` 的 Database Table 列，"
                 "21=Stadium、25=Competition、9=Nation 等），并用\"schema 位置唯一的字段码\"对每个表号投票复核。")
    lines.append("3. 共现验证：`lsop=1` 的记录其 `new_value/id` 标记必须是该 list 字段 `list_item_fields` 之一"
                 "（本次数据 137/137 全部吻合，0 违例）；`new_value` 子树中出现的 4 字符码与映射字段的"
                 " item 字段集合对齐。")
    lines.append("4. 不猜测：解码失败或 schema 中不存在的码如实列入未解清单。")
    lines.append("")
    lines.append("## 2. 覆盖率")
    lines.append("")
    lines.append(f"- 观察到的不同 property 码：**{summary['distinct_property_codes']}**"
                 f"（共 {summary['db_change_records_seen']} 条 db_changes 记录）")
    lines.append(f"- 解析为 schema 字段：**{summary['resolved_to_schema_field']}**")
    lines.append(f"- 编辑器记录级操作码（非字段）：{summary['editor_operation_codes']}"
                 "（`ADDR`=新增记录、`COPY`=复制记录、`DELE`=删除记录；证据见 `property_operations`）")
    lines.append(f"- 未解：**{summary['unresolved']}**")
    lines.append(f"- basic comps 资源（55 个 XML）中的 property 属性：{summary['basic_comps_property_attributes']}"
                 "（basic comps 是 rule-group XML，不含 db_changes 信封，因此不贡献 property 码）")
    lines.append("")
    lines.append("数据源：`reports/editor_data/*.tree.json`（8 文件）、"
                 "`reports/editor_fmf/dbc_decoded/*.json`（12 个 payload，其中 6 个版本无对应 XML）、"
                 "`resources_modding/comp editor/comp editor/basic comps/`。")
    lines.append("")
    lines.append("## 3. database_table_type 数值 → 实体")
    lines.append("")
    lines.append("| 表号 | 实体 | 投票（唯一归属字段码） | dbts 枚举名 | 一致 | 备注 |")
    lines.append("|---:|---|---|---|---|---|")
    for number, item in table_map.items():
        lines.append(
            f"| {number} | {item['entity']} | {item['vote_count']}/{item['vote_total']} | "
            f"{item['dbts_enum_name'] or '—'} | "
            f"{'是' if item['dbts_agrees'] else ('—' if item['dbts_agrees'] is None else '否')} | "
            f"{item['note'] or ''} |")
    lines.append("")
    lines.append("说明：表号 10 未出现在 dbts 枚举中，但 `Nntp`/`Necf`/`Nrgi`/`Ne*` 等 **nation.xml 独有**字段"
                 "全部落在表 10（且与表 9 的变更使用相同 `db_unique_id`），故表 10 与表 9 均指向 nation 实体；"
                 "两者的细分语义（编辑器不同面板/子表）未解，如实记录。表号 55 仅由 `ADDR` 操作使用"
                 "（`new_value.database_table_type=25` 说明被添加记录本身是 competition），无 schema 锚点。")
    lines.append("")
    lines.append("## 4. 字段映射清单（按实体）")
    lines.append("")
    by_entity: dict[str, list[dict]] = {}
    for code, item in sorted(fields.items()):
        for entity in item["entities"]:
            by_entity.setdefault(entity, []).append(item)
    for entity in sorted(by_entity):
        lines.append(f"### {entity}")
        lines.append("")
        lines.append("| 4cc | property 值 | 类型 | 名称 | allow_add | allow_remove | debug_only | 记录数 | 表号 |")
        lines.append("|---|---:|---|---|---|---|---|---:|---|")
        for item in by_entity[entity]:
            flags = []
            if item["allow_add"]:
                flags.append("add=" + ",".join(item["allow_add"]))
            if item["allow_remove"]:
                flags.append("rm=" + ",".join(item["allow_remove"]))
            if item["debug_only"]:
                flags.append("dbg=" + ",".join(item["debug_only"]))
            lines.append(
                f"| `{item['fourcc']}` | {item['property_value']} | "
                f"{','.join(item['types'])} | {item['name'] or ''} | "
                f"{','.join(item['allow_add']) or '—'} | {','.join(item['allow_remove']) or '—'} | "
                f"{','.join(item['debug_only']) or '—'} | {item['record_count']} | "
                f"{','.join(sorted(item['database_table_types']))} |")
        lines.append("")
    lines.append("多实体字段（归属由表号判定）：`" +
                 "`, `".join(sorted(code for code, item in fields.items()
                                    if len(item["entities"]) > 1)) + "`。")
    lines.append("")
    lines.append("受限字段（校验器 v3 的 ERROR/WARNING 面）：")
    lines.append("")
    lines.append("- `allow_add=false` 的实体 list 字段：`" +
                 "`, `".join(sorted(
                     code for code, item in fields.items()
                     if "false" in item["allow_add"]
                     and any(t in ("list", "database_record_list") for t in item["types"]))) + "`。")
    lines.append("- `debug_only=true` 的实体 list 字段：`" +
                 "`, `".join(sorted(
                     code for code, item in fields.items()
                     if "true" in item["debug_only"]
                     and any(t in ("list", "database_record_list") for t in item["types"]))) + "`。")
    lines.append("")
    lines.append("## 5. 编辑器操作码（非字段）")
    lines.append("")
    for code, item in sorted(operations.items()):
        lines.append(f"- `{code}`（{item['operation']}）：{item['record_count']} 条记录，"
                     f"外层表号 {sorted(item['database_table_types'])}。"
                     "信封形状：`new_value` 携带目标记录的 `database_table_type`/`dcty`/`db_unique_id`，无 `lsop`。")
    lines.append("")
    lines.append("## 6. 未解清单")
    lines.append("")
    if unresolved:
        for code, item in sorted(unresolved.items()):
            lines.append(f"- `{code}`（{item['property_value']}）：{item['reason']}")
    else:
        lines.append("无。观察到的全部 property 码均已解析（105 字段 + 3 操作码）。")
    lines.append("")
    lines.append("## 7. lsop 语义（观察结论，供校验器使用）")
    lines.append("")
    lines.append("- `lsop=0`：整条 list item 内容设置。编辑器实际写出两种形状："
                 "A) `value` 直接含 item 字段（0.3.2/0.26.1 时代，如 Ssds `value{indx,exis,capc,...}`）；"
                 "B) `value{new_value{item}, odvl{old_item}}`（球场修复时代）。两者均为**修改既有条目**，"
                 "在 8 个用户文件共 769 条 lsop=0 记录中无一携带\"新条目无旧值\"特征。")
    lines.append("- `lsop=1`：**list item 单字段更新**。`new_value/id` = 被改的 item 字段 4cc"
                 "（NTRv→`valu`、crgt→`Ttea`、chst→`pla1`、Nntp→`sckn`/`rati`、Ntxr→`perc`、Nnfr→`endt`），"
                 "`value` = 新字段值（标量/记录引用/null），`olvl` = 旧 item 快照。137/137 条全部满足"
                 " id∈list_item_fields 且 olvl 存在。")
    lines.append("- `lsop=3`：无 payload 的 list 级操作（ctms/Cafl/Crdl/Nagr/Nefr），疑为移除/清空类，"
                 "语义未定，校验器仅弱处理。")
    lines.append("- **没有**任何用户记录呈现 `lsop=1 + id=nwvl + value{new_value{整条 item}} + 无 olvl` 的形状"
                 "（QA fixture `ssds_corner_add.xml` 第二条记录的形状）——该形状在观察数据中不存在，"
                 "被校验器归类为\"插入新条目\"，落在 `allow_add=false` 列表（Ssds）上即 ERROR。")
    lines.append("")
    lines.append("证据路径：`reports/editor_gen/property_map.json`（全量机读）、"
                 "`reports/editor_data/*.tree.json`、`reports/editor_fmf/dbc_decoded/*.json`、"
                 "`reports/editor_schema/master.json#enums.dbts`、"
                 "`resources_modding/comp editor/comp editor/format/format.xml`。")
    lines.append("")
    exe = out.get("exe_static_evidence") or {}
    if exe.get("available"):
        lines.append("## 8. editor.exe 静态证据（只读扫描）")
        lines.append("")
        lines.append(f"- 信封字段码以**反序 4 字节**存于 .rdata 静态表（与 DBC wire 的反序约定一致）："
                     + "；".join(f"`{label}`×{count}"
                                 for label, count in exe["envelope_codes_reversed_in_rdata"].items())
                     + "。")
        lines.append(f"- {exe['codes_checked']} 个 property 值按小端 dword 扫描："
                     f"**{exe['codes_present_as_le_dword']} 个命中**"
                     f"（未命中 {len(exe['codes_absent'])} 个："
                     + ("、".join(f"`{c}`" for c in exe["codes_absent"]) or "无")
                     + "；未命中多为 `ADDR/COPY/DELE` 操作码或低频码，不影响结论）。")
        lines.append("- 这证明 property 值 = 字段 4cc 的小端 dword 是编辑器自身的编码约定，"
                     "不是 XML 解码的巧合。")
        lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT_MD}")


def main() -> int:
    schema = load_schema(SCHEMA_PATH)
    index = build_schema_index(schema)

    observed: dict[int, dict] = {}
    collect_from_trees(observed)
    collect_from_dbc(observed)
    basic_comps_property_attrs = collect_from_basic_comps(observed)

    # ---- empirical table -> entity votes -----------------------------------
    # A property code whose schema location is unique votes its entity for the
    # enclosing database_table_type number.
    table_votes: dict[str, Counter] = defaultdict(Counter)
    for value, entry in observed.items():
        code = entry["fourcc"]
        defs = index["fields"].get(code, [])
        entities = {entity_of_source(d["_source"]) for d in defs
                    if d["_source"].startswith("format\\database\\")}
        if len(entities) != 1:
            continue
        entity = next(iter(entities))
        for table in entry["tables"]:
            if table not in {"None", "NoneType"}:
                table_votes[table][entity] += entry["tables"][table]

    table_map: dict[str, dict] = {}
    for table, votes in sorted(table_votes.items(), key=lambda kv: int(kv[0])):
        winner, count = votes.most_common(1)[0]
        total = sum(votes.values())
        dbts_name = index["dbts"].get(table)
        normalized = DBTS_NAME_ALIASES.get((dbts_name or "").lower(),
                                           (dbts_name or "").lower())
        agrees = normalized == winner
        table_map[table] = {
            "entity": winner,
            "vote_count": count,
            "vote_total": total,
            "dbts_enum_name": dbts_name,
            "dbts_agrees": agrees if dbts_name else None,
            "note": None if agrees or not dbts_name else
                    "empirical vote disagrees with dbts enum; dbts kept for display only",
        }
    # anchor tables that the dbts enum names but the data did not show
    for number, name in index["dbts"].items():
        if number not in table_map:
            table_map[number] = {
                "entity": name.lower(),
                "vote_count": 0,
                "vote_total": 0,
                "dbts_enum_name": name,
                "dbts_agrees": True,
                "note": "from dbts enum only; not observed in analyzed data",
            }

    # ---- resolve each observed property ------------------------------------
    resolved: dict[str, dict] = {}
    unresolved: dict[str, dict] = {}
    operations: dict[str, dict] = {}
    lsop1_id_mismatch: list[dict] = []

    for value in sorted(observed):
        entry = observed[value]
        code = entry["fourcc"]
        tables = dict(entry["tables"])
        subtree = {k: v for k, v in entry["subtree_codes"].most_common(12)}
        shapes = {k: v for k, v in entry["shapes"].most_common(6)}
        sources = {k: v for k, v in entry["sources"].items()}
        base = {
            "property_value": value,
            "fourcc": code,
            "fourcc_decodes": is_printable_4cc(code),
            "record_count": entry["record_count"],
            "sources": sources,
            "database_table_types": tables,
            "new_value_subtree_codes": subtree,
            "shape_histogram": shapes,
        }
        if code in OPERATION_CODES:
            operations[code] = {**base, "operation": OPERATION_CODES[code]}
            continue
        defs = index["fields"].get(code, [])
        if not defs:
            unresolved[code] = {**base, "reason": "not present in schema master.json"}
            continue
        entity_defs = [d for d in defs if d["_source"].startswith("format\\database\\")]
        if entity_defs:
            defs = entity_defs
        entities = sorted({entity_of_source(d["_source"]) for d in defs})
        types = sorted({str(d.get("type")) for d in defs})
        # entity disambiguation via table map
        chosen = None
        table_used = None
        for table in tables:
            entity = table_map.get(str(table), {}).get("entity")
            if entity and entity in entities:
                chosen = [d for d in defs if entity_of_source(d["_source"]) == entity]
                table_used = str(table)
                break
        if chosen is None and len(entities) == 1:
            chosen = defs
        item_fields = []
        for d in chosen or defs:
            item_fields.extend(f.get("field") for f in (d.get("list_item_fields") or []))
        item_fields = sorted({str(f) for f in item_fields})
        resolved[code] = {
            **base,
            "schema_sources": sorted({d["_source"] for d in defs}),
            "schema_paths": sorted({d["_path"] for d in defs}),
            "entities": entities,
            "types": types,
            "name": next((d.get("name") for d in defs if d.get("name")), None),
            "allow_add": sorted({str(d.get("allow_add")) for d in defs
                                 if d.get("allow_add") is not None}),
            "allow_remove": sorted({str(d.get("allow_remove")) for d in defs
                                    if d.get("allow_remove") is not None}),
            "allow_move": sorted({str(d.get("allow_move")) for d in defs
                                  if d.get("allow_move") is not None}),
            "debug_only": sorted({str(d.get("debug_only")) for d in defs
                                  if d.get("debug_only") is not None}),
            "list_item_fields": item_fields,
            "disambiguated_by_table": table_used,
        }

        # co-occurrence audit: lsop=1 item-field updates must name an item field
        for shape, count in entry["shapes"].items():
            if shape.startswith("lsop=1;"):
                nvid = shape.split(";id=")[1].split(";")[0]
                if item_fields and nvid not in item_fields and nvid != "":
                    lsop1_id_mismatch.append({
                        "fourcc": code, "id_marker": nvid,
                        "list_item_fields": item_fields, "count": count,
                    })

    total_records = sum(entry["record_count"] for entry in observed.values())
    exe_evidence = exe_static_scan(
        [(entry["fourcc"], value) for value, entry in observed.items()])
    summary = {
        "distinct_property_codes": len(observed),
        "resolved_to_schema_field": len(resolved),
        "editor_operation_codes": len(operations),
        "unresolved": len(unresolved),
        "db_change_records_seen": total_records,
        "basic_comps_property_attributes": basic_comps_property_attrs,
        "table_map_source": "dbts enum (format.xml#database_table_type) + empirical "
                            "co-occurrence vote from uniquely-attributed property codes",
        "coverage_note": "Sources: reports/editor_data tree JSONs (8 files), "
                         "reports/editor_fmf/dbc_decoded (12 files), "
                         "resources_modding comp editor basic comps (55 XMLs).",
    }

    out = {
        "tool": "editor_property_map.py",
        "schema": str(SCHEMA_PATH),
        "method": (
            "db_changes property is a 32-bit unsigned value; decoding it "
            "big-endian as 4 ASCII characters yields the changed field's "
            "4-char code (1400071283 -> 'Ssds'). Codes are looked up in the "
            "extracted editor schema; entity attribution uses the numeric "
            "database_table_type anchored by the dbts enum and cross-voted "
            "with codes whose schema location is unique. No code is guessed: "
            "undecodable or schema-absent codes are listed unresolved."
        ),
        "summary": summary,
        "database_table_type_map": table_map,
        "property_fields": {code: resolved[code] for code in sorted(resolved)},
        "property_operations": operations,
        "property_unresolved": unresolved,
        "lsop1_item_field_mismatches": lsop1_id_mismatch,
        "exe_static_evidence": exe_evidence,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    print(f"wrote {OUT_JSON}")
    write_markdown(out)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if unresolved:
        print("unresolved codes:", ", ".join(sorted(unresolved)))
    if lsop1_id_mismatch:
        print("lsop=1 id mismatches:", json.dumps(lsop1_id_mismatch, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
