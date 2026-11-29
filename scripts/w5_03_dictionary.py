#!/usr/bin/env python3
"""W5-03 Part A: league db_changes dictionary + FM24->FM27 migration red lines."""
from __future__ import annotations

from collections import Counter, defaultdict

import fm27_config as cfg
import w5_03_schema_loader as sl

# DB table type: 4CC of the entity name (little-endian int) as observed in cbd dtty;
# FM27 nation split means NTC fields must be written against NTC, not NATN.
TABLE_TYPES = {
    "comp": {"code": " comp", "name_zh": "赛事", "note": "leading space preserved"},
    "club": {"code": "club", "name_zh": "俱乐部", "note": ""},
    "team": {"code": "team", "name_zh": "球队", "note": "男/女足 team 分别建记录"},
    "nation": {"code": "nati", "name_zh": "国家", "note": "FM27 保留 63 字段，NTC 拆分后不得写已搬走码"},
    "national_team_container": {"code": "ntc", "name_zh": "国家队容器", "note": "FM27 新实体 ntc；男足/女足容器分开"},
    "stadium": {"code": "stad", "name_zh": "球场", "note": ""},
    "award": {"code": "awrd", "name_zh": "奖项", "note": ""},
    "derby": {"code": "derb", "name_zh": "德比", "note": ""},
    "person": {"code": "pers", "name_zh": "人员", "note": "联赛建人常用子集"},
}

# Record/list children commonly used in league XML; codes are from FM27 schema.
LIST_CHILDREN = {
    "comp_teams": {"container_types": ["database_record_list", "list"],
                   "children": {"CTsT": "team record", "CTtd": "start date", "CTdr": "end date",
                                "CTsd": "seed", "CTpo": "position"},
                   "note": "赛事参赛队按 team unique id 列表，FM27 需区分男/女足 team"},
    "club_kits": {"container_types": ["database_record_list", "list"],
                  "children": {"KITc": "kit colour", "KITt": "kit type", "KITy": "year",
                               "PLgn": "league/level enum"},
                  "note": "俱乐部球衣；U21/女足套件在独立子表"},
    "club_relations": {"container_types": ["database_record_list", "list"],
                       "children": {"AFFc": "affiliate club", "AFFt": "affiliation type",
                                    "FDRc": "feeder club"},
                       "note": "附属/卫星/ feeder 俱乐部关系"},
    "club_leagues": {"container_types": ["database_record_list", "list"],
                     "children": {"CPsL": "league comp", "CLy": "year"},
                     "note": "俱乐部所属联赛历史"},
    "nation_agreements": {"container_types": ["database_record_list", "list"],
                          "children": {"NGag": "agreement nation", "NGsd": "start date",
                                       "NGed": "end date"},
                          "note": "国家双边协议"},
    "nation_euro": {"container_types": ["database_record_list", "list"],
                    "children": {"EUQt": "qualification type", "EUQy": "year"},
                    "note": "入欧资格/欧战名额"},
    "nation_languages": {"container_types": ["database_record_list", "list"],
                         "children": {"NLng": "language", "NLpc": "percent"},
                         "note": "国家语言分布"},
    "nation_transfer_windows": {"container_types": ["database_record_list", "list"],
                                "children": {"TWsD": "start date", "TWnD": "end date",
                                             "TWsT": "window type"},
                                "note": "转会窗"},
    "team_PLgn": {"container_types": ["enum"],
                  "children": {"PLgn": "league level enum (男足/女足分别取值)"},
                  "note": "team.xml PLgn；女足 team 有独立级别值集"},
}

SCALAR_TYPES = {"string", "integer", "boolean", "real", "date", "enum",
                "database_record_unique_id", "unique_id", "cash", "colour",
                "picture", "text", "button", "multiple_enum", "day_of_week",
                "month", "time", "short_distance", "long_distance"}
LIST_TYPES = {"list", "database_record_list"}


def signed_int(code):
    return sl.code_ints(code) if sl.code_fourcc(code) else None


