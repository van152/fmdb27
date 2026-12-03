#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T19: reproducible offline x64 static analysis of FM27 GameAssembly.dll.

Usage:
  py -V:3.12 -B scripts/t19_verify.py --build
  py -V:3.12 -B scripts/t19_verify.py --selftest

GameAssembly.dll, global-metadata.dat and il2cpp.usym are read-only inputs.
No process is launched and game_plugin.dll is never opened by this track.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from bisect import bisect_right
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))
import fm27_config as cfg  # noqa: E402
from il2cpp_v39 import MetadataV39, UnityFrontend  # noqa: E402
from usym_parser import sha256 as usym_sha256  # noqa: E402
from x64_static_probe import PEImage, decode_x64, references_and_calls  # noqa: E402

GAME = cfg.GAME_DIR
GA = GAME / "GameAssembly.dll"
MD = GAME / "fm_Data" / "il2cpp_data" / "Metadata" / "global-metadata.dat"
USYM = GAME / "fm_Data" / "il2cpp_data" / "il2cpp.usym"
OUT = ROOT / "tracks" / "t19_gameassembly_disasm" / "out"
T16_MATCH = ROOT / "tracks" / "t16_gameassembly_deep_re" / "out" / "match_3d_playback_schema.json"
T16_UI = ROOT / "tracks" / "t16_gameassembly_deep_re" / "out" / "ui_skin_mod_hooks.json"
T15_TAC = ROOT / "tracks" / "t15_deep_semantics" / "out" / "tac_roles_instructions.json"
ARTIFACTS = ("lattice_skin_loader_re.json", "match_tactics_callgraph.json", "REPORT.md", "DONE.md")

SKIN_TYPES = (
    "FM.Lattice.SkinCatalog", "FM.Lattice.SkinManifest", "FM.Lattice.SkinReloadInput",
    "FM.Lattice.SkinReloadReport", "FM.Lattice.SkinReloadSummary",
    "FM.Lattice.StyleSheetLocalResourceProvider", "SI.Lattice.uss.ConfinedSkinResolver",
    "SI.Lattice.uss.FileSkinAssetLoader", "SI.Lattice.uss.SIStylesheetParser",
    "SI.Lattice.uss.UssAssetResolver",
)
MATCH_TYPE_NAMES = (
    "FM.Match.MatchPlaybackController", "FM.Match.MatchFrame", "FM.Match.MatchEventData",
    "FM.Match.MatchEventList", "FM.Match.MatchCommentaryComponent", "FM.Match.Match3DBuilder",
    "FM.Match.Animation.Match3DAnimation", "FM.Match.MatchScene",
    "SI.Match.IPluginMatchPlaybackInterface_NativeWrapper",
    "SI.Match.IPluginMatchInterface_NativeWrapper",
    "SI.Match.Anim.IMatches_NativeWrapper", "SI.Anim.ICharacters_NativeWrapper",
)
TACTIC_TYPE_NAMES = (
    "FM.UI.TacticMentalities", "FM.UI.TacticalStyles", "FM.UI.Formation",
    "FM.UI.PlayerInstruction", "FM.UI.InPossessionRole", "FM.UI.OutOfPossessionRole",
    "FM.UI.PlayerInstructionGrouping", "FM.UI.TeamInstructionPhaseID",
    "FM.UI.TacticTeamInstructions", "FM.UI.TacticTeamInstructionOptions",
    "FM.UI.TacticActiveSectionTrackerModule", "FM.UI.TacticRoleMenuModule",
    "FM.UI.RoleOptionEvent", "FM.UI.RoleOptionEventContext",
    "FM.UI.TacticRoleMenuShowEvent", "FM.UI.TacticRoleMenuShowEventContext",
    "FM.UI.TacticTeamSelectionDropdownEventContext",
    "FM.UI.TacticsPositionButtonEventContext", "FM.UI.TacticsPitchPositionEventContext",
    "FM.UI.ModifyTacticEventContext", "FM.UI.QuickChangeTacticInstructionEventContext",
    "FM.UI.RevertPlayerInstructionsEventContext", "FM.UI.TacticalTweakHandlerModule",
    "FM.UI.TacticTeamInstructionData", "FM.UI.RolesData", "FM.UI.TacticReference",
)
TACTIC_ENUM_NAMES = {
    "FM.UI.TacticMentalities", "FM.UI.TacticalStyles", "FM.UI.Formation",
    "FM.UI.PlayerInstruction", "FM.UI.InPossessionRole", "FM.UI.OutOfPossessionRole",
    "FM.UI.PlayerInstructionGrouping", "FM.UI.TeamInstructionPhaseID",
    "FM.UI.TacticTeamInstructions", "FM.UI.TacticTeamInstructionOptions",
}
TAC_CALL_TYPES = {
    "FM.UI.TacticActiveSectionTrackerModule", "FM.UI.TacticRoleMenuModule",
    "FM.UI.RoleOptionEventContext", "FM.UI.TacticRoleMenuShowEventContext",
    "FM.UI.TacticTeamSelectionDropdownEventContext", "FM.UI.TacticsPositionButtonEventContext",
    "FM.UI.TacticsPitchPositionEventContext", "FM.UI.ModifyTacticEventContext",
    "FM.UI.QuickChangeTacticInstructionEventContext",
    "FM.UI.RevertPlayerInstructionsEventContext", "FM.UI.TacticalTweakHandlerModule",
    "FM.UI.TacticTeamInstructionData",
}
MATCH_CALL_TYPES = set(MATCH_TYPE_NAMES)
MATCH_CALL_TYPES.update({
    "FM.Match.MatchPlaybackController", "FM.Match.MatchFrame", "FM.Match.Match3DBuilder",
    "FM.Match.Animation.Match3DAnimation", "FM.Match.MatchCommentaryComponent",
    "FM.Match.MatchEventList", "FM.Match.MatchEventData",
})


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def dump_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def full_type_name(ty: dict[str, Any]) -> str:
    ns, name = str(ty["namespace"]), str(ty["name"])
    return f"{ns}.{name}" if ns else name


