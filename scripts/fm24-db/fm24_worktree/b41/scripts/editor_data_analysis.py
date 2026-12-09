#!/usr/bin/env python3
"""Static FM24 editor-data/schema comparison. Run with: python -I scripts/editor_data_analysis.py"""
import collections
import datetime
import json
import os
import pathlib
import re
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation

ROOT = pathlib.Path.cwd()
DATA = ROOT / "reports" / "editor_data"
SCHEMA_PATH = ROOT / "reports" / "editor_schema" / "master.json"
EXTRAS_PATH = ROOT / "reports" / "editor_schema" / "enum_extras.json"
master = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
field_codes = master["field_codes"]
index = json.loads((DATA / "index.json").read_text(encoding="utf-8"))
index_by_name = {pathlib.Path(x["file"]).name: x for x in index}
CURRENT_UNRESOLVED_ENUM_REFS = master["meta"].get("enum_refs_unresolved", [])
MERGED_ENUM_REFS = master["meta"].get("enum_extras_merged", {}).get("added", [])
TASK_ENUM_REFS = CURRENT_UNRESOLVED_ENUM_REFS or MERGED_ENUM_REFS
STRUCTURAL_IDS = {"files", "verf", "competition", "db_changes", "file_type"}
FOUR = re.compile(r"^[A-Za-z0-9+]{4}$")

