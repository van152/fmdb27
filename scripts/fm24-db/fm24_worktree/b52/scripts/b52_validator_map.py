#!/usr/bin/env python3
"""Upgrade b42's validator index to a b52 L3 evidence-complete v3 map.

Run under Python 3.12 isolated mode. The v2 base is regenerated from the
tracked b42 builder inputs, then enriched with vtable, CRT-initializer triage,
dynamic rule-group field-code evidence, and bounded .reloc end-boundary reference triage. Rerunning works after the v3 map is built.

Examples:
  py -V:3.12 -I scripts/b52_validator_map.py --help
  py -V:3.12 -I scripts/b52_validator_map.py --selftest
  py -V:3.12 -I scripts/b52_validator_map.py --json
  py -V:3.12 -I scripts/b52_validator_map.py --dump REQ-RANKING-STAGE-RESOLVE
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "reports" / "editor_gen" / "validator_rule_map.json"
DEFAULT_REPORT = ROOT / "reports" / "editor_gen" / "VALIDATOR_PARITY_V3.md"
DEFAULT_VTABLE = ROOT / "reports" / "editor_gen" / "vtable_predicates.json"
DEFAULT_IDA = ROOT / "reports" / "editor_gen" / "b52_evidence" / "vtable_slot80_ida.json"
DEFAULT_RELOC = ROOT / "reports" / "editor_gen" / "b52_evidence" / "reloc_array_batch_0000.json"
DEFAULT_RELOC_BOUNDARY = ROOT / "reports" / "editor_gen" / "b52_evidence" / "reloc_end_boundary_refs.json"
DEFAULT_DEBUG96 = ROOT / "reports" / "editor_gen" / "b52_evidence" / "debug96_table_triage.json"
DEFAULT_DEBUG762 = ROOT / "reports" / "editor_gen" / "b52_evidence" / "debug762_crt_initializer.json"
DEFAULT_FIELD_METADATA = ROOT / "reports" / "editor_gen" / "b52_evidence" / "rule_group_field_metadata.json"


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _module_from_path(path: Path):
    spec = importlib.util.spec_from_file_location("b42_validator_map", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load builder module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _base_v2() -> dict[str, Any]:
    mod = _module_from_path(ROOT / "scripts" / "b42_validator_map.py")
    return mod.build_map(mod.DEFAULT_STATIC, mod.DEFAULT_PARITY, mod.DEFAULT_PREFLIGHT, mod.DEFAULT_SCHEMA)


def _inside_root(raw: str | None, default: Path) -> Path:
    path = Path(raw) if raw else default
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"output must stay inside worktree: {path}")
    return path


def build_v3(vtable_path: Path = DEFAULT_VTABLE, ida_path: Path = DEFAULT_IDA,
             reloc_path: Path = DEFAULT_RELOC, debug96_path: Path = DEFAULT_DEBUG96,
             field_metadata_path: Path = DEFAULT_FIELD_METADATA,
             debug762_path: Path = DEFAULT_DEBUG762,
             reloc_boundary_path: Path = DEFAULT_RELOC_BOUNDARY) -> dict[str, Any]:
    base = _base_v2()
    vtable = _load_json(vtable_path)
    ida = _load_json(ida_path)
    reloc = _load_json(reloc_path)
    debug96 = _load_json(debug96_path)
    field_metadata = _load_json(field_metadata_path)
    debug762 = _load_json(debug762_path)
    reloc_boundary = _load_json(reloc_boundary_path)
    if base.get("schema_version") != 2:
        raise ValueError("b42 builder did not produce schema v2")
    if vtable.get("evidence_level") != "L3":
        raise ValueError("vtable inventory is not marked L3")

    xrefs = vtable["evidence"]["validator_xref_alignments"]
    xref_by_static = {row["static_candidate_number"]: row for row in xrefs if row["static_candidate_number"] is not None}
    for candidate in base["static_candidates"]:
        if candidate["candidate_number"] == 14:
            candidate["assessment"] = {
                "mode": "conditional_stage_virtual_predicate_mapped",
                "immediately_addable_to_current_dbc_preflight": False,
                "missing": "The complete stage array and runtime class identity are not present in decoded DBC input; preserve review-only behavior for archive preflight.",
                "rationale": "L3 vftable mapping shows slot +640 returns true for VIRTUAL_*_STAGE and false for the enumerated non-virtual stage classes; duplicate-index rejection is conditional, not unconditional.",
            }
        if candidate["candidate_number"] in xref_by_static:
            candidate["v3_error_string_xref"] = xref_by_static[candidate["candidate_number"]]

    for pair in base["pairwise_matrix"]:
        if pair["static_candidate_number"] == 14:
            pair["rationale"] = (
                "No same predicate is established for this pair. L3 resolves stage slot +640 as a conditional "
                "virtual-type predicate (3 VIRTUAL_*_STAGE true, 9 nonvirtual stage classes false); the "
                "preflight sees DBC changes only and lacks the full runtime stage array/class identity. "
                "Therefore no pairwise overlap is established, and duplicate-index is not unconditional."
            )
            pair["evidence_refs"]["vtable_predicate"] = "reports/editor_gen/vtable_predicates.json#/evidence/stage_duplicate_index"

    engine_rules = base["engine_rule_field_mappings"]["rules"]
    by_rule = {row["rule_id"]: row for row in engine_rules}

    stage_dup = by_rule["STAGE-DUP-INDEX"]
    stage_dup["mapping_status"] = "l3_conditional_virtual_predicate_mapped_leaf_fourcc_not_applicable"
    stage_dup["runtime_predicate_mapping"] = {
        "vtable_byte_offset": 640,
        "slot": 80,
        "stage_vftable_count": vtable["census"]["stage_class_vftables_with_slot80"],
        "return_true_virtual_stage_count": vtable["census"]["stage_class_slot80_true_count"],
        "return_false_nonvirtual_stage_count": vtable["census"]["stage_class_slot80_false_count"],
        "true_stub_va": "0x1400015e0",
        "false_stub_va": "0x1400015b0",
        "error_string_va": "0x1418d9bcc",
        "evidence_refs": [
            "reports/editor_gen/b42_evidence/engine_decomp_140981550.c:339-371",
            "reports/editor_gen/vtable_predicates.json#/evidence/stage_duplicate_index",
            "reports/editor_gen/b52_evidence/vtable_slot80_ida.json#/records",
        ],
    }
    stage_dup["leaf_fourcc"] = None
    stage_dup["mapping_note"] = (
        "The exact virtual predicate shape is recovered: slot 80 returns true for VIRTUAL_CUP_STAGE, "
        "VIRTUAL_LEAGUE_STAGE, and VIRTUAL_GROUP_STAGE, and false for nine enumerated non-virtual stage "
        "classes. sub_140981550 emits the duplicate-index error only when this predicate returns false. "
        "This is conditional uniqueness, not an unconditional rule. The rule-group leaf index is not a DB "
        "property FourCC; do not invent one."
    )

    teams = by_rule["REQ-TEAMS-RANKING"]
    teams["mapping_status"] = "l3_dynamic_rule_field_codes_and_semantics_mapped_fixed_member_offset_not_applicable"
    teams["leaf_fourcc"] = None
    teams["field_metadata_crosswalk"] = field_metadata["rule_crosswalk"]["REQ-TEAMS-RANKING"]
    teams["v3_field_chain"] = {
        "actual_team_vector_begin_offset": 1976,
        "actual_team_vector_end_offset": 1984,
        "actual_team_count_local": "v9/v112",
        "ranking_level_loop_count_local": "(char)v109",
        "ranking_count_sum_local": "v13/v111, sum of per-level v115 returned by sub_14093AE60 -> sub_143881DE0",
        "comparison": "ranking count sum == actual team vector count; mismatch formats 0x14193d710",
        "resolver_thunk_va": "0x14093ae60",
        "resolver_body_va": "0x143881de0",
        "stage_virtual_result_method_byte_offset": 312,
        "comparison_message_va": "0x14193d710",
        "comparison_message": "Number of teams in competition ([%number#1]) doesn't match expected number of teams from rankings ([%number#2])",
        "additional_inline_diagnostic": "ranking level is wrong",
        "rule_group_field_vector": {
            "lookup_thunk_va": field_metadata["runtime_field_vector"]["lookup_thunk_va"],
            "lookup_body_va": field_metadata["runtime_field_vector"]["lookup_body_va"],
            "entry_stride_bytes": field_metadata["runtime_field_vector"]["entry_stride_bytes"],
            "key_u32_offset": field_metadata["runtime_field_vector"]["metadata_key_u32_offset"],
            "value_wrapper_pointer_offset": field_metadata["runtime_field_vector"]["value_wrapper_pointer_offset"],
            "field_codes_used": ["ntms", "cts1", "cts2", "cts3", "cts4", "cts5", "cts6"],
            "semantics": "ntms supplies the explicit count candidate; valid ctsN selectors resolve stage-array entries and stage +392 count results, which are accumulated before comparison",
            "fixed_per_member_struct_offset": None,
        },
        "evidence_refs": [
            "reports/editor_gen/b42_evidence/engine_decomp_140934cf0.c:136-176,617",
            "reports/editor_gen/b52_evidence/engine_decomp_14093d3e0.c:599-677,1051-1316",
            "reports/editor_gen/b52_evidence/engine_decomp_143881de0.c",
            "reports/editor_gen/b52_evidence/rule_group_field_metadata.json#/rule_crosswalk/REQ-TEAMS-RANKING",
            "reports/editor_gen/b52_evidence/rule_group_field_lookup_ida.json#/records/0x143886870",
            "reports/editor_gen/b52_evidence/vtable_slot80_ida.json#/records/0x143881de0",
        ],
    }
    teams["strict_mapping_negative"] = {
        "runtime_member_to_master_leaf": "L3 metadata-key lookup and semantic path mapped; fixed per-member C++ offset is not applicable to the dynamic field vector",
        "candidate_master_leaves": [
            "rlvi.ranking_level_info.number_teams",
            "rlvi.ranking_level_info.count_teams_from_stage_1..count_teams_from_stage_6",
        ],
        "metadata_field_codes": {"number_teams": "ntms", **{f"count_teams_from_stage_{n}": f"cts{n}" for n in range(1, 7)}},
        "dynamic_entry_layout": {"stride": 16, "key_offset": 0, "value_wrapper_pointer_offset": 8},
        "leaf_fourcc": None,
        "reason": "The runtime evaluator iterates a dynamic 16-byte key/value vector, rather than reading a fixed rlvi member offset. Metadata keys and their semantics are mapped, but they are rule-group field tags, not DB PROPERTY_MAP leaf properties; retain leaf_fourcc=null.",
    }
    teams["mapping_note"] = (
        "L3 now maps rlvi.number_teams -> ntms and count_teams_from_stage_1..6 -> cts1..cts6, including "
        "direct use by sub_14093D3E0. The generic runtime field vector has key at +0, value wrapper at +8, "
        "and 16-byte stride; cts selectors resolve stage counts which feed the actual-team comparison. A fixed "
        "per-member C++ offset does not exist in this dynamic representation, and leaf_fourcc remains null "
        "because these are rule-group metadata tags, not DB properties."
    )

    resolve = by_rule["REQ-RANKING-STAGE-RESOLVE"]
    resolve["mapping_status"] = "l3_dynamic_stage_field_codes_mapped_fixed_member_offset_not_applicable"
    resolve["leaf_fourcc"] = None
    resolve["field_metadata_crosswalk"] = field_metadata["rule_crosswalk"]["REQ-RANKING-STAGE-RESOLVE"]
    resolve["v3_selector_census"] = {
        "stage_array_begin_offset": 448,
        "stage_array_end_offset": 456,
        "virtual_method_byte_offsets": vtable["evidence"]["ranking_stage_resolver_virtual_offsets"],
        "stage_class_vftable_count": len({row["vtable_va"] for row in vtable["evidence"]["ranking_stage_resolver_selector_rows"]}),
        "stage_class_method_pointer_rows": len(vtable["evidence"]["ranking_stage_resolver_selector_rows"]),
        "new_error_string_va": "0x1418f86af",
        "new_error_string": "Competition is using wrong stage for ranking level info",
        "error_code_ref_va": "0x14093e132",
        "error_helper_call_va": "0x14093e143",
        "other_static_candidate": "STAGE-ACH-NO-STAGE (#48), string 0x1418e14ba at code ref 0x14093e3ad",
        "mapped_static_candidate": "STAGE-NAME-MISS (#49), via CUP_STAGE slot +312 and string 0x14190cb7e",
        "evidence_refs": [
            "reports/editor_gen/b42_evidence/engine_decomp_14093b0c0.c:44-130",
            "reports/editor_gen/b52_evidence/engine_decomp_14093d3e0.c:599-855,927-954",
            "reports/editor_gen/b52_evidence/rule_group_field_metadata.json#/rule_crosswalk/REQ-RANKING-STAGE-RESOLVE",
            "reports/editor_gen/b52_evidence/rule_group_field_lookup_ida.json#/records/0x143886870",
            "reports/editor_gen/vtable_predicates.json#/evidence/ranking_stage_resolver_selector_rows",
            "reports/editor_gen/b52_evidence/virtual_method_thunks.txt",
        ],
    }
    resolve["strict_mapping_negative"] = {
        "candidate_master_leaves": [
            "rlvi.ranking_level_info.main_stage_name",
            "rlvi.ranking_level_info.sub_stage_name",
            "rlvi.ranking_level_info.competition",
            "rlvi.ranking_level_info.requirements",
            "rlvi.ranking_level_info.level",
        ],
        "metadata_field_codes": {"level": "levl", "competition": "comp", "main_stage_name": "mnsn", "sub_stage_name": "sbsn", "requirements": "strq"},
        "dynamic_entry_layout": {"stride": 16, "key_offset": 0, "value_wrapper_pointer_offset": 8},
        "leaf_fourcc": None,
        "reason": "sub_14093D3E0 directly consumes the matching dynamic field keys, including mnsn/sbsn name resolution. The remaining offset boundary is a fixed per-member C++ offset, which is not applicable to the runtime key/value vector; these tags are not DB PROPERTY_MAP leaf properties.",
    }
    resolve["mapping_note"] = (
        "L3 now directly maps level/competition/main_stage_name/sub_stage_name/requirements to levl/comp/mnsn/sbsn/strq, "
        "and sub_14093D3E0 consumes those keys, resolving the main/sub stage values. The separate RTTI selector "
        "census remains complete. Runtime storage is a dynamic key/value vector (key +0, value +8, stride 16), "
        "so no fixed per-member C++ offset applies; leaf_fourcc remains null under the DB-property-only meaning."
    )

    base["schema_version"] = 3
    base["tool"] = "scripts/b52_validator_map.py"
    base["v3_scope"] = {
        "static_candidate_count": 59,
        "preflight_rule_count": 9,
        "engine_rule_count": 5,
        "pairwise_static_preflight_comparison_count": len(base["pairwise_matrix"]),
        "static_candidates_with_disposition": sum(bool(row.get("assessment")) for row in base["static_candidates"]),
        "preflight_rules_with_disposition": sum(bool(row.get("source_ref") and row.get("evidence_va")) for row in base["preflight_rules"]),
        "all_59_static_and_9_preflight_items_have_conclusion": (
            len(base["static_candidates"]) == 59
            and all(bool(row.get("assessment")) for row in base["static_candidates"])
            and len(base["preflight_rules"]) == 9
            and all(bool(row.get("source_ref") and row.get("evidence_va")) for row in base["preflight_rules"])
            and all(bool(row.get("verdict") and row.get("rationale") and row.get("evidence_refs")) for row in base["pairwise_matrix"])
        ),
        "vtable_rtti_address_points": vtable["census"]["rtti_vftable_address_points"],
        "vtable_slot80_rows": vtable["census"]["vftables_with_slot80"],
        "stage_slot80_rows": vtable["census"]["stage_class_vftables_with_slot80"],
        "requested_640_validator_predicate_set_identified": False,
        "untyped_pointer_run_negative_candidates": [
            {"start_va": hex(run["start_va"]), "pointer_count": run["pointer_count"],
             "unique_target_count": run["unique_target_count"],
             "all_entries_have_negative_reason": all(bool(entry.get("negative_reason")) for entry in run["entries"])}
            for run in vtable["evidence"]["untyped_code_pointer_run_candidates"]
        ],
        "untyped_reloc_pointer_array_candidates": len(reloc["arrays"]),
        "untyped_reloc_pointer_count": reloc["census"]["untyped_pointer_entries"],
        "reloc_exact_ida_function_starts": reloc["census"]["unique_exact_ida_function_starts"],
        "reloc_batch0_function_count": reloc["census"]["batch_function_count"],
        "reloc_batch0_hexrays_success": reloc["census"]["batch_decompiled_count"],
        "reloc_batch0_error_helper_calls": reloc["census"]["batch_error_helper_call_count"],
        "reloc_arrays_proven_to_be_validators": False,
        "reloc_end_boundary_rip_relative_reference_count": reloc_boundary["reference_count"],
        "reloc_end_boundary_reference_scan_method": reloc_boundary["scan_method"],
        "reloc_end_boundary_refs_establish_array_identity": False,
        "debug96_pointer_count": debug96["table"]["pointer_count"],
        "debug96_unique_targets": debug96["table"]["unique_target_count"],
        "debug96_direct_float_narrowing_adapter_count": len(debug96["direct_float_narrowing_adapters"]),
        "debug96_direct_float_narrowing_store_widths": [row["output_store_width_bits"] for row in debug96["direct_float_narrowing_adapters"]],
        "debug96_tail_jump_wrappers": debug96["census"]["tail_jump_wrappers"],
        "debug96_tail_jump_destinations": debug96["ida"]["census"]["tail_jump_destinations"],
        "debug96_decompiled_destinations": debug96["ida"]["census"]["decompiled"],
        "debug96_numeric_conversion_helper_refs": debug96["ida"]["census"]["numeric_conversion_helper_references"],
        "debug96_numeric_helper_floor_like_identified": (
            debug96["numeric_conversion_helper_semantics"]["implementation_hexrays_status"] == "decompiled"
            and all(debug96["numeric_conversion_helper_semantics"]["hexrays_shape_checks"].values())
            and debug96["numeric_conversion_helper_semantics"]["constants"]["one_float"]["value"] == 1.0
        ),
        "debug96_table_level_use_recovered": False,
        "debug96_cell_address_qword_scan_count": len(debug96["cell_address_qword_reference_searches"]),
        "debug96_cell_address_qword_reference_hits": sum(row["count"] for row in debug96["cell_address_qword_reference_searches"]),
        "debug96_fixed_size_memcpy_wrapper_count": len(debug96["fixed_size_memcpy_adapter_semantics"]["fixed_size_wrappers"]),
        "debug96_fixed_size_memcpy_sizes": [row["copy_size_bytes"] for row in debug96["fixed_size_memcpy_adapter_semantics"]["fixed_size_wrappers"]],
        "debug96_candidate_index80_memcpy_size": debug96["fixed_size_memcpy_adapter_semantics"]["slot80_candidate"]["copy_size_bytes"],
        "debug96_candidate_index80_is_validator": debug96["fixed_size_memcpy_adapter_semantics"]["slot80_candidate"]["validator_predicate_identity_established"],
        "debug96_error_helper_calls": debug96["ida"]["census"]["error_helper_calls"],
        "debug96_validator_identity_established": False,
        "debug762_initializer_pointer_count": debug762["main_initializer_array"]["pointer_count"],
        "debug762_initializer_unique_targets": debug762["main_initializer_array"]["unique_target_count"],
        "debug762_initializer_tail_jump_wrappers": debug762["main_initializer_array"]["tail_jump_wrapper_count"],
        "debug762_crt_initializer_identity_established": debug762["verdict"] == "crt_dynamic_initializer_array_not_validator_predicate",
        "debug762_validator_identity_established": False,
        "debug762_global_direct_crt_callsite_count": debug762["global_crt_reference_census"]["direct_reference_count"],
        "debug762_global_crt_iat_reference_count": debug762["global_crt_reference_census"]["iat_reference_count"],
        "debug762_global_direct_calls_only_startup": debug762["global_crt_reference_census"]["direct_references_all_owned_by_startup_function"],
        "rule_group_field_registration_count": field_metadata["metadata_registry"]["field_registration_call_count"],
        "rlvi_dynamic_field_codes_mapped": len({member["field_name"] for rule in field_metadata["rule_crosswalk"].values() for member in rule["members"]}),
        "rule_group_runtime_field_vector_stride": field_metadata["runtime_field_vector"]["entry_stride_bytes"],
        "ranking_rule_field_semantics_mapped_at_l3": True,
        "ranking_rule_fixed_member_offsets_applicable": False,
        "l4_status": "0; static reverse engineering only",
        "interpretation": "build-time static reference, not validator capability progress or runtime acceptance",
    }
    base["sources"]["vtable_predicates"] = "reports/editor_gen/vtable_predicates.json"
    base["sources"]["vtable_hexrays_batch"] = "reports/editor_gen/b52_evidence/vtable_slot80_ida.json"
    base["sources"]["vtable_thunk_disassembly"] = "reports/editor_gen/b52_evidence/virtual_method_thunks.txt"
    base["sources"]["untyped_reloc_array_batch0"] = "reports/editor_gen/b52_evidence/reloc_array_batch_0000.json"
    base["sources"]["reloc_end_boundary_refs"] = "reports/editor_gen/b52_evidence/reloc_end_boundary_refs.json"
    base["sources"]["untyped_debug96_table_triage"] = "reports/editor_gen/b52_evidence/debug96_table_triage.json"
    base["sources"]["debug762_crt_initializer"] = "reports/editor_gen/b52_evidence/debug762_crt_initializer.json"
    base["sources"]["rule_group_field_metadata"] = "reports/editor_gen/b52_evidence/rule_group_field_metadata.json"
    base["v3_crosswalk"] = {
        "static_error_string_xrefs": xrefs,
        "reloc_end_boundary_refs": {
            "arrays": reloc_boundary["arrays"],
            "rip_relative_code_references": reloc_boundary["rip_relative_code_references"],
            "literal_qword_searches": reloc_boundary["literal_qword_searches"],
            "interpretation": reloc_boundary["interpretation"],
            "l4_status": reloc_boundary["l4_status"],
        },
        "untyped_debug96_table_triage": {
            "table": {k: debug96["table"][k] for k in ("start_va", "end_va_exclusive", "pointer_count", "unique_target_count", "section", "section_characteristics", "section_executable", "has_rtti_col")},
            "static_census": debug96["census"],
            "ida_census": debug96["ida"]["census"],
            "numeric_conversion_helper_semantics": {
                "wrapper_va": debug96["numeric_conversion_helper_semantics"]["wrapper_va"],
                "implementation_va": debug96["numeric_conversion_helper_semantics"]["implementation_va"],
                "behavior": debug96["numeric_conversion_helper_semantics"]["behavior"],
                "constants": debug96["numeric_conversion_helper_semantics"]["constants"],
                "destination_function_references": debug96["numeric_conversion_helper_semantics"]["numeric_conversion_destination_functions_using_thunk"],
                "validator_identity_established": debug96["numeric_conversion_helper_semantics"]["validator_identity_established"],
                "table_level_use_still_unrecovered": debug96["numeric_conversion_helper_semantics"]["table_level_use_still_unrecovered"],
            },
            "direct_float_narrowing_adapters": debug96["direct_float_narrowing_adapters"],
            "fixed_size_memcpy_adapter_semantics": debug96["fixed_size_memcpy_adapter_semantics"],
            "rip_relative_ref_count": len(debug96["rip_relative_refs_into_table"]),
            "literal_qword_reference_counts": {row["label"]: row["count"] for row in debug96["literal_qword_searches"]},
            "cell_address_qword_reference_scan": {
                "cell_count": len(debug96["cell_address_qword_reference_searches"]),
                "hit_count": sum(row["count"] for row in debug96["cell_address_qword_reference_searches"]),
            },
            "status": "untyped_callback_or_field_transform_candidate_not_validator_predicate",
        },
        "debug762_crt_initializer": {
            "crt_import_thunks": debug762["crt_import_thunks"],
            "initializer_function": debug762["initializer_function"],
            "debug_section": debug762["debug_section"],
            "main_initializer_array": {k: debug762["main_initializer_array"][k] for k in ("crt_range_begin_va", "first_pointer_va", "end_exclusive_va", "pointer_count", "unique_target_count", "tail_jump_wrapper_count", "unique_tail_jump_destination_count", "target_section_counts", "tail_jump_destination_sections", "all_entries_are_pointer_values_in_rdata")},
            "preinitializer_array": debug762["preinitializer_array"],
            "global_crt_reference_census": debug762["global_crt_reference_census"],
            "verdict": debug762["verdict"],
            "l4_status": debug762["l4_status"],
        },
        "rule_group_field_metadata": {
            "initializer_va": field_metadata["metadata_registry"]["initializer_va"],
            "registration_helper_va": field_metadata["metadata_registry"]["registration_helper_va"],
            "registration_count": field_metadata["metadata_registry"]["field_registration_call_count"],
            "runtime_field_vector": field_metadata["runtime_field_vector"],
            "rule_crosswalk": field_metadata["rule_crosswalk"],
            "mapping_boundary": field_metadata["mapping_boundary"],
        },
        "untyped_reloc_array_triage": {
            "arrays": [{k: row[k] for k in ("name", "start_va", "end_va_exclusive", "pointer_count", "unique_target_count", "ida_function_owner_pointer_count", "exact_ida_function_start_pointer_count", "error_helper_owner_pointer_count", "slot80_target_va")} for row in reloc["arrays"]],
            "function_batch": {k: reloc["census"][k] for k in ("batch_index", "batch_size", "batch_function_count", "batch_decompiled_count", "batch_error_helper_call_count")},
            "status": "untyped_candidate_only_not_promoted_to_validator_predicates",
        },
        "engine_rule_updates": [
            "STAGE-DUP-INDEX: slot-80 conditional class predicate mapped; no unconditional uniqueness claim",
            "REQ-TEAMS-RANKING: ntms and cts1..cts6 metadata keys, dynamic entry layout, and team-count semantics mapped; fixed member offset not applicable",
            "REQ-RANKING-STAGE-RESOLVE: levl/comp/mnsn/sbsn/strq metadata keys and stage-name resolution mapped; fixed member offset not applicable",
        ],
    }
    base["evidence_level_policy"] = (
        "L3 means static executable/RTTI/Hex-Rays evidence. No runtime behavior or L4 acceptance claim; "
        "all assertions remain build-time static references."
    )
    return base


def render_report(data: dict[str, Any]) -> str:
    counts = data["pairwise_verdict_counts"]
    lines = [
        "# 校验器规则映射对照 V3（b52）", "",
        "构建期静态参考台账；L3=exe/RTTI/Hex-Rays 静态证据，L4=0。本文不表示验证器能力进度，也不表示编辑器运行时通过。", "",
        "## 完备性口径", "",
        "| 来源 | 条目 | 逐项结论 | 备注 |", "|---|---:|---|---|",
        "| 静态断言候选 | 59 | 59/59 | 来源仍不是 editor.exe 全校验规则全集 |",
        "| 当前 preflight | 9 | 9/9 | decoded DBC 输入子集 |",
        f"| 交叉映射 | {len(data['pairwise_matrix'])} | 每对有 verdict/rationale/evidence VA | 59×9 |",
        "| 独立引擎规则 | 5 | 5/5 | 两条 ranking 已映射动态字段码与语义；固定成员偏移不适用 |", "",
        f"Pair verdict counts: {counts.get('unmappable_without_runtime_context', 0)} context-blocked / "
        f"{counts.get('partial_overlap', 0)} partial / {counts.get('related_not_same', 0)} related / "
        f"{counts.get('no_direct_semantic_match', 0)} no-direct / "
        f"{counts.get('different_source_domain_or_not_a_rule', 0)} other-domain。", "",
        "## b52 新增 L3 映射", "",
        "- `STAGE-DUP-INDEX`：`sub_140981550` 的 vtable byte offset +640 / slot 80 映射到 stage-class vftables。12 个 stage vtable address point 中 3 个 `VIRTUAL_*_STAGE` 返回 true、9 个非虚拟 stage 返回 false；只有返回 false 才走 duplicate-index 错误。#14 仍不得写成无条件 ERROR。",
        "- `STAGE-NAME-MISS`（#49）：`CUP_STAGE` vtable +312 目标 `sub_140AB5390` 引用字符串 `0x14190cb7e`，代码引用 `0x140ab5a06`，构造调用 `0x140ab5a18`。",
        "- `STAGE-ACH-NO-STAGE`（#48）：`sub_14093D3E0` 字符串 `0x1418e14ba` → code ref `0x14093e3ad` / helper call `0x14093e3be`。",
        "- 新字符串候选 `0x1418f86af`（“Competition is using wrong stage for ranking level info”）在 `sub_14093D3E0`，code ref `0x14093e132`，helper call `0x14093e143`；未塞进既有 59 项，因为它不在 seed 行。",
        "- 规则组字段注册初始化 `sub_140F968A0` 的 1,236 个 `sub_14080D1A0` 调用已恢复 XML 字段名→metadata FourCC；`sub_14093D3E0` 直接消费相关键。运行时是 16-byte 动态条目（key +0、value wrapper +8），不是固定 `rlvi` C++ 成员偏移。",
        "- `.debug` run B 的 762-entry table 已由 IAT 与调用界限识别为 CRT `_initterm` 初始化回调数组；相邻 4-entry 范围交给 `_initterm_e`。全可执行段线性扫描仅找到这两处 direct CRT callsite，均在 startup function 中；该 run 不是 validator predicates。", "",
        "## 五条引擎规则字段审计", "",
        "| Rule | v3 结论 | 严格 leaf FourCC |", "|---|---|---|",
    ]
    for rule in data["engine_rule_field_mappings"]["rules"]:
        fourcc = rule.get("leaf_fourcc") or "null"
        lines.append(f"| `{rule['rule_id']}` | `{rule['mapping_status']}` | `{fourcc}` |")
    lines += [
        "", "### 两条 ranking 规则的字段映射与剩余边界", "",
        "- `REQ-TEAMS-RANKING`：`number_teams→ntms`，`count_teams_from_stage_1..6→cts1..cts6`。`sub_14093D3E0` 按这些键取值；ctsN wrapper `+64` 选 stage array 项，再调用 stage `+392` 取得 count 并累加，外层与 actual team vector `[a3+1976,a3+1984)` 比较。动态 entry 结构为 stride 16、key `+0`、value wrapper `+8`。",
        "- `REQ-RANKING-STAGE-RESOLVE`：`level→levl`、`competition→comp`、`main_stage_name→mnsn`、`sub_stage_name→sbsn`、`requirements→strq`；`sub_14093D3E0` 直接消费对应键并解析主/子 stage 名。stage array `[a1+448,a1+456)` 与 8 个 virtual selector census 仍是独立补充证据。",
        "- 现在已映射动态字段键、字段语义及运行时查找结构；固定 `rlvi` 成员偏移不适用于这种 key/value vector。这些 metadata FourCC 不是 DB `PROPERTY_MAP` 叶属性码，因此严格 `leaf_fourcc=null` 保留；L4=0。", "",
        "## 640 计数的 source mismatch", "",
        f"PE RTTI 扫描得到 {data['v3_scope']['vtable_rtti_address_points']} 个 COL-backed vftable address point；{data['v3_scope']['vtable_slot80_rows']} 个存在 slot 80，其中 {data['v3_scope']['stage_slot80_rows']} 个为 stage-family。任务书预期的 640 个 predicate 集合未在证据源中识别。",
        f"另有 4 个 executable-address runs（96/762 个 .debug qword，1605/1650 个 .reloc qword，共 {sum(row['pointer_count'] for row in data['v3_scope']['untyped_pointer_run_negative_candidates'])} 项）。96 项 .debug run 仍是无 validator identity 的 field-transform/callback 候选；{data['v3_scope']['debug96_numeric_conversion_helper_refs']}/{data['v3_scope']['debug96_decompiled_destinations']} 个反编译 destination 使用 floor-like numeric helper（低 32-bit float lane，ABI/input 类型不独立定论），0 项直接调用 error helper；全 {data['v3_scope']['debug96_cell_address_qword_scan_count']} 个 cell VA 的 qword literal scan 命中 {data['v3_scope']['debug96_cell_address_qword_reference_hits']} 次；run A 另有两个直接 `cvttss2si` adapter（float32→signed integer 后写入低 8/16 位）；index 80 是 `memcpy`-16 adapter。run 本身仍未证明是 vftable 或目标 predicate 集合。762 项 run B 已 L3 确认为 CRT `_initterm` initializer array（589 targets、497 tail-jump wrappers），排除 validator。两段 .reloc 候选有 {data['v3_scope']['reloc_exact_ida_function_starts']} 个 exact IDA function starts；batch0 50 项中 {data['v3_scope']['reloc_batch0_hexrays_success']} 项可反编译、{data['v3_scope']['reloc_batch0_error_helper_calls']} 项直接调用 error helper。两处 end-exclusive qword 的全可执行段 RIP-relative scan 只有一处 LEA 与一处 ADD memory operand，不能据此认定数组消费或身份。以上仍未识别任务书的 640 predicate 集合，不能冒充目标达成。", "",
        "重放：`py -V:3.12 -I scripts/b52_validator_map.py --selftest`。L4=0。", "",
    ]
    return "\n".join(lines)


def selftest(data: dict[str, Any]) -> list[tuple[str, bool]]:
    rules = {row["rule_id"]: row for row in data["engine_rule_field_mappings"]["rules"]}
    xrefs = data["v3_crosswalk"]["static_error_string_xrefs"]
    field_meta = data["v3_crosswalk"]["rule_group_field_metadata"]
    teams_fields = {member["field_name"]: member for member in field_meta["rule_crosswalk"]["REQ-TEAMS-RANKING"]["members"]}
    resolve_fields = {member["field_name"]: member for member in field_meta["rule_crosswalk"]["REQ-RANKING-STAGE-RESOLVE"]["members"]}
    return [
        ("schema_v3", data.get("schema_version") == 3),
        ("59_static_candidates", len(data["static_candidates"]) == 59),
        ("9_preflight_rules", len(data["preflight_rules"]) == 9),
        ("531_pairs", len(data["pairwise_matrix"]) == 531),
        ("all_59_plus_9_concluded", data["v3_scope"]["all_59_static_and_9_preflight_items_have_conclusion"] and data["v3_scope"]["static_candidates_with_disposition"] == 59 and data["v3_scope"]["preflight_rules_with_disposition"] == 9),
        ("untyped_candidates_each_negative", all(row["all_entries_have_negative_reason"] for row in data["v3_scope"]["untyped_pointer_run_negative_candidates"])),
        ("reloc_array_batch0_is_candidate_only", data["v3_scope"]["untyped_reloc_pointer_array_candidates"] == 2 and data["v3_scope"]["untyped_reloc_pointer_count"] == 3255 and data["v3_scope"]["reloc_exact_ida_function_starts"] == 733 and data["v3_scope"]["reloc_batch0_function_count"] == 50 and data["v3_scope"]["reloc_batch0_error_helper_calls"] == 0 and not data["v3_scope"]["reloc_arrays_proven_to_be_validators"]),
        ("reloc_end_boundary_refs_not_array_identity", data["v3_scope"]["reloc_end_boundary_rip_relative_reference_count"] == 2 and not data["v3_scope"]["reloc_end_boundary_refs_establish_array_identity"] and data["v3_crosswalk"]["reloc_end_boundary_refs"]["rip_relative_code_references"][0]["reference_kind"] == "address_materialization" and data["v3_crosswalk"]["reloc_end_boundary_refs"]["rip_relative_code_references"][1]["reference_kind"] == "rip_relative_memory_operand"),
        ("debug96_callback_candidate_not_validator", data["v3_scope"]["debug96_pointer_count"] == 96 and data["v3_scope"]["debug96_unique_targets"] == 74 and data["v3_scope"]["debug96_direct_float_narrowing_adapter_count"] == 2 and data["v3_scope"]["debug96_direct_float_narrowing_store_widths"] == [8, 16] and data["v3_scope"]["debug96_decompiled_destinations"] == 31 and data["v3_scope"]["debug96_numeric_conversion_helper_refs"] == 21 and data["v3_scope"]["debug96_numeric_helper_floor_like_identified"] and not data["v3_scope"]["debug96_table_level_use_recovered"] and data["v3_scope"]["debug96_fixed_size_memcpy_wrapper_count"] == 3 and data["v3_scope"]["debug96_fixed_size_memcpy_sizes"] == [4, 8, 16] and data["v3_scope"]["debug96_candidate_index80_memcpy_size"] == 16 and data["v3_scope"]["debug96_cell_address_qword_scan_count"] == 96 and data["v3_scope"]["debug96_cell_address_qword_reference_hits"] == 0 and not data["v3_scope"]["debug96_candidate_index80_is_validator"] and data["v3_scope"]["debug96_error_helper_calls"] == 0 and not data["v3_scope"]["debug96_validator_identity_established"]),
        ("debug762_crt_initializer_not_validator", data["v3_scope"]["debug762_initializer_pointer_count"] == 762 and data["v3_scope"]["debug762_initializer_unique_targets"] == 589 and data["v3_scope"]["debug762_initializer_tail_jump_wrappers"] == 497 and data["v3_scope"]["debug762_crt_initializer_identity_established"] and not data["v3_scope"]["debug762_validator_identity_established"] and data["v3_scope"]["debug762_global_direct_crt_callsite_count"] == 2 and data["v3_scope"]["debug762_global_crt_iat_reference_count"] == 2 and data["v3_scope"]["debug762_global_direct_calls_only_startup"] and data["v3_crosswalk"]["debug762_crt_initializer"]["crt_import_thunks"]["_initterm"]["import"]["name"] == "_initterm"),
        ("ranking_dynamic_metadata_keys_mapped", data["v3_scope"]["rule_group_field_registration_count"] == 1236 and data["v3_scope"]["rlvi_dynamic_field_codes_mapped"] == 15 and data["v3_scope"]["rule_group_runtime_field_vector_stride"] == 16 and teams_fields["number_teams"]["metadata_codes"][0]["metadata_code_be_ascii"] == "ntms" and all(teams_fields[f"count_teams_from_stage_{n}"]["metadata_codes"][0]["metadata_code_be_ascii"] == f"cts{n}" and teams_fields[f"count_teams_from_stage_{n}"]["runtime_consumer_lines_in_sub_14093d3e0"] for n in range(1, 7)) and resolve_fields["main_stage_name"]["metadata_codes"][0]["metadata_code_be_ascii"] == "mnsn" and resolve_fields["sub_stage_name"]["metadata_codes"][0]["metadata_code_be_ascii"] == "sbsn"),
        ("all_static_have_conclusion_and_va", all(bool(row.get("assessment")) and isinstance(row.get("evidence_va_literals"), list) for row in data["static_candidates"])),
        ("all_preflight_have_conclusion_and_evidence", all(bool(row.get("source_ref")) and bool(row.get("evidence_va")) for row in data["preflight_rules"])),
        ("candidate14_pairs_use_v3_predicate_evidence", len([row for row in data["pairwise_matrix"] if row["static_candidate_number"] == 14]) == 9 and all("unresolved vtable" not in row["rationale"] and "vtable_predicate" in row["evidence_refs"] for row in data["pairwise_matrix"] if row["static_candidate_number"] == 14)),
        ("stage_dup_mapped", rules["STAGE-DUP-INDEX"]["mapping_status"].startswith("l3_conditional")),
        ("teams_rule_dynamic_mapping_and_strict_boundary", rules["REQ-TEAMS-RANKING"]["mapping_status"].startswith("l3_dynamic") and rules["REQ-TEAMS-RANKING"]["strict_mapping_negative"]["leaf_fourcc"] is None),
        ("resolver_rule_dynamic_mapping_and_strict_boundary", rules["REQ-RANKING-STAGE-RESOLVE"]["mapping_status"].startswith("l3_dynamic") and rules["REQ-RANKING-STAGE-RESOLVE"]["strict_mapping_negative"]["leaf_fourcc"] is None),
        ("candidate49_xref", any(row.get("static_candidate_number") == 49 and row.get("error_string_va") == "0x14190cb7e" for row in xrefs)),
        ("candidate48_xref", any(row.get("static_candidate_number") == 48 and row.get("error_string_va") == "0x1418e14ba" for row in xrefs)),
        ("l4_zero", data["v3_scope"]["l4_status"].startswith("0;")),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build b52 validator_rule_map schema v3 (59+9+5; static L3).",
                                     epilog="No runtime/L4 claim. The v3 file preserves all 531 pair dispositions and adds vtable, initializer, .reloc boundary, and dynamic rule-field evidence.")
    parser.add_argument("--vtable-json", type=Path, default=DEFAULT_VTABLE, help="b52 RTTI/vftable inventory JSON")
    parser.add_argument("--ida-json", type=Path, default=DEFAULT_IDA, help="IDA batch Hex-Rays/negative-result inventory JSON")
    parser.add_argument("--reloc-json", type=Path, default=DEFAULT_RELOC, help="untyped .reloc array census/batch JSON")
    parser.add_argument("--reloc-boundary-json", type=Path, default=DEFAULT_RELOC_BOUNDARY, help=".reloc end-boundary reference triage JSON")
    parser.add_argument("--debug96-json", type=Path, default=DEFAULT_DEBUG96, help="96-entry untyped .debug callback/table triage JSON")
    parser.add_argument("--debug762-json", type=Path, default=DEFAULT_DEBUG762, help="762-entry .debug CRT initializer triage JSON")
    parser.add_argument("--field-meta-json", type=Path, default=DEFAULT_FIELD_METADATA, help="rule-group field metadata/runtime code crosswalk JSON")
    parser.add_argument("--json", nargs="?", const=str(DEFAULT_JSON), metavar="PATH", help="write v3 JSON under worktree")
    parser.add_argument("--report", nargs="?", const=str(DEFAULT_REPORT), metavar="PATH", help="write V3 Markdown under worktree")
    parser.add_argument("--dump", nargs="?", const="summary", metavar="RULE_ID", help="print summary or one engine rule record")
    parser.add_argument("--selftest", action="store_true", help="check 59+9+531+5 coverage and L3 boundary")
    args = parser.parse_args(argv)
    try:
        vtable_path = args.vtable_json if args.vtable_json.is_absolute() else ROOT / args.vtable_json
        ida_path = args.ida_json if args.ida_json.is_absolute() else ROOT / args.ida_json
        reloc_path = args.reloc_json if args.reloc_json.is_absolute() else ROOT / args.reloc_json
        reloc_boundary_path = args.reloc_boundary_json if args.reloc_boundary_json.is_absolute() else ROOT / args.reloc_boundary_json
        debug96_path = args.debug96_json if args.debug96_json.is_absolute() else ROOT / args.debug96_json
        field_metadata_path = args.field_meta_json if args.field_meta_json.is_absolute() else ROOT / args.field_meta_json
        debug762_path = args.debug762_json if args.debug762_json.is_absolute() else ROOT / args.debug762_json
        data = build_v3(vtable_path.resolve(), ida_path.resolve(), reloc_path.resolve(), debug96_path.resolve(), field_metadata_path.resolve(), debug762_path.resolve(), reloc_boundary_path.resolve())
        if args.dump is not None:
            if args.dump == "summary":
                print(json.dumps(data["v3_scope"], indent=2, ensure_ascii=False))
            else:
                rule = next((row for row in data["engine_rule_field_mappings"]["rules"] if row["rule_id"] == args.dump), None)
                if rule is None:
                    print(f"unknown engine rule: {args.dump}", file=sys.stderr)
                    return 1
                print(json.dumps(rule, indent=2, ensure_ascii=False))
        if args.json is not None:
            out = _inside_root(args.json, DEFAULT_JSON)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"wrote {out}")
        if args.report is not None:
            out = _inside_root(args.report, DEFAULT_REPORT)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(render_report(data), encoding="utf-8")
            print(f"wrote {out}")
        if args.selftest:
            tests = selftest(data)
            for name, ok in tests:
                print(f"{'PASS' if ok else 'FAIL'} {name}")
            return 0 if all(ok for _, ok in tests) else 1
        if args.dump is None and args.json is None and args.report is None:
            print(json.dumps(data["v3_scope"], indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, RuntimeError, ImportError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
