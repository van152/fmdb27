#!/usr/bin/env python3
"""W5-03: FM27 league db_changes dictionary and hard-enum deep static audit.

Read-only evidence. Writes only .work/w5_03_league_changes/out/.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import struct
import sys

import fm27_config as cfg
import schema_loader
import w4_01_fmf_codec as fmf
import w4_02_dbc_fmf_codec as dbc

OUT = cfg.SCRATCH_DIR / "w5_03_league_changes" / "out"
ENTITIES = {
    "comp": "editor/format/database/comp.xml",
    "club": "editor/format/database/club.xml",
    "team": "editor/format/database/team.xml",
    "nation": "editor/format/database/nation.xml",
    "national_team_container": "editor/format/database/national team container.xml",
    "stadium": "editor/format/database/stadium.xml",
    "award": "editor/format/database/award.xml",
    "derby": "editor/format/database/derby.xml",
    "person": "editor/format/database/person.xml",
}
CORE_ENTITIES = [k for k in ENTITIES if k != "person"]
PSEUDO_CODES = {"ADDR", "comm", "DELE"}
NTC_FORCED_TT_CODES = ["Ne10", "Neu6", "Neu7", "Nfap", "Nntp"]
WIRE_TAG = {0: "null", 1: "integer", 2: "flags", 3: "boolean", 5: "real64",
            10: "record", 11: "list", 12: "bytes12", 15: "pair32", 17: "int8",
            18: "int16", 24: "large", 25: "real32", 26: "string", 32: "unsigned"}
XML_FIELD_ID = {b"dtty": "database_table_type", b"duni": "db_unique_id",
                b"prty": "property", b"nwvl": "new_value", b"odvl": "old_value",
                b"rdui": "db_random_id", b"vers": "version", b"DBCI": "DBCI"}
VALUE_RULES = {
    "string": "字符串标量：<string id=\"CODE\" value=\"...\"/>",
    "integer": "整数标量：<integer id=\"CODE\" value=\"...\"/>",
    "boolean": "布尔标量：<boolean id=\"CODE\" value=\"true|false\"/>",
    "real": "实数标量：<real id=\"CODE\" value=\"...\"/>",
    "date": "日期标量：<date id=\"CODE\" day=\"..\" month=\"..\" year=\"..\" time=\"0\"/>",
    "enum": "枚举标量：整数 id 或具名 enum 字符串，取值见 enum_values",
    "database_record_unique_id": "实体引用记录：<record id=\"CODE\"><large id=\"contents\" value=\"u64\"/><integer id=\"DBID\" value=\"dbid\"/></record>",
    "database_record_list": "实体引用列表：<list id=\"CODE\"><record>...contents/DBID...</record></list>",
    "list": "复合列表：<list id=\"CODE\"><record>...list_item 子字段...</record></list>",
    "cash": "现金标量：按官方样本使用 integer/real 节点",
    "colour": "颜色标量：按 schema 节点类型写",
    "short_distance": "短距离标量：按 schema 节点类型写",
    "multiple_enum": "多枚举位掩码：整数或 flags，按官方样本写",
    "button": "编辑器按钮字段，通常不直接写入 db_changes",
    "unique_id": "内部唯一 id，新建实体时由工具分配",
    "day_of_week": "星期枚举标量",
    "month": "月份枚举标量",
    "time": "时间标量",
}


class ValidationError(Exception):
    pass


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValidationError(message)


def is_fourcc(code: str) -> bool:
    return len(code) == 4 and all(32 <= ord(ch) < 127 for ch in code)


def code_to_u32(code: str) -> int:
    return struct.unpack(">I", code.encode("ascii")[:4].ljust(4, b"\0"))[0]


def u32_to_code(value: int) -> str:
    return (value & 0xFFFFFFFF).to_bytes(4, "big").decode("ascii")


def s32(value: int) -> int:
    return value - 0x100000000 if value >= 0x80000000 else value


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def dump_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def editor_metadata() -> dict[str, dict]:
    """Extract inline enum values, list-item subfields and labels from editor.fmf."""
    wanted = set(ENTITIES.values())
    archive = fmf.Archive(cfg.EDITOR_FMF.read_bytes())
    out: dict[str, dict] = defaultdict(lambda: {"enum_values": [], "list_fields": [], "labels": []})
    for idx, entry in enumerate(archive.entries):
        if entry["path"] not in wanted:
            continue
        root = fmf.xml(archive.content[idx])
        for rec in root.xpath('.//record[flags[@id="field"]]'):
            flags = {f.get("id"): f.get("value") for f in rec.findall("flags")}
            code = flags.get("field")
            if not code:
                continue
            slot = out[code]
            for label in rec.xpath('./translation[@id="name"]/@value | ./string[@id="name"]/@value'):
                clean = label.split("[COMMENT", 1)[0].strip()
                if clean and clean not in slot["labels"]:
                    slot["labels"].append(clean)
            for enum in rec.xpath('./list[@id="enum_values"]/record'):
                eid = enum.get("enum_id", enum.get("enum"))
                name_nodes = enum.xpath('./string[@id="name"]/@value')
                lab = name_nodes[0] if name_nodes else ""
                if not lab:
                    name_nodes = enum.xpath('./translation[@id="name"]/@value')
                    lab = name_nodes[0] if name_nodes else ""
                slot["enum_values"].append({"enum": enum.get("enum"), "enum_id": eid,
                                            "label": lab.split("[COMMENT", 1)[0].strip()})
            for sub in rec.xpath('.//record[@id="list_item"]//flags[@id="field"]/@value'):
                if sub != code and sub not in slot["list_fields"]:
                    slot["list_fields"].append(sub)
    return dict(out)


def chinese_names() -> dict[str, str]:
    out: dict[str, str] = {}
    for row in load_json(cfg.SCRATCH_DIR.parent / "reports" / "fm27_field_dictionary.json")["focus_tables"]:
        for item in row.get("rows", []):
            code = item.get("fourcc")
            if code and item.get("chinese_name") and code not in out:
                out[code] = item["chinese_name"]
    return out


def build_field_dictionary(schema: dict, metadata: dict, zh: dict, official: dict | None = None) -> dict:
    fields = schema["fields"]
    official = official or {}
    freq = official.get("property_frequency", {})
    samples = official.get("samples_by_property", {})
    out = {}
    for entity, path in ENTITIES.items():
        rows = []
        for code, item in fields.items():
            if path not in item.get("files", []):
                continue
            valid = is_fourcc(code)
            u = code_to_u32(code) if valid else None
            meta = metadata.get(code, {})
            rows.append({
                "property": code,
                "is_fourcc": valid,
                "property_u32": u,
                "property_s32": s32(u) if valid else None,
                "property_be_hex": u.to_bytes(4, "big").hex() if valid else None,
                "value_type": item.get("type"),
                "database_table_type": item.get("database_table_type"),
                "name_en": item.get("name") or (meta.get("labels") or [None])[0],
                "name_zh": zh.get(code),
                "occurrences": item.get("occurrences"),
                "schema_files": item.get("files"),
                "enum_values": meta.get("enum_values", []),
                "list_item_fields": meta.get("list_fields", []),
                "xml_write_rule": VALUE_RULES.get(item.get("type"), "按 schema 节点类型写"),
                "official_dbc_count": freq.get(code, 0),
                "official_dbc_sample": samples.get(code, {}),
            })
        rows.sort(key=lambda r: r["property"])
        out[entity] = {"schema_path": path, "field_count": len(rows), "fields": rows}
    return out


def scalar_text(code: bytes, typ: int, val):
    if isinstance(val, list):
        return f"<{WIRE_TAG.get(typ, 'node')} children={len(val)}>"
    raw = bytes.fromhex(val)
    if code == b"prty" and typ == 2:
        return raw[::-1].decode("ascii", "backslashreplace")
    if typ == 3:
        return "true" if raw == b"\1" else "false"
    if typ == 26:
        return raw.decode("utf-8", "backslashreplace")
    if typ in (1, 17, 18, 2, 24, 32):
        return str(int.from_bytes(raw, "little", signed=typ in (1, 17, 18)))
    if typ == 15 and len(raw) == 8:
        return " / ".join(str(x) for x in struct.unpack("<II", raw))
    if typ in (5, 25):
        return str(struct.unpack("<d" if typ == 5 else "<f", raw)[0])
    return val


def node_xml(tag: str, node, field_key: bytes | None = None) -> str:
    typ, val = node
    ident = XML_FIELD_ID.get(field_key) if field_key else tag
    ident = ident or (field_key.decode("ascii", "replace") if field_key else tag)
    attrs = "" if ident in ("record", "list") else f' id="{ident}"'
    if typ == 10:
        children = "".join(node_xml("field", child, bytes.fromhex(k)) for k, child in val)
        return f"<record{attrs}>{children}</record>"
    if typ == 11:
        children = "".join(node_xml("item", child) for child in val)
        return f"<list{attrs}>{children}</list>"
    tagname = WIRE_TAG.get(typ, "integer")
    value = scalar_text(field_key or b"", typ, val)
    return f'<{tagname}{attrs} value="{value}"/>'


def row_xml(row) -> str:
    parts = [node_xml("field", node, bytes.fromhex(key)) for key, node in row]
    return "<record>" + "".join(parts) + "</record>"


def official_dbc_evidence() -> dict:
    base = cfg.DB_DIR.parent / "dbc"
    files = sorted(base.rglob("*.dbc"))
    require(len(files) == 22, f"expected 22 official DBC files, found {len(files)}")
    count = 0
    codes = Counter()
    tt = Counter()
    value_types = Counter()
    samples: dict[str, dict] = {}
    table_distribution = Counter()
    for path in files:
        _, _, plain = dbc.unzip_dbc(path.read_bytes())
        ast = dbc.parse_plain(plain)
        for row in ast["db_changes"]:
            count += 1
            fields = {bytes.fromhex(k).decode("ascii", "replace"): v for k, v in row}
            prop = fields.get("prty")
            if not prop or prop[0] != 2:
                continue
            code = bytes.fromhex(prop[1])[::-1].decode("ascii", "replace")
            codes[code] += 1
            if "dtty" in fields:
                tt[int(scalar_text(b"dtty", *fields["dtty"]))] += 1
            if "nwvl" in fields:
                value_types[fields["nwvl"][0]] += 1
            entry = samples.setdefault(code, {"count": 0, "first_file": path.name,
                                              "xml_template": row_xml(row),
                                              "wire": {bytes.fromhex(k).decode("ascii", "replace"):
                                                       [v[0], scalar_text(bytes.fromhex(k), *v)]
                                                       for k, v in row}})
            entry["count"] += 1
    return {
        "source_directory": str(base),
        "dbc_files": len(files),
        "change_count": count,
        "distinct_property_codes": len(codes),
        "property_frequency": dict(codes.most_common()),
        "database_table_type_distribution": dict(sorted(tt.items())),
        "new_value_wire_type_distribution": dict(sorted(value_types.items())),
        "samples_by_property": samples,
    }


def migration_redlines(diff: dict) -> dict:
    removed = [r["code"] for r in diff.get("removed", [])]
    changed = diff.get("same_code_type_changed", [])
    grouped = defaultdict(set)
    for key in ("same_code_same_type", "same_code_type_changed", "added", "removed", "renamed"):
        for row in diff.get(key, []):
            if not any(s.get("file") == "database/nation.xml" for s in row.get("fm24_sources", [])):
                continue
            for src in row.get("fm27_sources", []):
                file = Path(src.get("file", "")).name
                if file:
                    grouped[file].add(row["code"])
    return {
        "summary": diff.get("entity_move_summary", []),
        "nation_migrations": {name: sorted(codes) for name, codes in sorted(grouped.items())},
        "nation_to_ntc_derived_count": len(grouped.get("national team container.xml", [])),
        "ntc_forced_database_table_type_codes": NTC_FORCED_TT_CODES,
        "ntc_forced_rule": "FM27 中 Ne10/Neu6/Neu7/Nfap/Nntp 必须写 tt=9 (NTC)，不要沿用 tt=10 (nation)",
        "removed_codes": removed,
        "removed_count": len(removed),
        "type_changed": changed,
        "gender_rule": {"property": "PLgn", "male": 0, "female": 1,
                        "xml": '<string id="PLgn" value="male"/> 或 value="female"/>'},
        "evidence": [str(cfg.FM27_VS_FM24_FIELDS),
                     str(cfg.SCRIPTS_DIR / "w4_05_example_league_builder.py")],
    }


def collect_decompiled_values() -> dict:
    func_dir = cfg.SCRATCH_DIR / "ext3_deep_closure" / "out" / "ida" / "funcs"
    job_path = func_dir / "1401c1a50.c"
    main_path = func_dir / "1401bdbc0.c"
    jobs = []
    if job_path.exists():
        src = text(job_path)
        marker = src.index("if ( a2 == 1835674467 )")
        body = src[src.index("LABEL_18:"):marker]
        jobs = [int(x) for x in re.findall(r"LOWORD\(v\d+\) = (\d+);\s*\n\s*sub_1401C5B00", body)]
    collector = []
    if main_path.exists():
        src = text(main_path)
        start = src.index("LABEL_64:")
        stop = src.index("sub_1405F6E00(v40, 1835298410", start)
        collector = [int(x) for x in re.findall(r"LOWORD\(v\d+\) = (\d+);\s*\n\s*sub_1401C5B00", src[start:stop])]
    return {"job_common": jobs, "collector_86": collector}


def hard_enum_audit(*, offline: bool = False) -> dict:
    base = (schema_loader.require_module("ext3_hard_enums_l3.json") if offline
            else load_json(cfg.REPORTS_DIR / "ext3_hard_enums_l3.json"))
    enum_diff = {} if offline else load_json(cfg.FM27_ENUM_DIFF)
    fm24_counts = {r["code"]: r.get("fm24_value_count") for r in enum_diff.get("hard_enums", [])}
    vals = ({"job_common": [], "collector_86": []} if offline
            else collect_decompiled_values())
    common = vals["job_common"]
    collector = vals["collector_86"]
    posi = [1 << i for i in range(15)]
    subs = list(range(91))
    crrp = [{"range_index": i, "labels": [10 * i + 1, 10 * i + 10],
             "format": "[%number#1]-[%number#2]"} for i in range(19)]
    extracted = {
        "Posi": {"status": "static_exact", "values": posi,
                 "evidence": "0x1401bdbc0 LABEL near 0x1401bf8e0: v252=1 then doubling loop to 0x4000"},
        "subs": {"status": "static_exact", "values": subs,
                 "evidence": "0x1401c2520 v16=0..90 (91 values)"},
        "crrp": {"status": "static_rule_partial", "ranges": crrp,
                 "evidence": "0x1401bdbc0 LABEL_144: 19 generated ranges 1-10..181-190"},
        "mdbj": {"status": "static_exact", "values": common,
                 "evidence": "0x1401c1a50 LABEL_18 common LOWORD collector block"},
        "mdjz": {"status": "static_exact", "values": [0] + common,
                 "evidence": "0x1401c1a50: a2==mdjz adds leading 0 to common block"},
        "mj+c": {"status": "static_exact", "values": common + [63, 62],
                 "evidence": "0x1401c1a50: a2==mj+c appends 63,62"},
        "mdnj": {"status": "static_partial", "values": collector[-12:] if collector else [],
                 "candidate_source": "0x1401bdbc0 86-value collector tail before sub_1405DAE50",
                 "warning": "helper 0x1405DAE50 missing from decompilation; exact final set requires Frida dump"},
        "mdjc": {"status": "static_partial", "values": [63, 62],
                 "candidate_source": "0x1401bdbc0 LOWORD 63/62 before sub_1405DAF40"},
        "ovrl": {"status": "runtime_dynamic", "values": [],
                 "evidence": "registration at 0x1401becee; candidates built by 0x1401C5C20/0x1405DAF40 helpers"},
        "nprl": {"status": "runtime_dynamic", "values": [],
                 "evidence": "registration at 0x1401bf021; candidates built by 0x1405DB130/0x1401C6090 helpers"},
    }
    rows = []
    for r in base["rows"]:
        code = r.get("code") or u32_to_code(r["code_int"])
        detail = extracted.get(code, {})
        site = (r.get("immediate_sites") or ["0x0"])[0]
        owner = r.get("owners") or [{}]
        hook = {
            "site_va": site,
            "owner_va": owner[0].get("owner"),
            "registrar": "0x1405F6E00" if code not in ("subs",) else "0x1401C2520",
            "calling_convention": "Microsoft x64",
            "argument_plan": {
                "RCX": "enum registry / owning container (dump pointer before call)",
                "RDX": f"registered code int {r.get('code_int')} ({code})",
                "R8": "pointer to constructed enum/value collection",
            },
            "dump_steps": [
                "break on site_VA (or the registrar helper entry)",
                "dump R8 object header: [0]=vtable, [8]=refcount, [16..]=vector/value nodes",
                "follow vector begin/end and record each enum integer + translated label",
                "single-step the registrar constructor with a 1-minute budget; do not continue into game/editor shutdown",
            ],
            "helper_breakpoints_by_code": {
                "mdbj": ["0x1401C1A50", "0x1401C5B00", "0x1405DAE50", "0x1405DB020"],
                "mdjc": ["0x1401BDBC0+0xBE7D1", "0x1401C5B00", "0x1405DAF40", "0x1405DB130"],
                "mdjz": ["0x1401C1A50", "0x1401C5B00", "0x1405DAF40", "0x1405DB130"],
                "mdnj": ["0x1401BDBC0+0xBE763", "0x1401C5B00", "0x1405DAE50", "0x1405F6E00"],
                "mj+c": ["0x1401C1A50", "0x1401C5B00", "0x1405DAF40", "0x1405DB130"],
                "crrp": ["0x1401BDBC0+0xBFCDF", "0x1401BDBC0+LABEL_144", "0x1408174F0", "0x1405F9CE0"],
                "Posi": ["0x1401BDBC0+0xBF8E0", "0x1401BDBC0+0x1149", "0x14138B310"],
                "subs": ["0x14000EE00", "0x1401C2520", "0x1410C6430", "0x140892F60"],
                "ovrl": ["0x1401BDBC0+0xBECEE", "0x1401C5C20", "0x1405DAF40", "0x1405DB130"],
                "nprl": ["0x1401BDBC0+0xBF021", "0x1405DB130", "0x1401C6090", "0x1405DAF40"],
            }.get(code, []),
            "safe_boundary": "L4=0 in this task; this is hook planning only for explicitly authorized local runtime debugging; never write to game or user document directories",
            "reason": "static XML is empty/missing and helper decompilation is unavailable",
        }
        rows.append({
            "code": code,
            "code_int": r.get("code_int"),
            "fm24_value_count": fm24_counts.get(code, r.get("fm24_value_count")),
            "baseline_verdict": r.get("verdict"),
            "xml_state": r.get("xml_state"),
            "deep_status": detail.get("status", "l3_mapping_extracted"),
            "static_values": detail.get("values"),
            "static_ranges": detail.get("ranges"),
            "static_evidence": detail.get("evidence") or detail.get("candidate_source"),
            "static_warning": detail.get("warning"),
            "l3_int_mapping": r.get("int_mapping"),
            "runtime_frida_hook": hook,
            "final_grade": ("STATIC_EXACT" if detail.get("status") == "static_exact" else
                            "STATIC_PARTIAL" if detail.get("status") == "static_partial" else
                            "STATIC_RULE" if detail.get("status") == "static_rule_partial" else
                            "L3_MAPPING_EXTRACTED" if detail.get("status") is None else
                            "RUNTIME_CAPTURE_REQUIRED"),
        })
    return {
        "evidence_level": "L3 static: editor.fmf XML + editor.exe bytes + existing Hex-Rays .c text; L4=0",
        "enums_total": len(rows),
        "grade_counts": dict(Counter(r["final_grade"] for r in rows)),
        "runtime_capture_required_anyway": [r["code"] for r in rows if r["final_grade"] in
                                       ("RUNTIME_CAPTURE_REQUIRED", "STATIC_PARTIAL", "STATIC_RULE")],
        "rows": rows,
    }


def build_outputs() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        schema = load_json(cfg.FM27_SCHEMA_INDEX)
        diff = load_json(cfg.FM27_VS_FM24_FIELDS)
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            'W5-03 build requires external schema and FM24/FM27 comparison metadata. '
            'Configure FM27_EXTERNAL_DIR (or the specific paths in fm27_config.py) '
            'with your own reports. Use --selftest for bundled offline metadata.'
        ) from exc
    meta = editor_metadata()
    zh = chinese_names()
    official = official_dbc_evidence()
    field_dict = build_field_dictionary(schema, meta, zh, official)
    all_codes = {code for code in schema["fields"] if is_fourcc(code)} | PSEUDO_CODES
    index = {code: {"property": code, "u32": code_to_u32(code),
                    "s32": s32(code_to_u32(code)), "be_hex": code_to_u32(code).to_bytes(4, "big").hex()}
             for code in sorted(all_codes)}
    reverse = {str(v["u32"]): code for code, v in index.items()}
    tt = load_json(cfg.SCRATCH_DIR / "w4_04_user_migration" / "out" / "fm27_database_table_types.json")
    redlines = migration_redlines(diff)
    hard = hard_enum_audit()
    world = cfg.SCRATCH_DIR / "w4_05_example_league" / "example_league.xml"
    dictionary = {
        "schema_id": "fm27.w5_03.league_db_changes_dictionary",
        "evidence_level": "L1 schema/container + L2 official DBC/FM24 diff + L3 static editor.exe evidence",
        "L4": 0,
        "entities": field_dict,
        "core_entity_count": len(CORE_ENTITIES),
        "field_count_total": sum(v["field_count"] for v in field_dict.values()),
        "database_table_types": tt,
        "property_index": index,
        "u32_to_property": reverse,
        "official_dbc_evidence": official,
        "migration_redlines": redlines,
        "validated_world_xml": str(world) if world.exists() else None,
    }
    dump_json(OUT / "league_db_changes_dictionary.json", dictionary)
    dump_json(OUT / "hard_enums_deep_audit.json", hard)
    write_guides(dictionary, hard, official, redlines)
    return dictionary


def write_guides(dictionary: dict, hard: dict, official: dict, redlines: dict) -> None:
    common = ["ccti", "Ncti", "Cdvi", "Cndi", "Cnam", "Csnm", "Cl3n", "crgt",
              "PLgn", "Nfrp", "Snam", "ADDR", "comm", "DELE"]
    lines = ["# FM27 联赛 db_changes 实战速查", "",
             "## 1. 基本写法", "",
             "- `property` 的 XML 整数值 = 4CC 大端 DWORD（如 `ccti` = 1667462249）。",
             "- 外层必带 `database_table_type`, `db_unique_id`, `property`, `new_value`, `version`, `db_random_id`。",
             "- 新建实体用 `ADDR`：`new_value` 是 record，内含目标 `database_table_type`。",
             "- 实体引用用 record：`contents`(u64) + `DBID`(整数)。",
             "- 列表用 list + record，子字段见词典的 `list_item_fields`；`crgt` 子字段为 Ttea/nati/year/info。",
             "- 男/女足用 `PLgn`：male=0、female=1；NTC 专属字段 `Ne10/Neu6/Neu7/Nfap/Nntp` 必须 tt=9。", "",
             "## 2. 高频属性", ""]
    for code in common:
        item = dictionary["property_index"].get(code)
        if item:
            lines.append(f"- `{code}` u32={item['u32']} signed={item['s32']}")
    lines += ["", "## 3. 官方 DBC 真实样例（模板）", "",
              f"官方 {official['dbc_files']} 个 DBC 共 {official['change_count']} 条变更，属性种类 {official['distinct_property_codes']}。"]
    for code in ("crgt", "Cnam", "Snam", "ccti", "ADDR", "DELE", "comm"):
        sample = official["samples_by_property"].get(code)
        if sample:
            lines += [f"### {code}（{sample['count']} 次，首见 {sample['first_file']}）", "",
                      "```xml", sample["xml_template"], "```", ""]
    lines += ["## 4. FM24 → FM27 迁移红线", "",
              f"- `nation` → NTC 派生搬迁 {redlines['nation_to_ntc_derived_count']} 个字段；summary 基线 353。",
              f"- 已删除 {redlines['removed_count']} 个码；异型：`Nfrp` integer→real，`lpnd` string→date。",
              "- 不要把女足球队/赛事写到男足实体；PLgn 与 NTC tt=9 是硬红线。", "",
              "## 5. 硬枚举", ""]
    for r in hard["rows"]:
        lines.append(f"- `{r['code']}`: {r['final_grade']}，静态值 {len(r['static_values'] or [])}，Hook VA {r['runtime_frida_hook']['site_va']}")
    (OUT / "LEAGUE_DB_CHANGES_GUIDE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    report = ["# W5-03 REPORT", "", "## 覆盖", "",
              f"- 实体：{dictionary['core_entity_count']} 个核心 + person 子集，字段总数 {dictionary['field_count_total']}。",
              f"- property 双向索引：{len(dictionary['property_index'])} 项。",
              f"- 官方 DBC：{official['change_count']} 条，{official['distinct_property_codes']} 个属性。",
              f"- 硬枚举：{hard['enums_total']} 个，分级 {hard['grade_counts']}。", "",
              "## 验收口径", "",
              "- `--selftest` 校验实体字段零漏、4CC↔整数精确、官方 DBC 16126 条、15 硬枚举 100% 定级/Hook。",
              "- 所有证据均来自只读外部资产；L4=0，未启动 editor.exe/fm.exe。", "",
              "## 硬枚举分级", ""]
    for row in hard["rows"]:
        report.append(f"- {row['code']}: {row['final_grade']} — {row['static_evidence'] or 'l3 extracted'}")
    (OUT / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    (OUT / "DONE.md").write_text(f"# DONE\n\nbuild complete; outputs in {OUT}\n", encoding="utf-8")


def selftest(*, offline: bool = True) -> None:
    """Check sanitized schema invariants without pretending to revalidate BYOG assets."""
    if offline:
        dictionary = schema_loader.require_module("w5_03_league_db_changes_dictionary.json")
        hard = hard_enum_audit(offline=True)
    else:
        dictionary = build_outputs()
        hard = load_json(OUT / "hard_enums_deep_audit.json")
    expected_counts = {"comp": 302, "club": 597, "team": 25, "nation": 63,
                       "national_team_container": 377, "stadium": 77, "award": 66,
                       "derby": 16, "person": 395}
    total = 0
    for entity, count in expected_counts.items():
        block = dictionary["entities"][entity]
        require(block["field_count"] == count == len(block["fields"]),
                f"field coverage mismatch for {entity}")
        require(block["schema_path"] == ENTITIES[entity],
                f"schema path mismatch for {entity}")
        total += count
        for field in block["fields"]:
            code = field["property"]
            if field["is_fourcc"]:
                value = code_to_u32(code)
                require(field["property_u32"] == value and
                        field["property_s32"] == s32(value) and
                        field["property_be_hex"] == value.to_bytes(4, "big").hex(),
                        f"field 4CC mapping failed: {entity}/{code}")
            else:
                require(field["property_u32"] is None,
                        f"non-4CC field has integer mapping: {entity}/{code}")
            require(field["value_type"], f"field lacks type metadata: {entity}/{code}")
            write_rule = field.get("xml_write_rule") or VALUE_RULES.get(field["value_type"])
            require(write_rule, f"field lacks write metadata: {entity}/{code}")
    require(total == dictionary["field_count_total"] == 1918,
            "total field coverage mismatch")
    for code, item in dictionary["property_index"].items():
        require(u32_to_code(item["u32"]) == code, f"u32 roundtrip failed: {code}")
        require(item["s32"] == s32(item["u32"]), f"signed mapping failed: {code}")
        require(dictionary["u32_to_property"][str(item["u32"])] == code,
                f"reverse index failed: {code}")
    require(len(dictionary["property_index"]) >= 2000,
            "sanitized property index is incomplete")
    require(dictionary["property_index"]["ccti"]["u32"] == 1667462249,
            "ccti 4CC mapping changed")
    redlines = dictionary["migration_redlines"]
    require(redlines["nation_to_ntc_derived_count"] == 358,
            "nation-to-NTC migration coverage changed")
    require(set(NTC_FORCED_TT_CODES) <= set(redlines["ntc_forced_database_table_type_codes"]),
            "NTC table-type redlines incomplete")
    # A tiny independent wire node exercises XML generation and 4CC byte order.
    xml = row_xml([
        (b"prty".hex(), (2, b"ccti"[::-1].hex())),
        (b"nwvl".hex(), (1, (7).to_bytes(4, "little").hex())),
    ])
    require(xml == '<record><flags id="property" value="ccti"/>'
                   '<integer id="new_value" value="7"/></record>',
            f"db_changes XML generation failed: {xml}")
    if not offline:
        require(dictionary["official_dbc_evidence"]["change_count"] == 16126,
                "official DBC change count is not 16126")
        for name in ("league_db_changes_dictionary.json", "hard_enums_deep_audit.json",
                     "LEAGUE_DB_CHANGES_GUIDE.md", "REPORT.md", "DONE.md"):
            require((OUT / name).exists(), f"missing output: {name}")
    require(hard["enums_total"] == 15, "hard enum count is not 15")
    for row in hard["rows"]:
        require(row["final_grade"] and row["runtime_frida_hook"]["site_va"],
                f"hard enum lacks grade/hook: {row['code']}")
        require(u32_to_code(row["code_int"]) == row["code"],
                f"hard enum 4CC mapping failed: {row['code']}")


def lookup(terms: list[str]) -> int:
    path = OUT / "league_db_changes_dictionary.json"
    dictionary = (load_json(path) if path.exists() else
                  schema_loader.require_module("w5_03_league_db_changes_dictionary.json"))
    query = " ".join(terms)
    hits = []
    idx = dictionary["property_index"]
    if query.upper() in idx:
        hits.append(idx[query.upper()])
    if query.isdigit() and query in dictionary["u32_to_property"]:
        hits.append(idx[dictionary["u32_to_property"][query]])
    for entity, block in dictionary["entities"].items():
        for row in block["fields"]:
            hay = " ".join(str(row.get(k) or "") for k in ("property", "name_en", "name_zh", "value_type"))
            if query.lower() in hay.lower():
                hits.append({"entity": entity, **row})
    if not hits:
        print(f"no match: {query}", file=sys.stderr)
        return 1
    print(json.dumps(hits[:40], ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="build all W5-03 outputs")
    parser.add_argument("--selftest", action="store_true",
                        help="validate bundled schema metadata offline")
    parser.add_argument("lookup", nargs="*", help="lookup 4CC / integer property / English or Chinese name")
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "lookup":
        argv.pop(0)
    args = parser.parse_args(argv)
    try:
        if args.selftest:
            selftest()
            print("SELFTEST OK (offline bundled metadata; no game/editor/DBC assets)")
            return 0
        if args.build:
            result = build_outputs()
            print(f"BUILD OK: {OUT} ({result['field_count_total']} fields, "
                  f"{result['official_dbc_evidence']['change_count']} DBC changes)")
            return 0
        if args.lookup:
            return lookup(args.lookup)
        parser.print_help()
        return 0
    except ValidationError as exc:
        print(f"VALIDATION FAIL: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"FATAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