# Explanations are deliberately phrased as observations or hypotheses, not schema definitions.
SEMANTICS = {
    "database_table_type": "数据库变更记录的表类型/实体类别编号（由 db_changes 上下文推断，枚举定义未收录）。",
    "db_unique_id": "数据库记录的 large 型唯一标识（名称和变更记录位置支持；具体生成方式未知）。",
    "db_random_id": "数据库记录随机/辅助 ID（依据字段名；用途未由 schema 定义）。",
    "property": "数据库变更目标属性代码，存为 unsigned；属性码具体映射不在 master.field_codes。",
    "new_value": "变更后的值或其序列化子树。",
    "DBID": "数据库记录编号；与 competition 引用中的 large ID 配对出现。",
    "is_client_field": "是否为客户端/显示字段的标志（按名称推断）。",
    "is_language_field": "是否为语言/本地化字段的标志（按名称推断）。",
    "Nnat": "四字符数据库字段代码；出现在 nation 记录引用位置，可能是 nation 引用字段，未有 schema 定义。",
    "dcty": "四字符数据库字段代码；在 new_value 子树中出现，具体含义未解析。",
    "lsop": "四字符数据库字段代码；在数据库变更值中出现，具体含义未解析。",
    "odvl": "数据库变更记录中的额外旧值/原始值候选（与 new_value 同现；此释义为推断）。",
    "ratio": "名为 ratio 的整数字段，出现在数据库变更的嵌套值中；范围/语义未由 schema 定义。",
    "contents": "large/整数型 contents 子字段或打包载荷；从位置可见其在记录/引用子树中，编码未知。",
    "eytr": "四字符数据库字段代码，出现在 olvl 嵌套值中，具体含义未知。",
    "chtf": "四字符数据库字段代码，出现在数据库变更新值子树中，具体含义未知。",
    "hjtw": "四字符数据库字段代码，出现在数据库变更新值子树中，具体含义未知。",
    "file_type": "顶层 files 记录类型判别值（观测到 nation/comp/parent_comp/international），结构性，不是 schema 字段代码。",
    "author": "编辑器 XML 头部作者元数据；样本为空，schema 未定义。",
    "beta": "编辑器头部 beta 标志，schema 未定义。",
    "orvs": "编辑器头部字符串元数据，样本为空；用途未知。",
    "svvs": "编辑器头部/版本相关字符串（样本为 2430），具体语义未知。",
    "rule_group_version": "规则组版本/格式号，样本为 1536；非比赛规则字段。",
    "EDfb": "四字符头部元数据，样本为空；用途未知。",
    "EDvb": "四字符头部整数字段，样本为 1；用途未知。",
    "EdBr": "四字符分支/branch 元数据候选（值 main）；具体定义未知。",
    "EdDt": "四字符日期元数据（XML 日期属性）；含义可能为编辑/保存时间，未证实。",
    "UNTX": "四字符本地化/UI 文本元数据（值为规则面板路径文本）；具体定义未知。",
    "XSvC": "四字符头部整数元数据；数值在版本间变动，具体语义未知。",
    "SubF": "国际赛事子目录路径（按样本值和国际赛事上下文推断）。",
    "percentage_initial_tv_money": "初始电视转播金百分比（按字段名及其 competition 顶层位置推断）。",
    "comp_inactive": "competition 是否停用标志（按字段名推断）。",
    "add_sub_comp_history_to_main_comp_history": "是否把子赛事历史并入主赛事历史（按字段名推断）。",
    "allow_sub_comp_own_screen": "子赛事是否显示独立页面标志（按字段名推断）。",
    "dont_process_as_champions": "是否不把该轮/队按冠军处理（按字段名推断）。",
    "games_banned": "禁赛场次值（按字段名/discipline_rules 位置推断）。",
    "ban_scope": "禁赛适用范围（值 all_comps_in_nation；按字段名推断）。",
    "decision_date": "纪律决定日期策略（如 next_week / 24th_of_month；按字段名推断）。",
    "red_card_rule": "红牌纪律策略（按枚举样式值和 discipline_rules 位置观察；schema 缺定义）。",
    "sort_stage_teams": "阶段球队排序策略（值 desc_seeding；按字段名推断）。",
    "use_game_rules": "是否/如何使用游戏规则的开关（出现 boolean 与字符串值；schema 未定义，需区分上下文）。",
    "has_sub_divisions": "是否存在子级联赛标志（按字段名推断）。",
    "lower_division": "低级别联赛关联槽位/空值（按字段名和 null 观察推断）。",
    "upper_division": "高级别联赛关联槽位/空值（按字段名和 null 观察推断）。",
    "number_child_competitions": "子赛事数量计数（按字段名推断）。",
    "newgen_intake_variance": "新生代球员入队波动值（按字段名推断）。",
    "send_news": "赛事新闻策略/级别（值 chosen；按字段名推断）。",
    "send_news_start": "转会窗口开始时新闻开关（按名称/transfer_windows 位置推断）。",
    "send_news_end": "转会窗口结束时新闻开关（按名称/transfer_windows 位置推断）。",
    "send_news_media_speculation": "媒体猜测新闻开关（按字段名推断）。",
    "does_use_transfer_deadline_day_activity": "是否启用转会截止日活动（按字段名推断）。",
    "can_view_parent_comp": "是否允许查看父赛事（按字段名推断）。",
    "dont_organise_teams_into_child_comps": "是否不把球队编入子赛事（按字段名推断）。",
    "use_regional_division_for_child_comp_allocation": "子级分配是否采用区域联赛（按字段名推断）。",
    "use_regional_divisions_to_organise_teams": "是否用区域联赛组织球队（按字段名推断）。",
    "skip_teams_with_fate_already": "分配时跳过已有 fate 的球队（按字段名推断）。",
    "use_for_straight_red": "纪律设置是否用于直接红牌（按字段名推断）。",
    "actual_comp_flags": "实际赛事标志/位字段（按字段名推断，编码未知）。",
    "stage_flags": "阶段标志字符串（按字段名推断，编码未知）。",
    "id_1": "日期/赛程记录中的第一标识字段（schedule/dates 上下文；具体含义未知）。",
    "id_2": "日期/赛程记录中的第二标识字段（schedule/dates 上下文；具体含义未知）。",
    "clear_yellow_cards": "是否清除黄牌累积（按字段名推断）。",
    "is_first_year": "是否为首年标志（按字段名推断）。",
    "randomise_teams": "是否随机化球队（按字段名推断）。",
    "draw_date_to_stage_setup_day": "抽签日是否绑定阶段设置日（按字段名推断）。",
    "number_stadiums": "球场池/容量规则中的球场数量（按字段名推断）。",
    "hide_rules_until_stage_is_added": "是否等阶段加入后再显示规则（按字段名推断）。",
    "next_round_for_winner": "胜者后续轮次/阶段索引（值 -1 可能为 sentinel，推断）。",
    "next_round_for_loser": "负者后续轮次/阶段索引（值 -1 可能为 sentinel，推断）。",
    "last_day_of_season_stage_index": "赛季最后一天关联阶段索引（值 -1 可能代表未设置，推断）。",
    "clear_teams_if_not_enough_teams": "球队不足时是否清空球队（按字段名推断）。",
    "dont_add_stage_if_not_enough_teams": "球队不足时是否不创建阶段（按字段名推断）。",
    "is_league_fixtures": "是否为联赛赛程标志（按字段名推断）。",
    "randomise_stadiums": "是否随机选择球场（按字段名推断）。",
    "stage_finished_actions": "阶段结束动作（观测值 add_history_record；定义未知）。",
    "dont_scan": "config.xml 扫描控制标志（按名称/单字段 config 上下文推断）。",
}


def class_id(identifier, tag):
    if identifier in STRUCTURAL_IDS:
        return "structural"
    if tag in ("record", "list") and identifier not in field_codes:
        return "structural"
    if identifier in field_codes:
        locs = field_codes[identifier].get("locations", [])
        if len(identifier) == 4 and any(x.startswith("database/database/") for x in locs):
            return "database_4char_code"
        return "schema_editor_code"
    if FOUR.fullmatch(identifier or ""):
        return "database_4char_candidate"
    return "unknown"


def node_segment(node):
    return node["tag"] + (f"[{node['id']}]" if node.get("id") is not None else "")


def walk_tree(node, path=""):
    yield node, path
    counts = collections.Counter()
    for child in node.get("children", []):
        segment = node_segment(child)
        counts[child["tag"]] += 1
        suffix = f"#{counts[child['tag']]}" if counts[child["tag"]] > 1 else ""
        yield from walk_tree(child, path + "/" + segment + suffix)


def canonical(node):
    return (node.get("tag"), node.get("id"), node.get("value"), tuple(canonical(c) for c in node.get("children", [])))


def direct_child(node, identifier):
    return next((x for x in node.get("children", []) if x.get("id") == identifier), None)


