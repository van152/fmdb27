#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FM24 competition rule explainer, independent of the game's execution engine.

Reads official basic-comps XML, generated advanced competition XML, or the
preset-to-spec JSON intermediate. Uses schema/rule_groups.json for terminology
and conditional numeric constraints. Does not write to the original project.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any, Iterable
import xml.etree.ElementTree as ET

DEFAULT_SCHEMA = Path(r"D:\tmp\fm24\reports\editor_schema\rule_groups.json")
SCHEMA_BASIC_LEAGUE = "basic league format.xml"
SCHEMA_BASIC_STAGE = "basic stage.xml"
SCHEMA_ADV_STAGE = "advanced\\stage.xml"
SCHEMA_ADV_LEAGUE = "advanced\\league.xml"
SCHEMA_ADV_CUP_ROUND = "advanced\\cup round.xml"
SCHEMA_ADV_GROUP = "advanced\\group.xml"
SCHEMA_BASIC_REQUIREMENTS = "basic nation rules.xml"
SCHEMA_ADV_REQUIRED_TEAMS = "advanced" + chr(92) + "required teams.xml"
SCHEMA_BASIC_CUP = "basic cup settings.xml"

ENGINE_RULE_EVIDENCE = [
    {
        "id": "LEAGUE-REQ-BACKUP",
        "function": "sub_1408DDCC0",
        "function_range": "0x1408DDCC0-0x1408DE313",
        "reference_va": "0x1408DE168",
        "source_file": "..\\..\\code\\rule_group_rules.cpp",
        "source_function": "operator()",
        "message_va": "0x1418DC76B",
        "message": "For divisions which change size, a backup number of teams should be set in the nation's required teams list",
        "finding": "The engine calculates a team-count change and emits this error when the corresponding required-team row has an unset 0xFFFF sentinel in a 16-bit slot. The required-teams schema independently identifies backup_teams as Fallback Number Of Teams. The exact structure-offset-to-field mapping remains a high-confidence cross-reference, not a fully recovered struct definition.",
        "confidence": "high_cross_evidence"
    },
    {
        "id": "STAGE-DUP-INDEX",
        "function": "sub_140981550",
        "function_range": "0x140981550-0x140981F66",
        "reference_va": "0x140981E38",
        "source_file": "not_resolved_in_this_pass",
        "source_function": "not_resolved_in_this_pass",
        "message_va": "0x1418D9BCC",
        "message": "stage already found at index",
        "finding": "A negative/invalid stage index is rejected separately. For a non-negative index already in the current stage array, the engine calls an existing-stage virtual predicate at vtable offset +640 and reports a duplicate only when that predicate returns false. This is not a proven unconditional uniqueness rule; the predicate's exact meaning remains to be recovered.",
        "confidence": "direct_control_flow_partial_predicate"
    },
    {
        "id": "REQ-STAGE-GAMES-RANGE",
        "function": "sub_140C68830",
        "function_range": "0x140C68830-0x140C6921A",
        "reference_va": "0x140C68A35",
        "source_file": "..\\..\\code\\comp\\league_stage.cpp",
        "source_function": "calculate_min_and_max_league_games",
        "message_va": "0x14192668F",
        "message_vas": ["0x14192668F", "0x1419266F7"],
        "message": "Actual max/min games from stage must fit inside expected range",
        "finding": "The engine independently checks actual maximum and actual minimum league games against the stage's expected lower/upper range, and reports invalid number of league games if the aggregate minimum exceeds the maximum. The runtime expected-range fields have not yet been mapped to exact XML field codes.",
        "confidence": "direct_control_flow"
    },
    {
        "id": "REQ-TEAMS-RANKING",
        "function": "sub_140934CF0",
        "function_range": "0x140934CF0-0x140935C27",
        "reference_va": "0x140934F90",
        "source_file": "..\\..\\code\\comp\\actual_comp.cpp",
        "source_function": "rank_teams",
        "message_va": "0x14193D710",
        "message": "Number of teams in competition does not match expected number of teams from rankings",
        "finding": "The engine resolves each ranking-level row to a matching league stage, obtains that stage's expected team count, sums the resolved counts, and compares the sum with the actual competition team-list count. A mismatch emits this error.",
        "confidence": "direct_control_flow"
    },
    {
        "id": "REQ-RANKING-STAGE-RESOLVE",
        "function": "sub_14093B0C0",
        "function_range": "0x14093B0C0-0x14093B675",
        "reference_va": "0x14093B0C0",
        "source_file": "..\\..\\code\\comp\\actual_comp.cpp",
        "source_function": "rank_teams helper",
        "message_va": "0x1418F642F",
        "message": "no league stage found for league ranking level info",
        "finding": "The ranking resolver scans the competition stage array, filters candidate stages by type and several virtual predicates, and calls a stage method to derive the expected count. If no suitable league stage resolves for a ranking-level row, it emits this error. The individual virtual predicate meanings are not yet recovered.",
        "confidence": "direct_control_flow_partial_virtual_predicates"
    }
]
ENGINE_RULE_BY_ID = {row["id"]: row for row in ENGINE_RULE_EVIDENCE}
KNOWN_FIELDS = {
    "id", "file_type", "DBID", "nation", "version", "branch", "competition",
    "level", "description", "type", "format", "year", "year_interval", "base_year",
    "date_range", "start_month", "end_month", "start_year_offset", "end_year_offset",
    "minimum_number_teams", "maximum_number_teams", "number_teams", "number_rounds",
    "number_groups", "number_matches", "number_legs", "number_replays",
    "number_extra_teams", "number_qualifying_teams", "number_extra_lower_teams_to_be_promoted",
    "competition", "upper_division", "lower_division", "promotion_places",
    "relegation_places", "year", "number_rounds", "index", "sort_rules",
    "points_for_win", "points_for_draw", "points_for_defeat", "stage_name",
    "main_stage_name", "subs_rules", "match_rules", "draw_rules",
    "priority", "stadium_rules", "teams", "rounds", "stages", "required_teams",
    "league_comps", "secondary_league_comps", "cup_comps", "fixture_rules",
    "draw_date", "date", "date_2", "start_date", "end_date", "time",
    "month", "day_of_month", "day_of_week", "match_days", "schedule",
    "check_clashes", "tv_dates", "new_day_of_week", "new_time",
    "tv_type", "first_date_index", "last_date_index", "ranking_level_info",
    "teams", "get_division_teams", "registered_teams", "comp_inactive",
    "group_data", "number_extra_teams", "requirements", "number_post_split_rounds_1",
    "number_post_split_rounds_2", "add_split_at_early_finish", "relegation",
    "prize_money", "winner_prize_money", "loser_prize_money",
    "appearance_money", "win_prize_money", "draw_prize_money",
    "defeat_prize_money", "cash", "currency", "current", "high", "low",
    "top_team_are_champions", "schedule_fixtures", "use_game_rules",
    "registered_teams", "use_min_or_max", "ignore_minor_teams", "backup_teams",
    "next_season", "level", "seat", "winner_ranking_levels",
    "loser_ranking_levels", "ranking_levels", "ranking_level_info",
    "number_teams", "number_rounds", "minimum_stadium_capacity",
    "minimum_stadium_seating_capacity", "maximum_stadium_capacity",
    "minimum_stadium_used_capacity", "minimum_b_team_stadium_capacity",
    "year", "months", "points_multiplier", "season_update_day",
    "offset_dates", "date", "draw_date", "priority", "fixture_order",
    "teams_not_for_promotion", "nation_list", "sort_rules", "top_team_are_champions",
    "check_clashes", "check_if_empty_stage", "process_results_into_stage",
    "typical_prize_money", "start_month", "end_month", "start_year_offset",
    "end_year_offset", "base_year", "stage_name", "sub_stage_name",
}
# The above is an *explanation vocabulary*, not a claim of parser/schema coverage.

