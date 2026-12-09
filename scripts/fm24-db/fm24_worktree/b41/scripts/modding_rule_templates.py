"""Parse FM24 official basic competition examples into a schema-aligned template library.

Inputs are read-only. Outputs are restricted to reports/rule_templates/ and the
explicit summary deliverable reports/RULE_TEMPLATES.md. Run with system Python
3.12, e.g. ``py -3.12 -I scripts/modding_rule_templates.py``.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "resources_modding" / "comp editor" / "comp editor" / "basic comps"
SCHEMA_FILE = ROOT / "reports" / "editor_schema" / "master.json"
OUT_DIR = ROOT / "reports" / "rule_templates"
PATTERNS_FILE = OUT_DIR / "patterns.md"
TEMPLATES_FILE = OUT_DIR / "templates.json"
SUMMARY_FILE = ROOT / "reports" / "RULE_TEMPLATES.md"

PARSER_PATH = ROOT / "scripts" / "modding_editor_xml.py"
_SPEC = importlib.util.spec_from_file_location("modding_editor_xml", PARSER_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError(f"Cannot load parser: {PARSER_PATH}")
_EDITOR_XML = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_EDITOR_XML)

SCALAR_TAGS = set(_EDITOR_XML.SCALAR_TAGS) | {"unsigned_large", "long", "int", "float"}
PREFERRED_SOURCES = {
    "rule_group": ["basic nation rules.xml"],
    "required_teams": ["basic nation rules.xml", "advanced\\required teams.xml"],
    "league_comps": [
        "basic league format.xml", "basic league dates.xml",
        "basic league fixture rules.xml", "basic league playoffs.xml",
        "basic league other rules.xml", "basic league prize money.xml",
        "basic stage.xml", "advanced\\league.xml",
    ],
    "secondary_league_comps": [
        "basic league format.xml", "basic league dates.xml",
        "basic league fixture rules.xml", "basic stage.xml",
    ],
    "cup_comps": [
        "advanced\\comp.xml", "basic cup settings.xml", "basic stage.xml",
        "basic league fixture rules.xml", "basic league dates.xml",
        "basic league prize money.xml", "basic versus cup.xml",
        "basic international cup.xml",
    ],
    "rounds": ["basic stage.xml", "basic cup settings.xml", "basic versus cup.xml", "advanced\\stage.xml"],
    "fixture_rules": ["basic league fixture rules.xml", "advanced\\fixture rules.xml"],
    "transfer_windows": ["advanced\\transfer rules.xml"],
}
PARAMETER_SPECS = [
    ("team_count_min", "minimum_number_teams", "league_comps[*].minimum_number_teams", "Lower bound on the configured division team count", "${minimum_teams}", "basic league format.xml"),
    ("team_count_max", "maximum_number_teams", "league_comps[*].maximum_number_teams", "Upper bound; -1 occurs in source data and is kept uninterpreted", "${maximum_teams}", "basic league format.xml"),
    ("cup_team_count", "number_teams", "cup_comps[*].number_teams", "Cup entrant count", "${cup_entrants}", "basic stage.xml"),
    ("league_rounds", "number_rounds", "league_comps[*].number_rounds", "Number of meetings per pair / configured rounds", "${league_rounds}", "basic league format.xml"),
    ("promotion_places", "promotion_places", "league_comps[*].promotion_places", "Automatic promotion places", "${promotion_places}", "basic league format.xml"),
    ("relegation_places", "relegation_places", "league_comps[*].relegation_places", "Relegation places", "${relegation_places}", "basic league format.xml"),
    ("extra_promotion_places", "number_extra_lower_teams_to_be_promoted", "league_comps[*].number_extra_lower_teams_to_be_promoted", "Additional lower-division promotion places (meaning depends on editor rule) ", "${extra_promotions}", "basic league format.xml"),
    ("group_count", "number_groups", "stages[*].number_groups", "Groups in a group stage; schema-derived where absent in basic samples", "${group_count}", "basic stage.xml"),
    ("round_type", "type", "rounds[*].type", "Stage/round type; enum ref may be absent from this schema location", "${round_type}", "basic stage.xml"),
    ("qualifying_teams", "number_qualifying_teams", "rounds[*].number_qualifying_teams", "Teams advancing from a stage", "${qualifiers}", "basic stage.xml"),
    ("cup_legs", "number_legs", "rounds[*].number_legs", "Legs per cup tie", "${legs}", "basic stage.xml"),
    ("cup_matches", "number_matches", "rounds[*].number_matches", "Matches / round configuration", "${matches}", "basic stage.xml"),
    ("start_date", "start_date", "league_comps[*].start_date", "Competition start date", "${start_date}", "basic league dates.xml"),
    ("end_date", "end_date", "league_comps[*].end_date", "Competition end date", "${end_date}", "basic league dates.xml"),
    ("winner_prize", "winner_prize_money", "rounds[*].winner_prize_money", "Winner prize in the source's currency/unit (not normalized)", "${winner_prize}", "basic stage.xml"),
    ("loser_prize", "loser_prize_money", "rounds[*].loser_prize_money", "Loser prize in the source's currency/unit (not normalized)", "${loser_prize}", "basic stage.xml"),
    ("appearance_money", "appearance_money", "rounds[*].appearance_money", "Appearance payment in the source's currency/unit", "${appearance_money}", "basic stage.xml"),
    ("substitution_rules", "subs_rules", "league_comps[*].subs_rules", "Substitution rule enum", "${substitution_rule}", "basic league fixture rules.xml"),
    ("match_fixture_rules", "match_fixture_rules", "league_comps[*].match_fixture_rules", "Matchday constraints list", "${match_rules}", "basic league fixture rules.xml"),
    ("max_squad_size", "max_squad_size", "league_comps[*].max_squad_size", "Maximum registered squad size", "${max_squad_size}", "basic league fixture rules.xml"),
    ("squad_fixture_rules", "squad_fixture_rules", "league_comps[*].squad_fixture_rules", "Squad eligibility/selection constraints", "${squad_rules}", "basic league fixture rules.xml"),
    ("work_permit_initial_without", "initial_without_permit", "work_permit_rules.initial_without_permit", "Permit policy for a new player without a current permit", "${permit_policy}", "work permit rules.xml"),
    ("work_permit_initial_with", "initial_with_permit", "work_permit_rules.initial_with_permit", "Permit policy for an existing permit holder", "${permit_policy_existing}", "work permit rules.xml"),
    ("work_permit_appeal", "appeal_bid", "work_permit_rules.appeal_bid", "Appeal-bid permit policy", "${permit_appeal_policy}", "work permit rules.xml"),
    ("work_permit_renewal", "contract_renewal", "work_permit_rules.contract_renewal", "Contract-renewal permit policy", "${permit_renewal_policy}", "work permit rules.xml"),
    ("work_permit_staff", "staff_work_permit", "work_permit_rules.staff_work_permit", "Staff work-permit policy record", "${staff_permit_policy}", "work permit rules.xml"),
    ("outside_eu_amateur_permit", "amateurs_from_outside_eu_need_work_permits", "transfer_rules.amateurs_from_outside_eu_need_work_permits", "Whether amateur players from outside the EU need work permits", "${amateur_permit_required}", "advanced\\transfer rules.xml"),
    ("qualifier_nation", "nation", "required_teams[*].nation", "Nation selector for a required-team clause; -1 retained as source value", "${qualifier_nation_id}", "advanced\\required teams.xml"),
    ("qualifier_competition", "competition", "required_teams[*].competition", "Competition ID whose teams are selected", "${qualifier_competition_id}", "advanced\\required teams.xml"),
]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def scalar_value(node: dict[str, Any]) -> Any:
    """Convert XML scalar to JSON while preserving raw strings for unknown types."""
    tag = node.get("tag", "")
    raw = node.get("value")
    if raw is None:
        if tag == "date":
            return {k: v for k, v in node.items() if k not in ("tag", "id", "children", "text")}
        return node.get("text")
    if tag == "boolean":
        lowered = raw.casefold()
        return True if lowered == "true" else False if lowered == "false" else raw
    if tag in {"integer", "unsigned", "large", "unsigned_large", "long", "int"}:
        try:
            return int(raw)
        except (TypeError, ValueError):
            return raw
    if tag in {"real", "float"}:
        try:
            number = float(raw)
            return number if math.isfinite(number) else raw
        except (TypeError, ValueError):
            return raw
    return raw


def raw_value_key(node: dict[str, Any]) -> str | None:
    value = node.get("value")
    if value is not None:
        return str(value)
    if node.get("tag") == "date":
        attrs = {k: v for k, v in node.items() if k not in ("tag", "id", "children", "text")}
        if attrs:
            return json.dumps(attrs, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return None


def enum_options(enum_table: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not enum_table:
        return []
    return [
        {k: v for k, v in row.items() if v is not None}
        for row in enum_table.get("values", [])
    ]


def enum_match(raw: str | None, enum_ref: str | None, enums: dict[str, Any], multiple: bool = False) -> Any:
    if raw is None or not enum_ref or enum_ref not in enums:
        return None
    values = enum_options(enums[enum_ref])
    tokens = [part.strip() for part in raw.split(",")] if multiple else [raw.strip()]
    matches = []
    for token in tokens:
        found = None
        for option in values:
            possible = {str(option.get("enum")), str(option.get("enum_id"))}
            possible.discard("None")
            if token in possible:
                found = {"value": token, "label": option.get("name"), "enum": option.get("enum"), "enum_id": option.get("enum_id")}
                break
        matches.append(found or {"value": token, "matched": False})
    return matches if multiple else matches[0]


def build_schema_catalog(master: dict[str, Any]) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    by_field: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def walk_fields(fields: list[dict[str, Any]], source: str, record_id: str, depth: int = 0) -> None:
        for field in fields:
            code = field.get("field")
            if isinstance(code, str) and code:
                compact = {
                    "field_code": code,
                    "name": field.get("name"),
                    "type": field.get("type"),
                    "source": source,
                    "record_id": record_id,
                    "hint": field.get("hint"),
                    "enum_ref": field.get("enum_ref"),
                    "min_value": field.get("min_value"),
                    "max_value": field.get("max_value"),
                    "default_value": field.get("default_value"),
                    "database_table_type": field.get("database_table_type"),
                    "dependencies": field.get("dependencies") or [],
                    "hidden_dependencies": field.get("hidden_dependencies") or [],
                    "list_item_fields": field.get("list_item_fields") or [],
                    "depth": depth,
                }
                # Keep dependency and constraint context; omit absent keys for legible JSON.
                compact = {k: v for k, v in compact.items() if v not in (None, [], {})}
                by_field[code].append(compact)
            nested = field.get("list_item_fields") or []
            if nested:
                walk_fields(nested, source, record_id, depth + 1)
            nested_records = field.get("fields") or []
            if nested_records:
                walk_fields(nested_records, source, record_id, depth + 1)

    for source, records in master.get("rule_groups", {}).items():
        for record in records:
            record_id = record.get("id", "")
            walk_fields(record.get("fields", []), source, record_id)
            for other in record.get("other_records", []) or []:
                walk_fields(other.get("fields", []), source, other.get("id", record_id))

    # Remove duplicate field descriptions caused by nested record reuse.
    for code, candidates in by_field.items():
        seen = set()
        deduped = []
        for item in candidates:
            key = json.dumps(item, sort_keys=True, ensure_ascii=False)
            if key not in seen:
                seen.add(key)
                deduped.append(item)
        by_field[code] = deduped
    return by_field, master.get("enums", {})


def _context_preferences(list_context: list[str], node_id: str | None, xml_path: str = "") -> list[str]:
    if xml_path.startswith("/rule_group/") and xml_path.count("/") == 2 and node_id in {"league_comps", "secondary_league_comps", "cup_comps"}:
        return ["basic nation rules.xml"]
    if node_id in PREFERRED_SOURCES:
        return PREFERRED_SOURCES[node_id]
    for list_id in reversed(list_context):
        if list_id in PREFERRED_SOURCES:
            return PREFERRED_SOURCES[list_id]
    path_parts = [part for part in xml_path.split("/") if part]
    if len(path_parts) == 2 and path_parts[0] == "rule_group":
        field_id = path_parts[1]
        if field_id in PREFERRED_SOURCES:
            return PREFERRED_SOURCES[field_id]
    if node_id == "rule_group" or xml_path == "/rule_group":
        return PREFERRED_SOURCES["rule_group"]
    return []


def schema_for_field(
    field_id: str | None,
    tag: str,
    list_context: list[str],
    by_field: dict[str, list[dict[str, Any]]],
    enums: dict[str, Any],
    xml_path: str = "",
) -> dict[str, Any] | None:
    if not field_id:
        return None
    candidates = list(by_field.get(field_id, []))
    preferred = _context_preferences(list_context, field_id, xml_path)
    order = {source: len(preferred) - i for i, source in enumerate(preferred)}
    candidates.sort(key=lambda c: (order.get(c["source"], 0), -c.get("depth", 0), c["source"], c.get("record_id", "")), reverse=True)
    if not candidates:
        return {"status": "unmapped", "field_code": field_id, "xml_tag": tag}
    if len(candidates) > 1 and not preferred:
        return {
            "status": "ambiguous_unresolved",
            "field_code": field_id,
            "xml_tag": tag,
            "candidate_count": len(candidates),
            "candidates": [
                {k: v for k, v in candidate.items() if k not in ("list_item_fields", "depth")}
                for candidate in candidates[:5]
            ],
            "warning": "No enclosing rule-group/list context selected one of the schema definitions; candidates are shown without a guessed primary mapping.",
        }

    primary = dict(candidates[0])
    if field_id not in {"squad_fixture_rules", "match_fixture_rules"}:
        primary.pop("list_item_fields", None)
    primary.pop("depth", None)
    enum_ref = primary.get("enum_ref")
    if enum_ref:
        table = enums.get(enum_ref)
        primary["enum"] = {
            "ref": enum_ref,
            "table_source": table.get("file") if table else None,
            "resolved": bool(table),
        }
    elif primary.get("type") in {"enum", "multiple_enum"}:
        primary["enum"] = {"ref": None, "resolved": False, "warning": "Schema marks this as an enum but provides no enum_ref at this location."}
    primary["xml_tag"] = tag
    primary["context_source_preference"] = preferred[0] if preferred else None
    if len(candidates) == 1:
        status = "matched"
    else:
        status = "contextual_match_ambiguous"
    alternatives = []
    for item in candidates[1:4]:
        alt = {k: v for k, v in item.items() if k not in ("list_item_fields", "depth")}
        alternatives.append(alt)
    result = {
        "status": status,
        "field_code": field_id,
        "primary": primary,
        "candidate_count": len(candidates),
    }
    if alternatives:
        result["alternatives"] = alternatives
        result["warning"] = "Field code occurs in multiple schema locations; primary is selected using the enclosing list context. Check alternatives before editing."
    if primary.get("dependencies"):
        result.setdefault("warnings", []).append("Schema dependencies are conditional; review them when changing this field.")
    if primary.get("hidden_dependencies"):
        result.setdefault("warnings", []).append("Schema hidden_dependencies are conditional; review visibility and validity in the editor.")
    if primary.get("type") in {"enum", "multiple_enum"} and not primary.get("enum_ref"):
        result.setdefault("warnings", []).append("Enum values are not linked at this schema location; raw sample value is preserved without guessed decoding.")
    return result


def structured_node(
    node: dict[str, Any],
    path: str,
    list_context: list[str],
    by_field: dict[str, list[dict[str, Any]]],
    enums: dict[str, Any],
) -> dict[str, Any]:
    tag = node.get("tag", "")
    node_id = node.get("id")
    if tag == "list":
        context = list_context + ([node_id] if node_id else [])
        field_schema = schema_for_field(node_id, tag, list_context, by_field, enums, path)
        result = {
            "kind": "list",
            **({"id": node_id} if node_id else {}),
            "path": path,
            "items": [
                structured_node(child, f"{path}[*]", context, by_field, enums)
                for child in node.get("children", [])
            ],
        }
        if field_schema:
            result["schema"] = field_schema
        return result
    if tag == "record":
        field_schema = schema_for_field(node_id, tag, list_context, by_field, enums, path)
        result = {
            "kind": "record",
            **({"id": node_id} if node_id else {}),
            "path": path,
            "children": [
                structured_node(child, f"{path}/{child.get('id') or child.get('tag')}", list_context, by_field, enums)
                for child in node.get("children", [])
            ],
        }
        if field_schema:
            result["schema"] = field_schema
        return result

    value = scalar_value(node)
    field_schema = schema_for_field(node_id, tag, list_context, by_field, enums, path)
    item = {
        "kind": "field",
        "id": node_id,
        "xml_tag": tag,
        "path": path,
        "raw_value": node.get("value"),
        "value": value,
    }
    extra_attrs = {k: v for k, v in node.items() if k not in ("tag", "id", "value", "text", "children")}
    if extra_attrs:
        item["attributes"] = extra_attrs
    if field_schema:
        item["schema"] = field_schema
        primary = field_schema.get("primary", {})
        if primary.get("enum_ref"):
            item["enum_value"] = enum_match(node.get("value"), primary.get("enum_ref"), enums, primary.get("type") == "multiple_enum")
    elif node_id:
        item["schema"] = {"status": "unmapped", "field_code": node_id, "xml_tag": tag}
    return item


def children_by_id(node: dict[str, Any], field_id: str) -> list[dict[str, Any]]:
    return [c for c in node.get("children", []) if c.get("id") == field_id]


def first_child(node: dict[str, Any], field_id: str) -> dict[str, Any] | None:
    rows = children_by_id(node, field_id)
    return rows[0] if rows else None


def node_raw(node: dict[str, Any] | None) -> str | None:
    if not node:
        return None
    return node.get("value")


def node_int(node: dict[str, Any] | None) -> int | None:
    raw = node_raw(node)
    try:
        return int(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


def list_items(node: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not node or node.get("tag") != "list":
        return []
    return [c for c in node.get("children", []) if c.get("tag") == "record"]


def rule_group_node(root: dict[str, Any]) -> dict[str, Any] | None:
    for child in root.get("children", []):
        if child.get("tag") == "record" and child.get("id") == "rule_group":
            return child
    return None


def competition_row(record: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for child in record.get("children", []):
        field_id = child.get("id")
        if not field_id:
            continue
        if child.get("tag") in SCALAR_TAGS or child.get("tag") not in ("record", "list") and not child.get("children"):
            if child.get("value") is not None:
                result[field_id] = child.get("value")
        elif child.get("tag") == "list":
            result[field_id] = len(child.get("children", []))
    return result


def stage_rows(comp_record: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for child in comp_record.get("children", []):
        if child.get("id") == "rounds" and child.get("tag") == "list":
            for stage in list_items(child):
                out.append(competition_row(stage))
    return out


def classify_country(group: dict[str, Any], nation_id: str | None) -> dict[str, Any]:
    league_items = list_items(first_child(group, "league_comps"))
    cup_items = list_items(first_child(group, "cup_comps"))
    active_leagues = [r for r in league_items if node_raw(first_child(r, "type")) not in ("inactive", None)]
    active_cups = [r for r in cup_items if node_raw(first_child(r, "type")) not in ("inactive", None)]
    if active_leagues and active_cups:
        primary = "league_plus_cup"
    elif active_leagues:
        primary = "league_only"
    elif active_cups:
        primary = "cup_only"
    else:
        primary = "no_active_competitions_observed"

    group_markers = []
    multi_round_cups = 0
    for comp in league_items + cup_items:
        values = competition_row(comp)
        if int(values.get("number_groups", "0") or 0) > 1:
            group_markers.append({"competition": values.get("competition"), "marker": "number_groups>1"})
        for stage in stage_rows(comp):
            stage_type = str(stage.get("type", "")).casefold()
            if "group" in stage_type:
                group_markers.append({"competition": values.get("competition"), "stage_type": stage.get("type")})
        if comp in cup_items and len(stage_rows(comp)) > 1:
            multi_round_cups += 1

    foreign_team_constraints = []
    for required in list_items(first_child(group, "required_teams")):
        foreign_nation = node_raw(first_child(required, "nation"))
        if foreign_nation is not None and foreign_nation not in ("-1", nation_id):
            foreign_team_constraints.append({
                "competition": node_raw(first_child(required, "competition")),
                "nation": foreign_nation,
            })
    overlays = []
    if group_markers:
        overlays.append("group_or_multi_stage_marker")
    if multi_round_cups:
        overlays.append("cup_has_multiple_round_entries")
    if foreign_team_constraints:
        overlays.append("explicit_nonlocal_required_team_nation_proxy")
    return {
        "primary": primary,
        "overlays": overlays,
        "evidence": {
            "active_league_records": len(active_leagues),
            "cup_records": len(active_cups),
            "cup_records_with_multiple_round_entries": multi_round_cups,
            "group_stage_markers": group_markers,
            "required_team_nation_proxy_count": len(foreign_team_constraints),
            "required_team_nation_proxy": foreign_team_constraints[:20],
        },
        "method_note": "Country-level categories are inferred from the basic-comps records, not a complete semantic model. The foreign-nation proxy only identifies explicit nation values in required_teams; it does not prove the actual competition's full entrant pool.",
    }


def enumerate_fields(node: dict[str, Any], country_code: str, out: dict[str, list[tuple[str, str]]], path: str = "") -> None:
    tag = node.get("tag", "")
    node_id = node.get("id")
    here = f"{path}/{node_id or tag}"
    if tag not in ("record", "list") and node_id:
        key = raw_value_key(node)
        if key is not None:
            out[node_id].append((country_code, key))
    for child in node.get("children", []):
        enumerate_fields(child, country_code, out, here)


def field_profiles(field_observations: dict[str, list[tuple[str, str]]], sample_codes: list[str]) -> dict[str, Any]:
    profiles = {}
    n = len(sample_codes)
    for field_id, observations in sorted(field_observations.items()):
        countries_by_value: dict[str, set[str]] = defaultdict(set)
        per_country: dict[str, set[str]] = defaultdict(set)
        instance_counts = Counter()
        for country, value in observations:
            countries_by_value[value].add(country)
            per_country[country].add(value)
            instance_counts[value] += 1
        ordered = sorted(
            countries_by_value,
            key=lambda value: (-instance_counts[value], value),
        )
        same_one_value = None
        identical_sets = False
        if len(per_country) == n and all(len(per_country[code]) == 1 for code in sample_codes):
            one_values = {next(iter(per_country[code])) for code in sample_codes}
            if len(one_values) == 1:
                same_one_value = next(iter(one_values))
        if len(per_country) == n:
            sets = {tuple(sorted(per_country[code])) for code in sample_codes}
            identical_sets = len(sets) == 1
        profiles[field_id] = {
            "countries_present": len(per_country),
            "sample_countries": n,
            "instance_count": len(observations),
            "distinct_value_count": len(countries_by_value),
            "single_identical_value_all_countries": same_one_value,
            "identical_value_set_all_countries": identical_sets,
            "top_values": [
                {"raw_value": value, "instances": instance_counts[value], "countries": len(countries_by_value[value])}
                for value in ordered[:20]
            ],
            "top_values_truncated": len(ordered) > 20,
        }
    return profiles


def scoped_value_profile(records: list[tuple[str, dict[str, Any]]], field_ids: list[str]) -> dict[str, Any]:
    result = {}
    for field_id in field_ids:
        values: list[tuple[str, str]] = []
        for country, record in records:
            for child in children_by_id(record, field_id):
                key = raw_value_key(child)
                if key is not None:
                    values.append((country, key))
        counts = Counter(v for _, v in values)
        countries_for_value: dict[str, set[str]] = defaultdict(set)
        for country, value in values:
            countries_for_value[value].add(country)
        numeric = []
        for _, value in values:
            try:
                number = float(value)
                if number > 0 and math.isfinite(number):
                    numeric.append(number)
            except ValueError:
                pass
        profile: dict[str, Any] = {
            "country_count": len({country for country, _ in values}),
            "instance_count": len(values),
            "distinct_value_count": len(counts),
            "top_values": [
                {"raw_value": value, "instances": amount, "countries": len(countries_for_value[value])}
                for value, amount in counts.most_common(15)
            ],
            "top_values_truncated": len(counts) > 15,
        }
        if numeric:
            sorted_nums = sorted(numeric)
            profile["positive_numeric_summary"] = {
                "n": len(sorted_nums),
                "min": sorted_nums[0],
                "median": statistics.median(sorted_nums),
                "max": sorted_nums[-1],
                "interpretation": "Raw positive values only; source currencies/units are not normalized and sentinel values are excluded without interpreting them.",
            }
        result[field_id] = profile
    return result


def get_parameter_schema(field_id: str, preference: str, path: str, by_field: dict[str, list[dict[str, Any]]], enums: dict[str, Any]) -> dict[str, Any]:
    if path.startswith("required_teams"):
        context = ["required_teams"]
    elif path.startswith("league_comps"):
        context = ["league_comps"]
    elif path.startswith("cup_comps"):
        context = ["cup_comps"]
    elif "rounds" in path or "stages" in path:
        context = ["rounds"]
    else:
        context = []
    schema = schema_for_field(field_id, "schema_field", context, by_field, enums, "/" + path)
    if schema is None:
        schema = {"status": "unmapped", "field_code": field_id}
    if schema.get("status") == "unmapped":
        schema["warnings"] = ["No matching field definition was found in master.json rule_groups; keep the code provisional and verify in the editor schema."]
    return schema


def parameter_catalog(by_field: dict[str, list[dict[str, Any]]], enums: dict[str, Any], observed_profiles: dict[str, Any]) -> list[dict[str, Any]]:
    params = []
    for key, field_id, path, meaning, placeholder, pref in PARAMETER_SPECS:
        schema = get_parameter_schema(field_id, pref, path, by_field, enums)
        profile = observed_profiles.get(field_id)
        warnings = []
        if schema.get("status") == "unmapped":
            warnings.append("No direct schema match in master.json.")
        if schema.get("status") == "contextual_match_ambiguous":
            warnings.append("Multiple schema locations share this field code; inspect primary and alternatives.")
        if schema.get("primary", {}).get("dependencies"):
            warnings.append("Schema dependencies exist; changing this parameter may require related fields.")
        if schema.get("primary", {}).get("hidden_dependencies"):
            warnings.append("Schema hidden_dependencies exist; editor visibility is conditional.")
        if profile is None or profile.get("countries_present", profile.get("country_count", 0)) == 0:
            warnings.append("No value observed in the parsed basic-comps country samples; schema/template support is not evidence of sample use.")
        params.append({
            "key": key,
            "field_code": field_id,
            "template_path": path,
            "meaning": meaning,
            "placeholder": placeholder,
            "schema": schema,
            "observed_sample_profile": profile,
            "warnings": warnings,
        })
    return params


def skeleton_field_annotations(
    skeleton: dict[str, Any],
    by_field: dict[str, list[dict[str, Any]]],
    enums: dict[str, Any],
) -> list[dict[str, Any]]:
    annotations = []

    def visit(mapping: dict[str, Any], path: str, list_context: list[str]) -> None:
        for field_id, value in mapping.items():
            field_path = f"{path}/{field_id}"
            if field_id == "rule_group":
                if isinstance(value, dict):
                    visit(value, field_path, list_context)
                continue
            if isinstance(value, list):
                schema = schema_for_field(field_id, "list", list_context, by_field, enums, field_path)
                annotations.append({"field_code": field_id, "template_path": field_path, "node_kind": "list", "schema": schema})
                next_context = list_context + [field_id]
                for index, item in enumerate(value):
                    if isinstance(item, dict):
                        visit(item, f"{field_path}[*]", next_context)
                continue
            if isinstance(value, dict):
                visit(value, field_path, list_context)
                continue
            schema = schema_for_field(field_id, "template_value", list_context, by_field, enums, field_path)
            annotations.append({
                "field_code": field_id,
                "template_path": field_path,
                "node_kind": "field",
                "template_value": value,
                "schema": schema,
            })

    visit(skeleton, "", [])
    return annotations


def make_templates(
    countries: dict[str, Any],
    country_groups: dict[str, dict[str, Any]],
    classifications: Counter,
    by_field: dict[str, list[dict[str, Any]]],
    enums: dict[str, Any],
    field_profiles_by_id: dict[str, Any],
    class_country_counts: dict[str, int],
) -> list[dict[str, Any]]:
    sample_n = len(countries)
    params = parameter_catalog(by_field, enums, field_profiles_by_id)
    by_key = {p["key"]: p for p in params}

    def refs(keys: list[str]) -> list[dict[str, Any]]:
        return [by_key[key] for key in keys]

    def template(template_id: str, label: str, evidence: str, sample_size: dict[str, Any], skeleton: dict[str, Any], parameter_keys: list[str], notes: list[str], observed: bool = True, evidence_status: str | None = None) -> dict[str, Any]:
        return {
            "id": template_id,
            "label": label,
            "evidence_status": evidence_status or ("observed_pattern" if observed else "schema_derived_skeleton"),
            "sample_size": {"country_count": sample_n, **sample_size},
            "basis": evidence,
            "minimal_reusable_skeleton": skeleton,
            "field_schema_annotations": skeleton_field_annotations(skeleton, by_field, enums),
            "parameters_to_change": refs(parameter_keys),
            "notes": notes,
        }

    templates = []
    league_count = sum(1 for c in countries.values() if c["classification"]["evidence"]["active_league_records"])
    cup_only_count = sum(1 for c in countries.values() if c["classification"]["evidence"]["cup_records"] and not c["classification"]["evidence"]["active_league_records"])
    multi_group_countries = sum(1 for c in countries.values() if "group_or_multi_stage_marker" in c["classification"]["overlays"])
    multi_round_countries = sum(1 for c in countries.values() if "cup_has_multiple_round_entries" in c["classification"]["overlays"])
    cross_proxy_countries = sum(1 for c in countries.values() if "explicit_nonlocal_required_team_nation_proxy" in c["classification"]["overlays"])
    league_comp_count = sum(len(list_items(first_child(g, "league_comps"))) for g in country_groups.values())
    cup_comp_count = sum(len(list_items(first_child(g, "cup_comps"))) for g in country_groups.values())

    templates.append(template(
        "pure_league", "纯联赛 / 国内联赛", "The `league_comps` collection in basic-comps country samples; excludes records typed inactive for country class counts.",
        {"qualifying_country_count": class_country_counts.get("league_only", 0), "competition_record_count": league_comp_count},
        {"rule_group": {"league_comps": [{"competition": "${competition_id}", "type": "league", "minimum_number_teams": "${minimum_teams}", "maximum_number_teams": "${maximum_teams}", "number_rounds": "${rounds}", "promotion_places": "${promotion_places}", "relegation_places": "${relegation_places}", "subs_rules": "${substitution_rule}", "start_date": "${start_date}", "end_date": "${end_date}"}]}},
        ["team_count_min", "team_count_max", "league_rounds", "promotion_places", "relegation_places", "extra_promotion_places", "start_date", "end_date", "substitution_rules", "match_fixture_rules", "max_squad_size", "squad_fixture_rules", "work_permit_initial_without", "work_permit_initial_with", "work_permit_appeal", "work_permit_renewal", "work_permit_staff", "outside_eu_amateur_permit"],
        ["This is a minimal conceptual skeleton, not editor-ready XML; preserve IDs, required teams, date records, and any required rule-group fields when implementing.", "The sample set may not contain a country with only a league; `qualifying_country_count` reports that directly."],
        observed=class_country_counts.get("league_only", 0) > 0,
    ))
    templates.append(template(
        "league_plus_cup", "联赛 + 杯赛", "Countries with at least one active league record and at least one cup record.",
        {"qualifying_country_count": class_country_counts.get("league_plus_cup", 0), "league_competition_records": league_comp_count, "cup_competition_records": cup_comp_count},
        {"rule_group": {"league_comps": [{"competition": "${league_id}", "type": "league", "minimum_number_teams": "${teams}", "maximum_number_teams": "${teams}", "number_rounds": "${rounds}", "promotion_places": "${promotions}", "relegation_places": "${relegations}"}], "cup_comps": [{"competition": "${cup_id}", "type": "main_cup", "format": "cup", "number_teams": "${entrants}", "rounds": [{"type": "cup", "number_matches": "${matches}", "number_legs": "${legs}", "winner_prize_money": "${winner_prize}"}]}]}},
        ["team_count_min", "team_count_max", "league_rounds", "promotion_places", "relegation_places", "cup_team_count", "round_type", "qualifying_teams", "cup_legs", "cup_matches", "winner_prize", "loser_prize", "appearance_money", "substitution_rules", "max_squad_size", "squad_fixture_rules", "work_permit_initial_without", "work_permit_initial_with", "work_permit_appeal", "work_permit_renewal", "work_permit_staff", "outside_eu_amateur_permit", "start_date", "end_date"],
        ["Basic-comps examples commonly store cups and leagues as sibling collections, but competition IDs/entry selection must be linked to database records.", "Prize amounts are source values; currencies and sentinel conventions are not normalized here."],
        observed=class_country_counts.get("league_plus_cup", 0) > 0,
    ))
    templates.append(template(
        "multi_stage_group", "多阶段 / 分组赛", "A schema-derived extension using the basic stage fields. The sample classifier only counts explicit group markers; it does not infer groups from the number of cup rounds.",
        {"qualifying_country_count": multi_group_countries, "countries_with_multi_round_cups": multi_round_countries},
        {"rule_group": {"cup_comps": [{"competition": "${competition_id}", "type": "cup", "format": "cust", "rounds": [{"type": "group", "number_groups": "${group_count}", "number_rounds": "${group_rounds}", "number_qualifying_teams": "${qualifiers}"}, {"type": "cup", "number_matches": "${knockout_matches}", "number_legs": "${legs}"}]}]}},
        ["round_type", "group_count", "league_rounds", "qualifying_teams", "cup_legs", "cup_matches", "start_date", "end_date", "winner_prize", "substitution_rules"],
        ["Group-stage fields are supported by the schema but may not be emitted in these simplified country files. Do not treat zero observed markers as proof the editor cannot express groups.", "Stage ordering, advancement, team-source links, and schedule dates must be checked in the editor."],
        observed=multi_group_countries > 0,
    ))
    templates.append(template(
        "cross_national_participants", "跨国参赛 / 多国资格来源", "Schema-derived starter for explicit nation/team qualification. Country samples are only checked for non-local nation values in `required_teams`; this is a proxy, not a definitive entrant audit.",
        {"countries_with_nonlocal_nation_proxy": cross_proxy_countries, "proxy_definition": "required_teams[*].nation not equal to -1 or this file's rule_group.nation"},
        {"rule_group": {"required_teams": [{"competition": "${target_competition_id}", "nation": "${nation_id}", "minimum_number_teams": "${min_teams}", "maximum_number_teams": "${max_teams}", "backup_teams": "${backup_teams}"}], "cup_comps": [{"competition": "${cross_national_cup_id}", "type": "cup", "format": "cup", "number_teams": "${entrants}", "rounds": [{"type": "cup", "number_matches": "${matches}"}]}]}},
        ["qualifier_nation", "qualifier_competition", "cup_team_count", "round_type", "qualifying_teams", "cup_matches", "start_date", "end_date"],
        ["The skeleton is schema-driven; three source files have only a non-local required-team nation proxy, which does not validate the entrant pool or establish cross-border competition behavior.", "Use explicit team/nation selection and inspect the relevant advanced required-team/stage-team schema before creating the actual rules."],
        observed=False,
        evidence_status="schema_derived_with_sample_proxy" if cross_proxy_countries else "schema_derived_skeleton",
    ))
    templates.append(template(
        "cup_knockout", "单败 / 多轮淘汰杯赛", "Cup records with round lists in the basic-comps samples; round lists are not assumed to be group stages.",
        {"countries_with_cups": sum(1 for c in countries.values() if c["classification"]["evidence"]["cup_records"]), "competition_record_count": cup_comp_count},
        {"rule_group": {"cup_comps": [{"competition": "${competition_id}", "type": "main_cup", "format": "cup", "number_teams": "${entrants}", "rounds": [{"type": "cup", "number_matches": "${matches}", "number_legs": "${legs}", "number_replays": "${replays}", "winner_prize_money": "${winner_prize}", "loser_prize_money": "${loser_prize}"}]}]}},
        ["cup_team_count", "round_type", "qualifying_teams", "cup_legs", "cup_matches", "winner_prize", "loser_prize", "appearance_money", "substitution_rules", "start_date", "end_date"],
        ["Some basic cup rows use zero or omit entrant counts; raw values are retained and not interpreted as a rule definition.", "Use one round record per distinct stage and verify by editor validation."],
        observed=cup_comp_count > 0,
    ))
    return templates


def distribution_text(profile: dict[str, Any], limit: int = 8) -> str:
    if not profile or not profile.get("top_values"):
        return "无可统计值"
    rows = profile["top_values"][:limit]
    return ", ".join(f"`{r['raw_value']}`（{r['countries']} 国 / {r['instances']} 条）" for r in rows)


def compact_schema_occurrences(library: dict[str, Any], enums: dict[str, Any]) -> None:
    """Intern verbose schema descriptors once and leave field-level references."""
    definitions: dict[str, dict[str, Any]] = {}

    def intern(descriptor: dict[str, Any]) -> str:
        stable = {k: v for k, v in descriptor.items() if k not in ("context_source_preference", "xml_tag")}
        encoded = json.dumps(stable, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        ref = "schema_" + hashlib.sha1(encoded.encode("utf-8")).hexdigest()[:12]
        definitions.setdefault(ref, stable)
        return ref

    def compact_schema(schema: dict[str, Any]) -> dict[str, Any]:
        result = {k: v for k, v in schema.items() if k not in ("primary", "alternatives", "candidates")}
        primary = schema.get("primary")
        if isinstance(primary, dict):
            ref = intern(primary)
            result["primary_ref"] = ref
            result["schema_type"] = primary.get("type")
            result["schema_source"] = primary.get("source")
            result["schema_record_id"] = primary.get("record_id")
            result["enum_ref"] = primary.get("enum_ref")
            result["has_dependencies"] = bool(primary.get("dependencies"))
            result["has_hidden_dependencies"] = bool(primary.get("hidden_dependencies"))
        alternatives = schema.get("alternatives", [])
        if alternatives:
            result["alternative_refs"] = [intern(item) for item in alternatives]
        candidates = schema.get("candidates", [])
        if candidates:
            result["candidate_refs"] = [intern(item) for item in candidates]
        return result

    def visit(value: Any) -> None:
        if isinstance(value, dict):
            schema = value.get("schema")
            if isinstance(schema, dict):
                value["schema"] = compact_schema(schema)
            for key, child in list(value.items()):
                if key != "schema":
                    visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(library)
    enum_refs = set()
    def collect_enum_refs(value: Any) -> None:
        if isinstance(value, dict):
            ref = value.get("enum_ref")
            if ref in enums:
                enum_refs.add(ref)
            for child in value.values():
                collect_enum_refs(child)
        elif isinstance(value, list):
            for child in value:
                collect_enum_refs(child)
    collect_enum_refs(definitions)
    used_enum_refs = sorted(enum_refs)
    library["schema_definitions"] = definitions
    library["enum_tables"] = {ref: enums[ref] for ref in used_enum_refs}
    library["meta"]["included_enum_table_count"] = len(library["enum_tables"])


def write_patterns_md(
    path: Path,
    country_count: int,
    country_codes: list[str],
    class_counts: Counter,
    profiles: dict[str, Any],
    scoped_profiles: dict[str, Any],
    fixed: list[tuple[str, Any, dict[str, Any]]],
    variable: list[tuple[str, dict[str, Any]]],
    special: dict[str, Any],
) -> None:
    lines = [
        "# FM24 官方 basic comps 样例：规则模式观察",
        "",
        f"- 样本：**{country_count} 个国家 XML**（`config.xml` 单独排除）；文件：{', '.join(f'`{c}.xml`' for c in country_codes)}。",
        "- 数据：`resources_modding/comp editor/comp editor/basic comps/*.xml`；字段解释来自 `reports/editor_schema/master.json`；XML 解析复用 `scripts/modding_editor_xml.py::parse_file()`。",
        "- 重要边界：这是本机编辑器资源副本的静态样例，不等于完整赛事数据库或规则引擎定义。实例数与国家数分开报告；值是 XML 原值，尤其奖金没有币种统一，`-1` 等 sentinel 不做语义猜测。",
        "",
        "## 赛制类型与分类",
        "",
        "国家主类是按国家文件内活跃 `league_comps` / `cup_comps` 记录计算；`type=inactive` 的联赛记录不计入活跃联赛。覆盖类型可以重叠。",
        "",
        "| 类别 | 国家数 / 样本 | 解释 |",
        "|---|---:|---|",
        f"| 纯联赛 | {class_counts.get('league_only', 0)} / {country_count} | 有活跃联赛记录，没有杯赛记录 |",
        f"| 联赛 + 杯赛 | {class_counts.get('league_plus_cup', 0)} / {country_count} | 两类记录均存在 |",
        f"| 仅杯赛 | {class_counts.get('cup_only', 0)} / {country_count} | 有杯赛、没有活跃联赛 |",
        f"| 未识别活跃赛事 | {class_counts.get('no_active_competitions_observed', 0)} / {country_count} | 本样例规则组未找到活跃联赛/杯赛 |",
        f"| 明确分组阶段标记 | {special['group_marker_countries']} / {country_count} | 只认 `number_groups>1` 或 round `type` 含 group；不按多轮杯赛推断 |",
        f"| 杯赛 round 列表含多于一条 | {special['multi_round_cup_countries']} / {country_count} | 结构上有多轮；不代表分组赛 |",
        f"| required_teams 中出现非本地 nation 代理 | {special['cross_national_proxy_countries']} / {country_count}（{', '.join(f'`{code}`' for code in special['cross_national_proxy_files']) or '无'}） | nation 既非 `-1` 也非本文件 nation；是线索，不足以证明实际参赛池 |",
        "",
        "### 骨架解读",
        "",
        "- **纯联赛**：以 `rule_group/league_comps[*]` 为最小骨架。升降级字段并非每个层级都出现，顶级/底级、附加赛和层级链接要单独设计。",
        "- **联赛 + 杯赛**：两个集合并列；杯赛 `rounds` 是轮次记录，不自动表示 group stage。",
        "- **多阶段 / 分组**：basic stage schema 含 `number_groups`、`number_qualifying_teams` 等，但观察样例中是否出现由上表单独计数；骨架标为 schema-derived，不将 schema 能力误称为样例惯例。",
        "- **跨国参赛**：使用 nation/team/competition 资格来源字段的 schema 骨架。统计只用 `required_teams` nation 字段代理，跨国规则可能以别的方式编码，未观测不能证明不存在。",
        "",
        "## 固定惯例（严格判定）",
        "",
        "严格条件：字段在全部国家样本都有值、每个国家的该字段只有一个 distinct value、且各国值一致。结构上同一字段可能在不同 competition 有多个值，因此即使覆盖 56 国也不会被误报成固定值。",
        "",
    ]
    if fixed:
        lines.extend(["| 字段 | 固定原值 | 覆盖 | 总实例 |", "|---|---:|---:|---:|"])
        for field_id, value, profile in fixed:
            lines.append(f"| `{field_id}` | `{value}` | {profile['countries_present']} / {country_count} 国 | {profile['instance_count']} |")
    else:
        lines.append("本轮在所有国家同时满足上述严格条件的字段：**0 个**。这是判定结果，不表示规则引擎没有默认惯例。")
    lines.extend(["", "### 跨国同值集合（结构线索）", ""])
    identical = [(fid, p) for fid, p in profiles.items() if p.get("identical_value_set_all_countries")]
    if identical:
        lines.extend(["字段在 56 国的 distinct-value 集合相同（各国集合可含多个值）；这不是单项字段值恒定：", "", "| 字段 | 覆盖 | 每国共同值集合（最多 12 项） |", "|---|---:|---|"])
        for fid, p in identical[:30]:
            values = ", ".join(f"`{r['raw_value']}`" for r in p["top_values"][:12])
            lines.append(f"| `{fid}` | {p['countries_present']} / {country_count} | {values} |")
    else:
        lines.append("未发现字段的 distinct-value 集合在所有国家完全相同。")
    lines.extend(["", "## 设计自由度与取值分布", "", "以下为按 XML 字段实例统计的原始值；国家数表示至少出现该值的国家数。分布不是推荐值或规则边界。", ""])
    focus = ["number_rounds", "minimum_number_teams", "maximum_number_teams", "promotion_places", "relegation_places", "number_extra_lower_teams_to_be_promoted", "number_teams", "subs_rules", "winner_prize_money", "loser_prize_money", "appearance_money"]
    lines.extend(["| 字段 | 国家覆盖 | 实例 | 常见原值（国家数 / 实例数） |", "|---|---:|---:|---|"])
    for fid in focus:
        p = profiles.get(fid)
        if p:
            lines.append(f"| `{fid}` | {p['countries_present']} / {country_count} | {p['instance_count']} | {distribution_text(p)} |")
        else:
            lines.append(f"| `{fid}` | 0 / {country_count} | 0 | 未观测 |")
    lines.extend(["", "### 按语义集合分开的分布", "", "以下区分国家级联赛记录、杯赛记录与杯赛轮次；某字段的同名记录可能在不同模板上下文含义不同。", ""])
    scoped_specs = [
        ("league_comps", ["minimum_number_teams", "maximum_number_teams", "number_rounds", "promotion_places", "relegation_places", "number_extra_lower_teams_to_be_promoted", "subs_rules"]),
        ("cup_comps", ["number_teams", "winner_prize_money", "loser_prize_money", "appearance_money", "subs_rules"]),
        ("cup_rounds", ["type", "number_matches", "number_legs", "number_replays", "number_qualifying_teams", "winner_prize_money", "loser_prize_money", "appearance_money"]),
    ]
    for scope, fields in scoped_specs:
        lines.append(f"#### `{scope}`")
        lines.append("")
        lines.extend(["| 字段 | 国家覆盖 | 实例 | 常见原值 |", "|---|---:|---:|---|"])
        pgroup = scoped_profiles.get(scope, {})
        for fid in fields:
            p = pgroup.get(fid, {})
            if p.get("instance_count"):
                lines.append(f"| `{fid}` | {p['country_count']} / {country_count} | {p['instance_count']} | {distribution_text(p)} |")
            else:
                lines.append(f"| `{fid}` | 0 / {country_count} | 0 | 未观测 |")
        for fid in fields:
            numeric = pgroup.get(fid, {}).get("positive_numeric_summary")
            if numeric and fid in {"winner_prize_money", "loser_prize_money", "appearance_money"}:
                lines.append(f"- `{fid}` 正值尺度（n={numeric['n']}）：最小 {numeric['min']:,.0f}，中位数 {numeric['median']:,.1f}，最大 {numeric['max']:,.0f}；未按币种/汇率归一，不是推荐奖金。")
        lines.append("")
    lines.extend([
        "### 名单、外籍与工作许可",
        "",
        f"- 在此 basic-comps 样例集合中，`squad_fixture_rules` 的非空配置记录：{special['squad_rule_records']} 条（涉及 {special['squad_rule_countries']} 国）；permit 相关字段/开关可观察值：{special['work_permit_values']} 条（涉及 {special['work_permit_countries']} 国）。",
        f"- `fixture_rules` 列表本身出现在 {special['fixture_rules_countries']} / {country_count} 国；其空 record 占位共 {special['empty_fixture_rule_records']} 条，不能据此断言已设置具体限制。",
        "- Schema 的 `squad_fixture_rules` 列表项 enum `ssqs` 包含非欧盟/外籍球员上限及本土培养条件；但样例没有具体配置值，因此**不能给出这些限制的国家分布或典型数值**。工作许可 schema 暴露了若干 record 型策略入口和一个欧盟外业余球员开关；record 内部未在 master.json 此定义中展开，需在编辑器检查。",
        "",
        "## Schema 对齐与验证警告",
        "",
        "- 每个国家字段保留 `xml_tag`、原值/类型化值、schema 字段代码、类型、出处、enum ref/解析值以及 dependencies/hidden_dependencies（如 schema 有提供）。",
        "- 同一字段代码可能在多个规则组定义中重用：输出记录 `contextual_match_ambiguous`、首选出处与备选出处；不将上下文启发式伪装成唯一映射。",
        "- 某些 enum 字段的规则组定义未提供 `enum_ref`。此时保留原值并附警告，不从值名称猜枚举表。",
        "- schema dependencies 仅转录静态字段依赖，不等于已运行编辑器验证；实际约束需在官方编辑器检查并通过赛季模拟验证。",
        "- 全样例字段分布见 `templates.json` 的 `patterns.field_profiles`；结构化逐国记录见 `country_samples`。",
        "",
        "## 重跑",
        "",
        "```powershell",
        "py -3.12 -I D:\\tmp\\fm24\\scripts\\modding_rule_templates.py",
        "```",
        "",
    ])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def write_summary_md(path: Path, country_count: int, class_counts: Counter, templates: list[dict[str, Any]], special: dict[str, Any]) -> None:
    template_rows = []
    for item in templates:
        count = item["sample_size"].get("qualifying_country_count", item["sample_size"].get("countries_with_nonlocal_nation_proxy", item["sample_size"].get("countries_with_cups", 0)))
        unit = "个代理文件" if "countries_with_nonlocal_nation_proxy" in item["sample_size"] else "国"
        template_rows.append(f"| `{item['id']}` | {item['label']} | {count} {unit} | {item['evidence_status']} |")
    lines = [
        "# 使用规则模板库起步架空赛事（FM24）",
        "",
        "## 这份库是什么",
        "",
        f"模板库从编辑器自带 basic comps 中解析 **{country_count} 个国家样例**，保留国家规则组的嵌套 record/list 结构，并将字段与 `reports/editor_schema/master.json` 对齐。逐国字段、分布、骨架和字段 schema 在 [`rule_templates/templates.json`](rule_templates/templates.json)；人读模式分析在 [`rule_templates/patterns.md`](rule_templates/patterns.md)。",
        "",
        "它是起步参考，不是可直接导入的 XML 生成器，也不是游戏规则语义的完整定义。样例来源于本机编辑器资源副本；没有执行编辑器验证。字段代码的 enum ref、schema dependencies 与歧义提示请以 JSON 为准。",
        "",
        "## 模板目录",
        "",
        "| ID | 类型 | 样例数 | 证据级别 |",
        "|---|---|---:|---|",
        *template_rows,
        "",
        "注：跨国模板是 schema-derived skeleton；样例数只是非本地 nation 字段代理，不是确认的跨国赛事。多阶段分组骨架在样例中没有明确 group 标记。纯联赛分类按样例中是否有杯赛记录判定，不能把样例覆盖当成现实赛事分类。",
        "",
        "## 起步步骤",
        "",
        "1. **选骨架，不复制样例 ID。** 在 `templates.json` 选择 `pure_league`、`league_plus_cup`、`multi_stage_group`、`cross_national_participants` 或 `cup_knockout`。从编辑器新建规则组/赛事，按骨架重建。数据库对象（国家、俱乐部、比赛）ID 是本机样例的链接值，不能直接搬到新 Mod。",
        "2. **先建国家和参赛球队。** 建立目标国家、俱乐部及 competition 数据库记录；为每一级联赛设参赛来源与队伍上下限。`required_teams` 中的 `competition`/`nation` 是链接参数，需指向有效对象；不要把 `-1` sentinel 按字面改成比赛 ID。",
        "3. **确定联赛规模和赛程。** 改 `minimum_number_teams`、`maximum_number_teams`、`number_rounds`、日期/比赛日。轮次与队伍数须能形成有效赛程；跨自然年/非自然年赛制要单独检查日期。",
        "4. **闭合升降级链。** 在相邻 division 中协调 `promotion_places` 与 `relegation_places`，再决定附加赛、降级保护、底级无降级、扩军和多分区晋级。字段缺省不等于规则引擎默认值；按编辑器字段条件填写。",
        "5. **加杯赛或多阶段。** 为杯赛填赛事 ID、人数、rounds/stages、每轮比赛数、回合数、晋级人数与赛程；分组阶段要配置分组数、组赛轮次及晋级来源。杯赛 `rounds` 多条只是多轮，不自动是分组赛。",
        "6. **设名单和比赛规则。** 修改替补规则、`match_fixture_rules`、`squad_fixture_rules`、最大名单等参数。其 `ssqs` enum 包含非欧盟/外籍球员上限和本土培养条件；但 basic comps 国家样例没有可统计的具体配置值。工作许可 schema 暴露 record 策略入口和欧盟外业余球员开关，完整嵌套结构、依赖条件及枚举需在规则组面板确认。",
        "7. **奖金按币种重设。** `winner_prize_money` / `loser_prize_money` / `appearance_money` 是样例原值，报表未做汇率换算；`-1`/`0` 的引擎含义未在此推断。选择目标联赛币种并按 editor 可接受范围填写。",
        "8. **验证和跨赛季测试。** 在官方赛前编辑器运行该规则组的规则验证；修复无效参赛来源、升降级数不平衡、日期冲突和未闭合阶段。随后新建测试存档至少模拟一个完整赛季及赛季切换，检查球队数量、升降级、资格赛、奖金、名单注册与赛程。规则模板静态解析本身不证明能通过验证。",
        "",
        "## 示例：虚构的“海湾联赛”",
        "",
        "以下数值纯属示例参数，不是官方样例或推荐配置：",
        "",
        "- 顶级联赛：16 队，双循环，2 队直接降级；字段示例：`minimum_number_teams=16`、`maximum_number_teams=16`、`number_rounds=2`、`relegation_places=2`。",
        "- 次级联赛：18 队，双循环，2 队直接升级；与顶级联赛的 `promotion_places`/`relegation_places` 对齐。若另设升级附加赛，按编辑器实际支持的 playoff 结构单独添加，不把晋级名额简单重复计数。",
        "- 国内杯：32 队单场淘汰；每轮用一条 stage/round 记录，明确参赛队来源、比赛数、比赛规则和晋级数。奖金按虚构国家货币设置。",
        "- 名单规则：例如注册名单上限 25 人、允许的本土/青训条件由 squad selection rule enum 指定；先在 schema 中沿字段 `squad_fixture_rules` 检查 enum ref 和 dependencies。不要从样例没出现的字段猜具体枚举。",
        "",
        "## 统计和 schema 提醒",
        "",
        f"- 样例国家主类：纯联赛 {class_counts.get('league_only', 0)}、联赛+杯赛 {class_counts.get('league_plus_cup', 0)}、仅杯赛 {class_counts.get('cup_only', 0)}、未识别活跃赛事 {class_counts.get('no_active_competitions_observed', 0)}（样本总数 {country_count}）。",
        f"- 明确分组标记 {special['group_marker_countries']} 国；required-team 非本地 nation 代理 {special['cross_national_proxy_countries']} 个文件（{', '.join(special['cross_national_proxy_files']) or '无'}）。代理判定只依 XML 字段，不是游戏中参赛资格的确认。",
        f"- basic-comps 名单规则记录 {special['squad_rule_records']} 条、工作许可可观察配置 {special['work_permit_values']} 条。缺少字段/值是“未观测”，不意味着规则不存在或默认关闭。",
        "- `templates.json` 每个 schema 匹配包含 field code、schema 类型、出处、enum ref/值解码及 dependencies；有多个同名定义时会提示 ambiguity 并给出备选。",
        "- Schema dependencies 是提示而不是完整验证器；用官方编辑器验证并在新存档中模拟。",
        "",
        "## 重跑",
        "",
        "```powershell",
        "py -3.12 -I D:\\tmp\\fm24\\scripts\\modding_rule_templates.py",
        "```",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def compute_scoped_profiles(country_groups: dict[str, dict[str, Any]]) -> dict[str, Any]:
    league_records: list[tuple[str, dict[str, Any]]] = []
    cup_records: list[tuple[str, dict[str, Any]]] = []
    stage_records: list[tuple[str, dict[str, Any]]] = []
    for country, group in country_groups.items():
        league_records.extend((country, record) for record in list_items(first_child(group, "league_comps")))
        for record in list_items(first_child(group, "cup_comps")):
            cup_records.append((country, record))
            stage_records.extend((country, stage) for stage in list_items(first_child(record, "rounds")))
    return {
        "league_comps": scoped_value_profile(league_records, ["minimum_number_teams", "maximum_number_teams", "number_rounds", "promotion_places", "relegation_places", "number_extra_lower_teams_to_be_promoted", "subs_rules"]),
        "cup_comps": scoped_value_profile(cup_records, ["number_teams", "winner_prize_money", "loser_prize_money", "appearance_money", "subs_rules"]),
        "cup_rounds": scoped_value_profile(stage_records, ["type", "number_matches", "number_legs", "number_replays", "number_qualifying_teams", "winner_prize_money", "loser_prize_money", "appearance_money"]),
    }


def sample_special_stats(groups: dict[str, dict[str, Any]], countries: dict[str, Any]) -> dict[str, Any]:
    squad_records = 0
    squad_countries = set()
    work_values = 0
    work_countries = set()
    fixture_countries = set()
    empty_fixture_records = 0
    group_marker_countries = sum("group_or_multi_stage_marker" in c["classification"]["overlays"] for c in countries.values())
    multi_round_countries = sum("cup_has_multiple_round_entries" in c["classification"]["overlays"] for c in countries.values())
    cross_proxy_countries = sum("explicit_nonlocal_required_team_nation_proxy" in c["classification"]["overlays"] for c in countries.values())
    for code, group in groups.items():
        for node in group.get("children", []):
            if node.get("id") == "fixture_rules" and node.get("tag") == "list":
                fixture_countries.add(code)
                empty_fixture_records += sum(1 for item in node.get("children", []) if item.get("tag") == "record" and not item.get("children"))
        for node in _walk(group):
            fid = node.get("id")
            if fid == "squad_fixture_rules" and node.get("tag") == "list":
                nonempty = [item for item in node.get("children", []) if item.get("tag") == "record" and item.get("children")]
                squad_records += len(nonempty)
                if nonempty:
                    squad_countries.add(code)
            if fid in {"work_permit_rules", "initial_without_permit", "initial_with_permit", "appeal_bid", "contract_renewal", "staff_work_permit", "amateurs_from_outside_eu_need_work_permits"} and node.get("tag") not in ("record", "list") and node.get("value") is not None:
                work_values += 1
                work_countries.add(code)
    cross_proxy_files = sorted(code for code, country in countries.items() if "explicit_nonlocal_required_team_nation_proxy" in country["classification"]["overlays"])
    return {
        "group_marker_countries": group_marker_countries,
        "multi_round_cup_countries": multi_round_countries,
        "cross_national_proxy_countries": cross_proxy_countries,
        "cross_national_proxy_files": cross_proxy_files,
        "squad_rule_records": squad_records,
        "squad_rule_countries": len(squad_countries),
        "work_permit_values": work_values,
        "work_permit_countries": len(work_countries),
        "fixture_rules_countries": len(fixture_countries),
        "empty_fixture_rule_records": empty_fixture_records,
    }


def _walk(node: dict[str, Any]):
    yield node
    for child in node.get("children", []):
        yield from _walk(child)


def main() -> int:
    ap = argparse.ArgumentParser(description="Build a schema-aligned library from official FM24 basic-comps XML samples")
    ap.add_argument("--input-dir", type=Path, default=SOURCE_DIR, help="Input basic-comps directory (read-only)")
    ap.add_argument("--schema", type=Path, default=SCHEMA_FILE, help="master.json schema index (read-only)")
    ap.add_argument("--limit", type=int, default=None, help="Optional first-N country files for a quick diagnostic run")
    args = ap.parse_args()

    if not args.input_dir.is_dir():
        raise SystemExit(f"Input directory not found: {args.input_dir}")
    if not args.schema.is_file():
        raise SystemExit(f"Schema file not found: {args.schema}")
    master = load_json(args.schema)
    by_field, enums = build_schema_catalog(master)

    files = sorted(p for p in args.input_dir.glob("*.xml") if p.name.casefold() != "config.xml")
    if args.limit is not None:
        files = files[:max(0, args.limit)]
    if not files:
        raise SystemExit(f"No country XML files found in {args.input_dir}")

    countries: dict[str, Any] = {}
    source_groups: dict[str, dict[str, Any]] = {}
    errors = []
    observations: dict[str, list[tuple[str, str]]] = defaultdict(list)
    classes = Counter()
    country_codes = []
    for path in files:
        parsed, error = _EDITOR_XML.parse_file(path)
        if error or not parsed:
            errors.append({"file": path.name, "error": error or "unknown parse failure"})
            continue
        root = parsed["root"]
        group = rule_group_node(root)
        if group is None:
            errors.append({"file": path.name, "error": "No record id=rule_group found"})
            continue
        code = path.stem
        country_codes.append(code)
        source_groups[code] = group
        nation_node = first_child(group, "nation")
        nation_id = node_raw(nation_node)
        classification = classify_country(group, nation_id)
        classes[classification["primary"]] += 1
        all_values: dict[str, list[tuple[str, str]]] = defaultdict(list)
        enumerate_fields(group, code, all_values)
        for field_id, rows in all_values.items():
            observations[field_id].extend(rows)
        tree = structured_node(group, "/rule_group", [], by_field, enums)
        list_counts = {}
        for list_id in ("required_teams", "league_comps", "secondary_league_comps", "cup_comps", "fixture_rules"):
            list_node = first_child(group, list_id)
            if list_node is not None:
                list_counts[list_id] = len(list_node.get("children", []))
        countries[code] = {
            "source_file": path.name,
            "nation_id": int(nation_id) if nation_id and nation_id.lstrip("-").isdigit() else nation_id,
            "parse_stats": parsed["stats"],
            "top_level_list_item_counts": list_counts,
            "classification": classification,
            "rule_group": tree,
        }
        print(f"[ok] {path.name}: {parsed['stats']['field_rows']} fields; class={classification['primary']}")

    if not countries:
        raise SystemExit("No valid country samples parsed")
    country_codes = sorted(countries)
    profiles = field_profiles(observations, country_codes)
    fixed = [
        (fid, profile["single_identical_value_all_countries"], profile)
        for fid, profile in profiles.items()
        if profile.get("single_identical_value_all_countries") is not None
    ]
    variable = [
        (fid, profile) for fid, profile in profiles.items()
        if profile["countries_present"] == len(country_codes) and profile["distinct_value_count"] > 1
    ]
    scoped = compute_scoped_profiles(source_groups)
    special = sample_special_stats(source_groups, countries)
    class_counts = Counter(c["classification"]["primary"] for c in countries.values())
    templates = make_templates(countries, source_groups, classes, by_field, enums, profiles, dict(class_counts))

    patterns = {
        "sample_size": {"country_count": len(countries), "files": [f"{code}.xml" for code in country_codes], "config_xml_skipped": True, "parse_errors": errors},
        "country_class_counts": dict(class_counts),
        "country_overlay_counts": {
            "group_or_multi_stage_marker": special["group_marker_countries"],
            "cup_has_multiple_round_entries": special["multi_round_cup_countries"],
            "explicit_nonlocal_required_team_nation_proxy": special["cross_national_proxy_countries"],
            "files_with_nonlocal_required_team_nation_proxy": special["cross_national_proxy_files"],
        },
        "special_rule_sample_counts": special,
        "field_profiles": profiles,
        "scoped_competition_profiles": scoped,
        "fixed_fields_strict": [
            {"field_code": fid, "value": value, "country_count": profile["countries_present"], "instance_count": profile["instance_count"]}
            for fid, value, profile in fixed
        ],
        "all_country_variable_fields": [
            {"field_code": fid, **profile} for fid, profile in variable
        ],
    }

    library = {
        "meta": {
            "title": "FM24 official basic comps schema-aligned rule template library",
            "game_version": master.get("meta", {}).get("game_version"),
            "source_directory": "resources_modding/comp editor/comp editor/basic comps",
            "schema_source": "reports/editor_schema/master.json",
            "xml_parser": "scripts/modding_editor_xml.py::parse_file",
            "country_sample_count": len(countries),
            "config_xml_skipped": True,
            "country_parse_errors": errors,
            "schema_field_code_count": master.get("meta", {}).get("distinct_field_codes"),
            "schema_rule_group_file_count": master.get("meta", {}).get("rule_group_files"),
            "enum_table_count": master.get("meta", {}).get("enum_tables"),
            "scope_note": "Static sample observations, not editor validation or universal rules. Raw values and schema ambiguity are preserved.",
        },
        "country_samples": countries,
        "competition_type_templates": templates,
        "parameter_catalog": parameter_catalog(by_field, enums, profiles),
        "patterns": patterns,
    }
    compact_schema_occurrences(library, enums)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TEMPLATES_FILE.write_text(json.dumps(library, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    write_patterns_md(PATTERNS_FILE, len(countries), country_codes, class_counts, profiles, scoped, fixed, variable, special)
    write_summary_md(SUMMARY_FILE, len(countries), class_counts, templates, special)
    print(f"[done] {len(countries)} country samples -> {TEMPLATES_FILE}")
    print(f"[done] patterns -> {PATTERNS_FILE}")
    print(f"[done] guide -> {SUMMARY_FILE}")
    if errors:
        print(f"[warning] {len(errors)} input parse errors; see meta.country_parse_errors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