def file_records_and_paths(tree):
    paths = {id(n): p for n, p in walk_tree(tree)}
    files_node = next((n for n in tree.get("children", []) if n.get("id") == "files" and n.get("tag") == "list"), None)
    result = []
    if files_node is None:
        return [], paths
    for idx, rec in enumerate(files_node.get("children", []), 1):
        ft = direct_child(rec, "file_type")
        comp = direct_child(rec, "competition")
        comp_info = None
        if comp is not None:
            if comp.get("tag") == "record":
                ident = direct_child(comp, "id")
                dbid = direct_child(comp, "DBID")
                cval = direct_child(comp, "competition")
                comp_info = {
                    "encoding": "record",
                    "marker_tag": ident.get("tag") if ident else None,
                    "marker_value": ident.get("value") if ident else None,
                    "DBID": dbid.get("value") if dbid else None,
                    "DBID_tag": dbid.get("tag") if dbid else None,
                    "competition_value": cval.get("value") if cval else None,
                    "competition_tag": cval.get("tag") if cval else None,
                }
            else:
                comp_info = {"encoding": "scalar", "tag": comp.get("tag"), "value": comp.get("value")}
        scalars = {}
        list_counts = {}
        for child in rec.get("children", []):
            if child.get("id") and child.get("tag") not in ("record", "list"):
                scalars.setdefault(child["id"], []).append(child.get("value"))
            if child.get("tag") == "list" and child.get("id"):
                list_counts[child["id"]] = len(child.get("children", []))
        result.append({
            "record_index": idx,
            "path": paths.get(id(rec)),
            "file_type": ft.get("value") if ft else None,
            "year": (direct_child(rec, "year") or {}).get("value"),
            "branch": (direct_child(rec, "branch") or {}).get("value"),
            "nation": (direct_child(rec, "nation") or {}).get("value"),
            "competition": comp_info,
            "top_level_list_child_counts": list_counts,
            "top_level_scalar_values": scalars,
        })
    return result, paths


def suspicious(rows):
    zero, minus, huge = [], [], []
    byzero, byminus, byhuge = collections.Counter(), collections.Counter(), collections.Counter()
    for row in rows:
        if row.get("tag") not in ("integer", "unsigned", "large", "real", "float") or row.get("value") is None:
            continue
        try:
            number = Decimal(str(row["value"]))
        except (InvalidOperation, ValueError):
            continue
        identifier = row.get("id") or "(no-id)"
        item = {"id": row.get("id"), "tag": row["tag"], "value": row.get("value"), "path": row["path"]}
        if number == 0:
            byzero[identifier] += 1
            if len(zero) < 20:
                zero.append(item)
        if number == -1:
            byminus[identifier] += 1
            if len(minus) < 20:
                minus.append(item)
        if abs(number) > Decimal(2**53):
            byhuge[(row["tag"], identifier)] += 1
            if len(huge) < 20:
                huge.append(item)
    return {
        "zero": {"count": sum(byzero.values()), "by_id": dict(sorted(byzero.items(), key=lambda x: (-x[1], x[0]))), "sample_paths": zero},
        "minus_one": {"count": sum(byminus.values()), "by_id": dict(sorted(byminus.items(), key=lambda x: (-x[1], x[0]))), "sample_paths": minus},
        "absolute_numeric_value_over_2_pow_53": {
            "count": sum(byhuge.values()),
            "by_tag_and_id": [{"tag": k[0], "id": k[1], "count": v} for k, v in byhuge.most_common()],
            "sample_paths": huge,
            "note": "大多数是 large 类型数据库/competition 引用，不自动视为错误；阈值用于提示精度风险。",
        },
    }


def duplicate_lists(tree):
    output = []
    for node, path in walk_tree(tree):
        if node.get("tag") != "list":
            continue
        seen = collections.defaultdict(list)
        counts = collections.Counter()
        for idx, child in enumerate(node.get("children", []), 1):
            segment = node_segment(child)
            counts[child["tag"]] += 1
            suffix = f"#{counts[child['tag']]}" if counts[child["tag"]] > 1 else ""
            child_path = path + "/" + segment + suffix
            seen[canonical(child)].append((idx, child_path, child))
        for group in seen.values():
            if len(group) > 1:
                output.append({
                    "list_path": path,
                    "duplicate_count": len(group),
                    "entry_paths": [item[1] for item in group],
                    "entry_tag": group[0][2].get("tag"),
                    "entry_id": group[0][2].get("id"),
                    "representative_subtree": group[0][2],
                })
    return output


def walk_with_wrapper(tree):
    def recurse(node, path="", inside=False):
        current = inside or (node.get("tag") == "record" and node.get("id") == "competition")
        yield node, path, current
        counts = collections.Counter()
        for child in node.get("children", []):
            segment = node_segment(child)
            counts[child["tag"]] += 1
            suffix = f"#{counts[child['tag']]}" if counts[child["tag"]] > 1 else ""
            yield from recurse(child, path + "/" + segment + suffix, current)
    yield from recurse(tree)