@dataclass
class Node:
    tag: str
    id: str | None = None
    value: Any = None
    children: list["Node"] = field(default_factory=list)
    attrs: dict[str, Any] = field(default_factory=dict)
    path: str = "/"

    def get(self, name: str) -> "Node | None":
        return next((ch for ch in self.children if ch.id == name), None)

    def all(self, name: str) -> list["Node"]:
        return [ch for ch in self.children if ch.id == name]

    def val(self, name: str, fallback: Any = None) -> Any:
        c = self.get(name)
        return c.value if c is not None else fallback

    def items(self, name: str) -> list["Node"]:
        c = self.get(name)
        if not c:
            return []
        return list(c.children)

def read_value(tag: str, raw: Any, attrs: dict[str, Any] | None = None) -> Any:
    if raw is None:
        if tag == "date":
            a = attrs or {}
            return {k: read_value("integer", a[k]) if k in {"day", "month", "year", "time"} else a[k]
                    for k in ("year", "month", "day", "time") if k in a}
        return None
    if not isinstance(raw, str):
        return raw
    if tag == "boolean":
        return raw.lower() == "true" if raw.lower() in {"true", "false"} else raw
    if tag in {"integer", "unsigned", "large", "unsigned_large", "signed", "long", "small"}:
        try:
            return int(raw, 0) if raw.lower().startswith("0x") else int(raw, 10)
        except ValueError:
            return raw
    return raw

def from_xml(e: ET.Element) -> Node:
    a = dict(e.attrib)
    return Node(
        tag=e.tag,
        id=a.get("id"),
        value=read_value(e.tag, a.get("value"), a),
        attrs=a,
        children=[from_xml(ch) for ch in e],
    )

def from_spec_node(obj: dict[str, Any]) -> Node:
    if not isinstance(obj, dict):
        raise ValueError(f"Invalid spec field: {type(obj).__name__}")
    tag = str(obj.get("tag", "record"))
    if "value" in obj:
        value = read_value(tag, obj["value"])
    elif obj.get("generate_id"):
        value = {"unresolved_provider": obj["generate_id"]}
    else:
        value = None
    return Node(tag, obj.get("id"), value,
                [from_spec_node(ch) for ch in obj.get("children", [])])

def assign_paths(node: Node, path: str = "/") -> None:
    node.path = path
    duplicates: Counter[str] = Counter()
    for i, child in enumerate(node.children):
        if node.tag == "list":
            suffix = f"[{i}]"
            if child.id:
                suffix += "/" + child.id
            child_path = path.rstrip("/") + suffix
        else:
            suffix = child.id or child.tag
            idx = duplicates[suffix]
            duplicates[suffix] += 1
            child_path = path.rstrip("/") + "/" + suffix
            if idx:
                child_path += f"[{idx}]"
        assign_paths(child, child_path)

def load_input(path: Path) -> tuple[Node, dict[str, Any]]:
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("JSON input must contain a generator spec object.")
        if data.get("mode") == "patch" and isinstance(data.get("operations"), list):
            root = Node("patch")
            info = {
                "input_kind": "generator_patch",
                "preset_source": data.get("meta", {}).get("source_preset"),
                "operations": data["operations"],
            }
            assign_paths(root)
            return root, info
        if "records" not in data:
            raise ValueError("JSON must be a skeleton spec with records[] or a patch spec with operations[].")
        records = []
        for rec in data["records"]:
            if not isinstance(rec.get("fields"), dict):
                raise ValueError("Spec records[] entry must have fields{}")
            fields = [Node("string", "file_type", rec.get("file_type"))]
            fields.extend(from_spec_node(v) for v in rec["fields"].values())
            records.append(Node("record", children=fields))
        root = Node("record", children=[Node("list", "files", children=records)])
        info = {
            "input_kind": "generator_spec",
            "preset_source": data.get("meta", {}).get("source_preset"),
            "preset_passthrough": summarize_passthrough(data.get("passthrough", {})),
            "conversion_report": {
                "mapped": data.get("conversion_report", {}).get("mapped_field_count"),
                "unmapped": data.get("conversion_report", {}).get("unmapped_field_count"),
            },
        }
    else:
        root = from_xml(ET.parse(path).getroot())
        info = {"input_kind": "xml"}
    assign_paths(root)
    return root, info

def summarize_passthrough(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        return {"field_ids": 0, "occurrences": 0, "top_unmapped": []}
    rows = sorted(
        ((k, int(v.get("occurrences", 0))) for k, v in data.items()
         if isinstance(v, dict)), key=lambda x: (-x[1], x[0])
    )
    return {
        "field_ids": len(rows),
        "occurrences": sum(n for _, n in rows),
        "top_unmapped": [{"field": k, "occurrences": n} for k, n in rows[:15]],
    }

def as_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None or isinstance(value, dict):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"[+-]?\d+", value):
        return int(value)
    return None

def shown(value: Any) -> str:
    if value is None:
        return "未指定"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dict) and "unresolved_provider" in value:
        return "待 ID-provider 解析：" + str(value["unresolved_provider"])
    if isinstance(value, dict):
        return ", ".join(f"{k}={v}" for k, v in value.items()) or "空"
    return str(value)

def scalar_fields(node: Node) -> Iterable[Node]:
    if node.children:
        for c in node.children:
            yield from scalar_fields(c)
    else:
        if node.id:
            yield node

def observed_field_nodes(node: Node) -> Iterable[Node]:
    if node.id:
        yield node
    for child in node.children:
        yield from observed_field_nodes(child)

def describe_date(node: Node | None) -> str | None:
    if node is None:
        return None
    v = node.value
    if isinstance(v, dict) and v:
        return "-".join(str(v[k]) for k in ("year", "month", "day") if k in v)
    if isinstance(v, (str, int)):
        return str(v)
    if node.children:
        values = [node.val(k) for k in ("year", "month", "day_of_month")]
        if any(v is not None for v in values):
            return "-".join(shown(v) for v in values)
    return None

def describe_time(value: Any) -> str:
    n = as_int(value)
    if n is not None and 0 <= n <= 2359 and n % 100 < 60:
        return f"{n // 100:02d}:{n % 100:02d}"
    return shown(value)

