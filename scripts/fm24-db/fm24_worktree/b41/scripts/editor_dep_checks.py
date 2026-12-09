"""Validator v4 rule layers: schema dependencies, schema value bounds and
exe-mirrored hidden test rules for FM24 editor-data XML.

Three layers, all read-only over the XML + extracted schema:

1. dependencies / hidden_dependencies (master.json)
   * A serialized field whose schema dependencies are unsatisfied is something
     the editor UI could not have written for that parent state -> WARNING.
   * A dependent field that is ABSENT while its trigger ("exis equals true"
     style) IS satisfied in the same record -> INFO diagnostic, restricted to
     whitelisted conditional families so real compact records stay clean.

2. schema value bounds (min_value/max_value on 1,224 schema fields)
   * Mirrors the editor's spin-control ranges (e.g. stadium capc 0..100000,
     sage 0..200) -> WARNING on violation.

3. exe-mirrored hidden rules (editor.exe static evidence, >=20 rules collected
   by scripts/editor_rule_scan.py -> reports/editor_gen/validation_v4/
   exe_rule_evidence.json). Only rules whose schema/XML mapping is pinned are
   automated here; the remaining rules are documented in VALIDATION_V4.md.

Every emitted issue carries ``layer`` and (for layer 3) ``va_evidence``.

Integration follows the v3 pattern: editor_validate.py calls run_v4_checks()
after the v3 audit; old signatures unchanged.
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
from editor_data_common import META_FIELD_IDS, xml_value  # noqa: E402
from editor_change_checks import decode_4cc  # noqa: E402

# --------------------------------------------------------------------------
# exe evidence: (string VA, code ref VA, function estimate) from
# scripts/editor_rule_scan.py run on input/editor.exe (see exe_rule_evidence.json)
# --------------------------------------------------------------------------
EXE_EVIDENCE: dict[str, dict[str, str]] = {
    # change-application guards (stadium/alt-stadium update path)
    "invalid_change_type": {
        "string": "Invalid change type", "string_va": "0x14190e157",
        "ref_va": "0x1414eb798", "function": "0x1414eb608 (db-change apply dispatch)"},
    "old_stadium_mismatch": {
        "string": "Old stadium doesn't match with current entry", "string_va": "0x1418d64ae",
        "ref_va": "0x1414eb6c3", "function": "0x1414eb608 (db-change apply dispatch)"},
    "stadium_setter_dispatch": {
        "string": "cmp ebx,'Ssds' -> stadium panel setter case",
        "string_va": "0x141186f72", "ref_va": "0x141186f78",
        "function": "0x141186900..0x14118805b (S-code binary-search dispatch)"},
    # cup round validation
    "cup_away_goals_1_leg": {
        "string": "CUP_SETTINGS::validate_round - cannot have away goals for 1 legged matches",
        "string_va": "0x1418ed56b", "ref_va": "0x140add34d",
        "function": "0x140add34d (cup_stage.cpp validate_round)"},
    "cup_1st_leg_decider": {
        "string": "CUP_SETTINGS::validate_round - 1st leg match should not have a decider",
        "string_va": "0x1418f377e", "ref_va": "0x140add34d",
        "function": "0x140add34d (cup_stage.cpp validate_round)"},
    "cup_best_of_3_decider": {
        "string": "CUP_SETTINGS::validate_round - best of 3 games should have a decider",
        "string_va": "0x1418f37c5", "ref_va": "0x140add8d8",
        "function": "0x140add34d (cup_stage.cpp validate_round)"},
    # stage / league structure
    "stage_dup_index": {
        "string": "stage already found at index", "string_va": "0x1418d9bcc",
        "ref_va": "0x140981e38", "function": "0x140981c2f"},
    "stage_rank_order": {
        "string": "lowest ranking level should be lower or equal to highest ranking level",
        "string_va": "0x1419021b6", "ref_va": "0x141eebbe3",
        "function": "0x141eebb73 / 0x142a60cc4 (.reloc)"},
    "stage_rank_low_missing": {
        "string": "should be a lowest ranking level set for this ranking level priority",
        "string_va": "0x1418d5f00", "ref_va": "0x140950e2b",
        "function": "0x140950c0c (actual_comp.cpp adjust_ranking_levels_for_team)"},
    "stage_rank_high_missing": {
        "string": "should be a highest ranking level set for this ranking level priority",
        "string_va": "0x1418d5f45", "ref_va": "0x140950c0b",
        "function": "0x14095094b"},
    "stage_pos_order": {
        "string": "highest position possible should be lower or equal than the lowest position possible",
        "string_va": "0x14191150b", "ref_va": "0x140c08c5f",
        "function": "0x140c083c5 (league_stage.cpp check_league_fates)"},
    "stage_max_games": {
        "string": "max games should be set", "string_va": "0x1418e14f1",
        "ref_va": "0x1411da941", "function": "0x1411da8c0 (reserve_child_comp.cpp create_stage_settings)"},
    "stage_achievement_no_stage": {
        "string": "stage achievement type ranking level with no stage set",
        "string_va": "0x1418e14ba", "ref_va": "0x14093e3ad",
        "function": "0x14093e245 (actual_comp.cpp get_and_cache_comp_ranking_level_info)"},
    "stage_virtual_parent": {
        "string": "stages should not be added virtually to parent comps, just children",
        "string_va": "0x1418fea66", "ref_va": "0x140936a8b",
        "function": "0x140936a1c (actual_comp.cpp add_virtual_stage)"},
    "stage_split_pos": {
        "string": "Rule group team: If this is a split league, there must be a split position in this league stage!",
        "string_va": "0x14193f812", "ref_va": "0x140b3428f",
        "function": "0x140b3428f"},
    "stage_name_missing": {
        "string": "stage name should be set here", "string_va": "0x14190cb7e",
        "ref_va": "0x140ab5a06", "function": "0x140ab59f7"},
    "stage_games_range": {
        "string": "Actual max games [%number#1] from stage doesn't fit inside expected range",
        "string_va": "0x14192668f", "ref_va": "0x140b0e619",
        "function": "0x14049bdbc / 0x140c689d8 (league_stage.cpp calculate_min_and_max_league_games)"},
    # sub-league windows
    "subleague_pos_range": {
        "string": "lowest position for sub league is greater than number of teams in group",
        "string_va": "0x1418f4d7c", "ref_va": "0x1409ddf49",
        "function": "0x1409ddc50 (actual_comp.cpp calculate_group_sub_league)"},
    "subleague_topb_range": {
        "string": "results against top b teams greater than number of teams in group",
        "string_va": "0x1418f4d3a", "ref_va": "0x14095b229",
        "function": "0x14095b0b8"},
    # promotion / playoff consistency
    "promo_playoff_match": {
        "string": "number of promotion places expected by upper division playoff should match what is set in this division",
        "string_va": "0x1418fddb4", "ref_va": "0x140910776",
        "function": "0x140910171 (get_lower_division_playoff_teams_from_inactive_d)"},
    "inactive_playoff_match": {
        "string": "playoff places in get_inactive_lower_division_teams doesn't match playoff places in the league stage's fate action",
        "string_va": "0x1418fb894", "ref_va": "0x14090f6b5",
        "function": "0x14090f65a (check_for_lower_division_playoff_teams_fate_acti)"},
    "inactive_promo_match": {
        "string": "promoted places in get_inactive_lower_division_teams doesn't match promoted places in the league stage's fate action",
        "string_va": "0x1418fb92b", "ref_va": "0x14090f569",
        "function": "0x14090f65a"},
    "inactive_lower_match": {
        "string": "lower division in get_inactive_lower_division_teams doesn't match lower division in the league stage's fate action",
        "string_va": "0x1418fb9c4", "ref_va": "0x14090f414",
        "function": "0x14090f65a"},
    # fixture rules
    "fixture_plan_conflict": {
        "string": "Cannot use fixture plan rules and a custom fixture plan at same time",
        "string_va": "0x14190f570", "ref_va": "0x140bd5bc4",
        "function": "0x140bd59fc (group_stage.cpp import_settings)"},
    "fixture_custom_no_norandom": {
        "string": "Custom fixture plan set but league rule to not randomise teams is not set",
        "string_va": "0x1418e12ba", "ref_va": "0x140c8f11e",
        "function": "0x140c8eedd (league_stage.cpp)"},
    "fixture_date_order": {
        "string": "sicomps::FIXTURE_MANAGER::get_fixture() - invalid dates: start date is > end date",
        "string_va": "0x14190b13b", "ref_va": "0x141056958",
        "function": "0x140b46d1c (fixture_manager.cpp get_fixture)"},
    "fixture_day_offset": {
        "string": "FIXTURE_RULES::add_registration_date_range() - invalid day offset",
        "string_va": "0x1418e0ff9", "ref_va": "0x140b5df01",
        "function": "0x140b5d671.. (fixture_rules.cpp; 7 refs)",
    },
    "fixture_subleague_table": {
        "string": "There should be at least one sub league table involved in this fixture",
        "string_va": "0x14190c0ef", "ref_va": "0x140c67156",
        "function": "0x140c6710b"},
    # squad rules
    "squad_over_11": {
        "string": "Can't have over 11 players in this squad selection rule",
        "string_va": "0x14191099e", "ref_va": "0x140cc1a69",
        "function": "0x140cc1a69"},
    "squad_homegrown_nation": {
        "string": "[%team#1] has homegrown type in squad selection eligiblity rules but nation is not set to update this type",
        "string_va": "0x14190d44a", "ref_va": "0x140d25cec",
        "function": "0x140d25cec / 0x140d28d0a"},
    # league requirements test (stadium capacity family)
    "league_requirements_test": {
        "string": "Testing league requirements...", "string_va": "0x14193ac05",
        "ref_va": "0x1405f0c25", "function": "0x1405f0747 (requirement walker)"},
    "req_max_stadium_capacity": {
        "string": "maximum_stadium_capacity", "string_va": "0x1418d62d8",
        "ref_va": "0x1405c29e2", "function": "0x1405c291c / 0x140f98d00 (requirement key dispatch)"},
    "req_min_stadium_capacity": {
        "string": "minimum_stadium_capacity", "string_va": "0x1418d62f1",
        "ref_va": "0x140f98d65", "function": "0x140f98d00"},
    "req_min_bteam_stadium_capacity": {
        "string": "minimum_b_team_stadium_capacity", "string_va": "0x1418d630a",
        "ref_va": "0x140f98dbc", "function": "0x140f98d00"},
    "req_min_stadium_seating_capacity": {
        "string": "minimum_stadium_seating_capacity", "string_va": "0x1418d632a",
        "ref_va": "0x140f98e4d", "function": "0x140f98d00"},
    "req_min_stadium_seating_pct": {
        "string": "minimum_stadium_seating_percentage_capacity", "string_va": "0x1418d634b",
        "ref_va": "0x140f98e6a", "function": "0x140f98d00"},
    "req_min_stadium_used_capacity": {
        "string": "minimum_stadium_used_capacity", "string_va": "0x1418d6377",
        "ref_va": "0x14084aa6e", "function": "0x14084aa47 / 0x140f98d00"},
    "stadium_requirements_recommendation": {
        "string": "stadium_requirements_are_recommendations", "string_va": "0x1418e6a51",
        "ref_va": "0x140f98d48", "function": "0x140f98d00 (downgrades requirement failures)"},
    "host_pool_cap_ge_seat": {
        "string": "ACTUAL_COMP::import_host_stadium_pool - why is min stadium capacity less than min seating capacity? Ignoring.",
        "string_va": "0x14193a284", "ref_va": "0x14095fe3a",
        "function": "0x14095fe3a"},
    "req_min_current_ability": {
        "string": "min_current_ability", "string_va": "0x1418d60e3",
        "ref_va": "0x140f9bb0c", "function": "0x140f9b94d"},
    "req_max_current_ability": {
        "string": "max_current_ability", "string_va": "0x1418d60cf",
        "ref_va": "0x140f9baef", "function": "0x140f9b94d"},
    "req_backup_team_count": {
        "string": "For divisions which change size, a backup number of teams should be set in the nation's required teams list",
        "string_va": "0x1418dc76b", "ref_va": "0x1408de16b",
        "function": "0x1408dde96 (rule_group_rules.cpp)"},
    "league_disabled_warning": {
        "string": "Rules disabled for [%nation#1] : [%string#1]", "string_va": "0x1418e16e0",
        "ref_va": "0x140099e3a", "function": "0x140099d1a (editor warning: league disabled when team requirements unmet)"},
    "real_fixture_window": {
        "string": "ERROR: Real Life Fixture on [%date#1] is more than 2 days before first scheduled date",
        "string_va": "0x141927470", "ref_va": "0x1400a2e33",
        "function": "0x1400a2e33 (game_rule_group_manager.cpp)"},
    "cup_no_xmas": {
        "string": "Cannot have date around Xmas", "string_va": "0x1418eeb83",
        "ref_va": "0x140becac0", "function": "0x140beca64"},
    "cup_second_leg_decider": {
        "string": "2nd leg should have deciding match rule", "string_va": "0x141910a3f",
        "ref_va": "0x140317cf0", "function": "0x140317b17"},
    "cup_round_alloc": {
        "string": "unable to allocate teams to cup rounds", "string_va": "0x1418ee2c0",
        "ref_va": "0x140a8c968", "function": "0x140a8c892"},
    "group_teams_invalid": {
        "string": "invalid number of group teams", "string_va": "0x1418e852a",
        "ref_va": "0x1410eb840", "function": "0x1410eb7f6"},
    "group_order_invalid": {
        "string": "invalid group order", "string_va": "0x1418f3399",
        "ref_va": "0x1408eae09", "function": "0x1408eaacc (get_rules_for_year; 4ccs cnti/comp/enyr/styr/type/year)"},
    "group_no_upper_division": {
        "string": "Competition [%comp#1-long] has no upper division for promoted teams",
        "string_va": "0x1418e88e1", "ref_va": "0x140a25a50",
        "function": "0x140a25a50"},
    "comp_max_stages": {
        "string": "invalid number of max stages for this competition", "string_va": "0x1418fa31d",
        "ref_va": "0x1409bb3f0", "function": "0x1409bb320"},
    "edt_save_before_tests": {
        "string": "Save all unsaved files first before running standard tests",
        "string_va": "0x1418e3743", "ref_va": "0x1400132c8",
        "function": "0x1400132c8 (test runner; refs test codes ETtf/ETts/ETCS 4cc immediates)"},
    "edt_no_leagues_for_test": {
        "string": "ERROR: no leagues specified for test", "string_va": "0x1418dce30",
        "ref_va": "0x14004734d", "function": "0x14004734d"},
    "edt_test_needs_db": {
        "string": "Cannot run test that has been loaded without a database",
        "string_va": "0x14191b01c", "ref_va": "0x14009cf3a",
        "function": "0x14009cf3a"},
    "edt_no_db_changes_while_xml": {
        "string": "Cannot make database changes whilst editing xml files",
        "string_va": "0x1418ec77b", "ref_va": "0x14001d0d1",
        "function": "0x14001d0d1 / 0x14030eda7"},
    "edt_unregistered_symbol": {
        "string": "ERROR: found unregistered symbol '[%string#1]' in format files - need to rebuild editor exe",
        "string_va": "0x141908c33", "ref_va": "0x140105140",
        "function": "0x140105140 (format-file symbol guard)"},
    "edt_non_encrypted_dbc": {
        "string": "Attempting to load a non-encrypted DBC from a folder where only encrypted DBC's should be present: ",
        "string_va": "0x141940e00", "ref_va": "0x140f576cc",
        "function": "0x140f576cc (DBC loader guard)"},
    "edt_unlicensed_pictures": {
        "string": "ERROR: Found %d people with pictures who are from unlicensed leagues",
        "string_va": "0x1418ea3c7", "ref_va": "0x14015edfb",
        "function": "0x14015edfb (database-test licensing guard)"},
}

# Conditional families where "trigger satisfied but dependent field absent"
# is worth an INFO diagnostic. Fields of stadium.xml Ssds items: the editor UI
# reveals capc/cond/sage/iuse/tclo/seat/roof/rofs/tunn/reno only when exis=true;
# every editor-written full snapshot serializes all of them.
CONDITIONAL_FAMILIES: dict[str, dict[str, Any]] = {
    "stadium_stand": {
        "trigger": ("exis", "true"),
        "fields": {"capc", "cond", "sage", "iuse", "tclo", "seat", "roof",
                   "rofs", "tunn", "reno"},
        "note": "stadium.xml Ssds item fields carry dependencies [{field: exis, equals: true}]",
    },
}

STADIUM_TABLE_TYPES = {"21"}  # dbts enum: 21 = Stadium
ENVELOPE_LIST_CONTEXT = "/list[db_changes]"


def _definitions(index: dict[str, Any], code: str | None,
                 item_contexts: list[list[dict[str, Any]]] | None) -> list[dict[str, Any]]:
    if not code:
        return []
    if item_contexts is not None:
        local = [field for fields in item_contexts for field in fields
                 if field.get("field") == code]
        if local:
            return local
    return index["by_id"].get(code, [])


def _child_by_id(parent: ET.Element, code: str) -> ET.Element | None:
    for child in parent:
        if child.get("id") == code:
            return child
    return None


def _condition_result(condition: dict[str, Any], parent: ET.Element) -> bool | None:
    target = str(condition.get("field", ""))
    matches = [child for child in parent if child.get("id") == target]
    if "exists" in condition:
        expected = str(condition["exists"]).lower() == "true"
        return bool(matches) == expected
    values = [xml_value(child) for child in matches]
    if not matches:
        return None
    if "equals" in condition:
        expected = str(condition["equals"])
        return any(value is not None and value == expected for value in values)
    if "not_equals" in condition:
        expected = str(condition["not_equals"])
        return all(value is None or value != expected for value in values)
    return None


def _deps_outcome(conditions_lists: list[list[dict[str, Any]]],
                  parent: ET.Element) -> bool | None:
    """True when any dependency set is fully satisfied, False when every set
    is definitely unsatisfied, None when undecidable."""
    outcomes: list[bool | None] = []
    for conditions in conditions_lists:
        results = [_condition_result(condition, parent)
                   for condition in conditions]
        if any(result is False for result in results):
            outcomes.append(False)
        elif all(result is True for result in results):
            outcomes.append(True)
        else:
            outcomes.append(None)
    if any(result is True for result in outcomes):
        return True
    if outcomes and all(result is False for result in outcomes):
        return False
    return None


# --------------------------------------------------------------------------
# layer 1: dependencies / hidden_dependencies
# --------------------------------------------------------------------------

def run_dep_checks(root: ET.Element, schema_index: dict[str, Any],
                   issue: Callable[..., None],
                   item_contexts: list[list[dict[str, Any]]] | None = None,
                   parent: ET.Element | None = None,
                   path: str = "/record",
                   stats: dict[str, Any] | None = None,
                   family_misses: dict[tuple[str, str, tuple], int] | None = None,
                   family_samples: dict[tuple[str, str, tuple], str] | None = None,
                   is_top: bool = True,
                   ) -> dict[str, Any]:
    """Walk the document and audit schema dependencies on serialized fields.

    The plain "serialized although deps unsatisfied" WARNING is owned by the
    v3 validator (validator.Validator._check_dependencies, codes
    dependency_not_satisfied / hidden_dependency_not_satisfied) and is NOT
    duplicated here. This layer adds:
      * coverage statistics (which dep-carrying fields appear in real data,
        satisfied vs unsatisfied counts);
      * an aggregated INFO diagnostic for whitelisted conditional families
        where a trigger is satisfied but dependent fields are missing.
    """
    own_stats = stats if stats is not None else {
        "serialized_fields_with_deps": Counter(),
        "dep_satisfied": 0,
        "dep_unsatisfied": 0,
        "hidden_dep_unsatisfied": 0,
        "conditional_missing_records": 0,
        "distinct_fields_unsatisfied": Counter(),
        "distinct_dep_fields_in_data": Counter(),
    }
    own_misses = family_misses if family_misses is not None else {}
    own_samples = family_samples if family_samples is not None else {}

    tag = root.tag
    code = root.get("id")
    definitions = _definitions(schema_index, code, item_contexts)

    # mirror the validator's list-item context propagation: score candidate
    # list_item_fields sets by field-code overlap and keep the best (>=0.5)
    next_contexts = None
    if tag == "list":
        list_defs = [d for d in definitions if d.get("type") == "list"
                     and isinstance(d.get("list_item_fields"), list)
                     and d.get("list_item_fields")]
        children = list(root)
        if list_defs and children and all(c.tag == "record" for c in children):
            all_item_codes = {c.get("id") for item in children for c in item
                              if c.get("id") and c.get("id") not in META_FIELD_IDS}
            scored = []
            for definition in list_defs:
                declared = {f.get("field") for f in definition["list_item_fields"]}
                score = (len(all_item_codes & declared) / len(all_item_codes)
                         if all_item_codes else 1.0)
                scored.append((score, definition))
            best = max(score for score, _ in scored)
            if best >= 0.5:
                next_contexts = [d["list_item_fields"] for score, d in scored
                                 if score == best]

    for child in root:
        run_dep_checks(child, schema_index, issue,
                       item_contexts=next_contexts or item_contexts,
                       parent=root,
                       path=f"{path}/{child.tag}[{child.get('id')}]",
                       stats=own_stats, family_misses=own_misses,
                       family_samples=own_samples, is_top=False)

    if tag in {"record", "list", "null"} or code is None:
        return _finish_dep_stats(own_stats, own_misses, own_samples, issue, is_top)
    if code in META_FIELD_IDS:
        return _finish_dep_stats(own_stats, own_misses, own_samples, issue, is_top)
    if ENVELOPE_LIST_CONTEXT in path and code in {"id", "value", "lsop"}:
        return _finish_dep_stats(own_stats, own_misses, own_samples, issue, is_top)
    if "[olvl]" in path or "[odvl]" in path:
        # old-value snapshots dump all 12 stand fields regardless of state;
        # dependency evaluation there would misread snapshot shape as
        # unsatisfied conditions
        return _finish_dep_stats(own_stats, own_misses, own_samples, issue, is_top)
    value = xml_value(root)
    if value in {None, ""}:
        return _finish_dep_stats(own_stats, own_misses, own_samples, issue, is_top)

    dep_sets = [d.get("dependencies") for d in definitions
                if isinstance(d.get("dependencies"), list) and d.get("dependencies")]
    hidden_sets = [d.get("hidden_dependencies") for d in definitions
                   if isinstance(d.get("hidden_dependencies"), list)
                   and d.get("hidden_dependencies")]
    if not dep_sets and not hidden_sets:
        return _finish_dep_stats(own_stats, own_misses, own_samples, issue, is_top)
    sources = {str(d.get("_source")) for d in definitions}
    if parent is None or (len(sources) > 1 and item_contexts is None):
        return _finish_dep_stats(own_stats, own_misses, own_samples, issue, is_top)

    own_stats["serialized_fields_with_deps"][code] += 1
    own_stats["distinct_dep_fields_in_data"][code] += 1
    if dep_sets:
        outcome = _deps_outcome(dep_sets, parent)
        if outcome is False:
            own_stats["dep_unsatisfied"] += 1
            own_stats["distinct_fields_unsatisfied"][code] += 1
        elif outcome is True:
            own_stats["dep_satisfied"] += 1
    if hidden_sets and _deps_outcome(hidden_sets, parent) is False:
        own_stats["hidden_dep_unsatisfied"] += 1
        own_stats["distinct_fields_unsatisfied"]["hidden:" + code] += 1

    # conditional-missing diagnostics for whitelisted families
    for family_id, family in CONDITIONAL_FAMILIES.items():
        trigger_field, trigger_value = family["trigger"]
        trigger_nodes = [child for child in parent
                         if child.get("id") == trigger_field]
        if not trigger_nodes:
            continue
        if not any(xml_value(node) == trigger_value for node in trigger_nodes):
            continue
        missing = tuple(field for field in sorted(family["fields"])
                        if _child_by_id(parent, field) is None)
        if missing:
            key = (family_id, path, missing)
            own_misses[key] = own_misses.get(key, 0) + 1
            own_samples.setdefault(key, f"{path} ({code}={value})")
    return _finish_dep_stats(own_stats, own_misses, own_samples, issue, is_top)


def _finish_dep_stats(stats: dict[str, Any],
                      misses: dict[tuple[str, str, tuple], int],
                      samples: dict[tuple[str, str, tuple], str],
                      issue: Callable[..., None],
                      is_top: bool = False) -> dict[str, Any]:
    """Emit one aggregated INFO per (family, list path, missing-set).

    Emission happens once, from the top-level call (recursion passes
    is_top=False), so per-file aggregation stays deterministic.
    """
    if not is_top:
        return stats
    for key, count in misses.items():
        family_id, path, missing = key
        family = CONDITIONAL_FAMILIES[family_id]
        stats["conditional_missing_records"] += count
        issue("INFO", "conditional_field_missing", path,
              f"trigger satisfied but dependent field(s) {list(missing)} are "
              f"not serialized ({family_id} family, {count} record(s); "
              f"{family['note']}). The editor UI shows them once the trigger "
              "is on and its own writes carry full snapshots; hand-written "
              "records missing them rely on slot defaults",
              family=family_id, missing=list(missing), record_count=count,
              sample=samples.get(key))
    return stats


# --------------------------------------------------------------------------
# layer 2: schema value bounds
# --------------------------------------------------------------------------

def run_bounds_checks(root: ET.Element, schema_index: dict[str, Any],
                      issue: Callable[..., None],
                      item_contexts: list[list[dict[str, Any]]] | None = None,
                      path: str = "/record",
                      stats: dict[str, Any] | None = None) -> dict[str, Any]:
    own_stats = stats if stats is not None else {
        "fields_with_bounds_checked": 0,
        "violations": 0,
        "distinct_fields_violating": Counter(),
    }
    tag = root.tag
    code = root.get("id")
    next_contexts = None
    if tag == "list":
        definitions = _definitions(schema_index, code, item_contexts)
        list_defs = [d for d in definitions if d.get("type") == "list"
                     and isinstance(d.get("list_item_fields"), list)
                     and d.get("list_item_fields")]
        children = list(root)
        if list_defs and children and all(c.tag == "record" for c in children):
            all_item_codes = {c.get("id") for item in children for c in item
                              if c.get("id") and c.get("id") not in META_FIELD_IDS}
            scored = []
            for definition in list_defs:
                declared = {f.get("field") for f in definition["list_item_fields"]}
                score = (len(all_item_codes & declared) / len(all_item_codes)
                         if all_item_codes else 1.0)
                scored.append((score, definition))
            best = max(score for score, _ in scored)
            if best >= 0.5:
                next_contexts = [d["list_item_fields"] for score, d in scored
                                 if score == best]
    for child in root:
        run_bounds_checks(child, schema_index, issue,
                          item_contexts=next_contexts or item_contexts,
                          path=f"{path}/{child.tag}[{child.get('id')}]",
                          stats=own_stats)

    if tag not in {"integer", "unsigned", "large", "unsigned_large",
                   "real", "float"} or code is None or code in META_FIELD_IDS:
        return own_stats
    if "/list[db_changes]" in path and code in {"id", "value", "lsop",
                                                "property", "version"}:
        return own_stats
    # Old-value snapshots (olvl/odvl) mirror the raw database state; schema
    # min/max are UI spin ranges for user input, and the official Stadium
    # improvements archive carries snapshot values far outside them
    # (e.g. sage=58362). Bounds apply to user-written values only.
    if "[olvl]" in path or "[odvl]" in path:
        return own_stats
    value = xml_value(root)
    if value is None:
        return own_stats
    definitions = _definitions(schema_index, code, item_contexts)
    if not definitions:
        return own_stats
    # Bounds are enforced only with an unambiguous binding: the definitions
    # that carry bounds must agree, and the code must not be reused across
    # schema sources (real data reuses codes like maximum_number_teams across
    # panels with different ranges -> false positives on accepted files).
    bound_defs = [d for d in definitions
                  if d.get("min_value") is not None or d.get("max_value") is not None]
    if not bound_defs:
        return own_stats
    if len({json.dumps((d.get("min_value"), d.get("max_value")), sort_keys=True)
            for d in bound_defs}) > 1:
        return own_stats  # disagreeing ranges: ambiguous, skip
    sources = {str(d.get("_source")) for d in definitions}
    if len(sources) > 1:
        return own_stats
    try:
        number = float(value)
    except (TypeError, ValueError):
        return own_stats  # lexical errors reported by the base validator
    # 0 / -1 are the editor's "unset/none" sentinels; real accepted files use
    # them below declared minimums (top_position=0, discipline_index=-1, ...).
    # 255 (0xff) is the byte-width "unknown" marker the official Stadium
    # improvements archive writes into sage (stand age, schema max 200) olvl
    # snapshots, so it is accepted as a sentinel as well.
    if number in (0.0, -1.0, 255.0):
        return own_stats
    mins = [float(d["min_value"]) for d in bound_defs if d.get("min_value") is not None]
    maxs = [float(d["max_value"]) for d in bound_defs if d.get("max_value") is not None]
    minimum = max(mins) if mins else None
    maximum = min(maxs) if maxs else None
    if (minimum is not None and number < minimum) or \
            (maximum is not None and number > maximum):
        own_stats["fields_with_bounds_checked"] += 1
        own_stats["violations"] += 1
        own_stats["distinct_fields_violating"][code] += 1
        issue("WARNING", "schema_value_out_of_range", path,
              f"value {value} of field {code!r} is outside the schema-declared "
              f"range [{minimum}, {maximum}]; the editor UI enforces this spin "
              f"range, hand-written values outside it are rejected or clamped",
              field=code, value=number, minimum=minimum, maximum=maximum,
              source=sorted(sources))
    else:
        own_stats["fields_with_bounds_checked"] += 1
    return own_stats


# --------------------------------------------------------------------------
# layer 3: exe-mirrored hidden rules (curated, evidence-annotated)
# --------------------------------------------------------------------------

def _iter_records(root: ET.Element):
    def walk(element: ET.Element, path: str):
        yield element, path
        for child in element:
            yield from walk(child, f"{path}/{child.tag}[{child.get('id')}]")
    yield from walk(root, f"/{root.tag}")


def _stadium_slot_rules(root: ET.Element, issue: Callable[..., None],
                        stats: dict[str, Any]) -> None:
    """exe rules on stadium stand lists (entity XML Ssds lists).

    * duplicate indx inside one Ssds list: the editor's stand setter keeps 8
      slots (indx enum 0..7; duplicate slot updates collapse/overwrite).
    * lsop=1 stadium updates without an old-value snapshot: the change-apply
      path compares the snapshot against the current entry ('Old stadium
      doesn't match with current entry'); official Ssds updates always carry
      a 12-field olvl.
    """
    for element, path in _iter_records(root):
        if element.tag != "list" or element.get("id") != "Ssds":
            continue
        seen: Counter[str] = Counter()
        for item in element:
            if item.tag != "record":
                continue
            indx = _child_by_id(item, "indx")
            value = xml_value(indx) if indx is not None else None
            if value is not None:
                seen[value] += 1
        for value, count in seen.items():
            if count > 1:
                stats["exe_rule_hits"]["stadium_duplicate_slot_index"] += 1
                issue("WARNING", "exe_stadium_duplicate_slot_index", path,
                      f"Ssds list declares indx={value} on {count} item(s); "
                      "the editor keeps one stand per slot (indx enum 0..7, 8 "
                      "slots) and duplicates collapse or conflict on load",
                      indx=value, count=count,
                      va_evidence=EXE_EVIDENCE["stadium_setter_dispatch"])


def _stadium_change_old_snapshot(root: ET.Element, schema_index: dict[str, Any],
                                 issue: Callable[..., None],
                                 stats: dict[str, Any]) -> None:
    """lsop=1 updates targeting the stadium table must carry an olvl snapshot."""
    changes = _child_by_id(root, "db_changes")
    if changes is None or changes.tag != "list":
        # also accept nested files records
        for element, path in _iter_records(root):
            if element.tag == "list" and element.get("id") == "db_changes":
                changes = element
                break
    if changes is None:
        return
    index = 0
    for record in changes:
        if record.tag != "record":
            continue
        index += 1
        table = _child_by_id(record, "database_table_type")
        if table is None or str(xml_value(table)) not in STADIUM_TABLE_TYPES:
            continue
        new_value = _child_by_id(record, "new_value")
        if new_value is None or new_value.tag != "record":
            continue
        lsop = _child_by_id(new_value, "lsop")
        if lsop is None or xml_value(lsop) != "1":
            continue
        old = (_child_by_id(new_value, "olvl") or _child_by_id(new_value, "odvl")
               or _child_by_id(record, "olvl") or _child_by_id(record, "odvl"))
        if old is None:
            stats["exe_rule_hits"]["stadium_update_without_old_snapshot"] += 1
            issue("WARNING", "exe_stadium_update_without_old_snapshot",
                  f"/list[db_changes]/record#{index}",
                  "stadium (table 21) lsop=1 update without an old-value "
                  "snapshot; the editor's change-apply path compares the "
                  "snapshot against the current database entry (see VA "
                  "evidence) and official Ssds updates always carry a "
                  "12-field olvl",
                  va_evidence=EXE_EVIDENCE["old_stadium_mismatch"])


def _fixture_plan_conflict(root: ET.Element, issue: Callable[..., None],
                           stats: dict[str, Any]) -> None:
    """group_stage_fixture_plan (preset enum) vs group_custom_fixture_plan list.

    exe: 'Cannot use fixture plan rules and a custom fixture plan at same
    time' (group_stage.cpp import_settings).
    """
    for element, path in _iter_records(root):
        if element.tag != "record":
            continue
        plan = _child_by_id(element, "group_stage_fixture_plan")
        custom = _child_by_id(element, "group_custom_fixture_plan")
        if plan is None or custom is None:
            continue
        plan_value = xml_value(plan)
        custom_items = [c for c in custom if c.tag == "record"]
        if plan_value and custom_items:
            stats["exe_rule_hits"]["fixture_plan_conflict"] += 1
            issue("WARNING", "exe_fixture_plan_conflict", path,
                  "record sets both group_stage_fixture_plan (preset enum) and "
                  "a non-empty group_custom_fixture_plan list; the editor "
                  "rejects using fixture plan rules and a custom fixture plan "
                  "at the same time",
                  plan=plan_value, custom_items=len(custom_items),
                  va_evidence=EXE_EVIDENCE["fixture_plan_conflict"])


def _db_change_value_bounds(root: ET.Element, schema_index: dict[str, Any],
                            issue: Callable[..., None],
                            stats: dict[str, Any]) -> None:
    """lsop=1 item-field updates: the scalar <value> must respect the schema
    range of the field named by the <id> marker (4cc, e.g. 1667330147='capc').

    The envelope fields themselves (id/value/lsop/property/version) are
    excluded by the bounds layer, so without this rule a generated product
    could carry capc=200000 without any bound check firing.
    """
    changes = _child_by_id(root, "db_changes")
    if changes is None or changes.tag != "list":
        for element, _path in _iter_records(root):
            if element.tag == "list" and element.get("id") == "db_changes":
                changes = element
                break
    if changes is None:
        return
    stats.setdefault("value_bounds_checked", 0)
    index = 0
    for record in changes:
        if record.tag != "record":
            continue
        index += 1
        new_value = _child_by_id(record, "new_value")
        if new_value is None or new_value.tag != "record":
            continue
        id_node = _child_by_id(new_value, "id")
        if id_node is None or id_node.tag != "unsigned":
            continue
        marker = xml_value(id_node)
        if marker is None or not marker.lstrip("-").isdigit():
            continue
        try:
            item_code = decode_4cc(int(marker, 10))
        except ValueError:
            continue
        if not re.fullmatch(r"[ -~]{4}", item_code):
            continue
        value_node = _child_by_id(new_value, "value")
        if value_node is None or value_node.tag not in {
                "integer", "unsigned", "large", "unsigned_large"}:
            continue
        raw = xml_value(value_node)
        if raw is None or raw.lstrip("-").isdigit() is False:
            continue
        definitions = schema_index["by_id"].get(item_code, [])
        bound_defs = [d for d in definitions
                      if d.get("min_value") is not None or d.get("max_value") is not None]
        if not bound_defs or len({json.dumps((d.get("min_value"), d.get("max_value")),
                                             sort_keys=True) for d in bound_defs}) > 1:
            continue
        if len({str(d.get("_source")) for d in definitions}) > 1:
            continue
        try:
            number = int(raw, 10)
        except ValueError:
            continue
        if number in (0, -1, 255):
            continue
        stats["value_bounds_checked"] += 1
        mins = [int(d["min_value"]) for d in bound_defs if d.get("min_value") is not None]
        maxs = [int(d["max_value"]) for d in bound_defs if d.get("max_value") is not None]
        minimum = max(mins) if mins else None
        maximum = min(maxs) if maxs else None
        if (minimum is not None and number < minimum) or \
                (maximum is not None and number > maximum):
            stats["exe_rule_hits"]["db_change_value_out_of_field_range"] += 1
            issue("WARNING", "db_change_value_out_of_field_range",
                  f"/list[db_changes]/record#{index}",
                  f"lsop=1 update sets item field {item_code!r} to {number}, "
                  f"outside the schema-declared range [{minimum}, {maximum}]; "
                  "the editor UI enforces this spin range for the target field",
                  item_field=item_code, value=number, minimum=minimum,
                  maximum=maximum)


def run_exe_rule_checks(root: ET.Element, schema_index: dict[str, Any],
                        issue: Callable[..., None]) -> dict[str, Any]:
    stats: dict[str, Any] = {"exe_rule_hits": Counter(), "rules_available": len(EXE_EVIDENCE),
                             "rules_automated": 4}
    _stadium_slot_rules(root, issue, stats)
    _stadium_change_old_snapshot(root, schema_index, issue, stats)
    _fixture_plan_conflict(root, issue, stats)
    _db_change_value_bounds(root, schema_index, issue, stats)
    return stats


# --------------------------------------------------------------------------
# orchestrator
# --------------------------------------------------------------------------

def run_v4_checks(root: ET.Element, schema_index: dict[str, Any],
                  issue: Callable[..., None]) -> dict[str, Any]:
    """Run all v4 layers; returns a summary dict for the validation report."""
    dep_stats = run_dep_checks(root, schema_index, issue)
    bounds_stats = run_bounds_checks(root, schema_index, issue)
    exe_stats = run_exe_rule_checks(root, schema_index, issue)
    for stats in (dep_stats, bounds_stats):
        for key, value in list(stats.items()):
            if isinstance(value, Counter):
                stats[key] = dict(value)
    layer_flagged = (dep_stats.get("dep_unsatisfied", 0)
                     or dep_stats.get("hidden_dep_unsatisfied", 0)
                     or bounds_stats.get("violations", 0)
                     or any(exe_stats["exe_rule_hits"].values()))
    return {
        "id": "V4-DEP-BOUNDS-EXE",
        "level": "static_checkable",
        "status": ("PASS_WITH_WARNINGS" if layer_flagged else "NOT_APPLICABLE"),
        "dependencies": dep_stats,
        "bounds": bounds_stats,
        "exe_rules": exe_stats,
        "evidence_file": "reports/editor_gen/validation_v4/exe_rule_evidence.json",
    }