def competition_analysis(tree):
    shapes = collections.Counter()
    shape_paths = collections.defaultdict(list)
    markers = collections.Counter()
    scalar_all = collections.Counter()
    scalar_wrapped = collections.Counter()
    scalar_standalone = collections.Counter()
    values_by_tag = collections.defaultdict(set)
    standalone_values = collections.defaultdict(set)
    pair_counts = collections.Counter()
    pair_paths = collections.defaultdict(list)
    db_to_large = collections.defaultdict(set)
    large_to_db = collections.defaultdict(set)
    for node, path, in_wrapper in walk_with_wrapper(tree):
        if node.get("id") == "competition" and node.get("tag") == "record":
            shape = tuple(f"{child['tag']}:{child.get('id')}" for child in node.get("children", []))
            shapes[shape] += 1
            if len(shape_paths[shape]) < 3:
                shape_paths[shape].append(path)
            marker = direct_child(node, "id")
            if marker:
                markers[(marker.get("tag"), marker.get("value"))] += 1
            dbid = direct_child(node, "DBID")
            comp = direct_child(node, "competition")
            if dbid and comp and comp.get("tag") == "large":
                pair = (str(dbid.get("value")), str(comp.get("value")))
                pair_counts[pair] += 1
                db_to_large[pair[0]].add(pair[1])
                large_to_db[pair[1]].add(pair[0])
                if len(pair_paths[pair]) < 3:
                    pair_paths[pair].append(path)
        elif node.get("id") == "competition" and node.get("tag") in ("integer", "unsigned", "large"):
            tag, value = node["tag"], str(node.get("value"))
            scalar_all[tag] += 1
            values_by_tag[tag].add(value)
            if in_wrapper:
                scalar_wrapped[tag] += 1
            else:
                scalar_standalone[tag] += 1
                standalone_values[tag].add(value)
    pairs = [
        {"DBID": dbid, "large_competition_id": large, "occurrences": count, "sample_paths": pair_paths[(dbid, large)]}
        for (dbid, large), count in sorted(pair_counts.items(), key=lambda x: (int(x[0][0]), int(x[0][1])))
    ]
    return {
        "record_id_competition_wrapper_count": sum(shapes.values()),
        "record_wrapper_shapes": [{"children": list(shape), "count": count, "sample_paths": shape_paths[shape]} for shape, count in shapes.most_common()],
        "wrapper_id_marker_values": [{"tag": key[0], "value": key[1], "count": value} for key, value in markers.most_common()],
        "scalar_competition_id_occurrences_by_tag": dict(scalar_all),
        "scalar_competition_unique_values_by_tag": {key: len(value) for key, value in values_by_tag.items()},
        "scalar_competition_values_inside_record_wrapper_by_tag": dict(scalar_wrapped),
        "standalone_scalar_competition_occurrences_by_tag": dict(scalar_standalone),
        "standalone_scalar_competition_unique_values_by_tag": {key: len(value) for key, value in standalone_values.items()},
        "DBID_to_large_pairs": pairs,
        "DBID_large_mapping_conflicts": {
            "DBID_with_multiple_large_values": sum(len(value) > 1 for value in db_to_large.values()),
            "large_value_with_multiple_DBIDs": sum(len(value) > 1 for value in large_to_db.values()),
        },
        "integer_competition_values_also_seen_as_DBID": sorted(set(db_to_large) & values_by_tag.get("integer", set()), key=lambda x: int(x)),
        "standalone_integer_competition_values_also_seen_as_DBID": sorted(set(db_to_large) & standalone_values.get("integer", set()), key=lambda x: int(x)),
        "standalone_large_values_also_seen_in_DBID_large_pairs": len(set(large_to_db) & standalone_values.get("large", set())),
    }


