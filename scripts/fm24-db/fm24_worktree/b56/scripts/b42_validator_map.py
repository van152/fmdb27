#!/usr/bin/env python3
"""Generate b42's 59 x 9 validator mapping index (read-only inputs).

The output preserves every source row and emits the full 531-pair comparison
matrix.  It deliberately keeps partial overlap, same subsystem, and exact rule
identity separate; unknown runtime context is not promoted to a hard match.

Run with:
    py -V:3.12 -I scripts/b42_validator_map.py --help
    py -V:3.12 -I scripts/b42_validator_map.py
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STATIC = ROOT / "reports" / "editor_schema" / "EDITOR_VALIDATION_FULL.md"
DEFAULT_PARITY = ROOT / "reports" / "editor_gen" / "validator_parity" / "RULE_PARITY.json"
DEFAULT_PREFLIGHT = ROOT / "scripts" / "editor_preflight.py"
DEFAULT_SCHEMA = ROOT / "reports" / "editor_schema" / "master.json"
DEFAULT_OUTPUT = ROOT / "reports" / "editor_gen" / "validator_rule_map.json"

PREFLIGHT_CODE = {
    "PREFLIGHT-DUPLICATE-CHANGE": {"lines": "447-469", "scope": "exact duplicate decoded DBC change identity"},
    "PREFLIGHT-DANGLING-REFERENCE": {"lines": "509-544", "scope": "reference check gated by caller-supplied complete target IDs"},
    "PREFLIGHT-DATE-START-AFTER-END": {"lines": "319-351,544-590", "scope": "schema-declared sortable date pairs in decoded DBC changes"},
    "PREFLIGHT-ENUM-OUT-OF-RANGE": {"lines": "473-501", "scope": "exact enum membership for changed database fields"},
    "PREFLIGHT-SSDS-ADD-FORBIDDEN": {"lines": "592-610", "scope": "full new item on an entity list with allow_add=false"},
    "PREFLIGHT-DB-CHANGE-SHAPE": {"lines": "368-379", "scope": "required decoded DBC outer envelope keys"},
    "PREFLIGHT-DB-CHANGE-LSOP-SHAPE": {"lines": "368-446", "scope": "lsop=0..5 payload shape and executor-required snapshots"},
    "PREFLIGHT-DB-CHANGE-OPCODE-SHAPE": {"lines": "379-410", "scope": "ADDR/COPY/DELE decoded DBC payload shape"},
    "PREFLIGHT-SCHEMA-VALUE-RANGE": {"lines": "473-507", "scope": "unique master.json bounds on changed database fields; schema policy"},
}

# These are semantic comparisons, not aliases.  In particular, a generic
# preflight guard over decoded DB changes does not validate rule-group XML.
PAIR_OVERRIDES: dict[tuple[int, str], tuple[str, str]] = {
    (1, "PREFLIGHT-SSDS-ADD-FORBIDDEN"): (
        "partial_overlap",
        "Both concern the Ssds no-add/list-change path. The static row also covers old-snapshot matching against the loaded base record; preflight only identifies a positively shaped full new item and reads allow_add=false.",
    ),
    (1, "PREFLIGHT-DB-CHANGE-LSOP-SHAPE"): (
        "related_not_same",
        "Both inspect list-operation payloads/olvl, but preflight checks required envelope shape while the static candidate concerns old-snapshot matching and application semantics.",
    ),
    (2, "PREFLIGHT-DB-CHANGE-SHAPE"): (
        "related_not_same",
        "Both are at DBC apply boundaries, but a version/change-type gate is not the same assertion as requiring dtty/duni/prty/nwvl/vers/rdui keys.",
    ),
    (2, "PREFLIGHT-DB-CHANGE-OPCODE-SHAPE"): (
        "related_not_same",
        "Both mention change dispatch/type, but the static candidate's vers/type guard is not the ADDR/COPY/DELE payload-shape checks.",
    ),
    (3, "PREFLIGHT-SSDS-ADD-FORBIDDEN"): (
        "related_not_same",
        "Ssds setter dispatch selects a field handler; dispatch presence alone is not a rejection rule and is not the allow_add=false predicate.",
    ),
    (13, "PREFLIGHT-DANGLING-REFERENCE"): (
        "related_not_same",
        "Both involve references/competitions, but row 13 is a league-requirements enable/disable decision; preflight checks an individual changed ID against a caller-declared complete ID index.",
    ),
    (29, "PREFLIGHT-DATE-START-AFTER-END"): (
        "partial_overlap",
        "The shared invariant is start<=end. Row 29 also groups registration/day-offset checks and its engine path consumes fixture-manager runtime dates; preflight only compares paired sortable dates present in decoded DBC changes.",
    ),
    (37, "PREFLIGHT-ENUM-OUT-OF-RANGE"): (
        "partial_overlap",
        "Alternative-stadium type is the closest field-level candidate (club.Calt/cate), but the static report explicitly leaves type-to-cate binding cautious. Preflight performs generic schema enum membership, not a recovered engine switch-to-field binding.",
    ),
}

ASSESSMENT_OVERRIDES: dict[int, dict[str, str]] = {
    1: {"mode": "conditional_with_base_database", "missing": "The complete base DB record and its old Ssds item snapshot; a DBC alone cannot tell whether olvl equals the current entry."},
    2: {"mode": "defer_until_wire_semantics", "missing": "A recovered mapping of the vers/change-type bits to accepted DBC versions and operation classes."},
    3: {"mode": "not_a_rejection_rule", "missing": "Nothing for a validator: this is a field-handler dispatch point, not a reject condition."},
    4: {"mode": "separate_rule_group_validator", "missing": "League requirement rows plus the complete competition/team/stadium database needed to calculate actual maximum capacity."},
    5: {"mode": "separate_rule_group_validator", "missing": "League requirement rows and actual minimum capacity for all applicable stadiums."},
    6: {"mode": "runtime_context_required", "missing": "B-team affiliation, league applicability, and the actual B-team stadium capacity."},
    7: {"mode": "runtime_context_required", "missing": "The applicable stadium's seat/capacity values and league requirement scope."},
    8: {"mode": "runtime_context_required", "missing": "The engine's seating-percentage denominator, seat count, and applicable league requirement."},
    9: {"mode": "runtime_context_required", "missing": "The engine's used-capacity calculation (iuse/capc) and applicable league requirement."},
    10: {"mode": "separate_rule_group_validator", "missing": "The nation/league recommendation toggle and test result severity transformation."},
    11: {"mode": "runtime_context_required", "missing": "Host nation, stadium pool membership, capacity requirement, and final-venue allocation state."},
    12: {"mode": "not_a_predicate", "missing": "This is a standard-test entrypoint, not an input invariant."},
    13: {"mode": "runtime_context_required", "missing": "Complete league requirements, nation/competition/club links, actual teams, stadiums, and rule-group enablement state."},
    14: {"mode": "runtime_context_required", "missing": "The candidate and existing stage arrays plus the unresolved vtable+0x280 predicate; duplicate index is not unconditional."},
    15: {"mode": "separate_rule_group_validator", "missing": "The ranking-level range values and the engine's signed/sentinel interpretation."},
    16: {"mode": "separate_rule_group_validator", "missing": "Ranking-priority rows and whether low/high declarations are required for the active competition type."},
    17: {"mode": "runtime_context_required", "missing": "Resolved league-fate actions, position ranges, stage type, and actual table positions."},
    18: {"mode": "runtime_context_required", "missing": "Generated fixtures across all stages/groups and computed actual min/max games; local DBC rows do not contain this schedule."},
    19: {"mode": "runtime_context_required", "missing": "Every ranking-level row, resolved stage expected counts, and the actual competition team list."},
    20: {"mode": "runtime_context_required", "missing": "Parent/child competition graph and resolved stage type."},
    21: {"mode": "runtime_context_required", "missing": "Group membership, sub-league table rows, and resolved team counts."},
    22: {"mode": "runtime_context_required", "missing": "Promotion/playoff/lower-division fate graph and actual allocations."},
    23: {"mode": "separate_rule_group_validator", "missing": "The active group/stage rule configuration and applicable team counts; schema enum/range checks alone do not reproduce engine semantics."},
    24: {"mode": "runtime_context_required", "missing": "Cup round legs, match rules, decider/away-goals state, and round type."},
    25: {"mode": "separate_rule_group_validator", "missing": "The second-leg configuration plus deciding match-rule selection."},
    26: {"mode": "runtime_context_required", "missing": "Generated cup fixture dates, nation calendar/blackout behavior, and round context."},
    27: {"mode": "separate_rule_group_validator", "missing": "The same group-stage object containing both preset fixture plan and custom plan fields."},
    28: {"mode": "separate_rule_group_validator", "missing": "The same stage's custom fixture-plan and no-randomise flags."},
    29: {"mode": "partial_existing_check", "missing": "Only decoded DBC date pairs are checked today; rule-group schedule dates and day-offset semantics need their own input adapter."},
    30: {"mode": "runtime_context_required", "missing": "Squad-selection rows, nation-rule support, player eligibility/rosters, and the active competition."},
    31: {"mode": "separate_container_loader_check", "missing": "The actual DBC path and encrypted-directory policy; decoded-DBC JSON is already past this loader boundary."},
    32: {"mode": "separate_format_registry_check", "missing": "The editor's registered format-symbol table at load time."},
    33: {"mode": "not_applicable_to_archive_preflight", "missing": "UI save state, league selection, and loaded database state."},
    34: {"mode": "not_applicable_to_archive_preflight", "missing": "Live editor XML-edit/database-edit mode state."},
    35: {"mode": "runtime_context_required", "missing": "Player picture records, nation licensing flags, and the tested competition/nation scope."},
    36: {"mode": "runtime_context_required", "missing": "Host pool members, their capacities, and scheduled final requirements."},
    37: {"mode": "partial_existing_check", "missing": "An exe-backed STAD-ALT-TYPE-to-club.Calt/cate field binding; preflight can only check schema enum values once the field is uniquely bound."},
    38: {"mode": "blocked_semantics_unknown", "missing": "The rule object's identity and the meaning of the observed constants/branches."},
    39: {"mode": "runtime_context_required", "missing": "All host-stadium pool candidates and the required final count."},
    40: {"mode": "runtime_context_required", "missing": "The applicable league requirement and current-ability values for the full player population."},
    41: {"mode": "runtime_context_required", "missing": "The applicable league requirement and current-ability values for the full player population."},
    42: {"mode": "runtime_context_required", "missing": "Squad-selection eligibility, nation-rule support, and eligible player lists."},
    43: {"mode": "not_a_predicate", "missing": "This is a Check Stage Requirements entrypoint, not an individual data constraint."},
    44: {"mode": "exact_engine_rule_but_context_gated", "missing": "Whether division size actually changes in the target season and the active required_teams row; missing backup alone is not always an error."},
    45: {"mode": "runtime_context_required", "missing": "Imported real-life fixture dates plus the first generated scheduled fixture date (±2-day comparison)."},
    46: {"mode": "runtime_context_required", "missing": "Imported real-life fixture dates plus the last generated scheduled fixture date (±2-day comparison)."},
    47: {"mode": "runtime_context_required", "missing": "Reserve child competition stage creation state and whether max_games is unset."},
    48: {"mode": "runtime_context_required", "missing": "The ranking-level achievement row and resolution of its target stage reference."},
    49: {"mode": "separate_rule_group_validator", "missing": "The active stage rule object and required display/name reference."},
    50: {"mode": "runtime_context_required", "missing": "Stage-name aliases and the resolved slot-to-name map."},
    51: {"mode": "runtime_context_required", "missing": "Split-stage configuration, split positions, and actual group sizes."},
    52: {"mode": "runtime_context_required", "missing": "Promotion target competition and an existing upper-division relation."},
    53: {"mode": "runtime_context_required", "missing": "Cup entrants, round allocation constraints, and the generated draw plan."},
    54: {"mode": "runtime_context_required", "missing": "Fixture stage and all sub-league table definitions for the relevant group."},
    55: {"mode": "separate_rule_group_validator", "missing": "The rule-group squad-selection type field and its exact enum binding; DBC entity enum preflight does not parse rule-group XML."},
    56: {"mode": "separate_rule_group_validator", "missing": "Squad-number records and their team/type uniqueness constraints."},
    57: {"mode": "runtime_context_required", "missing": "Reserve competition type and the active domestic-division squad-selection configuration."},
    58: {"mode": "not_an_archive_rule", "missing": "This is a generic editor container bounds safety assertion, not a DBC/schema field predicate."},
    59: {"mode": "string_only_ui_context", "missing": "Test-runner database state and a recovered call chain; the string is outside the counted 59 and has no direct code xref in the original scan."},
}

ENGINE_RULES = [
    {
        "rule_id": "LEAGUE-REQ-BACKUP", "function": "sub_1408DDCC0", "va_range": "0x1408ddcc0-0x1408de313",
        "runtime_access": {"array_stride": 64, "field_offset": 50, "width_bits": 16, "condition": "word == 0xffff", "source_lines": "reports/editor_gen/b42_evidence/engine_decomp_1408ddcc0.c:222-226"},
        "schema_candidate": {"source_suffix": "advanced\\required teams.xml", "record_id": "rqtm", "parent_field": "required_teams", "field": "backup_teams"},
        "mapping_status": "high_confidence_cross_reference_not_proven_at_offset",
        "mapping_note": "The function's error text and condition agree with the master definition 'Fallback Number Of Teams'. The old engine report explicitly says the exact runtime-structure-offset-to-field mapping is not recovered. Preserve that limit; do not claim +0x32 is proven to be backup_teams.",
        "evidence": ["reports/strongai_rules/reports/ENGINE_RULES.md#LEAGUE-REQ-BACKUP", "reports/editor_gen/b42_evidence/engine_decomp_1408ddcc0.c:222-226", "reports/editor_gen/b42_evidence/engine_disassembly.txt#0x1408ddcc0"]
    },
    {
        "rule_id": "STAGE-DUP-INDEX", "function": "sub_140981550", "va_range": "0x140981550-0x140981f66",
        "runtime_access": {"candidate_stage_index_offset": 76, "array_slot": "stage_list[v47]", "predicate_vtable_offset": 640, "error_condition": "existing stage non-null and virtual predicate returns 0", "source_lines": "reports/editor_gen/b42_evidence/engine_decomp_140981550.c:339-371"},
        "schema_candidate": {"source_suffix": "advanced\\stage.xml", "record_id": "stag", "parent_field": None, "field": "index"},
        "mapping_status": "strong_l3_semantic_link_leaf_offset_not_serialization_proven",
        "mapping_note": "The runtime value is explicitly used as a stage-array index and the branch reports 'stage already found at index'; master defines advanced/stage.xml#stag.index (integer 0..30). The root record id stag is a FourCC; the leaf field is the XML key index, not a four-character database property. The +0x4c structure-to-XML-member link is semantic cross-evidence, not a recovered serializer map.",
        "evidence": ["reports/strongai_rules/reports/ENGINE_RULES.md#STAGE-DUP-INDEX", "reports/editor_gen/b42_evidence/engine_decomp_140981550.c:339-371", "reports/editor_gen/b42_evidence/engine_disassembly.txt#0x140981550", "reports/editor_schema/master.json#/rule_groups/advanced\\stage.xml#stag.index"]
    },
    {
        "rule_id": "REQ-STAGE-GAMES-RANGE", "function": "sub_140C68830", "va_range": "0x140c68830-0x140c6921a",
        "runtime_access": {"runtime_range_object_offsets": [7, 8], "checks": "computed actual min/max games against per-stage byte range; emits two date-independent errors", "source_lines": "reports/editor_gen/b42_evidence/engine_decomp_140c68830.c:121-128,138,269"},
        "schema_candidate": {"source_suffix": None, "record_id": None, "candidate_fields": ["advanced\\reserves.xml[0]/fields[10]/list_item_fields[41]/list_item_fields[1] (minimum_matches)", "advanced\\reserves.xml[0]/fields[10]/list_item_fields[41]/list_item_fields[2] (maximum_matches)"]},
        "mapping_status": "blocked_expected_range_xml_binding_not_recovered",
        "mapping_note": "master has Minimum/Maximum Games only under reserve_league_extra_league_games; there is no expected_minimum_games/expected_maximum_games field definition or code evidence binding those reserve fields to this LEAGUE_STAGE calculation. Do not substitute them. No FourCC leaf mapping exists in the rule-group schema.",
        "evidence": ["reports/strongai_rules/reports/ENGINE_RULES.md#REQ-STAGE-GAMES-RANGE", "reports/editor_gen/b42_evidence/engine_decomp_140c68830.c:121-128,138,269", "reports/editor_gen/b42_evidence/engine_disassembly.txt#0x140c68830"]
    },
    {
        "rule_id": "REQ-TEAMS-RANKING", "function": "sub_140934CF0", "va_range": "0x140934cf0-0x140935c27",
        "runtime_access": {"actual_team_vector_offsets": [1976, 1984], "ranking_resolver": "sub_14093B0C0 and sub_14093AE60 thunk -> 0x143881de0", "source_lines": "reports/editor_gen/b42_evidence/engine_decomp_140934cf0.c:136-176,617"},
        "schema_candidate": {"source_suffix": "advanced\\ranking level info.xml", "record_id": "rlvi", "parent_field": "ranking_level_info", "candidate_fields": ["number_teams", "count_teams_from_stage_1", "count_teams_from_stage_2", "count_teams_from_stage_3", "count_teams_from_stage_4", "count_teams_from_stage_5", "count_teams_from_stage_6", "main_stage_name", "sub_stage_name"]},
        "mapping_status": "partial_schema_candidate_runtime_member_not_pinned",
        "mapping_note": "master exposes a ranking_level_info row with No. Teams and stage-name/count fields; code proves ranking-row resolution and comparison with the actual competition team vector. It does not prove which row member/byte offset supplies the expected count. The 0x14093AE60 wrapper jumps into .reloc (0x143881de0), whose virtual filters are still opaque. Root id rlvi is a FourCC; leaf fields are long XML keys, not FourCC properties.",
        "evidence": ["reports/strongai_rules/reports/ENGINE_RULES.md#REQ-TEAMS-RANKING", "reports/editor_gen/b42_evidence/engine_decomp_140934cf0.c:136-176,617", "reports/editor_gen/b42_evidence/engine_decomp_14093b0c0.c:1-240", "reports/editor_gen/b42_evidence/engine_disassembly.txt#0x140934cf0"]
    },
    {
        "rule_id": "REQ-RANKING-STAGE-RESOLVE", "function": "sub_14093B0C0", "va_range": "0x14093b0c0-0x14093b675",
        "runtime_access": {"stage_array_offsets": [448, 456], "candidate_virtual_predicates": [312, 616, 624, 632, 656, 784, 808, 1064], "error_string_va": "0x1418f642f", "source_lines": "reports/editor_gen/b42_evidence/engine_decomp_14093b0c0.c:44-130"},
        "schema_candidate": {"source_suffix": "advanced\\ranking level info.xml", "record_id": "rlvi", "parent_field": "ranking_level_info", "candidate_fields": ["main_stage_name", "sub_stage_name", "competition", "requirements", "level"]},
        "mapping_status": "blocked_virtual_filters_and_row_member_selection",
        "mapping_note": "The resolver scans stage objects and reaches a no-stage error. The master fields are plausible selectors but the function's row-member-to-XML binding and per-stage virtual predicates are not recovered. No FourCC leaf mapping can be asserted.",
        "evidence": ["reports/strongai_rules/reports/ENGINE_RULES.md#REQ-RANKING-STAGE-RESOLVE", "reports/editor_gen/b42_evidence/engine_decomp_14093b0c0.c:44-130", "reports/editor_gen/b42_evidence/engine_disassembly.txt#0x14093b0c0"]
    },
]

PREFLIGHT_ORIGINS = {
    "PREFLIGHT-DUPLICATE-CHANGE": "Preflight's exact repeated-payload warning is a conservative tool heuristic. VA 0x141919356 has a string and an xref in the b39 census, but no recovered call chain tying that message to this exact tuple identity; the string-only candidate was explicitly outside the 59-row seed index.",
    "PREFLIGHT-DANGLING-REFERENCE": "Conditional schema-reference check; requires a caller-supplied complete ID index. The missing-competition string 0x141927101 is outside the 59 rows and does not prove the generic index policy.",
    "PREFLIGHT-DATE-START-AFTER-END": "Direct fixture-manager date-order diagnostic; implemented only when both date values exist as sortable decoded DBC changes. No opaque date decoding or schedule generation.",
    "PREFLIGHT-ENUM-OUT-OF-RANGE": "Schema enum membership check over changed database fields. Alternative-stadium type is a candidate overlap, but static type-to-Calt/cate binding remains cautious.",
    "PREFLIGHT-SSDS-ADD-FORBIDDEN": "Schema allow_add=false + decoded full-new-item shape. Related to the Ssds apply guard; old-snapshot matching remains a separate invariant.",
    "PREFLIGHT-DB-CHANGE-SHAPE": "Decoded DBC envelope/corpus contract with an IDA call-site; no one of the 59 rows states this same six-key structural check.",
    "PREFLIGHT-DB-CHANGE-LSOP-SHAPE": "LSOP executor branch semantics plus payload-shape policy. b39's 0..5 switch is static; several branches have no corpus examples, and it is not a rule-group assertion row.",
    "PREFLIGHT-DB-CHANGE-OPCODE-SHAPE": "ADDR/COPY/DELE handler payload policy. Static handler sites are direct, but no matching single candidate row among the 59 expresses these decoded envelope checks.",
    "PREFLIGHT-SCHEMA-VALUE-RANGE": "Tool-side master.json range policy; no independent editor.exe assertion VA. It is not the stadium league-requirement comparisons in rows 4-9.",
}


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _table_rows(text: str, start: str, end: str) -> list[dict[str, Any]]:
    i = text.index(start)
    j = text.index(end, i + len(start))
    rows: list[dict[str, Any]] = []
    for line in text[i:j].splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [part.strip() for part in stripped.strip("|").split("|")]
        if not cells or not cells[0].isdigit():
            continue
        if len(cells) < 6:
            raise ValueError(f"Unexpected candidate table row: {line}")
        rows.append({
            "candidate_number": int(cells[0]),
            "rule_name_and_type": cells[1],
            "static_va_evidence": cells[2],
            "schema_entity_field_mapping": cells[3],
            "trigger_timing": cells[4],
            "preflight_column_in_source": cells[5],
            "source_ref": f"reports/editor_schema/EDITOR_VALIDATION_FULL.md row #{cells[0]}",
        })
    return rows


def _field_def(schema: dict[str, Any], source_suffix: str, record_id: str,
               field_name: str, parent: str | None = None) -> dict[str, Any] | None:
    for source, records in schema.get("rule_groups", {}).items():
        if not source.replace("\\", "/").endswith(source_suffix.replace("\\", "/")):
            continue
        for record in records if isinstance(records, list) else []:
            if record.get("id") != record_id:
                continue
            fields = record.get("fields", [])
            if parent is not None:
                parent_def = next((f for f in fields if f.get("field") == parent), None)
                fields = parent_def.get("list_item_fields", []) if parent_def else []
            found = next((f for f in fields if f.get("field") == field_name), None)
            if found:
                return {"source": source, "record_id": record_id, "parent_field": parent,
                        "field_definition": found}
    return None


def _entity_list_item(schema: dict[str, Any], entity_file: str, list_field: str,
                      item_field: str) -> dict[str, Any] | None:
    for source, records in schema.get("entities", {}).items():
        if not source.replace("\\", "/").endswith(entity_file):
            continue
        for record in records:
            parent = next((f for f in record.get("fields", []) if f.get("field") == list_field), None)
            if parent:
                item = next((f for f in parent.get("list_item_fields", []) if f.get("field") == item_field), None)
                return {"entity_file": source, "record_id": record.get("id"),
                        "parent_field": parent, "field_definition": item}
    return None


def _candidate_assessment(candidate: dict[str, Any]) -> dict[str, Any]:
    number = candidate["candidate_number"]
    override = ASSESSMENT_OVERRIDES.get(number, {})
    if override:
        return {
            **override,
            "immediately_addable_to_current_dbc_preflight": False,
            "rationale": (f"Trigger: {candidate['trigger_timing']}. Source preflight coverage: "
                          f"{candidate['preflight_column_in_source']}. "
                          f"Missing input: {override['missing']}"),
        }
    return {
        "mode": "separate_contextual_validator_required",
        "immediately_addable_to_current_dbc_preflight": False,
        "missing": (f"The full input named by trigger '{candidate['trigger_timing']}' and schema mapping "
                    f"'{candidate['schema_entity_field_mapping']}'. The current tool receives decoded DBC "
                    "db_changes only; it cannot infer editor rule-group state or generated runtime objects."),
        "rationale": (f"No exact preflight predicate is mapped. Source column says "
                      f"'{candidate['preflight_column_in_source']}'. Treat as a separate/contextual check, "
                      "not a hard DBC-only rejection."),
    }


def _va_literals(text: str) -> list[str]:
    found = re.findall(r"0x[0-9a-fA-F]{7,16}", text)
    return list(dict.fromkeys(found))


def build_map(static_doc: Path, parity_path: Path, preflight_path: Path,
              schema_path: Path) -> dict[str, Any]:
    static_text = static_doc.read_text(encoding="utf-8")
    static_rows = _table_rows(static_text, "## 2. v4 已列 35 项", "## 3. v4 种子集中的 24 个漏项")
    static_rows += _table_rows(static_text, "## 3. v4 种子集中的 24 个漏项", "## 4. 预检实现和双向回归")
    static_rows.sort(key=lambda row: row["candidate_number"])
    if [row["candidate_number"] for row in static_rows] != list(range(1, 60)):
        raise ValueError(f"Expected candidate rows 1..59; got {len(static_rows)} rows")

    parity = _read_json(parity_path)
    preflight = parity.get("rules", [])
    if len(preflight) != 9:
        raise ValueError(f"Expected 9 preflight rule IDs; got {len(preflight)}")
    schema = _read_json(schema_path)
    by_id = {rule["rule_id"]: rule for rule in preflight}
    code_lines = preflight_path.read_text(encoding="utf-8").splitlines()
    if len(code_lines) < 610:
        raise ValueError("editor_preflight.py layout changed; update line references")

    candidates = []
    for row in static_rows:
        number = row["candidate_number"]
        row["evidence_va_literals"] = _va_literals(row["static_va_evidence"])
        row["assessment"] = _candidate_assessment(row)
        candidates.append(row)

    preflight_rules = []
    for rule in preflight:
        rule_id = rule["rule_id"]
        code = PREFLIGHT_CODE[rule_id]
        first, last = [int(x) for x in code["lines"].split(",")[0].split("-")]
        code_refs = [
            {"path": "scripts/editor_preflight.py", "start_line": first,
             "end_line": int(code["lines"].split(",")[0].split("-")[-1]), "scope": code["scope"]}
        ]
        if "," in code["lines"]:
            second = code["lines"].split(",", 1)[1]
            a, b = [int(x) for x in second.split("-")]
            code_refs.append({"path": "scripts/editor_preflight.py", "start_line": a,
                              "end_line": b, "scope": code["scope"]})
        preflight_rules.append({
            **rule,
            "source_origin": PREFLIGHT_ORIGINS[rule_id],
            "preflight_code_refs": code_refs,
            "source_ref": f"reports/editor_gen/validator_parity/RULE_PARITY.json#{rule_id}",
            "scope": "decoded DBC db_changes only; not a full editor rule-group/runtime simulator",
        })

    candidate_by_no = {row["candidate_number"]: row for row in candidates}
    matrix = []
    relation_counts: dict[str, int] = {}
    for number in range(1, 60):
        candidate = candidate_by_no[number]
        for rule in preflight_rules:
            rule_id = rule["rule_id"]
            override = PAIR_OVERRIDES.get((number, rule_id))
            if override:
                verdict, rationale = override
            else:
                assessment_mode = candidate["assessment"]["mode"]
                if assessment_mode in {"runtime_context_required", "conditional_with_base_database",
                                      "exact_engine_rule_but_context_gated", "blocked_semantics_unknown"}:
                    verdict = "unmappable_without_runtime_context"
                    rationale = f"No same predicate is established for this pair. Missing context: {candidate['assessment']['missing']}"
                elif assessment_mode in {"not_a_predicate", "not_a_rejection_rule", "not_an_archive_rule",
                                        "not_applicable_to_archive_preflight", "string_only_ui_context"}:
                    verdict = "different_source_domain_or_not_a_rule"
                    rationale = f"Static entry is not a corresponding decoded-DBC predicate. {candidate['assessment']['missing']}"
                else:
                    verdict = "no_direct_semantic_match"
                    rationale = (f"Static assertion '{candidate['rule_name_and_type']}' and preflight "
                                 f"'{rule['category']}' have no recovered identical invariant. "
                                 f"Candidate trigger: {candidate['trigger_timing']}; preflight scope: {rule['scope']}.")
            relation_counts[verdict] = relation_counts.get(verdict, 0) + 1
            matrix.append({
                "static_candidate_number": number,
                "preflight_rule_id": rule_id,
                "verdict": verdict,
                "rationale": rationale,
                "evidence_refs": {
                    "static": {"path": "reports/editor_schema/EDITOR_VALIDATION_FULL.md",
                               "row": number, "va_literals": candidate["evidence_va_literals"]},
                    "preflight": {"path": "scripts/editor_preflight.py",
                                  "code_lines": code["lines"],
                                  "parity_ref": rule["source_ref"],
                                  "evidence_va": rule["evidence_va"]},
                },
            })

    if len(matrix) != 531:
        raise ValueError(f"Expected 531 pairwise comparisons; got {len(matrix)}")

    exact_engine_duplicates = [
        {"static_candidate_number": n, "engine_rule_id": r,
         "reason": reason}
        for n, r, reason in (
            (18, "REQ-STAGE-GAMES-RANGE", "same actual minimum/maximum league games vs expected range assertion"),
            (19, "REQ-TEAMS-RANKING", "same ranking-derived expected team count vs actual competition team count assertion"),
            (44, "LEAGUE-REQ-BACKUP", "same changing-division fallback-team requirement"),
        )
    ]
    partial_engine_overlaps = [{
        "static_candidate_number": 14, "engine_rule_id": "STAGE-DUP-INDEX",
        "reason": "The static row reads as unconditional duplicate-index prohibition; engine check is gated by unresolved vtable+0x280 predicate, so keep as partial and do not deduplicate."
    }]
    partial_preflight_overlaps = [
        {"static_candidate_number": n, "preflight_rule_id": p,
         "reason": why}
        for (n, p), (verdict, why) in PAIR_OVERRIDES.items() if verdict == "partial_overlap"
    ]

    def schema_field(source_suffix: str, record_id: str, parent: str | None, field: str) -> Any:
        return _field_def(schema, source_suffix, record_id, field, parent)

    engine_rules = []
    for entry in ENGINE_RULES:
        item = dict(entry)
        candidate = item["schema_candidate"]
        if candidate.get("source_suffix") and candidate.get("field"):
            item["master_definition"] = schema_field(candidate["source_suffix"], candidate["record_id"],
                                                       candidate.get("parent_field"), candidate["field"])
            item["leaf_fourcc"] = None
            item["record_id_fourcc"] = candidate["record_id"]
        elif (candidate.get("candidate_fields") and candidate.get("source_suffix")
              and candidate.get("record_id")):
            item["master_definitions"] = [
                schema_field(candidate["source_suffix"], candidate["record_id"],
                             candidate.get("parent_field"), name)
                for name in candidate["candidate_fields"]
            ]
            item["leaf_fourcc"] = None
            item["record_id_fourcc"] = candidate["record_id"]
        else:
            item["master_definitions"] = [
                {"status": "unconfirmed_candidate_only", "path": path}
                for path in candidate.get("candidate_fields", [])
            ]
            item["leaf_fourcc"] = None
            item["record_id_fourcc"] = None
        engine_rules.append(item)

    entity_fourcc_examples = {
        "PREFLIGHT-ENUM-OUT-OF-RANGE": _entity_list_item(schema, "club.xml", "Calt", "cate"),
        "PREFLIGHT-DATE-START-AFTER-END": {
            "start": _entity_list_item(schema, "club.xml", "Calt", "stdt"),
            "end": _entity_list_item(schema, "club.xml", "Calt", "endt"),
        },
    }
    ssds = None
    for source, records in schema.get("entities", {}).items():
        if source.replace("\\", "/").endswith("stadium.xml"):
            for record in records:
                field = next((f for f in record.get("fields", []) if f.get("field") == "Ssds"), None)
                if field:
                    ssds = {"entity_file": source, "record_id": record.get("id"), "field_definition": field}
                    break
    entity_fourcc_examples["PREFLIGHT-SSDS-ADD-FORBIDDEN"] = ssds

    return {
        "schema_version": 2,
        "tool": "scripts/b42_validator_map.py",
        "evidence_level_policy": "L3 means static executable logic; no claim of runtime behavior or L4 acceptance.",
        "scope": {
            "static_candidate_count": 59,
            "preflight_rule_count": 9,
            "engine_rule_count": 5,
            "pairwise_static_preflight_comparison_count": len(matrix),
            "raw_source_entries": 73,
            "exact_engine_static_duplicates_removed": len(exact_engine_duplicates),
            "strict_source_entry_union_after_exact_dedup": 70,
            "partial_overlaps_are_not_deduplicated": True,
            "exact_engine_static_duplicates": exact_engine_duplicates,
            "partial_engine_overlaps": partial_engine_overlaps,
            "partial_preflight_overlaps": partial_preflight_overlaps,
            "not_a_mathematical_total_of_all_editor_assertions": True,
        },
        "sources": {
            "static_candidates": "reports/editor_schema/EDITOR_VALIDATION_FULL.md §2-3",
            "preflight_rule_ids_and_stages": "reports/editor_gen/validator_parity/RULE_PARITY.json",
            "preflight_implementation": "scripts/editor_preflight.py",
            "engine_rules": "reports/strongai_rules/reports/ENGINE_RULES.md",
            "master_schema": "reports/editor_schema/master.json",
            "l4_status": "0; task did not launch editor/game",
        },
        "preflight_rules": preflight_rules,
        "static_candidates": candidates,
        "pairwise_matrix": matrix,
        "pairwise_verdict_counts": relation_counts,
        "engine_rule_field_mappings": {
            "rule_group_fourcc_boundary": "master.json rule_groups has four-character root record IDs (e.g. rqtm/rlvi/stag), but leaf rule-group fields are long XML names (backup_teams/index/number_teams), not four-character DB property codes. A leaf FourCC is therefore null unless separately recovered; do not invent one.",
            "rules": engine_rules,
        },
        "entity_fourcc_preflight_bindings": entity_fourcc_examples,
    }


def _md(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def render_report(result: dict[str, Any]) -> str:
    lines = [
        "# 校验器规则映射对照 V2（b42）", "",
        "静态证据索引；不代表编辑器运行时验收。L3=exe 静态；L4 本工作区仍为 0。", "",
        "## 0. 计数和去重口径", "",
        "| 项 | 数量 | 口径 |", "|---|---:|---|",
        "| 静态候选 | 59 | 35 聚合项 + 24 漏项；不是全 exe 完备规则数 |",
        "| preflight | 9 | 当前 editor_preflight.py::RULES |",
        "| 独立引擎规则 | 5 | ENGINE_RULES.md 五条 |",
        "| 原始条目和 | 73 | 59+9+5 |",
        "| 精确重复 | 3 | 引擎 #18/#19/#44 与静态候选 #18/#19/#44 |",
        f"| 严格去重后来源条目并集 | **{result['scope']['strict_source_entry_union_after_exact_dedup']}** | 部分重合按两条保留 |",
        f"| 59×9 成对比较 | {len(result['pairwise_matrix'])} | 每对均含 verdict + 静态 VA + preflight 行号 |",
        f"| Pair verdict counts | {result['pairwise_verdict_counts']['unmappable_without_runtime_context']} context-blocked / {result['pairwise_verdict_counts']['partial_overlap']} partial / {result['pairwise_verdict_counts']['related_not_same']} related / {result['pairwise_verdict_counts']['no_direct_semantic_match']} no-direct / {result['pairwise_verdict_counts']['different_source_domain_or_not_a_rule']} other-domain | sum=531 |", "",
        "不把“相关主题”当重复项：#14 与 STAGE-DUP-INDEX 仅部分重合（引擎另有未解 vtable 谓词）；静态 #18/#19/#44 与三条引擎规则是精确同一断言；preflight 与静态候选有 #1/#29/#37 三处部分重合。70 是保守的来源条目并集，不是 editor.exe 的数学完备规则总数；59 也不是完备全集。", "",
        "## 1. 59 条静态候选逐条对照", "",
        "完整 531 行 pairwise 细节和证据对象在 `validator_rule_map.json`。无同一规则时仍逐 pair 标明不映射/上下文阻塞；下面每条同时给出落地可行性。", "",
        "| # | 静态候选 | 静态 VA | 与 preflight 的关系 | Verdict / 可实现性评估 |", "|---:|---|---|---|---|",
    ]
    pairs_by_candidate: dict[int, list[dict[str, Any]]] = {}
    for pair in result["pairwise_matrix"]:
        pairs_by_candidate.setdefault(pair["static_candidate_number"], []).append(pair)
    for row in result["static_candidates"]:
        number = row["candidate_number"]
        related = [p for p in pairs_by_candidate[number]
                   if p["verdict"] in {"partial_overlap", "related_not_same"}]
        labels = []
        for pair in related:
            title = "部分" if pair["verdict"] == "partial_overlap" else "相关非同一"
            labels.append(f"{title}: {pair['preflight_rule_id']}")
        engine_links = {
            14: "部分引擎重合: STAGE-DUP-INDEX",
            18: "精确引擎规则: REQ-STAGE-GAMES-RANGE",
            19: "精确引擎规则: REQ-TEAMS-RANKING",
            44: "精确引擎规则: LEAGUE-REQ-BACKUP",
        }
        if number in engine_links:
            labels.append(engine_links[number])
        relation = "; ".join(labels) if labels else "无同一/直接映射"
        assessment = row["assessment"]
        lines.append("| {} | {} | {} | {} | `{}`：{} |".format(
            number, _md(row["rule_name_and_type"]), _md(row["static_va_evidence"]),
            _md(relation), assessment["mode"], _md(assessment["missing"])))
    lines += [
        "", "## 2. 9 条 preflight 规则的来源和双向差集", "",
        "当前 preflight 输入范围是 decoded DBC `db_changes`；不含 rule-group XML、生成赛程、完整基础 DB 或编辑器 UI 状态。", "",
        "| preflight ID | stage / 等级 | 对应静态行 | VA / editor_preflight.py 行 | 来源与边界 |", "|---|---|---|---|---|",
    ]
    pair_by_rule: dict[str, list[dict[str, Any]]] = {}
    for pair in result["pairwise_matrix"]:
        pair_by_rule.setdefault(pair["preflight_rule_id"], []).append(pair)
    for rule in result["preflight_rules"]:
        links = [p for p in pair_by_rule[rule["rule_id"]]
                 if p["verdict"] in {"partial_overlap", "related_not_same"}]
        relation = ", ".join(f"#{p['static_candidate_number']} {p['verdict']}" for p in links) or "59 行均无同一断言"
        code = "; ".join(f"L{x['start_line']}-{x['end_line']}" for x in rule["preflight_code_refs"])
        vas = ", ".join(rule.get("evidence_va", []))
        lines.append("| `{}` | {} / {} | {} | `{}` / {} | {} |".format(
            rule["rule_id"], rule.get("editor_stage", "—"), rule.get("evidence_level", "—"),
            _md(relation), vas, code, _md(rule["source_origin"])))
    lines += [
        "", "### Preflight-only 来源", "",
        "- `DUPLICATE-CHANGE`: exact-payload warning 是工具侧保守启发；VA `0x141919356` 有字符串/xref census，但未恢复调用链证明编辑器以该 tuple identity 拒绝；该 string-only 种子原本不在 59 行中。",
        "- `DANGLING-REFERENCE`: 只有 caller 声明完整目标 ID 集才启用；missing-competition 字符串不等于通用 FK 策略。",
        "- `DB-CHANGE-SHAPE` / `LSOP-SHAPE` / `OPCODE-SHAPE`: DBC envelope 与执行器静态结构策略；相关 VA/调用点在 b39 文档/LSOP 报告，59 个规则候选里没有同一条业务断言。",
        "- `SCHEMA-VALUE-RANGE`: master.json 值域工具策略，无独立 editor.exe 拒绝 VA；不可把它等同 stadium league requirement 的 4–9 行。",
        "- 已核实的 entity 叶绑定（完整定义在 JSON `entity_fourcc_preflight_bindings`）：`club.Calt/cate` enum、`club.Calt/stdt` + `endt` date、`stad.Ssds` list（`allow_add=false`）。这些 schema/工具绑定不自动证明任何静态 candidate 使用相同字段语义。",
        "", "## 3. 五条引擎规则字段映射审计", "",
        "规则组 XML 与 DB entity 字段是两套 schema。规则组根记录有 4 字符 record id（rqtm/rlvi/stag），叶字段是 backup_teams/index/number_teams 等长 XML key；master.json 未给这些叶字段 DB-property FourCC。本报告将 leaf_fourcc 留空，不造码。", "",
        "| 引擎规则 | runtime 访问 | master.json 候选 | leaf FourCC | 结论 |", "|---|---|---|---|---|",
    ]
    for rule in result["engine_rule_field_mappings"]["rules"]:
        cand = rule["schema_candidate"]
        fields = cand.get("field") or ", ".join(cand.get("candidate_fields", []))
        path = f"{cand.get('record_id') or '未定'}.{cand.get('parent_field') + '.' if cand.get('parent_field') else ''}{fields}"
        lines.append("| `{}` | `{}`; {} | `{}` | — | `{}`：{} |".format(
            rule["rule_id"], rule["function"], _md(json.dumps(rule["runtime_access"], ensure_ascii=False)),
            _md(path), rule["mapping_status"], _md(rule["mapping_note"])))
    lines += [
        "", "L3 映射层级：3/5 条的 runtime 字段语义直接由反汇编钉住——LEAGUE-REQ-BACKUP 的 +0x32 16-bit fallback sentinel、STAGE-DUP-INDEX 的 +0x4c stage index、REQ-STAGE-GAMES-RANGE 的 +7/+8 声明 min/max games；其中 backup_teams 与 stag.index 有对应 master 候选，games-range 的 XML leaf 仍未恢复。其余两条已钉住 runtime vector/stage-array 访问，但 ranking row member 与 virtual selector 未恢复。严格的“runtime offset → XML leaf FourCC”口径 0/5：master 的规则组叶字段不是 FourCC，不能虚构映射。",
        "", "## 4. 指定字段/规则边界", "",
        "- **REQ-REALFIX-BEFORE/AFTER（静态 #45/#46，±2 天）**：`sub_1400A2E20` 比较导入 real-life fixture 与首/末生成日程日期；见 `b42_evidence/validator_clusters_disassembly.txt` 和 `reports/reverse_engineering/decompiled/function_1400a2e20.c`。master 有 Basic Stage dates / League first/last fixture date 等候选，但 VA 没把 runtime vector 绑定到某个 leaf；需要完整 real-life fixture list + generated schedule window。",
        "- **Cup Xmas（静态 #26）**：`sub_140BEC1E0` / error string `0x1418eeb83` 在运行时按 fixture date 判定；cup-round schema 提供轮次和 offset dates，不等于生成后的绝对 fixture date；缺 nation calendar + round/schedule context。",
        "- **Stage/Fate**：#14 候选 `advanced/stage.xml#stag.index`；#17 可见 schema 候选为 `advanced/stage teams.xml#Stea` 的 fate/top_position/bottom_position；vtable predicate 与 runtime item binding 未解。",
        "- **Squad**：#30/#55 指向 `advanced/fixture rules.xml#fxrl` / `squad selection rules.xml#sqsr` 长 XML 字段；不是 DBC FourCC。max-11/homegrown 还需完整 squad/roster/nation context。",
        "", "## 5. GUI standard tests 分派链", "",
        "```text",
        "sub_1400128A0 (UI command/event dispatch)",
        "  └─ call sub_14009CF00 @ 0x140013914",
        "       └─ DB-loaded gate: string 0x14190bfad / ref 0x14009cf3a",
        "sub_1400464A0 (standard-test setup)",
        "  ├─ no-leagues gate: 0x1418dce30 / 0x14004734a",
        "  ├─ 'Testing league requirements...': 0x14193ac05 / 0x140046bcb",
        "  └─ call sub_1400415A0 @ 0x140046bfb",
        "       └─ generic executor; downstream checks use subsystem functions/virtual callbacks",
        "```",
        "", "调用点/字符串链可静态定位，但不是一个覆盖全部 rule groups 的万能 Validator。没有恢复集中 rule-function pointer table；`Validating database` 精确字符串未找到。断言簇到子系统可定位，逐条从 `sub_1400415A0` 到业务断言的动态/虚调用边仍未闭合：", "",
        "| 簇 | 锚点 | 源码/子系统归属 | GUI reachability |", "|---|---|---|---|",
        "| Stadium / League Requirements | `0x1405c291c`, `0x140f98d00`, `0x14084aa47` | `comps_rule_groups` / stadium capacity | 测试家族已定位，单规则 edge 未恢复 |",
        "| Stage / games | `sub_140981550`, `sub_140c68830` | `code\\comp` stage / league_stage | runtime rule path，未证明逐条直达 |",
        "| Ranking / stage resolver | `sub_140934cf0`, `sub_14093b0c0` | `code\\comp\\actual_comp.cpp` | 多个 vtable predicates；无集中表 |",
        "| Cup / Xmas | `sub_140add34d`, `sub_140bec1e0` | `code\\comp\\cup_stage.cpp` / fixture setup | subsystem 定位，GUI edge 未证 |",
        "| Real-life fixture windows | `sub_1400a2e20` | `game_rule_group_manager` | 生成赛程上下文 |",
        "| Squad selection | `sub_140cc11d0`, `sub_1400ac12c` | squad / game rule manager | static cluster，统一 dispatch 未证 |",
        "",
        "`EDITOR_EXE_MAP.md` 的独立字符串/RTTI 统计提供 subsystem 归类（2,935 RTTI descriptors、243 `sicomps` 类型、55 条 competition/rule source-path records）；归属证据不等于 GUI 调用链。",
        "", "## 6. vtable+640（slot 80）负结果", "",
        "`sub_140981550` 在重复 index 分支经 `[vtable+0x280]` 调现有 stage 对象谓词；只有返回 0 才报错（字符串引用位于 `0x140981e38`，字符串 VA `0x1418d9bcc`）。因此重复 index 不是无条件唯一规则。",
        "已排除/未恢复路径：saved IDB 94,586 functions、7,042 names，名字扫描 `??_7`/vftable/vtable 命中 0；目标函数只有间接 virtual call，现有 direct xrefs 不能指到 slot 80 实现；未恢复类层级/vftable slot map。语义结论留空，不推断“虚拟阶段”等含义。",
        "", "## 7. b44 preflight 扩展建议", "",
        "| 优先级 | 建议 | 门槛/边界 |", "|---|---|---|",
        "| P0 | 当前不新增 DBC-only hard rules | 9 条覆盖现有可判定形状；未发现可安全新增的独立引擎 predicate |",
        "| P1 | base snapshot mismatch review | #1；须有 complete base DB + old snapshot |",
        "| P1 | dynamic required-teams backup review | #44；须先算跨季人数变化，缺 backup 单独不足以拒绝 |",
        "| P2 | 单独 rule-group XML cross-field validator | #15/#16/#27/#28/#47/#49/#55；不是现有 preflight 输入 |",
        "| P2 | generated schedule checks | #18/#26/#45/#46；需完整赛程、nation blackout、stage context |",
        "| P3 | stage duplicate index 只做 review | #14；vtable+640 未解，禁设 unconditional ERROR |",
        "| P3 | vers/opcode 细化 | #2；先还原版本位域/调用顺序，勿把 handler failure 推成编辑器校验 |",
        "", "结论：当前没有新的规则能在不扩充输入模型的情况下安全加入 decoded-DBC preflight；后续优先扩充数据适配器，不为数量升级 L1 heuristic。", "",
        "## 8. 重放", "",
        "```powershell",
        "py -V:3.12 -I scripts/b42_validator_map.py --help",
        "py -V:3.12 -I scripts/b42_validator_map.py",
        "py -V:3.12 -I scripts/editor_pe_disasm.py --pe input/editor.exe func 0x1408DDCC0 0x140981550 0x140C68830 0x140934CF0 0x14093B0C0",
        "```",
        "IDA pseudocode was generated from the saved IDB's worktree-local copy `tmp_b42/editor_merge_v2.i64`; replay details and output VA register are in `reports/qa/IDA_PROVENANCE.md §7`. No game/editor launch or process attach. L4=0.",
        ""
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build the 59-static x 9-preflight validator map, 531-pair matrix, and human-readable V2 report.",
        epilog="The output is a static evidence index, not a claim of editor runtime behavior or L4 acceptance.")
    parser.add_argument("--static-doc", type=Path, default=DEFAULT_STATIC,
                        help="59-row static candidate report (default: %(default)s)")
    parser.add_argument("--parity", type=Path, default=DEFAULT_PARITY,
                        help="machine-readable preflight rule list (default: %(default)s)")
    parser.add_argument("--preflight-code", type=Path, default=DEFAULT_PREFLIGHT,
                        help="preflight source whose line references are recorded (default: %(default)s)")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA,
                        help="master.json schema definitions (default: %(default)s)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help="write JSON inside the workspace (default: %(default)s)")
    parser.add_argument("--report", type=Path,
                        default=ROOT / "reports" / "editor_gen" / "VALIDATOR_PARITY_V2.md",
                        help="write Markdown report inside the workspace (default: %(default)s)")
    args = parser.parse_args()
    try:
        result = build_map(args.static_doc, args.parity, args.preflight_code, args.schema)
        output = args.output if args.output.is_absolute() else ROOT / args.output
        report = args.report if args.report.is_absolute() else ROOT / args.report
        output = output.resolve()
        report = report.resolve()
        if not output.is_relative_to(ROOT.resolve()) or not report.is_relative_to(ROOT.resolve()):
            print("error: --output and --report must stay inside the workspace", file=sys.stderr)
            return 2
        output.parent.mkdir(parents=True, exist_ok=True)
        report.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report.write_text(render_report(result), encoding="utf-8")
        print(f"static={len(result['static_candidates'])} preflight={len(result['preflight_rules'])} "
              f"pairs={len(result['pairwise_matrix'])} engine={len(result['engine_rule_field_mappings']['rules'])} "
              f"strict_union={result['scope']['strict_source_entry_union_after_exact_dedup']}")
        print(f"wrote {output.relative_to(ROOT)} and {report.relative_to(ROOT)}")
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