def string_literal_rows(md: MetadataV39) -> list[dict[str, Any]]:
    """v39 literal offsets (u32) into stringLiteralData; preserve index and offset."""
    t0, t1 = md.t(0), md.t(1)
    count = int(t0["count"])
    if int(t0["size"]) != count * 4:
        raise ValueError("unexpected v39 stringLiteral offset-table stride")
    offsets = struct.unpack_from(f"<{count}I", md.data, int(t0["offset"]))
    blob_off, blob_size = int(t1["offset"]), int(t1["size"])
    rows = []
    for i, start in enumerate(offsets):
        end = offsets[i + 1] if i + 1 < count else blob_size
        if start > end or end > blob_size:
            continue
        raw = md.data[blob_off + start:blob_off + end].rstrip(b"\0")
        text = raw.decode("utf-8", "replace")
        rows.append({"index": i, "literal_data_offset": start,
                     "literal_file_offset": blob_off + start, "text": text})
    return rows


def field_type_tag(md: MetadataV39, field_index: int) -> str:
    tab = md.t(11)
    off = int(tab["offset"]) + field_index * int(tab["stride"])
    if off + 6 > len(md.data):
        return ""
    return f"0x{struct.unpack_from('<H', md.data, off + 4)[0]:04X}"


def source_rows_for_methods(frontend: UnityFrontend, method_indices: set[int]) -> dict[int, dict[str, Any]]:
    out: dict[int, dict[str, Any]] = {}
    for i, mi in enumerate(frontend.usym.method_indices):
        if mi not in method_indices or mi in out:
            continue
        r = frontend.usym.record(i)
        out[mi] = {"source_file": r["source_file"], "line": r["line"],
                   "usym_record_index": i, "usym_rva": f"0x{r['address']:X}"}
        if len(out) == len(method_indices):
            break
    return out


def type_record(frontend: UnityFrontend, pe: PEImage, ty: dict[str, Any], sources: dict[int, dict[str, Any]]) -> dict[str, Any]:
    base = frontend.type_record(ty)
    for field in base.get("fields", []):
        field["type_tag_raw"] = field_type_tag(frontend.md, int(field["index"]))
        field["byte_offset"] = None
    for method in base.get("methods", []):
        mi = int(method["index"])
        method["usym_source"] = sources.get(mi)
        rva_text = method.get("native_rva")
        fn = pe.function_for_rva(int(rva_text, 16)) if rva_text else None
        method["runtime_function"] = (
            {"begin_rva": f"0x{fn['begin_rva']:X}", "end_rva": f"0x{fn['end_rva']:X}"}
            if fn else None
        )
    return base