# User XML inputs are represented by the already parsed index/tree/fields artifacts.
file_summaries = {}
all_missing = collections.defaultdict(lambda: {
    "files": collections.Counter(), "tags": collections.Counter(), "values": collections.Counter(),
    "classes": collections.Counter(), "paths": collections.defaultdict(list),
})
for fields_path in sorted(DATA.glob("*.fields.json")):
    stem = fields_path.name[:-12]
    tree_path = DATA / (stem + ".tree.json")
    rows = json.loads(fields_path.read_text(encoding="utf-8"))
    tree = json.loads(tree_path.read_text(encoding="utf-8"))
    tree_nodes = list(walk_tree(tree))
    id_counter = collections.Counter()
    id_tags = collections.defaultdict(collections.Counter)
    id_values = collections.defaultdict(collections.Counter)
    id_paths = collections.defaultdict(list)
    class_occurrences = collections.Counter()
    class_ids = collections.defaultdict(set)
    for node, path in tree_nodes:
        identifier = node.get("id")
        if not identifier:
            continue
        category = class_id(identifier, node["tag"])
        id_counter[identifier] += 1
        id_tags[identifier][node["tag"]] += 1
        class_occurrences[category] += 1
        class_ids[category].add(identifier)
        if node.get("value") is not None:
            id_values[identifier][str(node.get("value"))] += 1
        if len(id_paths[identifier]) < 8:
            id_paths[identifier].append(path)
        if identifier not in field_codes:
            aggregate = all_missing[identifier]
            aggregate["files"][stem] += 1
            aggregate["tags"][node["tag"]] += 1
            aggregate["classes"][category] += 1
            if node.get("value") is not None:
                aggregate["values"][str(node.get("value"))] += 1
            if len(aggregate["paths"][stem]) < 8:
                aggregate["paths"][stem].append(path)
    file_records, _ = file_records_and_paths(tree)
    file_types = collections.Counter(r["file_type"] for r in file_records if r.get("file_type") is not None)
    top_lists = [
        {"id": node.get("id"), "path": path, "child_count": len(node.get("children", []))}
        for node, path in tree_nodes if node.get("tag") == "list" and path and path.count("/") == 1
    ]
    dbchanges = next((node for node in tree.get("children", []) if node.get("id") == "db_changes" and node.get("tag") == "list"), None)
    empty_verf = [path for node, path in tree_nodes if node.get("id") == "verf" and node.get("tag") == "list" and not node.get("children")]
    id_occurrences = sum(id_counter.values())
    matched = sum(count for identifier, count in id_counter.items() if identifier in field_codes)
    nonstruct = sum(count for identifier, count in id_counter.items() if any(class_id(identifier, tag) != "structural" for tag in id_tags[identifier]))
    matched_nonstruct = sum(count for identifier, count in id_counter.items() if identifier in field_codes and any(class_id(identifier, tag) != "structural" for tag in id_tags[identifier]))
    rows_with_id = [row for row in rows if row.get("id")]
    row_matched = sum(1 for row in rows_with_id if row["id"] in field_codes)
    id_frequency = {}
    for identifier, count in sorted(id_counter.items()):
        class_counts = collections.Counter()
        for tag, tag_count in id_tags[identifier].items():
            class_counts[class_id(identifier, tag)] += tag_count
        id_frequency[identifier] = {
            "count": count,
            "class_counts": dict(class_counts),
            "tags": dict(id_tags[identifier]),
            "top_values": [{"value": value, "count": value_count} for value, value_count in id_values[identifier].most_common(5)],
            "sample_paths": id_paths[identifier][:2],
        }
    index_entry = index_by_name.get(stem + ".xml", {})
    source_path = index_entry.get("file")
    mtime = None
    if source_path:
        try:
            mtime = datetime.datetime.fromtimestamp(os.path.getmtime(source_path)).isoformat(timespec="seconds")
        except OSError:
            pass
    missing_ids = []
    for identifier in sorted(id_counter):
        if identifier in field_codes:
            continue
        missing_ids.append({
            "id": identifier,
            "count": id_counter[identifier],
            "classes": sorted({class_id(identifier, tag) for tag in id_tags[identifier]}),
            "tags": dict(id_tags[identifier]),
            "sample_paths": id_paths[identifier][:8],
            "possible_semantics": SEMANTICS.get(identifier, "四字符数据库字段代码候选，master.json 未定义；具体含义未知。" if FOUR.fullmatch(identifier or "") else "master.json 未定义；按名称/上下文只能作弱推测。"),
        })
    file_summaries[stem] = {
        "source_xml": source_path,
        "source_xml_mtime_local": mtime,
        "fields_json": f"reports/editor_data/{fields_path.name}",
        "tree_json": f"reports/editor_data/{tree_path.name}",
        "flattened_field_rows": len(rows),
        "flattened_leaf_tag_counts": dict(collections.Counter(row.get("tag") for row in rows)),
        "tree_node_count": len(tree_nodes),
        "id_node_occurrences": id_occurrences,
        "distinct_ids": len(id_counter),
        "id_class_occurrence_counts": dict(class_occurrences),
        "id_class_distinct_counts": {key: len(value) for key, value in class_ids.items()},
        "id_sets_by_class": {key: sorted(value) for key, value in class_ids.items()},
        "schema_coverage": {
            "matched_id_occurrences": matched,
            "all_id_occurrences": id_occurrences,
            "rate_including_structural": round(matched / id_occurrences, 6) if id_occurrences else 0,
            "matched_nonstructural_occurrences": matched_nonstruct,
            "nonstructural_id_occurrences": nonstruct,
            "rate_excluding_structural": round(matched_nonstruct / nonstruct, 6) if nonstruct else 0,
            "matched_flattened_leaf_rows": row_matched,
            "id_bearing_flattened_leaf_rows": len(rows_with_id),
            "rate_flattened_leaf_rows": round(row_matched / len(rows_with_id), 6) if rows_with_id else 0,
            "distinct_schema_ids_used": len({identifier for identifier in id_counter if identifier in field_codes}),
            "distinct_ids_total": len(id_counter),
        },
        "id_frequency": id_frequency,
        "schema_missing_ids": missing_ids,
        "file_type_distribution": dict(file_types),
        "file_records": file_records,
        "top_level_lists": top_lists,
        "db_changes_record_count": len(dbchanges.get("children", [])) if dbchanges else 0,
        "empty_verf_list_paths": empty_verf,
        "exact_duplicate_list_entries": duplicate_lists(tree),
        "competition_id_forms": competition_analysis(tree),
        "suspicious_numeric_values": suspicious(rows),
    }

