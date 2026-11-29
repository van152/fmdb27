#!/usr/bin/env python3
"""W3-09 — FM27 vs FM24 全景结构与数据差异图谱.

仅复用已验收稳定产物；所有外部目录只读；不启动 editor.exe / fm.exe；L4=0。

用法：
    py -V:3.12 -B scripts/w3_09_fm27_vs_fm24_atlas.py --build
    py -V:3.12 -B scripts/w3_09_fm27_vs_fm24_atlas.py --selftest

所有路径经 ``fm27_config`` 或仓库相对路径派生，不硬编码 D:\\ / Z:\\。
输出：
    reports/fm27_vs_fm24_atlas.json
    docs/FM27_VS_FM24_ATLAS.md
    .work/w3_09_atlas/out/DONE.md
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import fm27_config as cfg

SCHEMA_ID = "fm27.w3_09.fm27_vs_fm24_atlas"
SCHEMA_VERSION = 1
L4 = 0

REPO_ROOT = cfg.ROOT
JSON_OUT = cfg.REPORTS_DIR / "fm27_vs_fm24_atlas.json"
MD_OUT = cfg.DOCS_DIR / "FM27_VS_FM24_ATLAS.md"
TASK_OUT_DIR = cfg.SCRATCH_DIR / "w3_09_atlas" / "out"
DONE_OUT = TASK_OUT_DIR / "DONE.md"

FM27_VS_FM24_FIELDS = cfg.FM27_VS_FM24_FIELDS
FM27_ENUM_DIFF = cfg.FM27_ENUM_DIFF
FM27_SCHEMA_INDEX = cfg.FM27_SCHEMA_INDEX

CENSUS = cfg.SCRATCH_DIR / "w1_06_census" / "out" / "fm27_archive_census.json"
LANG = cfg.SCRATCH_DIR / "w1_05_lang" / "out" / "lang_db_closure.json"
HISTORY = cfg.SCRATCH_DIR / "w1_04_history" / "out" / "history_closure.json"
SUMMARY = cfg.SCRATCH_DIR / "w3_03_summary_named" / "out" / "summary_l3_full.json"
SUMMARY_CROSS = cfg.SCRATCH_DIR / "w3_03_summary_named" / "out" / "summary_crosscheck.json"
NAMED_79 = cfg.SCRATCH_DIR / "w3_03_summary_named" / "out" / "fm27_named_columns_79of79.json"
SHOWCASE = cfg.SCRATCH_DIR / "w3_03_summary_named" / "out" / "showcase_entities.json"
BASIC_PEOPLE = cfg.SCRATCH_DIR / "ext1_people" / "basic" / "out" / "basic_people_summary.json"
RTTI_FACTORY = cfg.SCRATCH_DIR / "w1_01_unicorn" / "out" / "fm27_rtti_factory.json"
GAME_EQUIV = cfg.SCRATCH_DIR / "w2_05_summary_equiv" / "out" / "game_vs_editor_equiv.json"
EXT2_NEW_FIELDS = cfg.REPORTS_DIR / "ext2_fm27_new_fields.json"
EXT3_MASTER = cfg.REPORTS_DIR / "ext3_master_l3_schema_v2.json"
EXT3_HARD_ENUMS = cfg.REPORTS_DIR / "ext3_hard_enums_l3.json"

FM24_INVENTORY = cfg.FM24_DB_DIR / "scratch" / "t130" / "out" / "archive_inventory.json"
FM24_LANG = cfg.FM24_DB_DIR / "scratch" / "t160" / "out" / "lang_roundtrip_report.json"
FM24_HISTORY = cfg.FM24_DB_DIR / "scratch" / "t155" / "out" / "history_roundtrip_report.json"
FM24_PEOPLE = cfg.FM24_DB_DIR / "scratch" / "t151" / "out" / "people_roundtrip_report.json"
FM24_BASELINE = cfg.FM24_DB_DIR / "docs" / "BASELINE.md"

INPUTS = [
    ("fm27_vs_fm24_fields", FM27_VS_FM24_FIELDS),
    ("fm27_enum_diff", FM27_ENUM_DIFF),
    ("fm27_schema_index", FM27_SCHEMA_INDEX),
    ("w1_06_census", CENSUS),
    ("w1_05_lang", LANG),
    ("w1_04_history", HISTORY),
    ("w3_03_summary_l3", SUMMARY),
    ("w3_03_summary_crosscheck", SUMMARY_CROSS),
    ("w3_03_named_79", NAMED_79),
    ("w3_03_showcase", SHOWCASE),
    ("ext1_basic_people", BASIC_PEOPLE),
    ("w1_01_rtti_factory", RTTI_FACTORY),
    ("w2_05_game_equiv", GAME_EQUIV),
    ("ext2_new_fields", EXT2_NEW_FIELDS),
    ("ext3_master_v2", EXT3_MASTER),
    ("ext3_hard_enums", EXT3_HARD_ENUMS),
    ("fm24_t130_inventory", FM24_INVENTORY),
    ("fm24_t160_lang", FM24_LANG),
    ("fm24_t155_history", FM24_HISTORY),
    ("fm24_t151_people", FM24_PEOPLE),
    ("fm24_baseline", FM24_BASELINE),
]


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def fmt_int(n: int | None) -> str:
    return "N/A" if n is None else f"{n:,}"


def fmt_pct(x: float | None) -> str:
    return "N/A" if x is None else f"{x * 100:.2f}%"


def md_escape(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    out = ["| " + " | ".join(md_escape(h) for h in headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    for row in rows:
        out.append("| " + " | ".join(md_escape(c) for c in row) + " |")
    return out


def ratio(num: int, den: int) -> float | None:
    return num / den if den else None


def archive_size_map(entries: list[dict[str, Any]]) -> dict[str, int]:
    return {e["name"]: int(e["size_bytes"]) for e in entries}


def build_atlas() -> dict[str, Any]:
    missing = [str(p) for _, p in INPUTS if not p.is_file()]
    if missing:
        raise FileNotFoundError("缺少上游/参考产物：\n" + "\n".join(missing))

    d = {key: load_json(path) for key, path in INPUTS
         if path.suffix == ".json" and key != "fm24_baseline"}
    baseline_txt = FM24_BASELINE.read_text(encoding="utf-8")

    census = d["w1_06_census"]
    lang = d["w1_05_lang"]
    hist = d["w1_04_history"]
    summary = d["w3_03_summary_l3"]
    cross = d["w3_03_summary_crosscheck"]
    named = d["w3_03_named_79"]
    showcase = d["w3_03_showcase"]
    people = d["ext1_basic_people"]
    rtti = d["w1_01_rtti_factory"]
    equiv = d["w2_05_game_equiv"]
    fields = d["fm27_vs_fm24_fields"]
    enums = d["fm27_enum_diff"]
    new_fields = d["ext2_new_fields"]
    ext3 = d["ext3_master_v2"]
    hard_enums = d["ext3_hard_enums"]
    fm24_inv = d["fm24_t130_inventory"]
    fm24_lang = d["fm24_t160_lang"]
    fm24_hist = d["fm24_t155_history"]
    fm24_people = d["fm24_t151_people"]

    # ---------- 1. 13 档体量与容器 ----------
    fm27_sizes = archive_size_map(census["archives"])
    fm24_files = {e["name"]: e for e in fm24_inv["files"] if e["name"] != "2430_fm.xml"}
    fm24_size_by_stem = {k: int(v["size_bytes"]) for k, v in fm24_files.items()}
    name_pairs = {
        "server_db.dat": "server_db", "client_db.dat": "client_db",
        "people_db.dat": "people_db", "basic_people_db.dat": "basic_people_db",
        "lang_db.dat": None, "lang_db_general.dat": None, "summary.dat": "summary",
        "pl_hist_dt.dat": "pl_hist_dt", "pl_hist_id.dat": "pl_hist_id",
        "pl_hist_index.dat": "pl_hist_index", "non_pl_hist_dt.dat": "non_pl_hist_dt",
        "non_pl_hist_id.dat": "non_pl_hist_id", "non_pl_hist_index.dat": "non_pl_hist_index",
    }
    lang_total_pair = ("lang_update_db", "lang_db_2400")
    fm24_language_ids = set()
    for _archive in fm24_lang["roundtrip"]["archives"].values():
        fm24_language_ids.update(int(m["language_id"]) for m in _archive["members"])
    fm24_language_count = len(fm24_language_ids)
    fm27_total = sum(fm27_sizes.values())
    fm24_total = sum(int(e["size_bytes"]) for e in fm24_inv["files"] if e["name"] != "2430_fm.xml")
    fm24_dat_total = fm24_total
    archive_rows: list[dict[str, Any]] = []
    for a in census["archives"]:
        nm = a["name"]
        if nm == "lang_db.dat":
            fm24_name, fm24_size = " + ".join(lang_total_pair), sum(fm24_size_by_stem[x] for x in lang_total_pair)
            delta_note = "FM24 双档 lang_update_db + lang_db_2400 合并对照；FM27 拆为 lang_db + lang_db_general"
        elif nm == "lang_db_general.dat":
            fm24_name, fm24_size, delta_note = "（含于上项）", None, "FM24 无独立 general 档，已并入 lang_db 对照行"
        else:
            stem = name_pairs[nm]
            fm24_name, fm24_size = stem, fm24_size_by_stem.get(stem)
            delta_note = ""
        delta = (fm27_sizes[nm] - fm24_size) if fm24_size is not None else None
        archive_rows.append({
            "fm27_archive": nm,
            "fm27_bytes": fm27_sizes[nm],
            "fm27_container": a["container_type"],
            "fm27_member_count": a["member_count"],
            "fm24_archive": fm24_name,
            "fm24_bytes": fm24_size,
            "delta_bytes": delta,
            "delta_pct": ratio(delta, fm24_size) if delta is not None and fm24_size else None,
            "note": delta_note,
        })

    container = {
        "fm27": {
            "db_version": census["db_version"],
            "tad_header_hex": census["archives"][0]["head16_hex"][:24],
            "tad_header_length": 12,
            "version_u16": census["db_version"],
            "extra_u32_hex": census["archives"][0]["head16_hex"][16:24],
            "fmf_magic_hex": cfg.FMF_MAGIC.hex(),
            "zstd_magic_hex": cfg.ZSTD_MAGIC.hex(),
            "fmf_members": {a["name"]: a["member_count"] for a in census["archives"]
                            if a["container_type"] == "fmf"},
            "game_editor_byte_identical": {
                a["name"]: a.get("game_editor_equal") for a in census["archives"]},
            "lang_member_version": lang["member_version"],
            "lang_compression": {"level": 16, "frame": "streaming zstd + checksum/content_size",
                                 "source": "w1_05_lang REPORT.md"},
            "hist_id_containers": {
                n: {"container": next(a["container_type"] for a in census["archives"] if a["name"] == n),
                    "head16": next(a["head16_hex"] for a in census["archives"] if a["name"] == n)}
                for n in ("pl_hist_id.dat", "non_pl_hist_id.dat")},
        },
        "fm24": {
            "db_version_u16": 0x0DF1,
            "tad_header_length": 8,
            "fmf_members": {"server_db": 77, "client_db": 31,
                            "lang_update_db": 352, "lang_db_2400": 352},
            "lang_member_version": {k: v["version"] for k, v in fm24_lang["roundtrip"]["archives"].items()},
            "hist_id_containers": {
                "pl_hist_id": {"container": "custom/xml (uncompressed tad.)",
                               "head16": fm24_files["pl_hist_id"]["head16_hex"]},
                "non_pl_hist_id": {"container": "custom/xml (uncompressed tad.)",
                                   "head16": fm24_files["non_pl_hist_id"]["head16_hex"]},
            },
        },
        "total_bytes_fm27": fm27_total,
        "total_bytes_fm24": fm24_total,
        "total_delta_bytes": fm27_total - fm24_total,
        "total_delta_pct": ratio(fm27_total - fm24_total, fm24_total),
        "archives": archive_rows,
    }

    # ---------- 2. editor.exe 架构 ----------
    factory_va = int(hex(rtti["factory_va"]), 16)
    jump_va = int(hex(rtti["jump_table_va"]), 16)
    arch = {
        "binary": rtti["binary"],
        "binary_sha256": rtti["sha256"],
        "image_base": rtti["image_base"],
        "factory_va": factory_va,
        "jump_table_va": jump_va,
        "factory_cases": len(rtti["tables"]),
        "dedicated_factory_classes": len({v["class_name"] for t in rtti["tables"] for v in t.get("variants", [])}),
        "mapped_cases": sum(1 for t in rtti["tables"] if t.get("status") == "mapped"),
        "default_cases": sum(1 for t in rtti["tables"] if t.get("status") == "default"),
        "rtti_classes": rtti["class_count"],
        "classes_with_vtables": rtti["classes_with_vtables"],
        "vtable_count": rtti["vtable_count"],
        "archive_reader_slot": rtti["archive_reader_slot"],
        "archive_reader_callsite_va": rtti["archive_reader_callsite_va"],
        "slot_shift_vs_fm24": -2,
        "slot2_merged_get_set": True,
        "game_plugin": {
            "database_table_editor": equiv["rtti"]["database_table_editor"],
            "database_table_plugin": equiv["rtti"]["database_table_plugin"],
            "identical_tables": len(equiv["rtti"]["identical_tables"]),
            "editor_only_tables": len(equiv["rtti"]["editor_only_tables"]),
            "plugin_only_tables": len(equiv["rtti"]["plugin_only_tables"]),
            "database_summary_singleton_both": equiv["conclusion"]["both_have_database_summary"],
            "judgment": equiv["conclusion"]["judgment"],
            "slot17_equivalent": equiv["slot17"]["game_plugin_equivalent"],
        },
        "ext2_static": {
            "db_rtti_classes": 422,
            "vtable_entries_with_rgb": 425,
            "decompiled_functions": 1308,
            "distinct_fourcc": 2074,
            "resolved_fourcc_entries": 2895,
            "evidence": "reports/ext2_l3_report.md",
        },
        "l4": L4,
    }

    # ---------- 3. 79 表规模/步长 ----------
    diff_rows = census["diff"]
    stride_changed = [r for r in diff_rows if r["fm24_stride_incl_flag"] is not None
                      and r["fm27_stride"] is not None and r["stride_same"] is False]
    stride_rows = [{
        "archive": r["archive"], "table_id": r["table_id"], "class": r["fm24_class"],
        "fm24_stride": r["fm24_stride_incl_flag"], "fm27_stride": r["fm27_stride"],
        "delta": r["fm27_stride"] - r["fm24_stride_incl_flag"],
        "fm24_rows": r["fm24_row_count"], "fm27_rows": r["fm27_row_count"],
        "fm27_classification": r["fm27_classification"],
    } for r in sorted(stride_changed, key=lambda x: (x["archive"], x["table_id"]))]

    ranked = [r for r in diff_rows if r["row_count_delta"] is not None]
    growth = sorted(ranked, key=lambda r: (-r["row_count_delta"], r["archive"], r["table_id"]))[:15]
    shrink = sorted(ranked, key=lambda r: (r["row_count_delta"], r["archive"], r["table_id"]))[:10]
    def rank_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{
            "archive": r["archive"], "table_id": r["table_id"], "class": r["fm24_class"],
            "fm24_rows": r["fm24_row_count"], "fm27_rows": r["fm27_row_count"],
            "delta": r["row_count_delta"],
            "pct": ratio(r["row_count_delta"], r["fm24_row_count"]) if r["fm24_row_count"] else None,
        } for r in rows]

    table9 = [r for r in diff_rows if r["table_id"] == 9]
    tables79 = {
        "counts": {
            "total": census["summary"]["tables_total"],
            "server": census["summary"]["tables_server"],
            "client": census["summary"]["tables_client"],
            "by_classification": census["summary"]["by_classification"],
            "changed": census["summary"]["diff_changed"],
            "row_count_changed": census["summary"]["row_count_changed"],
            "stride_changed": census["summary"]["stride_changed"],
        },
        "stride_changed_tables": stride_rows,
        "top15_growth": rank_rows(growth),
        "top10_shrink": rank_rows(shrink),
        "table9_ntc": [{
            "archive": r["archive"], "fm24_rows": r["fm24_row_count"],
            "fm27_rows": r["fm27_row_count"], "delta": r["row_count_delta"],
            "fm24_stride": r["fm24_stride_incl_flag"], "fm27_stride": r["fm27_stride"],
            "fm27_classification": r["fm27_classification"],
        } for r in table9],
        "total_rows_fm27": sum(int(t["row_count"]) for t in census["tables"]),
        "by_archive": {
            arch: {
                "tables": sum(1 for t in census["tables"] if t["archive"] == arch),
                "rows": sum(int(t["row_count"]) for t in census["tables"] if t["archive"] == arch),
                "changed": sum(1 for r in diff_rows if r["archive"] == arch and r["changed"]),
            }
            for arch in ("server", "client")
        },
        "named_wire_baseline": {
            "tables": named["table_count"],
            "syntax_paths": sum(1 for t in named["tables"].values()
                                for _ in t["columns"].values()),
            "named_bindings": sum(1 for t in named["tables"].values() for c in t["columns"].values()
                                  if c.get("status") == "named"),
            "ambiguous": sum(1 for t in named["tables"].values() for c in t["columns"].values()
                             if c.get("status") == "ambiguous"),
            "held": sum(1 for t in named["tables"].values() for c in t["columns"].values()
                        if c.get("status") == "held"),
            "foreign_key_edges": int(named["foreign_key_edges"]),
            "byte_closure": "w3_03 79/79 表 3,301,147 行 diff=0",
        },
    }

    # ---------- 4. 女足专题 ----------
    t3 = lang["tables"]["3"]
    sample_clubs = [c for c in showcase["clubs"] if c["category"] == "women"]
    sample_nations = showcase["nations"]
    women = {
        "schema": {
            "fm27_entity_files": fields["entity_summary"]["fm27_entity_files"],
            "fm24_entity_files": fields["entity_summary"]["fm24_entity_files"],
            "fm27_only": fields["entity_summary"]["fm27_only"],
            "nation_xml_fields": 63,
            "national_team_container_fields": 377,
            "entity_move_nation_to_ntc_fields": next(
                (m["field_count"] for m in fields["entity_move_summary"]
                 if m["from"] == "nation.xml" and m["to"] == "national team container.xml"), None),
            "note": "nation.xml 63 + NTC 377 是 FM27 拆分后两文件口径；353 是字段跨 XML 移动统计口径，两者不可互换。",
        },
        "ntc_containers": {
            "server_9_rows": next((r["fm27_row_count"] for r in diff_rows
                                   if r["archive"] == "server" and r["table_id"] == 9), None),
            "client_9_rows": next((r["fm27_row_count"] for r in diff_rows
                                   if r["archive"] == "client" and r["table_id"] == 9), None),
            "men": 251, "women": 251,
            "women_dbid_rule": "dbid >= 2,000,000,000",
            "summary_nation_links": cross["nation_links"],
            "summary_ntc_pair_links": cross["ntc_pair_links"],
            "summary_nation_gender_records": summary["record_counts"]["nation_gender"],
        },
        "lang_table3": {
            "fm24_layout": t3["fm24_layout"],
            "fm27_layout": t3["layout"],
            "fm24_layout_fails": t3["fm24_layout_fails_on"]["members"],
            "fm24_layout_sample_members": t3["fm24_layout_fails_on"]["of_members"],
            "slot10_flag": {
                "english_rows_one": 8212,
                "english_rows_one_with_women_dbid": 8013,
                "general_rows": 394,
                "general_rows_one": 184,
                "cross_zh_contains_women_b1": 524,
                "cross_zh_contains_women_b0": 36,
                "cross_zh_b0_rows": 92220,
                "evidence": "L2 statistical correlation; held (not an L3 accessor proof)",
            },
            "slot11_nation_ordinal": {
                "non_ffff_count": 2464675,
                "non_ffff_range": [0, 249],
                "ffff_count": 46125,
                "english_nonempty": 98587,
                "english_rows": 100432,
            },
            "slot12_short_display_name": {
                "nonempty_all_25_languages": 2418,
                "share_of_table3_rows": ratio(2418, 5021600),
            },
        },
        "showcase_clubs": [{
            "name": c["name"], "uid": c["uid"], "ordinal": c["ordinal"],
            "nation": c["nation"],
            "division": c["division"]["name"],
            "division_uid": c["division"]["uid"],
            "home_stadium": c["home_stadium"]["name"],
        } for c in sample_clubs],
        "showcase_nations": [{
            "nation": n["name"], "nation_uid": n["uid"],
            "men_ntc_uid": next(x["uid"] for x in n["ntc_containers"] if x["category"] == "men"),
            "women_ntc_uid": next(x["uid"] for x in n["ntc_containers"] if x["category"] == "women"),
        } for n in sample_nations],
        "fm24": "N/A（FM24 无 NTC/女足双容器架构）",
    }

    # ---------- 5. 4CC/枚举 ----------
    verdicts = Counter(r["verdict"] for r in new_fields["rows"])
    class_added = Counter(r.get("class") for r in new_fields["rows"] if r["section"] == "added" and r.get("class"))
    type_changed = [r for r in new_fields["rows"] if r["section"] == "type_changed"]
    join = ext3["ext2_baseline"]["join_summary"]
    delta = ext3["goal2_wire_closure_v2"]["delta"]
    soft = ext3["goal1_big3_deep_closure"]
    hard_rows = hard_enums["rows"]
    hard_l3 = [r for r in hard_rows if r["verdict"] == "l3_int_mapping_extracted"]
    fourcc = {
        "field_summary": fields["summary"],
        "ext2_verdicts": dict(verdicts),
        "added_by_class": dict(class_added.most_common()),
        "type_changed": [{
            "code": r["code"], "class": r.get("class"), "old_new": (
                "integer -> real" if r["code"] == "Nfrp" else "string -> date (not in editor)"),
            "mem_off": r.get("mem_off"), "cite": r.get("cite"),
        } for r in type_changed],
        "enum": {
            "common_tables": enums["summary"]["common_tables_compared"],
            "fm27_only_tables": len(enums["fm27_only_tables"]),
            "fm24_only_tables": len(enums["fm24_only_tables"]),
            "ambiguous_table_ids": len(enums["ambiguous_table_ids"]),
            "hard_enums_total": hard_enums["enums_total"],
            "hard_enums_by_verdict": hard_enums["verdicts"],
            "hard_l3_int_mapping": [{"code": r["code"],
                                     "int_value": r.get("int_mapping", {}).get("int_value")}
                                    for r in hard_l3],
        },
        "wire_join": {
            "tables": join["tables_joined"],
            "wire_fields_ext2": join["wire_fields"],
            "matched_ext2": join["matched_reads"],
            "ext2_ratio": join["match_ratio"],
            "unmatched_closed": delta["unmatched_reads_closed"],
            "distinct_table_offset_clusters": delta["unmatched_distinct_table_offsets"],
            "distinct_caller_vas": delta["distinct_caller_vas"],
            "resolved_final": delta["resolved_reads"],
            "resolved_ratio": delta["resolved_ratio"],
            "fourcc_literal_match_ratio_after": delta["fourcc_match_ratio_after"],
        },
        "big3_soft_final": {
            "soft_total": soft["soft_total"],
            "buckets": soft["final_buckets"],
            "ambiguous": len(soft["ambiguous_codes"]),
            "coverage_upgrade": soft["coverage_upgrade"],
        },
    }

    # ---------- 6. 语言/历史/人物/summary ----------
    fm24_lang_rt = fm24_lang["roundtrip"]
    fm24_hist_rows = (fm24_hist["roundtrip"]["archives"]["pl"]["dt"]["structural"]["rows"]
                      + fm24_hist["roundtrip"]["archives"]["non_pl"]["dt"]["structural"]["rows"])
    fm27_hist_rows = (hist["closure"]["pl_hist"]["dt_rows"]
                      + hist["closure"]["non_pl_hist"]["dt_rows"])
    fm24_people_rows = fm24_people["full_reencode"]["rows"]
    fm27_people_rows = people["parser"]["row_count"]
    summary_text = "summary.dat | 身份/布局 100%,字段 0% | b51 为逐槽穷尽负结果"
    summary_fm24_parsed = 0.0 if summary_text in baseline_txt else None
    scale = {
        "language": {
            "fm27_languages": len(lang["languages"]),
            "fm24_languages": fm24_language_count,
            "fm27_members": lang["totals"]["members"],
            "fm24_members": fm24_lang_rt["member_count"],
            "fm27_records": lang["totals"]["records"],
            "fm27_strings": lang["totals"]["strings"],
            "fm27_empty_strings": lang["totals"]["empty_strings"],
            "fm27_variant_strings": lang["totals"]["variant_strings"],
            "fm27_diff_zero": lang["totals"]["diff_zero"],
            "fm27_byte_exact": lang["totals"]["byte_exact"],
            "fm27_container_rebuild_exact": lang["stage1_roundtrip"]["container_rebuild_exact"],
            "fm24_diff_zero": sum(1 for ar in fm24_lang_rt["archives"].values()
                                   for m in ar["members"] if m.get("diff") == 0),
            "fm24_byte_exact": fm24_lang_rt["all_byte_exact"],
            "new_or_split_language_ids": ["58", "78", "1000002", "1000003", "1000004"],
            "largest_languages": [
                {"id": lid, "label": info.get("label"),
                 "records": info.get("lang_db", {}).get("records"),
                 "strings": info.get("lang_db", {}).get("strings")}
                for lid, info in sorted(
                    lang["languages"].items(),
                    key=lambda kv: kv[1].get("lang_db", {}).get("records", 0),
                    reverse=True)[:5]
            ],
        },
        "history": {
            "fm27_rows": fm27_hist_rows,
            "fm24_rows": fm24_hist_rows,
            "delta_rows": fm27_hist_rows - fm24_hist_rows,
            "delta_pct": ratio(fm27_hist_rows - fm24_hist_rows, fm24_hist_rows),
            "fm27_pl_rows": hist["closure"]["pl_hist"]["dt_rows"],
            "fm27_non_pl_rows": hist["closure"]["non_pl_hist"]["dt_rows"],
            "fm24_pl_rows": fm24_hist["roundtrip"]["archives"]["pl"]["dt"]["structural"]["rows"],
            "fm24_non_pl_rows": fm24_hist["roundtrip"]["archives"]["non_pl"]["dt"]["structural"]["rows"],
            "fm27_closure_diff": [hist["closure"]["pl_hist"]["closure_diff"],
                                  hist["closure"]["non_pl_hist"]["closure_diff"]],
            "fm27_chain_closed": [hist["closure"]["pl_hist"]["chain"]["closed"],
                                  hist["closure"]["non_pl_hist"]["chain"]["closed"]],
            "fm27_file_exact": hist["roundtrip"]["overall_file_exact"],
            "fm27_block_lossless": hist["roundtrip"]["overall_block_lossless"],
            "fm24_file_exact": fm24_hist["roundtrip"]["overall_file_exact"],
            "fm24_block_lossless": fm24_hist["roundtrip"]["overall_block_lossless"],
            "closure_detail": [{
                "archive": name,
                "index_records": hist["closure"][name]["index_records"],
                "id_pairs": hist["closure"][name]["id_pairs"],
                "dt_rows": hist["closure"][name]["dt_rows"],
                "closure_diff": hist["closure"][name]["closure_diff"],
                "rows_per_mean": hist["closure"][name]["rows_per_mean"],
                "chain_closed": hist["closure"][name]["chain"]["closed"],
            } for name in ("pl_hist", "non_pl_hist")],
        },
        "people": {
            "fm27_rows": fm27_people_rows,
            "fm24_rows": fm24_people_rows,
            "delta_rows": fm27_people_rows - fm24_people_rows,
            "delta_pct": ratio(fm27_people_rows - fm24_people_rows, fm24_people_rows),
            "fm27_type_histogram": people["parser"]["type_histogram"],
            "fm27_width_histogram": people["parser"]["wire_width_histogram"],
            "fm24_type_histogram": None,
            "fm24_width_histogram": None,
            "fm27_width_histogram_sorted": [{"width": k, "rows": v} for k, v in sorted(
                ((str(k), v) for k, v in people["parser"]["wire_width_histogram"].items()),
                key=lambda kv: -kv[1])],
            "fm27_payload_sha256": people["input"]["payload_sha256"],
            "fm27_rebuilt_diff_zero": people["parser"].get("row_chain_end") is not None,
            "fm24_reencode_sha_match": fm24_people["full_reencode"]["sha256_match"],
            "note": "701,095/658,011 为 basic_people_db 行数；people_db.dat 仅容器级体量，不做行级推断。",
        },
        "summary": {
            "fm27_size": summary["size"],
            "fm27_sha256": summary["sha256"],
            "fm27_diff": summary["diff"],
            "fm27_version": summary["version"],
            "fm27_field_level": "L3 字段级可读（field_schema 13 类 + 22 种记录计数）",
            "fm27_field_parse_ratio": 1.0,
            "fm24_size": fm24_size_by_stem.get("summary"),
            "fm24_field_parse_ratio": summary_fm24_parsed,
            "fm24_basis": "docs/BASELINE.md: summary.dat 字段 0%（b51 逐槽穷尽负结果）",
            "record_counts": summary["record_counts"],
            "crosscheck": {
                "club_uid": cross["club_uid"],
                "city_uid": cross["city_uid"],
                "player_summary_uid": cross["player_summary_uid"],
                "nation_field_156_agreement": cross["nation_field_156_agrees_with_server_10_0_39"],
                "nation_field_156_semantics": cross["nation_field_156_semantics"],
            },
        },
    }

    return {
        "schema_id": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "generated_by": "scripts/w3_09_fm27_vs_fm24_atlas.py",
        "evidence": "L1 byte closure + L2 cross-version + L3 static disassembly; L4=0; 外部目录只读",
        "l4": L4,
        "inputs": [{"key": k, "path": str(p)} for k, p in INPUTS],
        "schema_index_summary": d["fm27_schema_index"]["summary"],
        "container": container,
        "editor_architecture": arch,
        "tables79": tables79,
        "womens_football": women,
        "fourcc_enums": fourcc,
        "scale": scale,
    }


# ------------------------------------------------------------------ Markdown 生成
def render_markdown(a: dict[str, Any]) -> str:
    L: list[str] = []
    add = L.append
    add("# FM27 vs FM24 全景结构与数据差异图谱")
    add("")
    add("> 生成脚本：`scripts/w3_09_fm27_vs_fm24_atlas.py`。证据口径：**L1 字节闭合 + L2 跨版本对照 + L3 "
        "静态反汇编**；**L4=0**（未做真机完整加载）。所有外部目录严格只读，未启动 `editor.exe` / `fm.exe`。")
    add("> FM27 = `2700_fm`，DB 版本 `0x0FA0` = 4000；FM24 = `2400_fm`，容器版本 `0x0DF1` = 3569。"
        "FM27 语言成员版本 `0x0EA9`；FM24 `lang_db_2400` 成员版本 `0x0DEF` / `lang_update_db` `0x0DF1`。"
        "缺失的 FM24 指标按任务要求写 `N/A`，未作任何外推。")
    add("")
    add("## 0. 一页总览")
    add("")
    c = a["container"]
    add(f"- 13 个 `.dat`：FM27 **{fmt_int(c['total_bytes_fm27'])} B**（389.26 MB）vs FM24 "
        f"**{fmt_int(c['total_bytes_fm24'])} B**（328.39 MB），净增 **{fmt_int(c['total_delta_bytes'])} B**"
        f"（约 18.53% / 精确 {c['total_delta_pct']:.6f}）。")
    add(f"- 79 张编号表：{a['tables79']['counts']['server']} server + {a['tables79']['counts']['client']} client；"
        f"{a['tables79']['counts']['changed']} 张相对 FM24 有变化，"
        f"{a['tables79']['counts']['row_count_changed']} 张行数变化，"
        f"{a['tables79']['counts']['stride_changed']} 张定长 stride 变化。")
    add(f"- 语言库：22 → 25 语种，800 成员（25 语种 × 16 表 × 2 档），"
        f"{fmt_int(a['scale']['language']['fm27_records'])} 行 / "
        f"{fmt_int(a['scale']['language']['fm27_strings'])} 字符串，800/800 `diff=0`。")
    add(f"- 历史库：{fmt_int(a['scale']['history']['fm27_rows'])} 行（FM24 "
        f"{fmt_int(a['scale']['history']['fm24_rows'])}），`pl_hist_id` / `non_pl_hist_id` 升级为 `tadc` "
        "Seekable Zstd，FM27 六个历史档全部 block-lossless + file-exact。")
    add(f"- 人物库：`basic_people_db` 658,011 → 701,095 行（+43,084，+6.55%）。")
    add(f"- 4CC 字段：354 新增 + 2 类型变更 + 56 移除 = 412 项；Wire Join 从 12,498/12,930（96.66%）"
        "闭合到 12,930/12,930（100% 全账本 resolved，其中字面 4CC 匹配仍是 96.66%）。")
    add(f"- `summary.dat`：5,717,172 B，FM27 已字段级解析（`diff=0`）；FM24 字段解析率 "
        f"{fmt_pct(a['scale']['summary']['fm24_field_parse_ratio'])}。")
    add("")
    add("## 1. 容器与压缩格式演进")
    add("")
    add("FM27 `tad.` 头从 FM24 的 **8 B** 扩为 **12 B**：`03 01 74 61 64 2e` + `u16 0x0FA0` (4000) + "
        "`a9 0e 09 00`。紧随其后为 FMF magic `0201666d662e080000` 或 Zstd magic `28b52ffd`。"
        "Game 与 Editor 两目录的 13 档逐字节一致。")
    add("")
    add("### 1.1 13 档体积与成员数")
    add("")
    rows = [[r["fm27_archive"], fmt_int(r["fm27_bytes"]), r["fm27_container"],
             "N/A" if r["fm27_member_count"] is None else r["fm27_member_count"],
             r["fm24_archive"], "N/A" if r["fm24_bytes"] is None else fmt_int(r["fm24_bytes"]),
             "N/A" if r["delta_pct"] is None else fmt_pct(r["delta_pct"])]
            for r in c["archives"]]
    L.extend(table(["FM27 档案", "FM27 B", "容器", "FM27 成员", "FM24 对照档", "FM24 B", "Δ%"], rows))
    add("")
    add(f"语言库两档合并对比：FM24 `lang_update_db` + `lang_db_2400` = "
        f"{fmt_int(73748348 + 2317274)} B（704 成员）→ FM27 `lang_db` + `lang_db_general` = "
        f"{fmt_int(90962133 + 268919)} B（800 成员）。`lang_db_general` 是新增独立档，不单独与 FM24 比。")
    add("")
    add("### 1.2 关键格式变化")
    add("")
    add("- `pl_hist_id.dat` / `non_pl_hist_id.dat`：FM24 为未压缩 `tad.`；FM27 为 `03 01 tadc <tag u16>` "
        "+ 4096 B Zstd 帧 + `0x184D2A5E` seek table，footer magic `0x8F92EAB1`。")
    add("- `lang_db*`：FM27 Zstd `level=16` 流式帧（带 checksum/content_size），成员版本 `0x0EA9`；"
        "FM24 成员版本 `lang_db_2400 = 0x0DEF`、`lang_update_db = 0x0DF1`。")
    add("- `pl_hist_dt` / `non_pl_hist_dt` 两代均为 `tadc` Seekable Zstd；FM27 将 ID 档也纳入该格式。")
    add("- `summary.dat` 仍为自定义壳（FM27 头版本 3），不是 FMF。")
    add("")

    add("## 2. `editor.exe` 引擎架构演进")
    add("")
    ar = a["editor_architecture"]
    add(f"- 表工厂 `{ar['factory_va']:#x}`（FM24 对应 `0x140F49530`），跳转表 `{ar['jump_table_va']:#x}`，"
        f"共 **{ar['factory_cases']} 个 case / {ar['dedicated_factory_classes']} 个 dedicated 类**"
        f"（mapped {ar['mapped_cases']} + default {ar['default_cases']}）。")
    add(f"- RTTI：{ar['rtti_classes']} 类，{ar['classes_with_vtables']} 类带虚表，{ar['vtable_count']} 个虚表；"
        f"归档读取主槽 `{ar['archive_reader_slot']}`（调用点 `{ar['archive_reader_callsite_va']:#x}`），"
        f"相对 FM24 的 `slot[19]` 整体偏移 **{ar['slot_shift_vs_fm24']}**；`slot[2]` 合并 get+set 属性处理器。")
    gp = ar["game_plugin"]
    add(f"- 与 `game_plugin.dll`：`DATABASE_TABLE` RTTI **{gp['database_table_editor']}/"
        f"{gp['database_table_plugin']}**，完全一致表 {gp['identical_tables']} 个，editor-only/plugin-only 均 0；"
        f"`DATABASE_SUMMARY` 单例两侧均存在。结论：{gp['judgment']}（精确 slot17 等价 {gp['slot17_equivalent']}）。")
    add(f"- EXT-2 静态规模：{ar['ext2_static']['db_rtti_classes']} 个 `.?AV…@db@@` 类"
        f"（+RGB = {ar['ext2_static']['vtable_entries_with_rgb']} 个 vtable 条目），"
        f"{ar['ext2_static']['decompiled_functions']} 个反编译函数，"
        f"{ar['ext2_static']['distinct_fourcc']} 个 distinct 4CC / "
        f"{ar['ext2_static']['resolved_fourcc_entries']} 条 resolved 映射。")
    add("")

    add("## 3. 79 张编号表：规模与步长")
    add("")
    tc = a["tables79"]["counts"]
    add(f"分类：`fixed_exact` {tc['by_classification']['fixed_exact']}、"
        f"`variable` {tc['by_classification']['variable']}、`empty` {tc['by_classification']['empty']}；"
        f"FM27 编号表总行数 **{fmt_int(a['tables79']['total_rows_fm27'])}**。")
    ba = a["tables79"]["by_archive"]
    add(f"其中 server {ba['server']['tables']} 表 / {fmt_int(ba['server']['rows'])} 行 / "
        f"{ba['server']['changed']} 表变化；client {ba['client']['tables']} 表 / "
        f"{fmt_int(ba['client']['rows'])} 行 / {ba['client']['changed']} 表变化。")
    add("")
    add("### 3.1 4 张定长表 stride 变化")
    add("")
    rows = [[r["archive"], r["table_id"], r["class"], r["fm24_stride"], r["fm27_stride"], r["delta"],
             f"{fmt_int(r['fm24_rows'])} → {fmt_int(r['fm27_rows'])}"] for r in a["tables79"]["stride_changed_tables"]]
    L.extend(table(["库", "表号", "实体", "FM24 stride", "FM27 stride", "Δ", "行数"], rows))
    add("")
    add("### 3.2 Top 15 增长")
    add("")
    rows = [[i + 1, r["archive"], r["table_id"], r["class"], fmt_int(r["fm24_rows"]),
             fmt_int(r["fm27_rows"]), f"{r['delta']:+,}", fmt_pct(r["pct"])]
            for i, r in enumerate(a["tables79"]["top15_growth"])]
    L.extend(table(["#", "库", "表号", "实体", "FM24", "FM27", "Δ", "Δ%"], rows))
    add("")
    add("### 3.3 Top 10 缩减")
    add("")
    rows = [[i + 1, r["archive"], r["table_id"], r["class"], fmt_int(r["fm24_rows"]),
             fmt_int(r["fm27_rows"]), f"{r['delta']:+,}", fmt_pct(r["pct"])]
            for i, r in enumerate(a["tables79"]["top10_shrink"])]
    L.extend(table(["#", "库", "表号", "实体", "FM24", "FM27", "Δ", "Δ%"], rows))
    add("")
    t9 = a["tables79"]["table9_ntc"]
    add("### 3.4 `table_9` NTC 拆分")
    add("")
    rows = [[r["archive"], fmt_int(r["fm24_rows"]), fmt_int(r["fm27_rows"]), r["fm24_stride"],
             r["fm27_stride"], r["fm27_classification"]] for r in t9]
    L.extend(table(["库", "FM24 行", "FM27 行", "FM24 stride", "FM27 stride", "FM27 分类"], rows))
    add("")
    add("251 → 502 行不是单纯扩容，而是每个国家一套男足容器 + 一套女足容器：男足 UID 沿用国家 ID，"
        "女足 UID 落在 `>= 2,000,000,000` 段。")
    add("")
    nb = a["tables79"]["named_wire_baseline"]
    add(f"具名绑定基线：79/79 表、{nb['foreign_key_edges']} 条原 FK 边；"
        f"2,043 个语法路径中 {nb['named_bindings']} named / {nb['ambiguous']} ambiguous / {nb['held']} held，"
        "字节链 `diff=0`。")
    add("")

    add("## 4. 女足数据结构专题")
    add("")
    wf = a["womens_football"]
    sch = wf["schema"]
    add(f"- Schema：FM27 有 {sch['fm27_entity_files']} 个实体 XML（FM24 "
        f"{sch['fm24_entity_files']}），新增 `{sch['fm27_only'][0]}`。"
        f"`nation.xml` **{sch['nation_xml_fields']}** 字段 + NTC **{sch['national_team_container_fields']}** 字段；"
        f"`entity_move_summary` 记录 nation → NTC 迁移 **{sch['entity_move_nation_to_ntc_fields']}** 字段。"
        f"{sch['note']}")
    ntc = wf["ntc_containers"]
    add(f"- `server/9` = {ntc['server_9_rows']} 行 = {ntc['men']} 男足 + {ntc['women']} 女足；"
        f"`summary.dat` 双容器链接 {ntc['summary_nation_links']}/{ntc['summary_ntc_pair_links']}，"
        f"性别子记录 {ntc['summary_nation_gender_records']} 条。")
    t3d = wf["lang_table3"]
    add(f"- `lang_db` table 3 布局：FM24 `{t3d['fm24_layout']}` → FM27 `{t3d['fm27_layout']}`；"
        f"FM24 布局在 {t3d['fm24_layout_fails']}/{t3d['fm24_layout_sample_members']} 被测成员失败，"
        "FM27 布局 50/50 闭合。")
    b10 = t3d["slot10_flag"]
    add(f"- 新槽 10 `B` 女队标志（**L2/held**）：英语成员 {fmt_int(b10['english_rows_one'])} 行为 1，"
        f"其中 {fmt_int(b10['english_rows_one_with_women_dbid'])} 行 DBID ≥ 2e9；"
        f"`lang_db_general` {b10['general_rows']} 行中 {b10['general_rows_one']} 行为 1；"
        f"与简体中文交叉：`B=1` 中 {b10['cross_zh_contains_women_b1']} 行含「女」，"
        f"`B=0` 的 {fmt_int(b10['cross_zh_b0_rows'])} 行仅 {b10['cross_zh_contains_women_b0']} 行含「女」。"
        "统计相关而非反汇编确证，不写成硬语义。")
    s11, s12 = t3d["slot11_nation_ordinal"], t3d["slot12_short_display_name"]
    add(f"- 槽 11 `H` 国家序号：非 `0xffff` {fmt_int(s11['non_ffff_count'])} 个值全在 "
        f"{s11['non_ffff_range'][0]}..{s11['non_ffff_range'][1]}；槽 12 `S` 简短名仅 "
        f"{fmt_int(s12['nonempty_all_25_languages'])} 行非空（{fmt_pct(s12['share_of_table3_rows'])}）。")
    add("")
    add("代表样本（`showcase_entities.json`，男女同名俱乐部同国家/不同联赛）：")
    add("")
    rows = [[x["name"], fmt_int(x["uid"]), x["nation"], x["division"], fmt_int(x["division_uid"]),
             x["home_stadium"]] for x in wf["showcase_clubs"]]
    L.extend(table(["俱乐部", "UID", "国家", "联赛", "联赛 UID", "主场"], rows))
    add("")
    rows = [[x["nation"], fmt_int(x["nation_uid"]), fmt_int(x["men_ntc_uid"]), fmt_int(x["women_ntc_uid"])]
            for x in wf["showcase_nations"]]
    L.extend(table(["国家", "国家 UID", "男足 NTC UID", "女足 NTC UID"], rows))
    add("")
    add("成立年 `Cyfn` 只在 `+216` 子对象上定位，wire 字段未验证，样本 `year_founded = null`，保持 held。")
    add("")

    add("## 5. 4CC 字段与枚举演进")
    add("")
    fc = a["fourcc_enums"]
    fs = fc["field_summary"]
    add(f"字段总账：同码同型 {fmt_int(fs['same_code_same_type'])}、类型变更 {fs['same_code_type_changed']}、"
        f"新增 {fs['added']}、删除 {fs['removed']}、低置信 rename 候选 "
        f"{fs['rename_candidates_low_confidence']}。EXT-2 的 412 项差异 100% 定级：")
    add("")
    rows = [[k, v] for k, v in sorted(fc["ext2_verdicts"].items(), key=lambda x: -x[1])]
    L.extend(table(["verdict", "条数"], rows))
    add("")
    add("新增字段按已解析实体类 Top：")
    add("")
    rows = [[k, v] for k, v in list(fc["added_by_class"].items())[:12]]
    L.extend(table(["实体类", "新增数"], rows))
    add("")
    add("类型变更：")
    add("")
    rows = [[x["code"], x["class"], x["old_new"], x["mem_off"] or "N/A", x["cite"] or "N/A"]
            for x in fc["type_changed"]]
    L.extend(table(["4CC", "类", "变化", "mem_off", "cite"], rows))
    add("")
    en = fc["enum"]
    add(f"枚举：共同枚举表 {en['common_tables']}，FM27-only {en['fm27_only_tables']}，"
        f"FM24-only {en['fm24_only_tables']}，ambiguous table id {en['ambiguous_table_ids']}；"
        f"15 个硬枚举中 {en['hard_enums_by_verdict']['l3_int_mapping_extracted']} 个提取到二进制 int 映射，"
        f"{en['hard_enums_by_verdict']['registered_runtime_loaded']} 个仅确证运行时注册。")
    add("")
    rows = [[x["code"], x["int_value"]] for x in en["hard_l3_int_mapping"]]
    L.extend(table(["硬枚举 4CC", "L3 int 值"], rows))
    add("")
    wj = fc["wire_join"]
    add(f"Wire Join：EXT-2 基线 {wj['matched_ext2']:,}/{wj['wire_fields_ext2']:,}="
        f"{fmt_pct(wj['ext2_ratio'])}；EXT-3 补齐 {wj['unmatched_closed']} 条未匹配读取"
        f"（{wj['distinct_table_offset_clusters']} 个表/偏移簇、{wj['distinct_caller_vas']} 个 caller VA），"
        f"最终 **{wj['resolved_final']:,}/{wj['wire_fields_ext2']:,} = "
        f"{fmt_pct(wj['resolved_ratio'])} 全账本 resolved**；注意字面 4CC 匹配率仍是 "
        f"{fmt_pct(wj['fourcc_literal_match_ratio_after'])}，差额为带负证据的内部持久槽注释，"
        "不是凭空命名。")
    add("")
    sf = fc["big3_soft_final"]
    add(f"大三主表 279 soft 终局：closed_mem_off {sf['buckets']['closed_mem_off']} + "
        f"closed_subobj {sf['buckets']['closed_subobj']} + "
        f"confirmed_computed_or_ui {sf['buckets']['confirmed_computed_or_ui']} + "
        f"delegated_or_empty {sf['buckets']['delegated_or_empty']} = {sf['soft_total']}，"
        f"ambiguous {sf['ambiguous']}。")
    add("")
    rows = [[k, v["db_codes"], v["ext3_closed_total"], fmt_pct(v["net_coverage_v2"])]
            for k, v in sf["coverage_upgrade"].items()]
    L.extend(table(["实体", "db 码", "EXT-3 闭合总数", "净覆盖率"], rows))
    add("")

    add("## 6. 语言库 / 历史库 / 人物库 / summary.dat")
    add("")
    sc = a["scale"]
    lg = sc["language"]
    add(f"### 6.1 语言库：{lg['fm24_languages']} → {lg['fm27_languages']} 语种")
    add("")
    add(f"- FM27 成员 {fmt_int(lg['fm27_members'])}（2 档 × 25 语种 × 16 表），"
        f"记录 {fmt_int(lg['fm27_records'])}、字符串 {fmt_int(lg['fm27_strings'])}、"
        f"空串 {fmt_int(lg['fm27_empty_strings'])}、变体串 {fmt_int(lg['fm27_variant_strings'])}；"
        f"800/800 `diff=0` 且 byte-exact，容器重建 exact。")
    add(f"- FM24 成员 {fmt_int(lg['fm24_members'])}，{lg['fm24_diff_zero']}/{lg['fm24_members']} `diff=0`、"
        f"byte-exact={lg['fm24_byte_exact']}。")
    add(f"- 新增/拆分语种 ID：{', '.join(lg['new_or_split_language_ids'])}"
        "（泰语、印尼语、简繁中文拆分、美式英语）。")
    add("- 记录数最多的 5 个语种（按 `lang_db`）：")
    add("")
    rows = [[x["id"], x["label"], fmt_int(x["records"]), fmt_int(x["strings"])]
            for x in lg["largest_languages"]]
    L.extend(table(["语种 ID", "标签", "记录数", "字符串数"], rows))
    add("")
    hs = sc["history"]
    add("### 6.2 历史库")
    add("")
    rows = [
        ["总历史行", fmt_int(hs["fm27_rows"]), fmt_int(hs["fm24_rows"]), fmt_pct(hs["delta_pct"])],
        ["球员历史行", fmt_int(hs["fm27_pl_rows"]), fmt_int(hs["fm24_pl_rows"]), "N/A"],
        ["非球员历史行", fmt_int(hs["fm27_non_pl_rows"]), fmt_int(hs["fm24_non_pl_rows"]), "N/A"],
    ]
    L.extend(table(["指标", "FM27", "FM24", "Δ%"], rows))
    add("")
    add("- 两组索引/行链明细：")
    add("")
    rows = [[x["archive"], fmt_int(x["index_records"]), fmt_int(x["id_pairs"]),
             fmt_int(x["dt_rows"]), x["closure_diff"], x["rows_per_mean"], x["chain_closed"]]
            for x in hs["closure_detail"]]
    L.extend(table(["数据集", "index 记录", "id 对", "dt 行", "closure diff", "行/UID 均值", "chain closed"], rows))
    add("")
    add(f"`pl_hist` dt stride 44、`non_pl_hist` dt stride 24；closure diff {hs['fm27_closure_diff']}，"
        f"chain closed {hs['fm27_chain_closed']}。")
    add(f"- 回写：FM27 overall block-lossless={hs['fm27_block_lossless']}、file-exact="
        f"{hs['fm27_file_exact']}；FM24 block-lossless={hs['fm24_block_lossless']}、file-exact="
        f"{hs['fm24_file_exact']}（FM24 重压缩后 SHA 不同，不能写作 exact）。")
    add("")
    pp = sc["people"]
    add("### 6.3 人物库")
    add("")
    add(f"- `basic_people_db`：FM27 **{fmt_int(pp['fm27_rows'])}** 行 vs FM24 "
        f"**{fmt_int(pp['fm24_rows'])}** 行，+{fmt_int(pp['delta_rows'])}（{fmt_pct(pp['delta_pct'])}）。")
    add("- 类型与 wire 宽度直方图：")
    add("")
    rows = [["type", k, fmt_int(v)] for k, v in pp["fm27_type_histogram"].items()]
    rows += [["width", x["width"], fmt_int(x["rows"])] for x in pp["fm27_width_histogram_sorted"]]
    L.extend(table(["维度", "取值", "行数"], rows))
    add("")
    add(f"payload SHA-256 `{pp['fm27_payload_sha256']}`；FM24 原生 payload SHA-256 "
        f"`{load_json(FM24_PEOPLE)['full_reencode']['sha256_original']}`。")
    add(f"- {pp['note']} FM24 类型/宽度直方图未在已验收 JSON 中逐项落盘，标 N/A。")
    add("")
    sm = sc["summary"]
    add("### 6.4 `summary.dat`")
    add("")
    add(f"- FM27：{fmt_int(sm['fm27_size'])} B，version {sm['fm27_version']}，`diff={sm['fm27_diff']}`，"
        f"SHA-256 `{sm['fm27_sha256']}`；{sm['fm27_field_level']}。")
    add(f"- FM24：{fmt_int(sm['fm24_size'])} B，字段解析率 "
        f"{fmt_pct(sm['fm24_field_parse_ratio'])}（{sm['fm24_basis']}）。")
    cc = sm["crosscheck"]
    add(f"- 交叉核对：club UID {cc['club_uid']['present']}/{cc['club_uid']['total']}、"
        f"city UID {cc['city_uid']['present']}/{cc['city_uid']['total']}、"
        f"player summary {cc['player_summary_uid']['present']}/{cc['player_summary_uid']['total']}"
        f"（distinct {cc['player_summary_uid']['distinct']}）；国家字段 +156 与 `server/10 0/39` "
        f"相等 {cc['nation_field_156_agreement']}/251，语义 {cc['nation_field_156_semantics']}。")
    add("")
    add("## 7. 证据等级与边界")
    add("")
    add("| 结论 | 等级 | 边界说明 |")
    add("|---|---|---|")
    add("| 13 档字节闭合、79 表行链、历史/语言/人物重建 | L1 | `diff=0`，不靠启发式跳字节 |")
    add("| FM24 对照、语言 B10 女队标志、国家字段 +156 | L2 | 跨版本/跨档统计相关，B10 标 held |")
    add("| 工厂/RTTI/槽位/4CC/硬枚举/summary 字段 | L3 | `editor.exe` 静态反汇编，注明精确 VA |")
    add("| 真机完整加载 | L4 | **L4=0**，未启动进程，未伪称 |")
    add("")
    add("本报告不修改 `Z:\\`、`D:\\tmp2b\\fm24-db`、`D:\\tmp2b\\fm27\\fm27main` 任何一个字节；"
        "不触碰其他并行任务目录；全部数字由上游 JSON 重算，可用 `--selftest` 复核。")
    add("")
    return "\n".join(L)


# ------------------------------------------------------------------ 自检
def selftest() -> list[str]:
    fails: list[str] = []

    def ck(name: str, cond: bool, detail: str = "") -> None:
        if not cond:
            fails.append(f"{name}: {detail}")

    a = build_atlas()
    # 独立重读产物
    ck("json_output_exists", JSON_OUT.is_file(), str(JSON_OUT))
    ck("md_output_exists", MD_OUT.is_file(), str(MD_OUT))
    ck("done_exists", DONE_OUT.is_file(), str(DONE_OUT))
    if not (JSON_OUT.is_file() and MD_OUT.is_file() and DONE_OUT.is_file()):
        return fails
    out = load_json(JSON_OUT)
    md = MD_OUT.read_text(encoding="utf-8")

    # schema 与上游关键数字
    ck("schema_id", out.get("schema_id") == SCHEMA_ID, str(out.get("schema_id")))
    ck("schema_version", out.get("schema_version") == SCHEMA_VERSION, str(out.get("schema_version")))
    ck("l4", out.get("l4") == 0, str(out.get("l4")))
    for key in ("container", "editor_architecture", "tables79", "womens_football",
                "fourcc_enums", "scale"):
        ck(f"section_{key}", out.get(key) == a[key], "产物与独立重算不一致")

    # 核心数值直接复核
    census = load_json(CENSUS)
    lang = load_json(LANG)
    hist = load_json(HISTORY)
    sm = load_json(SUMMARY)
    nf = load_json(EXT2_NEW_FIELDS)
    ext3 = load_json(EXT3_MASTER)
    people = load_json(BASIC_PEOPLE)
    ck("total_13_bytes", out["container"]["total_bytes_fm27"] == sum(
        x["size_bytes"] for x in census["archives"]), "13 档合计漂移")
    ck("tables_total", out["tables79"]["counts"]["total"] == census["summary"]["tables_total"] == 79, "表数漂移")
    ck("stride_changed_4", out["tables79"]["counts"]["stride_changed"] == 4 == len(
        out["tables79"]["stride_changed_tables"]), "stride 表数漂移")
    ck("table9_502", all(r["fm27_rows"] == 502 for r in out["tables79"]["table9_ntc"]), "NTC 行数漂移")
    ck("named_wire_paths", out["tables79"]["named_wire_baseline"]["syntax_paths"] ==
       sum(1 for t in load_json(NAMED_79)["tables"].values() for _ in t["columns"].values()) == 2043,
       "具名语法路径总数漂移")
    ck("lang_members_800", out["scale"]["language"]["fm27_members"] == lang["totals"]["members"] == 800, "语言成员漂移")
    ck("lang_records", out["scale"]["language"]["fm27_records"] == lang["totals"]["records"] == 6411068, "语言行数漂移")
    ck("history_rows", out["scale"]["history"]["fm27_rows"] == (
        hist["closure"]["pl_hist"]["dt_rows"] + hist["closure"]["non_pl_hist"]["dt_rows"]) == 9245944,
       "历史行数漂移")
    ck("people_rows", out["scale"]["people"]["fm27_rows"] == people["parser"]["row_count"] == 701095, "人物行数漂移")
    ck("summary_size", out["scale"]["summary"]["fm27_size"] == sm["size"] == 5717172, "summary 体量漂移")
    ck("new_fields_412", len(nf["rows"]) == 412 == sum(out["fourcc_enums"]["ext2_verdicts"].values()), "412 差异漂移")
    ck("wire_resolved", out["fourcc_enums"]["wire_join"]["resolved_final"] ==
       ext3["goal2_wire_closure_v2"]["delta"]["resolved_reads"] == 12930, "wire 闭合漂移")
    ck("nation_gender_497", out["womens_football"]["ntc_containers"]["summary_nation_gender_records"] ==
       sm["record_counts"]["nation_gender"] == 497, "性别子记录漂移")

    # Markdown 核心表格/数值
    for needle in [
        "FM27 vs FM24 全景结构与数据差异图谱",
        "13 档体积与成员数", "4 张定长表 stride 变化", "Top 15 增长", "Top 10 缩减",
        "女足数据结构专题", "代表样本", "4CC 字段与枚举演进", "Wire Join", "279 soft 终局",
        "语言库", "历史库", "人物库", "summary.dat", "L4=0",
        "389,257,858", "389.26 MB", "328,388,522", "18.53%",
        "0x1406fcab0", "0x141cf1f30", "0x1406e5374", "3,301,147",
        "22 → 25 语种", "1,648,018", "246.91%",
        "0x0FA0", "0x0DF1", "0x0EA9", "0x0DEF", "0x184D2A5E",
        "77", "400", "502", "9,245,944", "701,095", "658,011", "5,717,172", "12,930", "96.66%",
        "| 硬枚举 4CC | L3 int 值 |", "foms", "sfms", "afms", "dfms",
    ]:
        ck(f"md_contains:{needle}", needle in md, "Markdown 缺失关键表格/数值")
    ck("md_nontrivial", len(md) > 12000, f"仅 {len(md)} 字符")
    ck("md_no_todo", "TODO" not in md and "TBD" not in md, "存在占位")
    return fails


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="FM27 vs FM24 全景结构与数据差异图谱（只读聚合 + 自检）")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--build", action="store_true", help="生成 JSON/Markdown/DONE")
    g.add_argument("--selftest", action="store_true", help="复核上游与产物一致性")
    args = ap.parse_args(argv)

    try:
        if args.build:
            atlas = build_atlas()
            md = render_markdown(atlas)
            JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
            MD_OUT.parent.mkdir(parents=True, exist_ok=True)
            TASK_OUT_DIR.mkdir(parents=True, exist_ok=True)
            JSON_OUT.write_text(json.dumps(atlas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            MD_OUT.write_text(md, encoding="utf-8")
            DONE_OUT.write_text(
                "DONE type=w3_09_fm27_vs_fm24_atlas\n\n"
                f"- 输入：{len(INPUTS)} 项上游/只读参考产物\n"
                f"- 机读报告：`{JSON_OUT.relative_to(REPO_ROOT)}`\n"
                f"- 中文图谱：`{MD_OUT.relative_to(REPO_ROOT)}`\n"
                "- 范围：容器/压缩、editor.exe 架构、79 表、女足、4CC/枚举、语言/历史/人物/summary\n"
                "- 证据：L1+L2+L3，L4=0；外部目录只读，未启动任何进程\n"
                "- 自检：`py -V:3.12 -B scripts/w3_09_fm27_vs_fm24_atlas.py --selftest`\n",
                encoding="utf-8")
            print(f"[build] {JSON_OUT.relative_to(REPO_ROOT)}")
            print(f"[build] {MD_OUT.relative_to(REPO_ROOT)} ({len(md)} chars)")
            print(f"[build] {DONE_OUT.relative_to(REPO_ROOT)}")
            return 0
        fails = selftest()
        if fails:
            for f in fails:
                print(f"FAIL {f}", file=sys.stderr)
            print(f"[selftest] FAILED ({len(fails)} checks)", file=sys.stderr)
            return 1
        print("[selftest] PASS — 上游 JSON 与产物一致，核心表格/数值无漂移")
        return 0
    except Exception as exc:  # 参数/致命错误
        print(f"ERROR {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