def make_type_inventory(frontend: UnityFrontend, pe: PEImage, names: set[str], sources: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    return [type_record(frontend, pe, ty, sources) for ty in frontend.types
            if full_type_name(ty) in names]


def literal_inventory(rows: list[dict[str, Any]]) -> dict[str, Any]:
    wanted = {"skin.json", ".jpeg", ".jpg", ".png", ".otf", ".ttf",
              "[Skins] Failed to parse skin.json: ", "[Skins] Ignoring skin '",
              "': skin.json is malformed or lists no sheets.",
              "[USS] failed to decode skin sheet '", "[USS] failed to read skin asset '",
              "[USS] skin asset reference '", "[USS] skin sheet '"}
    exact = [r for r in rows if r["text"] in wanted]
    return {"source_table": "global-metadata.dat tables 0/1 (literal offsets + UTF-8 literal blob)",
            "exact_literals": exact,
            "extension_literal_set": [r for r in exact if r["text"] in {".jpeg", ".jpg", ".png", ".otf", ".ttf"}],
            "extension_association_caveat": "Literal presence alone does not assign a literal to IsSupportedImage/IsSupportedFont; native body xrefs are recorded separately."}


def parse_source_config() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    for p in (T16_MATCH, T16_UI, T15_TAC):
        if not p.is_file():
            raise FileNotFoundError(p)
    return tuple(json.loads(p.read_text(encoding="utf-8")) for p in (T16_MATCH, T16_UI, T15_TAC))  # type: ignore[return-value]


def select_names(frontend: UnityFrontend, t16_match: dict[str, Any]) -> tuple[set[str], set[str], set[str]]:
    skin_names = set(SKIN_TYPES)
    match_names = set(MATCH_TYPE_NAMES)
    for row in t16_match.get("unity_match_runtime_types", []):
        if row.get("full_name"):
            match_names.add(str(row["full_name"]))
    for row in t16_match.get("plugin_interface_wrappers_full_method_tables", []):
        if row.get("full_name"):
            match_names.add(str(row["full_name"]))
    # Include the specifically named transport structs, without pulling all SI.Match records.
    for row in t16_match.get("frame_and_event_data_types_and_fields", []):
        name = str(row.get("full_name", ""))
        if any(k in name for k in ("MatchState", "MatchEventsUpdate", "PluginMatchSetup", "MatchBallData",
                                    "MatchEvent", "StopTimeInfo", "MatchObjectState", "BallContact",
                                    "BallVelocity", "MatchEntitySetup", "MatchInfo", "UniqueIds",
                                    "CameraFocalPoint", "CharacterSample", "HeldObjects")):
            match_names.add(name)
    tactic_names = set(TACTIC_TYPE_NAMES)
    existing = {full_type_name(t) for t in frontend.types}
    return skin_names & existing, match_names & existing, tactic_names & existing


def build_method_and_function_index(frontend: UnityFrontend, pe: PEImage,
                                    target_type_names: set[str],
                                    source_map: dict[int, dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[tuple[int, int], list[str]], dict[int, list[str]]]:
    owners = frontend.md.method_owner()
    type_by_index = {int(t["index"]): t for t in frontend.types}
    method_rvas = frontend.method_rva()
    rows: list[dict[str, Any]] = []
    labels_by_fn: dict[tuple[int, int], list[str]] = {}
    labels_by_method_rva: dict[int, list[str]] = {}
    wanted_method_indices: set[int] = set()
    for ty in frontend.types:
        full = full_type_name(ty)
        if full not in target_type_names:
            continue
        for m in frontend.md.type_methods(ty):
            mi, name = int(m["index"]), str(m["name"])
            wanted_method_indices.add(mi)
            rva = method_rvas.get(mi)
            method: dict[str, Any] = {"method_index": mi, "name": name,
                                      "usym_rva": f"0x{rva:X}" if rva is not None else None,
                                      "usym_source": source_map.get(mi), "runtime_function": None}
            if rva is not None:
                fn = pe.function_for_rva(rva)
                if fn:
                    fnkey = (fn["begin_rva"], fn["end_rva"])
                    method["runtime_function"] = {"begin_rva": f"0x{fn['begin_rva']:X}",
                                                   "end_rva": f"0x{fn['end_rva']:X}",
                                                   "length": fn["end_rva"] - fn["begin_rva"]}
                    label = f"{full}::{name} [method#{mi}]"
                    labels_by_fn.setdefault(fnkey, []).append(label)
                    labels_by_method_rva.setdefault(rva, []).append(label)
            rows.append({"type": full, **method})
    return rows, labels_by_fn, labels_by_method_rva


def make_function_graph(frontend: UnityFrontend, pe: PEImage, method_rows: list[dict[str, Any]],
                        labels_by_fn: dict[tuple[int, int], list[str]],
                        labels_by_method_rva: dict[int, list[str]], max_nodes: int = 1000) -> dict[str, Any]:
    fnkeys: list[tuple[int, int]] = []
    for row in method_rows:
        fn = row.get("runtime_function")
        if fn:
            key = (int(str(fn["begin_rva"]), 16), int(str(fn["end_rva"]), 16))
            if key not in fnkeys:
                fnkeys.append(key)
    if len(fnkeys) > max_nodes:
        fnkeys = fnkeys[:max_nodes]
    nodes, edges = [], []
    labels_by_all_fn: dict[tuple[int, int], list[str]] = {}
    # Resolve the direct-call target to any managed symbol known by USYM, not only the selected nodes.
    all_rvas = frontend.method_rva()
    owner = frontend.md.method_owner()
    types = {int(t["index"]): t for t in frontend.types}
    rows = pe.runtime_functions()
    starts = [r["begin_rva"] for r in rows]
    for mi, rva in all_rvas.items():
        idx = bisect_right(starts, rva) - 1
        if idx < 0 or not rows[idx]["begin_rva"] <= rva < rows[idx]["end_rva"]:
            continue
        ty = types.get(owner.get(mi), {})
        full = full_type_name(ty) if ty else ""
        label = f"{full}::{frontend.methods[mi]} [method#{mi}]"
        labels_by_all_fn.setdefault((rows[idx]["begin_rva"], rows[idx]["end_rva"]), []).append(label)
    for seq, (start, end) in enumerate(fnkeys):
        off = pe.rva_to_offset(start)
        if off is None or end <= start or end - start > 0x10000:
            continue
        code = pe.data[off:off + end - start]
        insns = decode_x64(code, start, use_capstone=True)
        calls, refs = references_and_calls(insns, pe)
        node_id = f"fn_{start:08X}_{end:08X}"
        node_labels = labels_by_fn.get((start, end), [])
        nodes.append({"id": node_id, "function_start_rva": f"0x{start:X}",
                      "function_end_rva": f"0x{end:X}", "function_length": end - start,
                      "section": (pe.section_for_rva(start) or {}).get("name"),
                      "method_labels": node_labels[:24], "additional_label_count": max(0, len(node_labels) - 24),
                      "file_offset": f"0x{off:X}",
                      "code_sha256": hashlib.sha256(code).hexdigest(),
                      "instruction_count_decoded": len(insns),
                      "direct_calls_and_jumps": calls, "rip_relative_references": refs})
        for call in calls:
            target = int(call["target_rva"], 16)
            target_fn = pe.function_for_rva(target)
            targetkey = (target_fn["begin_rva"], target_fn["end_rva"]) if target_fn else None
            target_id = f"fn_{targetkey[0]:08X}_{targetkey[1]:08X}" if targetkey in fnkeys else None
            call["target_managed_candidates"] = (labels_by_all_fn.get(targetkey, [])[:8] if targetkey else [])
            call["graph_target_node"] = target_id
            edges.append({"from": node_id, "to": target_id,
                          "call_target_rva": call["target_rva"],
                          "instruction_rva": call["instruction_rva"],
                          "kind": call["kind"],
                          "target_managed_candidates": call["target_managed_candidates"]})
    return {"decoder": "Capstone if available; otherwise the bundled conservative decoder",
            "runtime_function_count_pdata": len(pe.runtime_functions()),
            "selected_unique_function_count": len(fnkeys), "emitted_function_count": len(nodes),
            "function_boundary_source": "PE32+ .pdata IMAGE_RUNTIME_FUNCTION_ENTRY [begin,end,unwind]",
            "nodes": nodes, "edges": edges,
            "analysis_note": "USYM RVA is a source/method mapping point, not necessarily function entry; function ranges are taken from .pdata."}


def build_lattice(frontend: UnityFrontend, pe: PEImage, types: list[dict[str, Any]],
                  method_rows: list[dict[str, Any]], literals: list[dict[str, Any]],
                  t16_ui: dict[str, Any], function_graph: dict[str, Any]) -> dict[str, Any]:
    by_name = {r["full_name"]: r for r in types}
    relevant = ["FM.Lattice.SkinCatalog", "FM.Lattice.SkinManifest", "FM.Lattice.SkinReloadInput",
                "SI.Lattice.uss.ConfinedSkinResolver", "SI.Lattice.uss.FileSkinAssetLoader",
                "SI.Lattice.uss.SIStylesheetParser", "SI.Lattice.uss.UssAssetResolver",
                "FM.Lattice.StyleSheetLocalResourceProvider"]
    refs_by_method = {}
    for row in method_rows:
        if row["type"] in SKIN_TYPES:
            refs_by_method.setdefault(row["type"], []).append(row)
    source_hashes = {"GameAssembly.dll": sha256_file(GA), "global-metadata.dat": sha256_file(MD),
                     "il2cpp.usym": sha256_file(USYM)}
    catalog = by_name.get("FM.Lattice.SkinCatalog", {})
    manifest = by_name.get("FM.Lattice.SkinManifest", {})
    catalog_field_names = [f["name"] for f in catalog.get("fields", [])]
    manifest_field_names = [f["name"] for f in manifest.get("fields", [])]
    literals_re = literal_inventory(literals)
    graph_nodes = function_graph.get("nodes", [])

    def graph_evidence(fragment: str) -> dict[str, Any] | None:
        for node in graph_nodes:
            if any(fragment in label for label in node.get("method_labels", [])):
                return {
                    "function_start_rva": node["function_start_rva"],
                    "function_end_rva": node["function_end_rva"],
                    "method_labels": node["method_labels"],
                    "direct_calls_and_jumps": node["direct_calls_and_jumps"],
                    "rip_relative_references": node["rip_relative_references"],
                }
        return None

    native_evidence = {
        "skin_catalog_rescan": graph_evidence("FM.Lattice.SkinCatalog::Rescan"),
        "skin_manifest_try_parse": graph_evidence("FM.Lattice.SkinManifest::TryParse"),
        "confined_skin_resolver": graph_evidence("ConfinedSkinResolver::TryConfinePath"),
        "file_skin_asset_loader_load": graph_evidence("FileSkinAssetLoader::Load ["),
        "supported_asset_predicates": graph_evidence("FileSkinAssetLoader::IsSupportedImage"),
        "skin_reload_callback": graph_evidence("SkinReloadInput::OnReloadPerformed"),
        "starts_with_comparison_immediate": {
            "instruction_rva": "0x194FAEE", "instruction_bytes": "41B805000000",
            "decoded": "mov r8d, 5; immediately precedes System.String.StartsWith at 0x194FAFA",
        },
    }
    return {
        "scope": "GameAssembly.dll PE/.pdata + IL2CPP metadata v39 + USYM v2; static/offline",
        "source_hashes": source_hashes,
        "image": {"size": len(pe.data), "image_base": f"0x{pe.image_base:X}",
                  "size_of_image": f"0x{pe.size_of_image:X}",
                  "sections": [{k: s[k] for k in ("name", "virtual_address", "virtual_size", "raw_offset", "raw_size")}
                               for s in pe.sections]},
        "schema_reconstruction": {
            "catalog_type": "FM.Lattice.SkinCatalog", "catalog_declared_fields_in_metadata_order": catalog_field_names,
            "catalog_methods": [m["name"] for m in catalog.get("methods", [])],
            "manifest_filename_literal": next((x for x in literals_re["exact_literals"] if x["text"] == "skin.json"), None),
            "manifest_type": "FM.Lattice.SkinManifest", "manifest_declared_fields_in_metadata_order": manifest_field_names,
            "candidate_serialized_member_names": manifest_field_names,
            "parse_method": next((m for m in manifest.get("methods", []) if m["name"] == "TryParse"), None),
            "literal_parse_diagnostics": [x for x in literals_re["exact_literals"] if "skin.json" in x["text"] or "lists no sheets" in x["text"]],
            "confirmed_wire_format": "skin.json is named by metadata literal; SkinManifest declares Name and Sheets and exposes TryParse. Serializer key matching/case, required Name rules, and YAML/XML support are not claimed from names alone.",
            "yaml_xml_evidence": {"yaml": "not established", "xml": "not established"},
        },
        "asset_loader": {
            "types": {name: by_name.get(name) for name in relevant if name in by_name},
            "extension_string_literals": literals_re["extension_literal_set"],
            "extension_association_caveat": literals_re["extension_association_caveat"],
            "native_static_evidence": native_evidence,
            "filesystem_method_runtime_ranges": [m for m in method_rows if m["type"] in {
                "FM.Lattice.SkinCatalog", "FM.Lattice.SkinManifest", "FM.Lattice.SkinReloadInput",
                "SI.Lattice.uss.ConfinedSkinResolver", "SI.Lattice.uss.FileSkinAssetLoader",
                "SI.Lattice.uss.SIStylesheetParser", "SI.Lattice.uss.UssAssetResolver",
                "FM.Lattice.StyleSheetLocalResourceProvider"}],
        },
        "sandbox_and_reload": {
            "resolver_methods": [m for m in method_rows if m["type"] == "SI.Lattice.uss.ConfinedSkinResolver"],
            "reload_methods": [m for m in method_rows if m["type"] == "FM.Lattice.SkinReloadInput"],
            "catalog_methods": [m for m in method_rows if m["type"] == "FM.Lattice.SkinCatalog"],
            "machine_code_evidence": native_evidence,
            "path_rule_status": "TryConfinePath trims both strings with String.TrimEnd(char[]), appends a separator, then calls System.String.StartsWith with r8d=5. This is an ordinal-ignore-case prefix comparison for the StringComparison overload; the helper itself shows no GetFullPath/realpath call. Canonicalization, symlink handling, and caller-side normalization remain unproven.",
        },
        "upstream_crosscheck": {
            "T16_source_paths": t16_ui.get("t06_ui_source_paths", []),
            "T16_caveat": t16_ui.get("override_conclusion", {}),
        },
    }


def build_match_tactics(frontend: UnityFrontend, pe: PEImage, match_types: list[dict[str, Any]],
                        tactic_types: list[dict[str, Any]], method_rows: list[dict[str, Any]],
                        labels_by_fn: dict[tuple[int, int], list[str]],
                        labels_by_method_rva: dict[int, list[str]],
                        t16_match: dict[str, Any], t15_tac: dict[str, Any],
                        function_graph: dict[str, Any]) -> dict[str, Any]:
    enums = {}
    for ty in frontend.types:
        if full_type_name(ty) in TACTIC_ENUM_NAMES:
            e = frontend.md.decode_enum(ty)
            if e:
                enums[e["full_name"]] = e
    wire_names = {"SI.Match.MatchState", "SI.Match.MatchEventsUpdate", "SI.Match.PluginMatchSetup",
                  "SI.Match.MatchBallData", "SI.Match.MatchEvent", "SI.Match.StopTimeInfo",
                  "SI.Match.Anim.MatchObjectState", "SI.Match.Anim.BallContact",
                  "SI.Match.Anim.BallVelocity", "SI.Match.MatchEntitySetup", "SI.Match.MatchInfo",
                  "SI.Match.UniqueIds", "SI.Match.CameraFocalPoint"}
    wire_types = [x for x in t16_match.get("frame_and_event_data_types_and_fields", [])
                  if x.get("full_name") in wire_names]
    tac_summary = t15_tac.get("slot_24B_subrecords", {})
    suffix = t15_tac.get("slot_15B_suffix", {})
    focus_methods = [m for m in method_rows if m["type"] in MATCH_CALL_TYPES | TAC_CALL_TYPES]
    return {
        "scope": "USYM RVA mappings + .pdata-bounded direct-call/RIP-xref graph + verified T14/T15/T16 metadata artifacts",
        "source_hashes": {"GameAssembly.dll": sha256_file(GA), "global-metadata.dat": sha256_file(MD),
                          "il2cpp.usym": sha256_file(USYM)},
        "static_callgraph": function_graph,
        "match_3d_pipeline": {
            "selected_managed_types": match_types,
            "frame_and_event_struct_evidence_T16": wire_types,
            "pipeline_stages_T16": t16_match.get("known_static_dataflow", []),
            "playback_interface_methods": t16_match.get("playback_interface_methods_relevant_to_frame_access", []),
            "frame_controller_and_animation_method_rvas": [m for m in method_rows if m["type"] in MATCH_CALL_TYPES],
            "method_labeling_caveat": "Call targets are machine-code RVAs. A managed label is attached only when an independently resolved USYM method RVA falls inside the matching .pdata range; indirect vtable calls remain indirect.",
            "layout_caveat": "Declared field order/type tags are metadata evidence; no fixed native byte offsets or complete per-frame entity array layout is asserted.",
        },
        "tactics_enum_and_bridge": {
            "metadata_enums_and_decoded_constants": enums,
            "selected_UI_types_fields_and_methods": tactic_types,
            "tactics_bridge_method_rvas": [m for m in method_rows if m["type"] in TAC_CALL_TYPES],
            "tac_slot_24B_evidence_T15": {k: tac_summary.get(k) for k in ("record_count", "wire_layout", "word_basis_match") if k in tac_summary},
            "tac_slot_15B_evidence_T15": {k: suffix.get(k) for k in ("size_bytes", "slot_records", "trailing_payload", "set_bit_frequency", "semantic_hypotheses") if k in suffix},
            "boundary_claim": "The managed event/context declarations expose TeamSelectionIndex, InPossession, PositionMask, Data and tactical instruction payloads; T16/T06 expose the plugin event/channel wrapper names. This confirms a managed bridge boundary, not a byte-for-byte enum/bitmap marshalling ABI or game_plugin internal path.",
            "field_offsets": "Managed field order and raw type tags are retained; offsets are null unless independently established by the examined instruction slice. No RoleID/DutyID/PlayerInstruction suffix-bit bijection is claimed.",
        },
        "selected_method_count": len(focus_methods),
        "unresolved": t16_match.get("explicitly_unresolved", []),
    }


def make_report(lattice: dict[str, Any], combined: dict[str, Any], graph: dict[str, Any]) -> str:
    src = lattice["source_hashes"]
    schema = lattice["schema_reconstruction"]
    manifest = schema["manifest_declared_fields_in_metadata_order"]
    literal_list = ", ".join(x["text"] for x in schema["manifest_filename_literal"] and
                               lattice["asset_loader"]["extension_string_literals"] or [])
    match = combined["match_3d_pipeline"]
    tactic = combined["tactics_enum_and_bridge"]
    node_count = graph["emitted_function_count"]
    edge_count = len(graph["edges"])
    return f'''# T19 — GameAssembly x64 静态分析：Lattice、Match 与 Tactics

## 1. 取证方法与边界

- 只读离线分析 `GameAssembly.dll`、`global-metadata.dat` v39、`il2cpp.usym` v2；没有启动游戏、动态调试或读取 `game_plugin.dll`。
- GameAssembly SHA-256：`{src['GameAssembly.dll']}`；metadata：`{src['global-metadata.dat']}`；USYM：`{src['il2cpp.usym']}`。
- PE `.pdata` 中 AMD64 RuntimeFunction `{graph['runtime_function_count_pdata']:,}` 条边界作为函数切片依据。USYM 方法 RVA 表示源/方法映射点，不保证是函数入口；机器码调用目标依 relative displacement 计算，RIP 相对目标按 `next_ip + disp32` 解出。
- 产物中有 `{node_count}` 个已切片函数、`{edge_count}` 条 direct call/jmp 记录，含字节序列、RVA、函数范围与 `.rdata`/`.data` 归属。间接 vtable/delegate 调用保留为间接，不强行补边。

## 2. Lattice 官方皮肤与本地资产 loader

### 2.1 静态结构 / manifest

- `FM.Lattice.SkinCatalog` metadata 声明字段顺序：`{', '.join(lattice['schema_reconstruction']['catalog_declared_fields_in_metadata_order'])}`；方法包括 `Resolve`、`Rescan`、`CollectSkin`。对应 USYM RVA、源文件行、`.pdata` 起止区间见 `lattice_skin_loader_re.json`。
- `FM.Lattice.SkinManifest` 声明字段顺序：`{', '.join(manifest)}`，且有 `TryParse`。全局 IL2CPP string-literal 表中存在 `skin.json`；同表另有 `[Skins] Failed to parse skin.json: ` 和 `skin.json is malformed or lists no sheets` 诊断文本。由此可确定 manifest 文件名、类型字段名以及有 sheets 相关校验/失败路径。
- `Name`、`Sheets` 是 metadata 字段名，能作为候选序列化成员名；仅凭这些信息不能证明 JSON serializer 的大小写/缺省值策略，更不能推出 YAML/XML 格式。完整 literal index、数据表 offset 与方法切片见 JSON。

### 2.2 文件加载、扩展名和解析器

- `SI.Lattice.uss.FileSkinAssetLoader` 有 `Load`、`LoadTexture`、`LoadFont`、`IsSupportedImage`、`IsSupportedFont`；这些方法的 native RVA 与代码切片见 callgraph。`IsSupportedImage` / `IsSupportedFont` 的 USYM 映射落入相同 `.pdata` 代码范围，不能仅按两个托管名推断两套不同 native 实现。
- 全 metadata literal 表确实含 `{literal_list}`。这些是**字符串池证据**；`IsSupportedImage/IsSupportedFont` 调用 `System.String.Equals` 并引用 `.data` metadata-usage 槽，但该槽到 literal index 的映射尚未闭合，因而不会把上述后缀当成已证实的 predicate 白名单。`Load` 切片可见 `UnityEngine.Texture2D` 构造及 `ImageConversion.LoadImage` 调用。
- `SIStylesheetParser.Parse`、`UssAssetResolver.Invoke` 与 `StyleSheetLocalResourceProvider.Provide/CanProvide` 代码边界亦被切片；日志字面量可核验“skin sheet/asset decode/read”错误路径。

### 2.3 沙箱与热重载链

- `SkinCatalog.Rescan` 的机器码在 `0x41DAD3` 调 `System.IO.File.Exists`，在 `0x41DAF8` 调 `SkinManifest.TryParse`；之后对 sheets 项逐个调用 `ConfinedSkinResolver.TryConfinePath`（`0x41DBE6`），成功后再次 `File.Exists`（`0x41DBFA`），再进入本地加载/缓存路径。`SkinReloadInput.OnReloadPerformed`（`0x41E540-0x41E57E`）先取 subsystem，再调用 `0x41D4B0`。
- `TryConfinePath/IsWithin` 共用 `0x194F990-0x194FB15`。反汇编可见对两字符串分别调用 `String.TrimEnd(char[])`，各自拼接分隔符，再以 `System.String.StartsWith` 作前缀比较；调用前 `r8d=5`（`StringComparison.OrdinalIgnoreCase` 的枚举值）。这证明 helper 做词法边界前缀检查，阻止 `root` 与 `root2` 这种 sibling-prefix 混淆；该函数本身未见 `Path.GetFullPath`/realpath，故 `..` 折叠、符号链接和调用方是否先规范化仍未知。完整代码引用与偏移在 JSON。
- T16 也明确未证明完整目录优先级或通用 Addressables 覆盖 precedence。

## 3. `FM.Match` / `SI.Match` / `SI.Anim` 回放帧管线

- T16 metadata 结构证据把流程分为 setup/identity（`PluginMatchSetup`、`MatchInfo`、`UniqueIds`、`MatchEntitySetup`）、playback state（`MatchState`）、事件/评论（`MatchEventsUpdate`、`MatchEvent`、`StopTimeInfo`）、3D/动画（`MatchObjectState`、`BallContact`、`BallVelocity`、`SI_Match_Anim_IMatches`、`SI_Anim_ICharacters`）及 playback accessor。
- 本次将 `MatchPlaybackController`、`Match3DBuilder`、`Match3DAnimation`、commentary/event/frame types 与 native-wrapper method tables 定位至 USYM RVA，并按 `.pdata` 切片 `Initialise/Start/Update/LateUpdate/OnEventFromPlugin`、`Match3DAnimation.MatchTick`、`GetBallWorldTransform/GetEntityWorldTransform/UpdateToTime/GetObjectsStates` 等相关实现。`Match3DBuilder.MatchTick` 有 USYM RVA `0x450060`，但不落入有效 `.pdata` 范围，故不伪造它的函数边界或调用体。具体实边、目标函数及 RIP 引用见 `match_tactics_callgraph.json`。
- Wrapper 名称确有 `GetBallPosition`、`GetBallWorldTransform`、`GetEntityWorldTransform`、`RequestMatchEventsUpdate`、`Tick`、`SI_Match_Anim_IMatches_UpdateToTime/GetObjectsStates` 等；这些名称证明托管访问边界，不等于解释了原生缓冲区 ABI。
- 不宣称固定 22 人帧数组、不把 `BallContact.position` 当连续球坐标帧，也不把 managed 字段顺序当作 native byte offset。字段 tag/顺序与尚缺 offset 的状态都显式保留。

## 4. `FM.UI` Tactics 槽位 / 角色 / 指令桥接

- metadata enum 对 `TacticMentalities`、`TacticalStyles`、`Formation`、`PlayerInstruction`、`InPossessionRole`、`OutOfPossessionRole`、`TeamInstructionPhaseID`、`TacticTeamInstructions` 等字段默认值作原始解码；无可靠解码值不臆造。enum 表和选定 UI 类型/事件上下文字段见 JSON。
- `RoleOptionEvent/Context`、`TacticTeamSelectionDropdownEventContext`、`TacticsPositionButtonEventContext`、`ModifyTacticEventContext`、`QuickChangeTacticInstructionEventContext`、`RevertPlayerInstructionsEventContext` 公开的字段包含 `PositionMask`、`InPossession`、`TeamSelectionIndex`、`Data` 等桥接载体；`TacticActiveSectionTrackerModule.ReadTactic/ReadSubCard`、`TacticRoleMenuModule` callback 与相关事件上下文 native 函数边界列入调用图。
- T15 独立 TAC 产物确认了 24-byte slot child record：3 个 big-endian u32 mask、固定 `02 02`、8 个零字节与 `FF 00`；15-byte suffix 的 8-byte tail 是高置信 bit-structured candidate，但具体低位到 `InPossessionRole/OutOfPossessionRole/PlayerInstruction` 的一一映射仍属 hypothesis。此 TAC 证据不自动证明 GameAssembly 将相同字节逐字传入 plugin。
- 可确认 Unity 托管侧有 event/context、`EventToPlugin`/channel 与 wrapper 命名边界；无法仅靠当前静态数据证明每一个 tactic enum/bitmap 的 native packing/calling convention 或 plugin 内部处理。`game_plugin.dll` 代码没有被读取。

## 5. 复现与验证

```text
py -V:3.12 -B scripts/t19_verify.py --build
py -V:3.12 -B scripts/t19_verify.py --selftest
```

自检重新校验输入 hash、USYM method→RVA→`.pdata` 函数定位、输出内每条 direct relative call/RIP 位移与原始 GameAssembly 字节一致，并以无外部依赖的合成指令验证 fallback 解码器。所有输出仅位于 `tracks/t19_gameassembly_disasm/out/`；新增 probe 位于 `lib/x64_static_probe.py`。
'''


def build() -> None:
    if not all(p.is_file() for p in (GA, MD, USYM, T16_MATCH, T16_UI, T15_TAC)):
        raise FileNotFoundError("missing required read-only input or upstream artifact")
    t16_match, t16_ui, t15_tac = parse_source_config()
    pe = PEImage(GA)
    frontend = UnityFrontend(MD, GA, USYM)
    skin_names, match_names, tactic_names = select_names(frontend, t16_match)
    selected_names = skin_names | match_names | tactic_names
    all_indices = {int(m["index"]) for ty in frontend.types if full_type_name(ty) in selected_names
                   for m in frontend.md.type_methods(ty)}
    source_map = source_rows_for_methods(frontend, all_indices)
    type_rows = make_type_inventory(frontend, pe, selected_names, source_map)
    type_by_name = {r["full_name"]: r for r in type_rows}
    method_rows, labels_by_fn, labels_by_method_rva = build_method_and_function_index(
        frontend, pe, selected_names, source_map)
    # Keep callgraph readable while covering every named pipeline/component class.
    graph = make_function_graph(frontend, pe, method_rows, labels_by_fn, labels_by_method_rva, max_nodes=1000)
    literals = string_literal_rows(frontend.md)
    lattice = build_lattice(frontend, pe, type_rows, method_rows, literals, t16_ui, graph)
    match_inventory = [x for x in type_rows if x["full_name"] in match_names]
    tactic_inventory = [x for x in type_rows if x["full_name"] in tactic_names]
    combined = build_match_tactics(frontend, pe, match_inventory, tactic_inventory,
                                   method_rows, labels_by_fn, labels_by_method_rva,
                                   t16_match, t15_tac, graph)
    report = make_report(lattice, combined, graph)
    lattice["function_graph_ref"] = "match_tactics_callgraph.json -> static_callgraph.nodes"
    lattice["selected_method_count"] = len(method_rows)
    lattice["selected_unique_function_count"] = graph["selected_unique_function_count"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "lattice_skin_loader_re.json").write_text(dump_json(lattice), encoding="utf-8")
    (OUT / "match_tactics_callgraph.json").write_text(dump_json(combined), encoding="utf-8")
    (OUT / "REPORT.md").write_text(report, encoding="utf-8")
    (OUT / "DONE.md").write_text(
        "# T19 完成\n\n离线静态产物已生成；输入仅只读。验证：`py -V:3.12 -B scripts/t19_verify.py --selftest`。\n",
        encoding="utf-8")
    print(f"T19 BUILD OK -> {OUT}")
    print(f"  functions={graph['emitted_function_count']} direct_edges={len(graph['edges'])} methods={len(method_rows)}")


def parse_hex(s: str) -> int:
    return int(s, 16)


def selftest() -> int:
    failures: list[str] = []
    def check(cond: bool, msg: str) -> None:
        if not cond:
            failures.append(msg)
    failures.extend([f"x64 probe: {x}" for x in __import__("x64_static_probe").selftest()])
    paths = [OUT / n for n in ARTIFACTS]
    for p in paths:
        check(p.is_file(), f"missing artifact {p.relative_to(ROOT)}")
    if failures:
        print("T19 SELFTEST FAILED:")
        for e in failures:
            print("  -", e)
        return 1
    lattice = json.loads((OUT / "lattice_skin_loader_re.json").read_text(encoding="utf-8"))
    combined = json.loads((OUT / "match_tactics_callgraph.json").read_text(encoding="utf-8"))
    pe = PEImage(GA)
    md = MetadataV39(MD)
    # Check provenance hashes against actual read-only inputs.
    src = lattice["source_hashes"]
    check(src["GameAssembly.dll"] == sha256_file(GA), "GameAssembly hash drift")
    check(src["global-metadata.dat"] == sha256_file(MD), "metadata hash drift")
    check(src["il2cpp.usym"] == sha256_file(USYM), "USYM hash drift")
    check(md.version == 39 and md.sanity == 0xFAB11BAF, "metadata v39 identity")
    check(pe.machine == 0x8664 and pe.function_for_rva(0x41E2FD) is not None, "PE AMD64/.pdata mapping")
    check(len(pe.runtime_functions()) > 100_000, "unexpectedly small .pdata function inventory")
    # Rebuild the known native method RVAs from metadata method table + USYM.
    front = UnityFrontend(MD, GA, USYM)
    target_name = "FM.Lattice.SkinManifest"
    ty = next((t for t in front.types if full_type_name(t) == target_name), None)
    check(ty is not None, "SkinManifest metadata type")
    rva_map = front.method_rva()
    tryparse = next((m for m in front.md.type_methods(ty) if m["name"] == "TryParse"), None) if ty else None
    tryparse_rva = rva_map.get(int(tryparse["index"])) if tryparse else None
    manifest = lattice["schema_reconstruction"]
    check(manifest["manifest_declared_fields_in_metadata_order"] == ["Name", "Sheets"], "SkinManifest fields")
    check(manifest["manifest_filename_literal"]["text"] == "skin.json", "skin.json literal")
    check(manifest["parse_method"]["native_rva"] == f"0x{tryparse_rva:X}", "TryParse USYM RVA")
    # Validate each emitted direct relative target and RIP displacement against original bytes.
    graph = combined["static_callgraph"]
    checked_calls = checked_rips = 0
    for node in graph["nodes"]:
        start = parse_hex(node["function_start_rva"])
        end = parse_hex(node["function_end_rva"])
        f = pe.function_for_rva(start)
        check(bool(f and f["begin_rva"] == start and f["end_rva"] == end), f".pdata range {node['id']}")
        for row in node["direct_calls_and_jumps"]:
            addr = parse_hex(row["instruction_rva"])
            raw = bytes.fromhex(row["instruction_bytes"])
            off = pe.rva_to_offset(addr)
            check(off is not None and pe.data[off:off + len(raw)] == raw, f"call bytes {addr:#x}")
            ro, rs = row.get("relative_offset"), row.get("relative_size")
            if off is not None and ro is not None and rs in (1, 4):
                disp = int.from_bytes(raw[int(ro):int(ro) + int(rs)], "little", signed=True)
                check(addr + len(raw) + disp == parse_hex(row["target_rva"]), f"relative target {addr:#x}")
                checked_calls += 1
        for row in node["rip_relative_references"]:
            addr = parse_hex(row["instruction_rva"])
            raw = bytes.fromhex(row["instruction_bytes"])
            off = pe.rva_to_offset(addr)
            check(off is not None and pe.data[off:off + len(raw)] == raw, f"RIP bytes {addr:#x}")
            do, ds = row.get("displacement_offset"), row.get("displacement_size")
            if off is not None and do is not None and ds == 4:
                disp = int.from_bytes(raw[int(do):int(do) + 4], "little", signed=True)
                check(addr + len(raw) + disp == parse_hex(row["target_rva"]), f"RIP target {addr:#x}")
                checked_rips += 1
    check(checked_calls > 100, "callgraph did not contain enough verifiable call sites")
    check(checked_rips > 50, "callgraph did not contain enough verifiable RIP references")
    labels = [label for n in graph["nodes"] for label in n["method_labels"]]
    check(any("FileSkinAssetLoader::Load" in x for x in labels), "loader function slice in graph")
    check(any("MatchPlaybackController::Update" in x for x in labels), "match Update function slice in graph")
    check(any("TacticRoleMenuModule" in x for x in labels), "tactics function slice in graph")
    tactics = combined["tactics_enum_and_bridge"]
    check("FM.UI.TacticMentalities" in tactics["metadata_enums_and_decoded_constants"], "TacticMentalities enum")
    check("FM.UI.Formation" in tactics["metadata_enums_and_decoded_constants"], "Formation enum")
    check("FM.UI.InPossessionRole" in tactics["metadata_enums_and_decoded_constants"], "InPossessionRole enum")
    check("FM.UI.OutOfPossessionRole" in tactics["metadata_enums_and_decoded_constants"], "OutOfPossessionRole enum")
    if failures:
        print("T19 SELFTEST FAILED:")
        for e in failures:
            print("  -", e)
        return 1
    print(f"T19 SELFTEST OK: PE/.pdata, USYM RVA, manifest, {checked_calls} relative calls, {checked_rips} RIP references")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--build", action="store_true")
    g.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.build:
        build()
        return 0
    return selftest()


if __name__ == "__main__":
    raise SystemExit(main())