class SchemaIndex:
    def __init__(self, path: Path | None):
        self.path = path
        self.by_source: dict[str, dict[str, list[dict[str, Any]]]] = {}
        if path and path.exists():
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            for src, records in data.items():
                if not isinstance(records, list):
                    continue
                mapping: dict[str, list[dict[str, Any]]] = {}
                for record in records:
                    for fld in record.get("fields", []):
                        code = fld.get("field")
                        if code:
                            mapping.setdefault(code, []).append({
                                **fld, "_record_id": record.get("id"), "_source": src
                            })
                        # Index list-row definitions while retaining their parent.
                        for child in fld.get("list_item_fields", []):
                            child_code = child.get("field")
                            if child_code:
                                mapping.setdefault(child_code, []).append({
                                    **child, "_record_id": record.get("id"),
                                    "_source": src, "_parent_field": code,
                                })
                self.by_source[src] = mapping

    def global_candidates(self, field_id: str) -> list[dict[str, Any]]:
        # A code can mean different things depending on enclosing panel.
        # Return candidates, never silently select an arbitrary definition.
        out = []
        for src, group in self.by_source.items():
            for f in group.get(field_id, []):
                out.append({
                    "schema_ref": (
                        f"{src}#{f['_record_id']}.{f['_parent_field']}[]:{field_id}"
                        if f.get("_parent_field") else
                        f"{src}#{f['_record_id']}:{field_id}"
                    ),
                    "parent_field": f.get("_parent_field"),
                    "name": f.get("name"),
                    "type": f.get("type"),
                    "hint": str(f.get("hint", ""))[:260] or None,
                    "enum_ref": f.get("enum_ref"),
                    "default_value": f.get("default_value"),
                    "dependencies": f.get("dependencies", []),
                })
        return out

    def fields(self, field_id: str, contexts: list[str]) -> list[dict[str, Any]]:
        out = []
        for ctx in contexts:
            out.extend(self.by_source.get(ctx, {}).get(field_id, []))
        return out

    def ref(self, field_id: str, contexts: list[str]) -> list[str]:
        return list(dict.fromkeys(
            (f"{fld['_source']}#{fld['_record_id']}.{fld['_parent_field']}[]:{field_id}"
             if fld.get("_parent_field") else
             f"{fld['_source']}#{fld['_record_id']}:{field_id}")
            for fld in self.fields(field_id, contexts)
        ))

    @staticmethod
    def dependency_result(dep: dict[str, Any], parent: Node) -> bool | None:
        code = dep.get("field")
        if not code:
            return None
        sibling = parent.get(code)
        if "exists" in dep:
            expected = str(dep["exists"]).lower() == "true"
            return (sibling is not None) == expected
        if sibling is None:
            return None
        actual = sibling.value
        if isinstance(actual, dict):
            return None
        if "equals" in dep:
            return str(actual).lower() == str(dep["equals"]).lower()
        if "not_equals" in dep:
            return str(actual).lower() != str(dep["not_equals"]).lower()
        if "contains" in dep:
            return str(dep["contains"]).lower() in str(actual).lower().split(", ")
        if "not_contains" in dep:
            return str(dep["not_contains"]).lower() not in str(actual).lower().split(", ")
        return None

    def constraints(self, fld_node: Node, parent: Node, contexts: list[str]) -> list[dict[str, Any]]:
        choices = self.fields(fld_node.id or "", contexts)
        valid = []
        for fd in choices:
            results = [self.dependency_result(d, parent) for d in fd.get("dependencies", [])]
            if False not in results:
                valid.append((fd, any(r is None for r in results)))
        certain = [v[0] for v in valid if not v[1]]
        if certain:
            return certain
        return [v[0] for v in valid]