missing_manifest = []
for identifier, aggregate in sorted(all_missing.items(), key=lambda x: (-sum(x[1]["files"].values()), x[0])):
    missing_manifest.append({
        "id": identifier,
        "occurrences": sum(aggregate["files"].values()),
        "classes_observed": sorted(aggregate["classes"]),
        "schema_match": False,
        "four_character_candidate": bool(FOUR.fullmatch(identifier or "")),
        "files": {name: {"occurrences": count, "sample_paths": aggregate["paths"][name]} for name, count in sorted(aggregate["files"].items())},
        "tag_counts": dict(aggregate["tags"]),
        "top_values": [{"value": value, "count": count} for value, count in aggregate["values"].most_common(8)],
        "possible_semantics": SEMANTICS.get(identifier, "四字符数据库字段代码候选，master.json 未定义；不能确认其业务语义。" if FOUR.fullmatch(identifier or "") else "master.json 未定义；仅可从字面名称和出现上下文弱推测。"),
    })

# Collect exact schema enum fields from field_codes and detailed definitions.
enum_meta = collections.defaultdict(lambda: {"names": set(), "types": set(), "locations": set(), "enum_refs": set(), "definition_paths": []})
for code, info in field_codes.items():
    if info.get("type") == "enum":
        enum_meta[code]["names"].add(info.get("name", ""))
        enum_meta[code]["types"].add("enum")
        enum_meta[code]["locations"].update(info.get("locations", []))


def collect_enum_defs(obj, section, path=""):
    if isinstance(obj, dict):
        code = obj.get("field")
        if code and obj.get("type") == "enum":
            item = enum_meta[code]
            item["names"].add(obj.get("name") or "")
            item["types"].add("enum")
            if obj.get("enum_ref"):
                item["enum_refs"].add(obj["enum_ref"])
            location = f"{section}/{path}" if path else section
            item["locations"].add(location)
            if len(item["definition_paths"]) < 12:
                item["definition_paths"].append(location)
        for key, value in obj.items():
            collect_enum_defs(value, section, (path + "/" + str(key)).strip("/"))
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            collect_enum_defs(value, section, (path + f"/{i}").strip("/"))


for section_name in ("entities", "rule_groups"):
    collect_enum_defs(master.get(section_name, {}), section_name)
enum_ids = set(enum_meta)


def empty_observations():
    return {"user_files": collections.defaultdict(lambda: {"count": 0, "values": collections.Counter(), "contexts": collections.defaultdict(list)}),
            "basic_files": collections.defaultdict(lambda: {"count": 0, "values": collections.Counter(), "contexts": collections.defaultdict(list)})}


enum_obs = {identifier: empty_observations() for identifier in enum_ids}
for fields_path in sorted(DATA.glob("*.fields.json")):
    stem = fields_path.name[:-12]
    rows = json.loads(fields_path.read_text(encoding="utf-8"))
    for row in rows:
        code = row.get("id")
        if code not in enum_ids or row.get("tag") in ("record", "list"):
            continue
        value = row.get("value")
        source = enum_obs[code]["user_files"][stem]
        source["count"] += 1
        source["values"][value] += 1
        if len(source["contexts"][value]) < 4:
            source["contexts"][value].append({"file": fields_path.name, "path": row["path"], "tag": row.get("tag")})

BASIC = ROOT / "resources_modding" / "comp editor" / "comp editor" / "basic comps"
basic_xmls = sorted(BASIC.glob("*.xml"))
basic_parse_errors = []


def walk_xml(root):
    def recurse(node, path):
        yield node, path
        counts = collections.Counter()
        for child in list(node):
            segment = child.tag + (f"[{child.attrib['id']}]" if child.attrib.get("id") is not None else "")
            counts[child.tag] += 1
            suffix = f"#{counts[child.tag]}" if counts[child.tag] > 1 else ""
            yield from recurse(child, path + "/" + segment + suffix)
    root_segment = root.tag + (f"[{root.attrib['id']}]" if root.attrib.get("id") is not None else "")
    yield from recurse(root, "/" + root_segment)


for xml_path in basic_xmls:
    try:
        root = ET.parse(xml_path).getroot()
    except Exception as exc:
        basic_parse_errors.append({"file": xml_path.name, "error": str(exc)})
        continue
    relative = f"basic comps/{xml_path.name}"
    for node, path in walk_xml(root):
        code = node.attrib.get("id")
        if code not in enum_ids or node.tag in ("record", "list"):
            continue
        value = node.attrib.get("value")
        if value is None and node.text and node.text.strip():
            value = node.text.strip()
        source = enum_obs[code]["basic_files"][xml_path.name]
        source["count"] += 1
        source["values"][value] += 1
        if len(source["contexts"][value]) < 4:
            source["contexts"][value].append({"file": relative, "path": path, "tag": node.tag})


def serialize_values(source_map):
    total = sum(item["count"] for item in source_map.values())
    counts = collections.Counter()
    contexts = collections.defaultdict(list)
    for item in source_map.values():
        counts.update(item["values"])
        for value, examples in item["contexts"].items():
            for example in examples:
                if len(contexts[value]) < 5:
                    contexts[value].append(example)
    values = [{"value": value, "count": count, "sample_contexts": contexts[value]}
              for value, count in sorted(counts.items(), key=lambda x: (-x[1], "" if x[0] is None else str(x[0])))]
    return total, values