def build_dictionary(inputs, dbc_stats):
    schema = inputs["schema"]
    diff = inputs["fields_diff"]
    enum_diff = inputs["enum_diff"]
    entities = {}
    index = {}
    for ent, path in sl.ENTITY_FILES.items():
        fields = sl.entity_fields(schema, ent)
        enums = sl.enums_for(schema, ent)
        rows = []
        for code, rec in sorted(fields.items()):
            ints = signed_int(code)
            typ = rec.get("type")
            enum_table = None
            if typ == "enum":
                # attach first enum table with a matching label name hint if possible
                enum_table = sorted(enums)[0] if enums else None
            freq = dbc_stats["property_frequencies"].get(code, 0)
            row = dict(
                entity=ent, entity_zh=sl.ENTITY_ZH[ent],
                database_table_type=TABLE_TYPES[ent]["code"],
                database_table_type_ints=sl.code_ints(TABLE_TYPES[ent]["code"]),
                property=code, property_ints=ints,
                name_en=rec.get("name"), name_zh=None,
                value_type=typ, scalar=typ in SCALAR_TYPES, is_list=typ in LIST_TYPES,
                enum_source=enum_table, enum_options=enums.get(enum_table, {}).get("values") if enum_table else None,
                non_4cc_field=(ints is None),
                xml_files=rec.get("files"),
                official_dbc_frequency=freq,
                official_samples=dbc_stats["samples"].get(code, []),
                xml_write_form=("property=\"%s\" value=\"<scalar>\"" % (ints["unsigned"] if ints else code))
                if typ in SCALAR_TYPES else
                ("<list id=\"db_changes\"><record ...><field property=\"%s\"><record>...</record></field></record></list>"
                 % (ints["unsigned"] if ints else code)),
            )
            rows.append(row)
            if ints is not None:
                key = (ent, code)
                index[str(ints["unsigned"])] = dict(entity=ent, code=code, name=rec.get("name"), type=typ)
                index.setdefault(code, []).append(dict(entity=ent, unsigned=ints["unsigned"], signed=ints["signed"], type=typ))
                if rec.get("name"):
                    index.setdefault(rec["name"].lower(), []).append(
                        dict(entity=ent, code=code, unsigned=ints["unsigned"], type=typ))
        entities[ent] = dict(table=TABLE_TYPES[ent], field_count=len(rows),
                             scalar_count=sum(r["scalar"] for r in rows),
                             list_count=sum(r["is_list"] for r in rows),
                             enums=enums, fields=rows)

    moved_to_ntc = []
    for item in diff.get("entity_move_summary", []):
        if item.get("to") == "national team container.xml":
            moved_to_ntc.append(item)
    ntc_fields = set(sl.entity_fields(schema, "national_team_container"))
    nation_fields = set(sl.entity_fields(schema, "nation"))
    migration = dict(
        removed_codes=diff.get("removed", []),
        removed_count=len(diff.get("removed", [])),
        type_changed=diff.get("same_code_type_changed", []),
        type_changed_count=len(diff.get("same_code_type_changed", [])),
        entity_move_summary=diff.get("entity_move_summary", []),
        nation_to_ntc_summary=moved_to_ntc,
        nation_to_ntc_codes=sorted(ntc_fields - nation_fields),
        nation_retained_codes=sorted(nation_fields),
        ntc_total_fields=len(ntc_fields),
        gender_rule=dict(
            male="nation.xml 字段写 nation/dttype；国家队阵容/赛事成绩/排名写男足 NTC 记录",
            female="女子国家队全部写入独立 NTC 记录（Women=true / gender enum=1），不得混用男足 NTC unique id",
            team="team.xml PLgn 男/女足取值不同，足球经理 27 新增女足级别；先查 enum_options 再写"),
        forbidden=("对已搬迁到 NTC 的字段继续写 nation 表；"
                   "把 Nfrp 当 integer（FM27=real）；把 lpnd 当 string（FM27=date）"),
    )
    return dict(
        schema_version=1, generated_by="w5_03_league_changes_dict", evidence_level="L1 schema + L1 DBC closure + L2 FM24 diff",
        database_version=cfg.DB_VERSION,
        scope=dict(entities=list(sl.ENTITY_FILES), extra_person_subset=True,
                   total_fields=sum(e["field_count"] for e in entities.values())),
        table_types={k: dict(v, property_ints=sl.code_ints(v["code"])) for k, v in TABLE_TYPES.items()},
        list_children=LIST_CHILDREN,
        entities=entities,
        index=index,
        official_dbc=dict(file_count=dbc_stats["file_count"], change_count=dbc_stats["change_count"],
                          per_file=dbc_stats["per_file"], property_frequencies=dbc_stats["property_frequencies"],
                          table_type_frequencies=dbc_stats["table_type_frequencies"],
                          wire_type_frequencies=dbc_stats["wire_type_frequencies"],
                          samples=dbc_stats["samples"]),
        migration=migration,
    )