class Explainer:
    def __init__(self, schema: SchemaIndex):
        self.schema = schema
        self.issues: list[dict[str, Any]] = []
        self.fact_count = 0

    def fact(self, scope: dict[str, Any], title: str, text: str,
             sources: Iterable[Node | None], contexts: list[str] | None = None,
             confidence: str = "direct", caveat: str | None = None,
             binary_refs: list[str] | None = None) -> None:
        evidence = [n for n in sources if n is not None]
        ids = list(dict.fromkeys(
            ref for n in evidence if n.id for ref in self.schema.ref(n.id, contexts or [])
        ))
        row: dict[str, Any] = {
            "title": title, "text": text, "confidence": confidence,
            "evidence_paths": list(dict.fromkeys(n.path for n in evidence)),
        }
        if ids:
            row["schema_refs"] = ids[:12]
        if caveat:
            row["caveat"] = caveat
        if binary_refs:
            row["binary_refs"] = list(dict.fromkeys(binary_refs))
        scope.setdefault("facts", []).append(row)
        self.fact_count += 1

    def issue(self, severity: str, code: str, text: str,
              nodes: Iterable[Node | None], confidence: str = "direct",
              binary_refs: list[str] | None = None) -> None:
        row = {
            "severity": severity, "code": code, "text": text,
            "confidence": confidence,
            "evidence_paths": list(dict.fromkeys(n.path for n in nodes if n is not None)),
        }
        if binary_refs:
            row["binary_refs"] = list(dict.fromkeys(binary_refs))
        self.issues.append(row)

    def bounds(self, parent: Node, field_names: Iterable[str], contexts: list[str]) -> None:
        for name in field_names:
            nd = parent.get(name)
            if nd is None:
                continue
            v = as_int(nd.value)
            if v is None:
                continue
            defs = self.schema.constraints(nd, parent, contexts)
            # Different contexts or conditional variants may have different
            # bounds: only flag when *every* viable variant excludes the value.
            ranges = []
            for fd in defs:
                lo = as_int(fd.get("min_value"))
                hi = as_int(fd.get("max_value"))
                if lo is not None or hi is not None:
                    ranges.append((lo, hi))
            # Unbounded viable variants are not evidence of a violation.
            # Conditional definitions may overlap; avoid inventing strict limits.
            if defs and len(ranges) == len(defs) and all(
                (lo is not None and v < lo) or (hi is not None and v > hi)
                for lo, hi in ranges
            ):
                self.issue("review", "SCHEMA-RANGE",
                           f"{name}={v} 超出所有候选 schema 范围 {ranges}；需核对条件字段及原样例。",
                           [nd], "schema_conditional")

    def pair(self, parent: Node, lo_name: str, hi_name: str) -> None:
        lo_nd, hi_nd = parent.get(lo_name), parent.get(hi_name)
        lo, hi = as_int(lo_nd.value) if lo_nd else None, as_int(hi_nd.value) if hi_nd else None
        # Official basic comps uses negative (-1) values in required_teams
        # limits. Treat these as opaque sentinels, not numeric upper bounds.
        if lo is not None and hi is not None and lo >= 0 and hi >= 0 and lo > hi:
            self.issue("error", "MIN-GT-MAX", f"{lo_name}={lo} 大于 {hi_name}={hi}。",
                       [lo_nd, hi_nd])

    def nonnegative(self, parent: Node, names: Iterable[str]) -> None:
        for name in names:
            nd = parent.get(name)
            if nd is not None and (v := as_int(nd.value)) is not None and v < 0:
                self.issue("review", "NEGATIVE-COUNT", f"{name}={v} 为负数；检查是否为合法哨兵。",
                           [nd], "possible_sentinel")

    def summarize_rules(self, parent: Node, scope: dict[str, Any],
                        contexts: list[str], label: str) -> None:
        for name, title in (
            ("subs_rules", "换人规则"),
            ("match_rules", "比赛规则"),
            ("draw_rules", "抽签规则"),
            ("priority", "赛程优先级"),
            ("stadium_rules", "场地规则"),
            ("fixture_order", "对阵次序"),
        ):
            nd = parent.get(name)
            if nd is not None and nd.value is not None:
                self.fact(scope, title, f"{label}{title}字段为 {shown(nd.value)}。",
                          [nd], contexts)
        nd = parent.get("sort_rules")
        if nd is not None:
            values = [str(c.value) for c in nd.children if c.value is not None]
            self.fact(scope, "排名排序",
                      f"排序字段依次为 {' → '.join(values) if values else '空列表'}。",
                      [nd], contexts,
                      caveat="次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。")

    def schedule(self, parent: Node, scope: dict[str, Any], contexts: list[str]) -> None:
        nodes = parent.items("schedule")
        match_days: list[Node] = []
        tv_rules = 0
        for schedule in nodes:
            match_days.extend(schedule.items("match_days"))
            tv_rules += len(schedule.items("tv_dates"))
        direct_match_days = parent.get("match_days")
        if direct_match_days is not None:
            if direct_match_days.tag == "list":
                match_days.extend(direct_match_days.children)
            else:
                match_days.append(direct_match_days)
        if match_days:
            details = []
            for m in match_days[:8]:
                dw = m.val("day_of_week")
                tm = m.val("time")
                details.append(f"{shown(dw)}{(' ' + describe_time(tm)) if tm is not None else ''}")
            self.fact(scope, "比赛日",
                      f"已配置比赛日：{', '.join(details)}"
                      + (f"（另有 {len(match_days)-8} 条）" if len(match_days) > 8 else "") + "。",
                      [direct_match_days or parent.get("schedule")], contexts)
        if tv_rules:
            self.fact(scope, "电视转播档期", f"赛程里有 {tv_rules} 条 TV date 配置。",
                      [parent.get("schedule")], contexts,
                      caveat="条数不代表最终转播场次；需编辑器/引擎计算。")

    def explain_round(self, round_node: Node, ordinal: int, basic: bool) -> dict[str, Any]:
        contexts = [SCHEMA_BASIC_STAGE] if basic else [SCHEMA_ADV_CUP_ROUND]
        out: dict[str, Any] = {
            "ordinal": ordinal, "path": round_node.path, "facts": [],
            "summary": {},
        }
        attrs = (
            ("number_teams", "参赛队"),
            ("number_extra_teams", "本轮新加入球队"),
            ("number_matches", "场次"),
            ("number_legs", "每组对阵回合数"),
            ("number_replays", "允许重赛数"),
            ("number_qualifying_teams", "晋级球队数"),
        )
        facts = []
        for code, label in attrs:
            nd = round_node.get(code)
            if nd is not None and nd.value is not None:
                out["summary"][code] = nd.value
                facts.append(f"{label}={shown(nd.value)}")
        if facts:
            self.fact(out, "轮次参数", f"第 {ordinal} 轮：" + "；".join(facts) + "。",
                      [round_node.get(k) for k, _ in attrs], contexts)
        self.summarize_rules(round_node, out, contexts, "本轮")
        dt = round_node.get("draw_date") or round_node.get("date")
        if dt is not None:
            v = describe_date(dt)
            if v:
                self.fact(out, "日期", f"本轮显式日期 {v}。", [dt], contexts)
        if not basic:
            offset = round_node.get("date")
            if offset is not None and offset.get("offset_dates"):
                a = offset.items("offset_dates")
                self.fact(out, "偏移比赛日", f"含 {len(a)} 个偏移比赛日条目。",
                          [offset.get("offset_dates")], contexts)
        for code, label in (
            ("winner_prize_money", "获胜奖金"),
            ("loser_prize_money", "失利奖金"),
            ("appearance_money", "出场奖金"),
        ):
            nd = round_node.get(code)
            if nd is None:
                continue
            val = nd.value if nd.value is not None else nd.val("cash")
            if val is not None:
                self.fact(out, label, f"{label}原始值为 {shown(val)}。",
                          [nd], contexts,
                          caveat="未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。")
        self.nonnegative(round_node, ("number_matches", "number_teams",
                                      "number_extra_teams", "number_legs",
                                      "number_replays"))
        self.bounds(round_node, ("number_matches", "number_teams", "number_legs",
                                 "number_replays"), contexts)
        return out

    def explain_stage(self, stage: Node, ordinal: int, type_hint: str | None = None) -> dict[str, Any]:
        typ = stage.val("type", type_hint)
        c = [SCHEMA_ADV_STAGE, SCHEMA_ADV_LEAGUE if typ == "league" else SCHEMA_ADV_GROUP]
        out = {
            "ordinal": ordinal, "path": stage.path, "id": stage.val("id"),
            "index": stage.val("index", ordinal - 1), "type": typ,
            "facts": [], "rounds": [],
        }
        nd_team, nd_idx = stage.get("number_teams"), stage.get("index")
        self.fact(out, "阶段概况",
                  f"阶段 {ordinal}：类型={shown(typ)}，index={shown(out['index'])}，"
                  f"number_teams={shown(nd_team.value) if nd_team else '未配置'}。",
                  [stage.get("type"), nd_idx, nd_team], c,
                  caveat="未指定人数不自动视为零；来源/默认值由引擎决定。")
        if typ == "league":
            nr = stage.get("number_rounds")
            n, r = as_int(nd_team.value) if nd_team else None, as_int(nr.value) if nr else None
            if nr is not None:
                self.fact(out, "联赛循环", f"number_rounds={shown(nr.value)}，schema 定义为每两队相遇次数。",
                          [nr], c)
            self.fact(out, "引擎场次范围校验",
                      "引擎会计算该阶段实际最少/最多联赛场次，并分别检查是否落在预期范围内；"
                      "聚合后的最小场次大于最大场次时还会报 invalid number of league games。",
                      [stage.get("number_rounds"), stage.get("schedule")], c,
                      "binary_reverse_engineered",
                      "已恢复执行检查与错误分支；运行时 expected-range 字段尚未映射到确定的 XML 字段码。",
                      ["REQ-STAGE-GAMES-RANGE"])
            if n is not None and r is not None and n >= 2 and r > 0:
                theo = n * (n - 1) * r // 2
                each = (n - 1) * r
                out["theoretical_round_robin"] = {"matches_per_team": each, "total_matches": theo}
                self.fact(out, "理论双循环场次" if r == 2 else "理论循环场次",
                          f"{n} 队、相遇 {r} 次时，标准完整循环赛每队 {each} 场、总计 {theo} 场。",
                          [nd_team, nr], c, "derived_arithmetic",
                          "仅为完整循环赛算术推导；分组、拆分、指定赛程及跳过比赛可能改变实际值。")
        rounds = stage.items("rounds")
        if rounds:
            self.fact(out, "杯赛轮次", f"包含 {len(rounds)} 条 rounds 记录。",
                      [stage.get("rounds")], [SCHEMA_ADV_STAGE])
            out["rounds"] = [self.explain_round(rd, i, basic=False)
                             for i, rd in enumerate(rounds, 1)]
        team_sources = stage.items("teams")
        if team_sources:
            modes = [shown(a.val("id")) for a in team_sources]
            self.fact(out, "参赛来源", f"定义了 {len(team_sources)} 个 teams 来源；"
                      + "、".join(modes[:8]) + ("……" if len(modes) > 8 else "") + "。",
                      [stage.get("teams")], c,
                      caveat="这只是取队指令，不证明最终参赛名单已成功解析。")
        group_data = stage.items("group_data")
        if group_data:
            self.fact(out, "分组配置",
                      f"包含 {len(group_data)} 条 group_data 记录。",
                      [stage.get("group_data")], [SCHEMA_ADV_GROUP],
                      caveat="不能仅凭 group_data 条数确定正式赛制。")
        for code, title in (("promotion_places", "升级名额"),
                            ("relegation_places", "降级名额"),
                            ("number_groups", "分组数量"),
                            ("points_for_win", "胜场积分"),
                            ("points_for_draw", "平场积分"),
                            ("points_for_defeat", "负场积分")):
            nd = stage.get(code)
            if nd is not None:
                self.fact(out, title, f"{title}={shown(nd.value)}。", [nd], c)
        self.schedule(stage, out, c)
        self.summarize_rules(stage, out, c, "阶段")
        self.pair(stage, "minimum_number_teams", "maximum_number_teams")
        self.nonnegative(stage, ("index", "number_teams", "number_rounds",
                                  "minimum_number_teams", "maximum_number_teams"))
        self.bounds(stage, ("index", "number_teams", "number_rounds"), c)
        return out

    def explain_advanced(self, root: Node) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        files = root.items("files")
        if not files:
            files = [root]
        comps = [r for r in files if r.val("file_type") == "comp" or r.get("stages")]
        if not comps:
            raise ValueError("No advanced competition records found under files[].")
        entries: list[dict[str, Any]] = []
        for rec in comps:
            ref = rec.get("competition")
            refid = ref.val("DBID") if ref is not None else None
            ref_field = "DBID" if ref is not None and ref.get("DBID") is not None else None
            if refid is None and ref is not None:
                refid = ref.val("competition")
                if ref.get("competition") is not None:
                    ref_field = "competition"
            out: dict[str, Any] = {
                "kind": "advanced_comp", "path": rec.path,
                "competition_dbid": refid if ref_field == "DBID" else None,
                "competition_reference": refid,
                "competition_reference_field": ref_field,
                "type": rec.val("type"),
                "description": rec.val("description"),
                "branch": rec.val("branch"),
                "facts": [], "stages": [],
            }
            self.fact(out, "赛事标识",
                      f"competition.{shown(ref_field)}={shown(refid)}；赛事类型={shown(out['type'])}；"
                      f"branch={shown(out['branch'])}，version={shown(rec.val('version'))}。",
                      [ref, rec.get("type"), rec.get("branch"), rec.get("version")])
            dr = rec.get("date_range")
            if dr is not None:
                self.fact(out, "赛事窗口",
                          f"日期区间：{shown(dr.val('start_month'))} (offset={shown(dr.val('start_year_offset'))}) "
                          f"至 {shown(dr.val('end_month'))} (offset={shown(dr.val('end_year_offset'))})；"
                          f"base_year={shown(rec.val('base_year'))}。",
                          [dr, rec.get("base_year")],
                          caveat="月份与年份偏移按原值描述；不能等同于比赛真实开始/结束日。")
            stgs = rec.items("stages")
            out["stages"] = [self.explain_stage(st, i) for i, st in enumerate(stgs, 1)]
            self.fact(out, "阶段数量", f"共有 {len(stgs)} 个 stages 条目。",
                      [rec.get("stages")])
            indexes = [as_int(st.val("index")) for st in stgs]
            known = [v for v in indexes if v is not None]
            if len(set(known)) != len(known):
                self.issue("review", "DUPLICATE-STAGE-INDEX",
                           "同一赛事多个阶段共用显式 index。反编译代码表明，编辑器还会调用既有阶段的"
                           "兼容性谓词后才决定是否报错；该谓词语义尚未恢复，因此这里只提示复核。",
                           [st.get("index") for st in stgs if st.get("index")],
                           "binary_reverse_engineered", ["STAGE-DUP-INDEX"])
            if any(v < 0 for v in known):
                self.issue("review", "NEGATIVE-STAGE-INDEX",
                           "阶段 index 出现负数；需核对 sentinel 或阶段指向。",
                           [st.get("index") for st in stgs if
                            st.get("index") and (as_int(st.val("index")) or 0) < 0])
            ranking = rec.items("ranking_level_info")
            if ranking:
                rank_counts = [as_int(item.val("number_teams")) for item in ranking]
                rank_total = sum(v for v in rank_counts if v is not None) if all(
                    v is not None for v in rank_counts) else None
                if rank_total is not None:
                    out["ranking_level_info_total_number_teams"] = rank_total
                self.fact(out, "级别席位表",
                          f"ranking_level_info 中有 {len(ranking)} 条席位/级别映射。"
                          + (f"显式 number_teams 合计 {rank_total}。" if rank_total is not None else ""),
                          [rec.get("ranking_level_info")],
                          caveat="引擎会将各 ranking level 解析出的预期人数求和，再与赛事实际队伍数比较；"
                          "此处合计只是 XML 显式 number_teams 的静态求和，运行时 helper 仍可能应用资格/动态条件。",
                          binary_refs=["REQ-TEAMS-RANKING", "REQ-RANKING-STAGE-RESOLVE"])
            templates = rec.items("typical_prize_money")
            if templates:
                self.fact(out, "奖金参考表",
                          f"typical_prize_money 含 {len(templates)} 条原值行。",
                          [rec.get("typical_prize_money")],
                          caveat="未处理币种和 -1/0 sentinel。")
            entries.append(out)
        return entries, {"advanced_records": len(entries),
                         "stages": sum(len(e["stages"]) for e in entries),
                         "cup_rounds": sum(len(s["rounds"]) for e in entries for s in e["stages"])}

    def explain_basic_league(self, node: Node, ordinal: int, section: str,
                             req_map: dict[int, list[Node]]) -> dict[str, Any]:
        dbid = as_int(node.val("competition"))
        ctx = [SCHEMA_BASIC_LEAGUE]
        out: dict[str, Any] = {
            "kind": "basic_league", "section": section, "ordinal": ordinal,
            "path": node.path, "competition_dbid": dbid,
            "type": node.val("type"), "level": node.val("level"),
            "facts": [], "stages": [],
        }
        amin, amax = node.get("minimum_number_teams"), node.get("maximum_number_teams")
        self.fact(out, "联赛范围",
                  f"赛事 DBID={shown(dbid)}，level={shown(out['level'])}；"
                  f"参赛队规模下限={shown(amin.value) if amin else '未配置'}、"
                  f"上限={shown(amax.value) if amax else '未配置'}。",
                  [node.get("competition"), node.get("level"), amin, amax], ctx)
        mode = node.get("use_game_rules")
        if mode is not None:
            self.fact(out, "规则启用配置",
                      f"use_game_rules={shown(mode.value)}。",
                      [mode], ctx,
                      caveat="编辑器字段值，不等于引擎已接受或运行此规则。")
        rounds = node.get("number_rounds")
        if rounds is not None:
            self.fact(out, "循环次数",
                      f"number_rounds={shown(rounds.value)}：schema 释义为每两队相遇的次数。",
                      [rounds], ctx)
        min_n, max_n, r = (as_int(amin.value) if amin else None,
                           as_int(amax.value) if amax else None,
                           as_int(rounds.value) if rounds else None)
        if min_n is not None and min_n == max_n and min_n >= 2 and r is not None and r > 0:
            total = min_n * (min_n - 1) * r // 2
            each = (min_n - 1) * r
            out["theoretical_round_robin"] = {
                "matches_per_team": each, "total_matches": total
            }
            self.fact(out, "理论循环赛场次",
                      f"{min_n} 队、相互比赛 {r} 次：理论每队 {each} 场、总共 {total} 场。",
                      [amin, amax, rounds], ctx, "derived_arithmetic",
                      "按标准完整循环赛计算；并非实际赛程保证。")
        for code, title in (
            ("promotion_places", "直接晋级名额（原字段）"),
            ("relegation_places", "直接降级名额（原字段）"),
            ("number_extra_lower_teams_to_be_promoted", "额外低级别升级队数"),
            ("upper_division", "上级联赛引用"),
            ("lower_division", "下级联赛引用"),
            ("number_groups", "分组数量"),
            ("points_for_win", "胜场积分"),
            ("points_for_draw", "平场积分"),
            ("points_for_defeat", "负场积分"),
        ):
            nd = node.get(code)
            if nd is not None:
                self.fact(out, title, f"{code}={shown(nd.value)}。",
                          [nd], ctx,
                          caveat="引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。" if
                          code in {"upper_division", "lower_division"} else None)
        for code in ("start_date", "end_date"):
            nd = node.get(code)
            if nd is not None:
                self.fact(out, "起止日期", f"{code}={describe_date(nd)}。", [nd], ctx)
        self.summarize_rules(node, out, ctx, "联赛")
        self.schedule(node, out, ctx)
        if dbid is not None and len(req_map.get(dbid, [])) == 1:
            req = req_map[dbid][0]
            req_min_node = req.get("minimum_number_teams")
            req_max_node = req.get("maximum_number_teams")
            req_min, req_max = as_int(req.val("minimum_number_teams")), as_int(req.val("maximum_number_teams"))
            exact_endpoint = req.val("use_min_or_max") is True
            backup_node = req.get("backup_teams")
            if req_min is not None and req_max is not None:
                if req_max < 0:
                    req_text = (
                        f"minimum={req_min}，maximum 原始值={req_max}。官方 Schema 对“只设置 minimum”的"
                        "定义是必须达到该最小值；样本中的 -1 按候选未设置上限哨兵保留，不作普通数值上限。"
                    )
                    req_caveat = "min-only 语义来自 advanced required-teams Schema；basic XML 的 -1 到运行时字段的精确映射仍待单独验证。"
                elif req_min == 0 and req_max == 0:
                    req_text = "minimum=0、maximum=0；保留原始零值，不自动解释为无限制或固定零队。"
                    req_caveat = "官方样本中此形状也用于没有对应 active league_comps 行的条目。"
                elif req_max > req_min:
                    if exact_endpoint:
                        req_text = f"允许边界为 {req_min}–{req_max}，但 use_min_or_max=true：只接受最小值 {req_min} 或最大值 {req_max}，不接受中间人数。"
                    else:
                        req_text = f"允许人数落在闭区间 [{req_min}, {req_max}]，区间内任一人数均可接受。"
                    req_caveat = "以上区间与端点规则来自官方 advanced required-teams Schema 的字段说明。"
                elif req_max == req_min:
                    req_text = f"固定人数约束：必须恰好 {req_min} 队。"
                    req_caveat = "由 minimum 与 maximum 相等直接得出。"
                else:
                    req_text = f"minimum={req_min} 大于 maximum={req_max}，配置范围反转。"
                    req_caveat = "需要检查原始档案和编辑器条件；此处不把它自动认定为引擎错误。"
            else:
                req_text = f"required_teams 原始下限={shown(req.val('minimum_number_teams'))}、上限={shown(req.val('maximum_number_teams'))}。"
                req_caveat = "至少一个边界缺失，不能构造完整区间。"
            if exact_endpoint:
                req_text += " use_min_or_max=true。"
            if req.val("next_season") is not None:
                req_text += f" next_season={shown(req.val('next_season'))}。"
            if req.val("ignore_minor_teams") is not None:
                req_text += f" ignore_minor_teams={shown(req.val('ignore_minor_teams'))}。"
            self.fact(out, "国家级参赛人数约束", req_text,
                      [req.get("competition"), req_min_node, req_max_node,
                       req.get("use_min_or_max"), req.get("next_season"),
                       req.get("ignore_minor_teams")],
                      [SCHEMA_ADV_REQUIRED_TEAMS], "schema_derived", req_caveat)
            if backup_node is not None:
                self.fact(out, "备用球队数",
                          f"backup_teams 原值={shown(backup_node.value)}（Schema 名称：Fallback Number Of Teams）。",
                          [backup_node], [SCHEMA_ADV_REQUIRED_TEAMS],
                          "direct", "引擎会在联赛规模实际发生变化且该备用值未设置时报告错误；仅凭区间可变不等于已经触发错误。",
                          ["LEAGUE-REQ-BACKUP"])
            else:
                self.fact(out, "备用球队数",
                          "该 required_teams 行没有显式 backup_teams 字段。",
                          [req], [SCHEMA_ADV_REQUIRED_TEAMS],
                          "direct", "只有当引擎检测到该联赛实际规模变化时才触发 fallback 检查；缺字段本身不构成当前静态错误。",
                          ["LEAGUE-REQ-BACKUP"])
            if (min_n is not None and max_n is not None and req_min is not None
                    and req_max is not None and not (req_min == 0 and req_max == 0)):
                if req_max < 0:
                    outside = min_n < req_min
                elif exact_endpoint:
                    outside = min_n == max_n and min_n not in {req_min, req_max}
                else:
                    outside = min_n < req_min or max_n > req_max
                if outside:
                    self.issue("review", "LEAGUE-OUTSIDE-REQUIRED-RANGE",
                               f"联赛人数范围 [{min_n}, {max_n}] 超出国家 required_teams 约束 [{req_min}, {req_max}]。",
                               [amin, amax, req_min_node, req_max_node], "cross_record")
        self.pair(node, "minimum_number_teams", "maximum_number_teams")
        self.nonnegative(node, ("minimum_number_teams", "maximum_number_teams",
                                "number_rounds", "promotion_places", "relegation_places"))
        self.bounds(node, ("minimum_number_teams", "maximum_number_teams",
                           "number_rounds", "promotion_places", "relegation_places"), ctx)
        return out

    def explain_basic_cup(self, node: Node, ordinal: int) -> dict[str, Any]:
        dbid = as_int(node.val("competition"))
        ctx = [SCHEMA_BASIC_CUP]
        out: dict[str, Any] = {
            "kind": "basic_cup", "ordinal": ordinal, "path": node.path,
            "competition_dbid": dbid, "type": node.val("type"),
            "format": node.val("format"), "facts": [], "rounds": [],
        }
        nd = node.get("number_teams")
        self.fact(out, "杯赛配置",
                  f"赛事 DBID={shown(dbid)}，类型={shown(out['type'])}，"
                  f"format={shown(out['format'])}，number_teams={shown(nd.value) if nd else '未指定'}。",
                  [node.get("competition"), node.get("type"), node.get("format"), nd], ctx)
        self.summarize_rules(node, out, ctx, "杯赛")
        rounds = node.items("rounds")
        self.fact(out, "轮次记录",
                  f"显式定义了 {len(rounds)} 轮；不能将轮次记录直接视为分组阶段。",
                  [node.get("rounds")], ctx)
        out["rounds"] = [self.explain_round(rd, i, basic=True)
                         for i, rd in enumerate(rounds, 1)]
        self.nonnegative(node, ("number_teams",))
        return out

    def explain_basic(self, root: Node) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        rg = root.get("rule_group")
        if rg is None:
            if root.id == "rule_group":
                rg = root
            else:
                raise ValueError("No rule_group record found for basic comps.")
        req = rg.items("required_teams")
        req_map: dict[int, list[Node]] = {}
        for item in req:
            dbid = as_int(item.val("competition"))
            if dbid is not None:
                req_map.setdefault(dbid, []).append(item)
            self.pair(item, "minimum_number_teams", "maximum_number_teams")
        sentinel = [item.get("maximum_number_teams") for item in req
                    if as_int(item.val("maximum_number_teams")) is not None
                    and as_int(item.val("maximum_number_teams")) < 0]
        if sentinel:
            self.issue("review", "REQUIRED-TEAMS-SENTINEL",
                       f"required_teams 中有 {len(sentinel)} 条负数上限（常见 -1）；"
                       "未证实其引擎语义，故不进行数值上下限或联赛一致性裁决。",
                       sentinel[:5], "opaque_sentinel")
        entry: dict[str, Any] = {
            "kind": "basic_nation_rules", "path": rg.path,
            "nation_id": rg.val("nation"), "version": rg.val("version"),
            "facts": [], "competitions": [], "required_teams": len(req),
        }
        self.fact(entry, "国家级规则",
                  f"nation={shown(entry['nation_id'])}，version={shown(entry['version'])}。",
                  [rg.get("nation"), rg.get("version")])
        for name, label in (("required_teams", "参赛需求"),
                            ("fixture_rules", "比赛日规则"),
                            ("league_comps", "顶层联赛"),
                            ("secondary_league_comps", "次级联赛"),
                            ("cup_comps", "杯赛")):
            nd = rg.get(name)
            if nd is not None:
                self.fact(entry, label,
                          f"{name}：{len(nd.children)} 条显式记录。",
                          [nd], caveat="仅为 XML 条目数，不等同于引擎生效数量。")
        for name in ("league_comps", "secondary_league_comps"):
            for i, league in enumerate(rg.items(name), 1):
                entry["competitions"].append(self.explain_basic_league(league, i, name, req_map))
        for i, cup in enumerate(rg.items("cup_comps"), 1):
            entry["competitions"].append(self.explain_basic_cup(cup, i))
        leagues = {
            c["competition_dbid"]: c for c in entry["competitions"]
            if c["kind"] == "basic_league" and c["competition_dbid"] is not None
        }
        for name in ("league_comps", "secondary_league_comps"):
            for league in rg.items(name):
                this_dbid = as_int(league.val("competition"))
                for other_field, inverse in (("upper_division", "lower_division"),
                                             ("lower_division", "upper_division")):
                    target = as_int(league.val(other_field))
                    if target is None or target not in leagues:
                        continue
                    target_node = next(
                        (r for sec in ("league_comps", "secondary_league_comps")
                         for r in rg.items(sec) if as_int(r.val("competition")) == target), None
                    )
                    if target_node is None:
                        continue
                    observed = as_int(target_node.val(inverse))
                    if observed is not None and observed != this_dbid:
                        self.issue("review", "DIVISION-LINK-ASYNCHRONOUS",
                                   f"赛事 {this_dbid} 的 {other_field}={target}，但目标赛事的 "
                                   f"{inverse}={observed}；可能是多分区拓扑。",
                                   [league.get(other_field), target_node.get(inverse)],
                                   "cross_record")
        return [entry], {
            "nation": entry["nation_id"],
            "required_teams": len(req),
            "league_comps": len(rg.items("league_comps")),
            "secondary_league_comps": len(rg.items("secondary_league_comps")),
            "cup_comps": len(rg.items("cup_comps")),
            "fixture_rules": len(rg.items("fixture_rules")),
            "cup_rounds": sum(len(c.get("rounds", [])) for c in entry["competitions"]),
        }

    def explain_patch(self, operations: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        entry: dict[str, Any] = {
            "kind": "patch_operations", "facts": [], "operations": [],
        }
        total_changes = 0
        for i, op in enumerate(operations):
            match = op.get("match", {})
            changes = op.get("set", {})
            row: dict[str, Any] = {"ordinal": i+1, "match": match, "facts": []}
            self.fact(row, "补丁匹配条件",
                      f"operation[{i}] 仅声明匹配目标 {shown(match)}。",
                      [], caveat="该 spec 不附带基础档案，无法证明匹配成功。")
            for key, value in changes.items():
                node = Node("patch_value", key, value,
                            path=f"/operations[{i}]/set/{key}")
                self.fact(row, "补丁设值",
                          f"修改意图：将 {key} 设为 {shown(value)}。",
                          [node], confidence="direct",
                          caveat="只解释补丁操作，不推断覆盖前数值、冲突合并或实际引擎行为。")
                total_changes += 1
            entry["operations"].append(row)
        return [entry], {"patch_operations": len(operations),
                         "patch_field_assignments": total_changes,
                         "cup_rounds": 0}

def analyze(source: Path, schema_path: Path | None = DEFAULT_SCHEMA) -> dict[str, Any]:
    root, info = load_input(source)
    schema = SchemaIndex(schema_path)
    engine = Explainer(schema)
    is_basic = root.get("rule_group") is not None or root.id == "rule_group"
    is_patch = info["input_kind"] == "generator_patch"
    if is_patch:
        entries, stats = engine.explain_patch(info["operations"])
    elif is_basic:
        entries, stats = engine.explain_basic(root)
    else:
        entries, stats = engine.explain_advanced(root)
    counts = Counter(i["severity"] for i in engine.issues)
    leaf_nodes = list(scalar_fields(root))
    all_nodes = list(observed_field_nodes(root))
    not_explained = Counter(
        n.id for n in all_nodes if n.id and n.id not in KNOWN_FIELDS
    )
    glossary = []
    for key, count in not_explained.most_common(30):
        defs = schema.global_candidates(key)
        paths = [n.path for n in all_nodes if n.id == key][:4]
        glossary.append({
            "field": key, "occurrences": count,
            "sample_paths": paths,
            "candidate_count": len(defs),
            "schema_candidates": defs[:5],
            "status": "not_in_schema" if not defs else (
                "unambiguous" if len(defs) == 1 else "ambiguous"),
        })
    result: dict[str, Any] = {
        "tool": "fm24-competition-rule-explainer",
        "tool_version": "0.1.0",
        "source": str(source.resolve()),
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "input": info,
        "classification": "patch_operations" if is_patch else (
            "basic_nation_rules" if is_basic else "advanced_competitions"),
        "schema_source": str(schema_path.resolve()) if schema_path and schema_path.exists() else None,
        "binary_evidence": ENGINE_RULE_EVIDENCE,
        "limits": [
            "静态解释，不运行 FM24 游戏或官方编辑器验证器。",
            "未显式出现的字段不等于默认 0/false 或规则不存在。",
            "本解释器不复原引擎隐藏执行器、赛事动态资格/跨赛季结算。",
            "schema 条件依赖并非充分验证，候选约束超界只标记 review。",
            "spec.json 仅描述已映射字段；其 passthrough 必须一并审阅。",
        ],
        "stats": {
            **stats,
            "facts": engine.fact_count,
            "leaf_scalar_occurrences": len(leaf_nodes),
            "named_field_occurrences": len(all_nodes),
            "not_yet_interpreted_occurrences": sum(not_explained.values()),
            "unexplained_field_ids": glossary,
            "issue_counts": {k: counts[k] for k in ("error", "review", "warning")},
        },
        "entries": entries,
        "issues": engine.issues,
    }
    pt = info.get("preset_passthrough")
    if pt and pt.get("occurrences", 0):
        engine.issue("review", "SPEC-PASSTHROUGH",
                     f"源 spec 存在 {pt['occurrences']} 个尚未映射的字段 occurrence，"
                     f"跨 {pt['field_ids']} 个字段标识；解释仅覆盖导出的已映射形状。",
                     [], "source_conversion_report")
        result["issues"] = engine.issues
        counts = Counter(i["severity"] for i in engine.issues)
        result["stats"]["issue_counts"] = {
            k: counts[k] for k in ("error", "review", "warning")
        }
    return result

def bt(value: Any) -> str:
    return chr(96) + str(value) + chr(96)

def render_fact_lines(facts: list[dict[str, Any]], indent: str = "") -> list[str]:
    out: list[str] = []
    for fact in facts:
        kind = "（计算推导）" if fact["confidence"] == "derived_arithmetic" else ""
        out.append(f"{indent}- **{fact['title']}**{kind}：{fact['text']}")
        if fact.get("evidence_paths"):
            out.append(f"{indent}  - 原字段：" +
                       "，".join(bt(p) for p in fact["evidence_paths"][:7]))
        if fact.get("schema_refs"):
            out.append(f"{indent}  - Schema：" +
                       "，".join(bt(p) for p in fact["schema_refs"][:5]))
        if fact.get("binary_refs"):
            for ref in fact["binary_refs"]:
                rule = ENGINE_RULE_BY_ID.get(ref, {})
                out.append(f"{indent}  - 引擎代码：{ref} ({rule.get('function', 'unknown')} @ {rule.get('reference_va', 'n/a')})")
        if fact.get("caveat"):
            out.append(f"{indent}  - 限制：{fact['caveat']}")
    return out

def render_rounds(rounds: list[dict[str, Any]], max_rounds: int) -> list[str]:
    shown_rounds = rounds if not max_rounds else rounds[:max_rounds]
    out = ["", f"#### 逐轮配置（{len(rounds)} 条）", ""]
    for rd in shown_rounds:
        out.extend([f"**第 {rd['ordinal']} 轮**（{bt(rd['path'])}）", ""])
        out.extend(render_fact_lines(rd["facts"]))
        out.append("")
    if max_rounds and len(shown_rounds) != len(rounds):
        out.append(f"另外 {len(rounds)-len(shown_rounds)} 轮未在 Markdown 展开，JSON 仍保留全量。")
    return out

def render_markdown(result: dict[str, Any], *, max_rounds: int = 0) -> str:
    stats = result["stats"]
    out = [
        "# FM24 竞赛规则静态解释报告",
        "",
        "- 输入：" + bt(result["source"]),
        "- SHA256：" + bt(result["sha256"]),
        "- 格式：" + bt(result["classification"]),
        "- Schema：" + bt(result["schema_source"] or "未提供"),
        f"- 解释事实：{stats['facts']} 条；待核实 {stats['issue_counts']['review']} 条；"
        f"结构错误 {stats['issue_counts']['error']} 条",
        "",
        "> 这是静态规则解释，不代表官方编辑器通过验证，也不代表实际赛季模拟结果。",
        "",
        "## 适用边界", "",
    ]
    out.extend("- " + v for v in result["limits"])
    out.extend(["", "## 已恢复的引擎机器码规则", ""])
    for rule in result.get("binary_evidence", []):
        out.append(f"- **{rule['id']}**：{rule['finding']}")
        out.append(f"  - 函数：{rule['function']} ({rule['function_range']})；引用地址：{rule['reference_va']}；错误字符串地址：{rule['message_va']}")
        out.append(f"  - 证据级别：{rule['confidence']}")
    pt = result.get("input", {}).get("preset_passthrough")
    if pt and pt["occurrences"]:
        out.extend(["", "## 源预设未转换部分", "",
                    f"保留在 spec 的 passthrough：{pt['field_ids']} 种字段、"
                    f"{pt['occurrences']} 次 occurrence。不能当作规则已丢失或已执行。",
                    ""])
        for row in pt["top_unmapped"][:12]:
            out.append(f"- {bt(row['field'])}：{row['occurrences']}")
    out.extend(["", "## 输入结构", "",
                chr(96)*3 + "json", json.dumps(
                    {k: v for k, v in stats.items() if k != "unexplained_field_ids"},
                    ensure_ascii=False, indent=2), chr(96)*3, ""])
    for e in result["entries"]:
        if e["kind"] == "patch_operations":
            out.extend(["## Generator patch（未应用）", ""])
            for op in e["operations"]:
                out.extend(["", f"### 操作 {op['ordinal']}", ""])
                out.extend(render_fact_lines(op["facts"]))
        elif e["kind"] == "basic_nation_rules":
            out.extend([f"## 国家 {shown(e['nation_id'])}（basic）", ""])
            out.extend(render_fact_lines(e["facts"]))
            for c in e["competitions"]:
                kind = "联赛" if c["kind"] == "basic_league" else "杯赛"
                out.extend(["", f"### {kind} DBID {shown(c['competition_dbid'])}", ""])
                out.extend(render_fact_lines(c["facts"]))
                rounds = c.get("rounds", [])
                if rounds:
                    out.extend(render_rounds(rounds, max_rounds))
        elif e["kind"] == "advanced_comp":
            out.extend([
                f"## Advanced competition {shown(e['competition_reference_field'])}="
                f"{shown(e['competition_reference'])}", "",
            ])
            out.extend(render_fact_lines(e["facts"]))
            for st in e["stages"]:
                out.extend(["", f"### 阶段 {st['ordinal']}（{shown(st['type'])}，"
                            f"index={shown(st['index'])}）", ""])
                out.extend(render_fact_lines(st["facts"]))
                if st["rounds"]:
                    out.extend(render_rounds(st["rounds"], max_rounds))
    out.extend(["", "## 结构自检与待复核", ""])
    if not result["issues"]:
        out.append("未发现当前已实现静态检查能够识别的异常（不等于通过编辑器验证）。")
    else:
        for issue in result["issues"]:
            out.extend([
                f"- **{issue['severity']} / {issue['code']}**：{issue['text']}",
                "  - 原字段：" + (
                    ", ".join(bt(p) for p in issue["evidence_paths"]) or "源转换账本")
            ])
    if stats["unexplained_field_ids"]:
        out.extend(["", "## 尚未单独解释的字段（频次前 30）", "",
                    "这里只统计不在解释词表内的字段，不代表 schema 缺失或格式未解。", ""])
        for item in stats["unexplained_field_ids"][:30]:
            candidates = item.get("schema_candidates", [])
            label = "；候选：" + " / ".join(
                f"{c['name']} ({c['schema_ref']})"
                for c in candidates[:2]) if candidates else "；无规则组 schema 候选"
            out.append(f"- {bt(item['field'])}：{item['occurrences']} 次；"
                       f"status={item.get('status')}{label}")
            out.append("  - 原字段示例：" +
                       "，".join(bt(x) for x in item.get("sample_paths", [])[:3]))
    return "\n".join(out) + "\n"

def output_in_workspace(dest: Path) -> bool:
    base = Path(__file__).resolve().parent
    return dest.resolve().is_relative_to(base)

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Explain FM24 competition rules from basic XML / advanced XML / preset spec JSON")
    parser.add_argument("source", type=Path, help="input .xml or editor_gen .spec.json")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA,
                        help="read-only editor_schema/rule_groups.json")
    parser.add_argument("--json", type=Path, help="write machine-readable report in this workspace")
    parser.add_argument("--markdown", type=Path, help="write full Chinese report in this workspace")
    parser.add_argument("--max-rounds", type=int, default=0,
                        help="truncate Markdown round detail (0=all); JSON always full")
    args = parser.parse_args(argv)
    if not args.source.is_file():
        parser.error(f"input not found: {args.source}")
    if args.max_rounds < 0:
        parser.error("--max-rounds must be >= 0")
    for dest in (args.json, args.markdown):
        if dest is None:
            continue
        if not output_in_workspace(dest):
            parser.error(f"output must stay inside the strongai_rules workspace (script directory): {dest}")
        if dest.resolve() == args.source.resolve() or (
            args.schema.is_file() and dest.resolve() == args.schema.resolve()
        ):
            parser.error("refusing to overwrite the input or the schema")
    try:
        result = analyze(args.source, args.schema if args.schema.is_file() else None)
    except (ET.ParseError, OSError, ValueError, TypeError) as exc:
        print(f"Input parse failed: {exc}", file=sys.stderr)
        return 2
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(render_markdown(result, max_rounds=args.max_rounds),
                                 encoding="utf-8")
    s = result["stats"]
    print(f"{result['classification']}: {s['facts']} facts, "
          f"{s['issue_counts']['error']} errors, {s['issue_counts']['review']} review; "
          f"{result['source']}")
    if not args.json and not args.markdown:
        print(render_markdown(result, max_rounds=args.max_rounds))
    return 1 if s["issue_counts"]["error"] else 0

if __name__ == "__main__":
    raise SystemExit(main())