enum_fields = {}
for code in sorted(enum_ids):
    meta = enum_meta[code]
    user_total, user_values = serialize_values(enum_obs[code]["user_files"])
    basic_total, basic_values = serialize_values(enum_obs[code]["basic_files"])
    enum_fields[code] = {
        "names": sorted(name for name in meta["names"] if name),
        "schema_types": sorted(meta["types"]),
        "locations_or_definition_paths": sorted(meta["locations"]),
        "enum_refs": sorted(meta["enum_refs"]),
        "enum_ref_status": {ref: ("defined_in_master_enums" if ref in master.get("enums", {}) else "unresolved_in_master") for ref in sorted(meta["enum_refs"])},
        "observed_user_data": {"count": user_total, "file_counts": {name: item["count"] for name, item in sorted(enum_obs[code]["user_files"].items())}, "values": user_values},
        "observed_basic_comps": {"count": basic_total, "file_counts": {name: item["count"] for name, item in sorted(enum_obs[code]["basic_files"].items())}, "values": basic_values},
    }

unresolved_tables = {}
for enum_ref in TASK_ENUM_REFS:
    related = []
    for code, meta in enum_meta.items():
        if enum_ref in meta["enum_refs"]:
            related.append({"field_id": code, "names": sorted(name for name in meta["names"] if name)})
    datasets = {}
    for dataset_name, observation_key in (("user_data", "user_files"), ("basic_comps", "basic_files")):
        aggregate = collections.defaultdict(lambda: {"count": 0, "fields": set(), "contexts": []})
        file_counts = collections.Counter()
        for field in related:
            code = field["field_id"]
            for filename, item in enum_obs[code][observation_key].items():
                file_counts[filename] += item["count"]
                for value, count in item["values"].items():
                    aggregate[value]["count"] += count
                    aggregate[value]["fields"].add(code)
                for value, contexts in item["contexts"].items():
                    for context in contexts:
                        example = dict(context)
                        example["field_id"] = code
                        if len(aggregate[value]["contexts"]) < 6:
                            aggregate[value]["contexts"].append(example)
        datasets[dataset_name] = {
            "count": sum(item["count"] for item in aggregate.values()),
            "source_file_counts": dict(sorted(file_counts.items())),
            "observations": [
                {"value": value, "count": item["count"], "field_ids": sorted(item["fields"]), "sample_contexts": item["contexts"]}
                for value, item in sorted(aggregate.items(), key=lambda x: (-x[1]["count"], "" if x[0] is None else str(x[0])))
            ],
        }
    master_table = master.get("enums", {}).get(enum_ref)
    master_values = master_table.get("values", []) if isinstance(master_table, dict) else []
    if enum_ref in CURRENT_UNRESOLVED_ENUM_REFS:
        current_status = "unresolved_in_current_master"
    elif master_table is None:
        current_status = "not_present_in_current_master"
    elif master_values:
        current_status = "values_present_in_current_master_enum_table"
    else:
        current_status = "enum_table_present_but_values_unresolved"
    unresolved_tables[enum_ref] = {
        "task_target": "one of the 15 enum_refs specified for observation; may have been merged into current master after the initial schema snapshot",
        "current_master_status": current_status,
        "current_master_enum_source": master_table.get("file") if isinstance(master_table, dict) else None,
        "current_master_enum_value_count": len(master_values),
        "current_master_enum_values": master_values,
        "related_enum_fields": related,
        "observed": datasets,
        "observations_are_not_schema_definitions": True,
    }

# Path-keyed diffs are useful for counts, but list reordering shifts #N paths.
def load_rows(stem):
    return json.loads((DATA / (stem + ".fields.json")).read_text(encoding="utf-8"))


def row_signature(row):
    return (row.get("tag"), row.get("id"), row.get("value"), row.get("text"), row.get("attrs"))


def section_for_path(path):
    if path.startswith("/list[files]"):
        return "files"
    if path.startswith("/list[db_changes]"):
        return "db_changes"
    return "header_or_rule_group"


version_diffs = []
for old, new, label in (
    ("世界0.26.1", "世界0.3.2", "mtime: 0.26.1 is older; 0.3.2 is later"),
    ("世界0.3.2", "世界0.3.2-球场修复", "base file to stadium-fix variant"),
):
    old_rows = {row["path"]: row for row in load_rows(old)}
    new_rows = {row["path"]: row for row in load_rows(new)}
    sections = {}
    for name in ("files", "db_changes", "header_or_rule_group"):
        a = {path: row for path, row in old_rows.items() if section_for_path(path) == name}
        b = {path: row for path, row in new_rows.items() if section_for_path(path) == name}
        added = set(b) - set(a)
        removed = set(a) - set(b)
        shared = set(a) & set(b)
        changed = [path for path in shared if row_signature(a[path]) != row_signature(b[path])]
        sections[name] = {
            "old_rows": len(a), "new_rows": len(b), "added_paths": len(added), "removed_paths": len(removed), "changed_same_paths": len(changed),
            "added_id_counts": dict(collections.Counter((b[path].get("id") or "(no-id)") for path in added)),
            "removed_id_counts": dict(collections.Counter((a[path].get("id") or "(no-id)") for path in removed)),
            "changed_id_counts": dict(collections.Counter((a[path].get("id") or "(no-id)") for path in changed)),
        }
    version_diffs.append({
        "old_file": old + ".fields.json", "new_file": new + ".fields.json", "label": label,
        "path_keyed_comparison_caveat": "#N path indices shift when list entries reorder; added/removed paths are not guaranteed semantic additions/deletions.",
        "sections": sections,
    })

coverage = {
    "meta": {
        "analysis": "FM24 editor data vs editor schema and basic comps static analysis",
        "python": "3.12 -I",
        "schema_source": "reports/editor_schema/master.json",
        "schema_file_mtime_local": datetime.datetime.fromtimestamp(SCHEMA_PATH.stat().st_mtime).isoformat(timespec="seconds"),
        "enum_extras_source": "reports/editor_schema/enum_extras.json" if EXTRAS_PATH.exists() else None,
        "enum_extras_file_mtime_local": datetime.datetime.fromtimestamp(EXTRAS_PATH.stat().st_mtime).isoformat(timespec="seconds") if EXTRAS_PATH.exists() else None,
        "schema_field_code_count": len(field_codes),
        "editor_data_index": "reports/editor_data/index.json",
        "user_parsed_xml_file_count": len(file_summaries),
        "basic_comps_xml_file_count": len(basic_xmls),
        "basic_comps_parse_errors": basic_parse_errors,
        "classification_policy": {
            "schema_editor_code": "id exists in master.field_codes; excluding identifiers assigned structural or database-code categories",
            "database_4char_code": "four-character id in field_codes with database/database/* schema location",
            "database_4char_candidate": "four ASCII alphanumeric/+ character id absent from field_codes; shape-based candidate, not confirmed semantics",
            "structural": "files/verf/competition/db_changes/file_type, plus id-bearing record/list nodes absent from field_codes",
            "unknown": "nonstructural id absent from master.field_codes and not a four-character candidate",
            "schema_match_rate": "all-id-node and nonstructural-id-node rates are both provided; flattened-leaf row rate excludes rows with no id",
        },
        "paths": "Paths use tree.json tag[id] / #N convention as fields.json; root record omitted.",
        "unresolved_enum_refs_in_current_master": CURRENT_UNRESOLVED_ENUM_REFS,
        "requested_enum_refs_observation_set": TASK_ENUM_REFS,
        "current_enum_extras_merged": master["meta"].get("enum_extras_merged"),
        "current_enum_table_count": master["meta"].get("enum_tables"),
        "source_modification_times_local": {name: item["source_xml_mtime_local"] for name, item in file_summaries.items()},
    },
    "files": file_summaries,
    "schema_missing_id_manifest": missing_manifest,
    "version_diff_path_summaries": version_diffs,
}

enum_usage = {
    "meta": {
        "schema_enum_field_id_count": len(enum_ids),
        "basic_comps_xml_count": len(basic_xmls),
        "basic_comps_parse_errors": basic_parse_errors,
        "observation_rule": "Exact schema type=enum fields from field_codes plus entity/rule-group definitions; XML occurrences matched by id. Values/context are observations only, not proof of enum validity or definition. Multiple fields may share an id (e.g. type), so context is retained.",
        "requested_enum_refs_observation_set": TASK_ENUM_REFS,
        "unresolved_enum_refs_in_current_master": CURRENT_UNRESOLVED_ENUM_REFS,
        "current_enum_extras_merged": master["meta"].get("enum_extras_merged"),
        "user_and_basic_comps_values_are_observations_not_definitions": True,
        "source_roots": {
            "user_parsed_xml": "reports/editor_data/*.fields.json",
            "basic_comps": "resources_modding/comp editor/comp editor/basic comps/*.xml",
        },
    },
    "enum_fields": enum_fields,
    "unresolved_enum_tables": unresolved_tables,
}

(DATA / "coverage.json").write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
(DATA / "enum_usage.json").write_text(json.dumps(enum_usage, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

print("WROTE", DATA / "coverage.json", (DATA / "coverage.json").stat().st_size)
print("WROTE", DATA / "enum_usage.json", (DATA / "enum_usage.json").stat().st_size)
for name, item in file_summaries.items():
    print("FILE", name, "rows", item["flattened_field_rows"], "id_occ", item["id_node_occurrences"], "unique", item["distinct_ids"], "schema_rate", item["schema_coverage"]["rate_excluding_structural"], "types", item["file_type_distribution"], "dbchanges", item["db_changes_record_count"], "empty_verf", len(item["empty_verf_list_paths"]), "duplicate_groups", len(item["exact_duplicate_list_entries"]))
print("SCHEMA_MISSING_IDS", len(missing_manifest), "ENUM_FIELDS", len(enum_ids))
for name, item in unresolved_tables.items():
    print("ENUM_REF_TARGET", name, "current", item["current_master_status"], "schema_values", item["current_master_enum_value_count"], "user", item["observed"]["user_data"]["count"], "basic", item["observed"]["basic_comps"]["count"], "related_fields", len(item["related_enum_fields"]))
