#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T16: offline GameAssembly/game_plugin ABI, UI skin loading and match playback survey.

Builds evidence-backed JSON from the read-only FM27 installation and the verified
T06/T14 artifacts.  It never loads or inspects game_plugin executable code; only
its PE export-name table is parsed.  No game process is launched.

Usage: py -V:3.12 -B scripts/t16_verify.py --build
       py -V:3.12 -B scripts/t16_verify.py --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))
import fm27_config as cfg  # noqa: E402
from il2cpp_v39 import PEImage, UnityFrontend  # noqa: E402

GAME = cfg.GAME_DIR
OUT = ROOT / "tracks" / "t16_gameassembly_deep_re" / "out"
GA = GAME / "GameAssembly.dll"
MD = GAME / "fm_Data" / "il2cpp_data" / "Metadata" / "global-metadata.dat"
USYM = GAME / "fm_Data" / "il2cpp_data" / "il2cpp.usym"
PLUGIN = GAME / "fm_Data" / "Plugins" / "x86_64" / "game_plugin.dll"
T06 = ROOT / "tracks" / "t06_gameassembly_il2cpp" / "out"
T14 = ROOT / "tracks" / "t14_il2cpp_enums_types" / "out"
T03_UI = ROOT / "tracks" / "t03_il2cpp_unity_bridge" / "out" / "ui_skin_architecture.json"
ARTIFACTS = (
    "gameplugin_abi_protocol.json",
    "ui_skin_mod_hooks.json",
    "match_3d_playback_schema.json",
    "REPORT.md",
    "DONE.md",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def pe_export_names_only(path: Path) -> list[str]:
    """Seek-read PE metadata needed to recover export names, and nothing else."""
    with path.open("rb") as f:
        def read_at(offset: int, size: int) -> bytes:
            f.seek(offset)
            data = f.read(size)
            if len(data) != size:
                raise ValueError(f"short PE read at {offset:#x}: {path}")
            return data

        if read_at(0, 2) != b"MZ":
            raise ValueError(f"not an MZ PE: {path}")
        pe = struct.unpack("<I", read_at(0x3C, 4))[0]
        if read_at(pe, 4) != b"PE\0\0":
            raise ValueError(f"invalid PE signature: {path}")
        file_header = read_at(pe + 4, 20)
        nsec = struct.unpack_from("<H", file_header, 2)[0]
        opt_size = struct.unpack_from("<H", file_header, 16)[0]
        opt = pe + 24
        optional = read_at(opt, min(opt_size, 136))
        magic = struct.unpack_from("<H", optional, 0)[0]
        if magic != 0x20B:
            raise ValueError(f"expected PE32+: {path}")
        export_rva, _export_size = struct.unpack_from("<II", optional, 112)
        section_table = opt + opt_size
        sections = []
        for i in range(nsec):
            header = read_at(section_table + 40 * i, 40)
            _vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", header, 8)
            sections.append((va, rawsize, rawptr))

        def rva_to_offset(rva: int) -> int | None:
            candidates = [(va, rawptr + rva - va) for va, rawsize, rawptr in sections
                          if va <= rva < va + rawsize]
            return max(candidates)[1] if candidates else None

        exp_off = rva_to_offset(export_rva)
        if exp_off is None:
            raise ValueError("missing export directory")
        # IMAGE_EXPORT_DIRECTORY: read only NumberOfNames and AddressOfNames.
        n_names = struct.unpack("<I", read_at(exp_off + 24, 4))[0]
        names_rva = struct.unpack("<I", read_at(exp_off + 32, 4))[0]
        names_off = rva_to_offset(names_rva)
        if names_off is None:
            raise ValueError("missing export-name array")
        name_rvas = struct.unpack(f"<{n_names}I", read_at(names_off, 4 * n_names))
        out: list[str] = []
        for name_rva in name_rvas:
            name_off = rva_to_offset(name_rva)
            if name_off is None:
                continue
            chars = bytearray()
            for j in range(4096):
                byte = read_at(name_off + j, 1)[0]
                if byte == 0:
                    break
                chars.append(byte)
            else:
                raise ValueError("unterminated/oversize export name")
            out.append(chars.decode("ascii", "replace"))
        return sorted(set(out))


ASCII_ZSTR = re.compile(rb"[\x20-\x7e]{4,}\x00")
ABI_PREFIX = re.compile(r"(?:^|_)si_|(?:^|_)fm_", re.I)
UI_TERMS = (
    "skins", "graphics", "panels", "languages", "tactics", "editor data",
    "matches", "games", "user_folder", "streamingassets", "config.xml",
    "stylesheet", "themestylesheet", "override", "mod",
)


def scan_rdata(pei: PEImage) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    sec = next(s for s in pei.sections if s["name"] == ".rdata")
    raw = int(sec["raw_offset"])
    blob = pei.data[raw:raw + int(sec["raw_size"])]
    all_strings: list[tuple[int, int, str]] = []
    for m in ASCII_ZSTR.finditer(blob):
        text = m.group()[:-1].decode("ascii", "replace")
        all_strings.append((raw + m.start(), int(sec["virtual_address"]) + m.start(), text))

    abi = []
    for off, rva, text in all_strings:
        low = text.casefold()
        tags = []
        if "game_plugin" in low:
            tags.append("game_plugin")
        if "marshalling_" in low:
            tags.append("marshalling_")
        if ABI_PREFIX.search(text):
            tags.append("si_/fm_ symbol fragment")
        if tags:
            abi.append({"file_offset": f"0x{off:X}", "rva": f"0x{rva:X}",
                        "string": text, "matched_rules": tags})

    counts = {term: sum(term.casefold() in s.casefold() for _, _, s in all_strings)
              for term in UI_TERMS}
    # Keep all path/config/style hits (including negative-search terms such as mod)
    # with offsets, but cap noisy generic "mod" substrings to preserve utility.
    ui_hits = []
    for off, rva, text in all_strings:
        low = text.casefold()
        hits = [term for term in UI_TERMS if term.casefold() in low]
        if hits:
            ui_hits.append({"file_offset": f"0x{off:X}", "rva": f"0x{rva:X}",
                            "string": text, "matched_terms": hits})
    return ({"section": {k: sec[k] for k in ("name", "virtual_address", "virtual_size", "raw_offset", "raw_size")},
             "ascii_nul_string_count_min_length_4": len(all_strings),
             "abi_match_count": len(abi), "abi_matches": abi,
             "ui_keyword_counts": counts, "ui_keyword_match_count": len(ui_hits),
             "ui_keyword_matches": ui_hits}, abi)


def scan_metadata_string_pool(frontend: UnityFrontend) -> dict[str, Any]:
    md = frontend.md
    blob = md.data[md.str_off:md.str_off + md.str_size]
    matches: dict[str, list[dict[str, Any]]] = {k: [] for k in UI_TERMS}
    counts = Counter()
    pos = 0
    while pos < len(blob):
        end = blob.find(b"\0", pos)
        if end < 0:
            end = len(blob)
        raw = blob[pos:end]
        if raw:
            text = raw.decode("utf-8", "replace")
            # Only retain printable strings, avoiding accidental binary fragments.
            if all(ch.isprintable() or ch in "\t\r\n" for ch in text):
                low = text.casefold()
                for term in UI_TERMS:
                    if term.casefold() in low:
                        counts[term] += 1
                        if len(matches[term]) < 250:
                            matches[term].append({
                                "metadata_string_offset": f"0x{pos:X}",
                                "string": text[:500],
                            })
        pos = end + 1
    return {"string_table_file_offset": f"0x{md.str_off:X}",
            "string_table_size": md.str_size,
            "keyword_counts": {k: counts[k] for k in UI_TERMS},
            "matches_capped_at_250_per_term": matches}


def compact_type(frontend: UnityFrontend, names: tuple[str, ...], max_types: int = 120) -> list[dict[str, Any]]:
    rows = []
    for ty in frontend.types:
        full = frontend.type_full_name(ty)
        if any(k.casefold() in full.casefold() for k in names):
            rows.append(frontend.type_record(ty))
            if len(rows) >= max_types:
                break
    return rows


def full_wrapper_type_records(frontend: UnityFrontend, wanted: set[str] | None = None) -> list[dict[str, Any]]:
    rows = []
    for ty in frontend.types:
        full = frontend.type_full_name(ty)
        if not full.endswith("_NativeWrapper"):
            continue
        if wanted is not None and full not in wanted:
            continue
        rows.append(frontend.type_record(ty))
    return rows


def ui_artifact(frontend: UnityFrontend, t06_subs: dict[str, Any], t03: dict[str, Any]) -> dict[str, Any]:
    raw_strings, _ = scan_rdata(frontend.pe)
    meta_strings = scan_metadata_string_pool(frontend)
    ui_classes = compact_type(frontend, (
        "SkinCatalog", "SkinManifest", "SkinReload", "StyleSheetLocalResourceProvider",
        "FileSkinAssetLoader", "ConfinedSkinResolver", "SIStylesheetParser", "UssAssetResolver",
        "GameUISkinManager", "StylesheetConfig", "StylesheetManager", "ReloadSkinEvent",
        "AddressableAssetsLoader", "AddressableAssetPreloaderComponent", "ThemeStyleSheet",
    ), 160)
    indices = sorted({m["index"] for t in ui_classes for m in t.get("methods", [])})
    source_rows = frontend.resolved_samples(indices, limit=max(1, len(indices))) if indices else []

    template_root = GAME / "data" / "game_simulation" / "templates"
    template_files = []
    for path in sorted(p for p in template_root.rglob("*") if p.is_file()):
        rel = path.relative_to(GAME).as_posix()
        row: dict[str, Any] = {"path": rel, "size": path.stat().st_size}
        if path.name.casefold() == "config.xml":
            data = path.read_bytes()
            row["sha256"] = hashlib.sha256(data).hexdigest()
            row["utf8_text"] = data.decode("utf-8-sig", "replace")
        template_files.append(row)
    bundle_root = GAME / "fm_Data" / "StreamingAssets" / "aa" / "StandaloneWindows64"
    bundle_files = sorted(p.name for p in bundle_root.glob("*.bundle"))
    bundle_groups = Counter(name.split("_assets", 1)[0] for name in bundle_files)
    addr_data = GAME / "fm_Data" / "StreamingAssets" / "AddrData"
    addr_data_bundles = sorted(p.name for p in addr_data.glob("*.bundle"))
    addr = t03["addressables"]
    t06_ui = t06_subs["subsystem_3_ui_skin_styles_addressables"]
    source_paths = sorted(set(t06_ui.get("addressables_source_paths", [])) |
                          {s for s in t03["ui_framework"].get("scripting_assemblies", [])})
    relevant_groups = {k: n for k, n in sorted(bundle_groups.items())
                       if k.startswith(("ui-", "graphics"))}
    categories = [
        {"category": "editor data", "evidence": "installed user_folder template; config.xml declares dont_scan=true and dont_recurse=true"},
        {"category": "games", "evidence": "user_folder and shared_user_folder templates; config.xml declares dont_scan=true; shared variant also dont_recurse=true"},
        {"category": "matches", "evidence": "user_folder template; config.xml declares dont_scan=true"},
        {"category": "languages", "evidence": "user_folder template contains example.zip; no directory scanner behavior inferred"},
        {"category": "skins / graphics / panels / tactics", "evidence": "no corresponding directory under shipped user_folder templates; local skin loader classes and UI Addressables groups are separately evidenced below; do not infer generic path override support"},
    ]
    return {
        "scope": "GameAssembly.dll PE .rdata + IL2CPP metadata/USYM + shipped FM27 user_folder template tree and Addressables inventory; static only",
        "source_hashes": {"GameAssembly.dll": sha256_file(GA), "global-metadata.dat": sha256_file(MD),
                          "il2cpp.usym": sha256_file(USYM)},
        "game_plugin_inspection": {"path": str(PLUGIN), "method": "PE export names only", "function_bodies_read": False},
        "gameassembly_rdata_scan": raw_strings,
        "metadata_string_pool_scan": meta_strings,
        "ui_skin_hook_types_methods": ui_classes,
        "ui_skin_hook_method_source_mappings": source_rows,
        "t06_ui_source_paths": t06_ui.get("addressables_source_paths", []),
        "t03_skin_loader_classes": [t for t in t03["ui_framework"]["skin_and_asset_classes"]
                                     if any(k in t["name"].casefold() for k in
                                            ("skin", "style", "addressable", "assetloader", "resolver", "parser"))],
        "skin_loading_evidence": {
            "metadata_literals": t06_ui.get("metadata_strings", {}),
            "static_design_evidence": [
                "SI.Lattice.uss.FileSkinAssetLoader / ConfinedSkinResolver / SIStylesheetParser are named in T03/T06 metadata/source evidence.",
                "FM.UI.GameUISkinManager exposes Initialise/Deinitialise and Skin; GameUISkin enum members FM/FMC.",
                "FM.UI stylesheet configs expose OnLoaded, OnBindingChanged, TryProcessStylesheets, OnProcessStylesheets, PanelOpening/PanelClosed, LanguageChanged.",
                "T03 source-path sample includes FileSkinAssetLoader.cs, ConfinedSkinResolver.cs, SkinCatalog.cs and SkinReloadInput.cs.",
            ],
            "priority_chain": [
                "T03/T06 establish component and class names, not a total runtime precedence order.",
                "Static evidence supports condition-driven stylesheet attachment (binding, selection, language direction/name order, open panels) and local skin resource loading; exact conflict precedence is not asserted without source bodies/runtime traces.",
                "Addressables catalog/bundles form the shipped asset set; there is no generic catalog override/priority proof in the examined metadata.",
            ],
        },
        "shipped_user_folder_templates": {
            "root": str(template_root), "files": template_files,
            "categories_and_limits": categories,
        },
        "addressables_inventory": {
            "settings": addr["settings"],
            "catalog": {k: addr["catalog"].get(k) for k in ("file", "size", "sha256", "hash_file", "ascii_string_count")},
            "aa_bundle_count_on_disk": len(bundle_files),
            "aa_bundle_names_sample": bundle_files[:30],
            "group_counts_relevant": relevant_groups,
            "ui_groups_from_t03_catalog": [g for g in addr["bundles"]["groups"] if g["group"].startswith(("ui-", "graphics"))],
            "t03_catalog_bundle_count": addr["bundles"]["count"],
            "AddrData_bundle_count_on_disk": len(addr_data_bundles),
            "AddrData_bundle_names_sample": addr_data_bundles[:20],
        },
        "override_conclusion": {
            "supported_by_direct_evidence": [
                "Shipped simulation user_folder template paths for editor data, games, matches and a languages example are explicit local data layout evidence.",
                "Skin-specific filesystem loading hooks and stylesheet processors are present by type/method/source-path names; this is not proof every asset type is replaceable.",
                "UI bundles (styles, visual tree assets, fonts, icons, backgrounds) are shipped under Addressables; arbitrary replacement through user folders is not established by these records.",
            ],
            "not_proven": ["generic skins/graphics/panels/tactics user-folder path probing", "arbitrary Addressables catalog precedence", "a complete runtime search order", "whether a specific UI asset can be replaced without a bundle"],
        },
    }


def abi_artifact(frontend: UnityFrontend, native: dict[str, Any], core: dict[str, Any]) -> dict[str, Any]:
    rdata, _ = scan_rdata(frontend.pe)
    export_names = pe_export_names_only(PLUGIN)
    export_set = set(export_names)
    abi_symbols = rdata["abi_matches"]
    symbol_names = {r["string"] for r in abi_symbols}
    matched = sorted(export_set & symbol_names)
    plugin_related_exports = [n for n in export_names if any(x in n.casefold() for x in
                               ("game_plugin", "marshalling_", "set_func_ptr", "layout_signature", "sicore__si__"))]
    marshalling = native["autogen_marshalling_types"]
    delegate_names = [t["full_name"] for t in marshalling if t["full_name"].endswith("_Delegate")]
    abi_struct_names = ("EventToPlugin", "UiRecordID", "EventToPluginContext", "EventToPluginBoundIdContext",
                        "ChannelData", "ChannelAction", "PluginData", "NativeExceptionsQueue")
    structs = [s for s in core["structs"] if any(k.casefold() in s["full_name"].casefold() for k in abi_struct_names)]
    wrappers = [t for t in marshalling if any(k in t["full_name"] for k in
                ("IGamePlugin_NativeWrapper", "IPluginDataReceiver", "IPluginMatch", "IEmbeddedDataCallback"))]
    full_wrappers = full_wrapper_type_records(frontend)
    native_methods = native["native_methods"]
    raw_targets = [r["string"] for r in abi_symbols]
    callbacks = [n for n in plugin_related_exports if n.endswith("_set_func_ptr")]
    game_plugin_methods = [n for n in plugin_related_exports if "game_plugin__fm__gameplugin__i_game_plugin_" in n]
    return {
        "scope": "Unity/IL2CPP-side static binding evidence plus game_plugin.dll PE export names only; game_plugin code/sections/function addresses are not read",
        "sources": {
            "GameAssembly.dll": {"path": str(GA), "size": GA.stat().st_size, "sha256": sha256_file(GA)},
            "global-metadata.dat": {"path": str(MD), "sha256": sha256_file(MD)},
            "il2cpp.usym": {"path": str(USYM), "sha256": sha256_file(USYM)},
            "game_plugin.dll": {"path": str(PLUGIN),
                                "inspection_limit": "PE export names only; no code, entry RVAs, ordinals, or DLL-wide hash read",
                                "named_export_count": len(export_names)},
        },
        "counts": {"managed_native_methods_from_T06": native["native_method_count"],
                   "managed_Marshal_methods_from_T06": native["marshal_method_count"],
                   "autogen_marshalling_types_from_T06": native["autogen_marshalling_type_count"],
                   "plugin_named_exports_read": len(export_names),
                   "GameAssembly_rdata_symbol_strings": len(abi_symbols),
                   "exact_plugin_export_to_rdata_name_matches": len(matched)},
        "GameAssembly_rdata_abi_strings": abi_symbols,
        "plugin_export_names": export_names,
        "plugin_related_export_names": plugin_related_exports,
        "exact_export_rdata_name_matches": matched,
        "plugin_related_exports_without_exact_rdata_match": sorted(set(plugin_related_exports) - symbol_names),
        "managed_native_method_table": native_methods,
        "autogen_marshalling_types": marshalling,
        "selected_event_and_data_structs_from_T14": structs,
        "T06_marshalling_struct_inventory": native["marshalling_structs"],
        "selected_native_wrapper_and_callback_types_T06_abbreviated": wrappers,
        "all_native_wrapper_types_full_method_tables_from_metadata": full_wrappers,
        "reverse_pinvoke_delegate_type_names": delegate_names,
        "duplex_evidence": {
            "unity_to_plugin": {
                "exported_interface_method_names": game_plugin_methods,
                "event_payload_types": [s for s in structs if "EventToPlugin" in s["full_name"] or "UiRecordID" in s["full_name"]],
                "evidence_note": "GameAssembly contains EventToPlugin* and IGamePlugin_* name strings; T14 supplies the managed field declarations. Names establish the bridge surface, not argument ABI widths or semantics beyond field names.",
            },
            "plugin_to_unity": {
                "callback_setter_export_names": callbacks,
                "reverse_pinvoke_delegate_types": delegate_names,
                "evidence_note": "Export setter names and managed delegate wrapper names evidence callback registration/data response/language notification directions. Callback signatures are not reconstructed here.",
            },
            "bindable_data_plane": {
                "evidence": "T06 includes FM.UI.InteropDataHandler BindingTree / OnBindingTreeOnOnChanged / UpdateChannel / OnChannelDataChanged and SI.Bindable reference registration types.",
                "limitations": "No transport packet bytes, per-field ABI layout, or channel priority ordering inferred from identifiers alone.",
            },
        },
        "layout_and_semantics_limits": [
            "GameAssembly.dll does not import game_plugin.dll per T06 PE import table; the managed generated wrappers and native export names are the observed seam.",
            "No function body in game_plugin.dll was read. Export ordinal, entry RVA, code bytes and decryption/bypass were intentionally excluded.",
            "T14 supplies field names plus raw type tags only; this task does not claim field offsets, packing, pointer ownership, calling convention, or full function signatures.",
            "EventToPlugin and marshalling names prove an interface surface but not exact send/receive serialization behavior.",
        ],
    }


def match_artifact(frontend: UnityFrontend, native: dict[str, Any], core: dict[str, Any], enums: dict[str, Any], subs: dict[str, Any]) -> dict[str, Any]:
    types = compact_type(frontend, (
        "MatchPlaybackController", "MatchComponent", "Match3DBuilder", "Match3DAnimation",
        "MatchScene", "MatchFrame", "MatchEventData", "MatchEventList", "MatchStateCache",
        "PlayerVisuals3D", "AnimatedCharacter", "SingleAnimationController", "MatchCommentaryComponent",
    ), 100)
    # Keep only relevant match/animation protocol structs, with original T14 field order and opaque type tags.
    data_structs = [s for s in core["structs"] if s["namespace"].startswith(("SI.Match", "SI.Anim"))]
    enum_map = enums["enums"]
    match_enums = {name: value for name, value in enum_map.items()
                   if name.startswith(("FM.Match", "SI.Match", "SI.Anim", "SI.MatchTypes"))}
    wanted_wrappers = ("SI_Match_IPluginMatchInterface_NativeWrapper",
                       "SI_Match_IPluginMatchPlaybackInterface_NativeWrapper",
                       "SI_Match_Anim_IMatches_NativeWrapper",
                       "SI_Anim_ICharacters_NativeWrapper",
                       "SI_Anim_IAnimationPackOracle_NativeWrapper")
    wrappers = full_wrapper_type_records(frontend, set(wanted_wrappers))
    selected_indices = sorted({m["index"] for t in types for m in t.get("methods", [])})
    sources = frontend.resolved_samples(selected_indices, limit=min(len(selected_indices), 300)) if selected_indices else []
    playback_wrapper = next((t for t in wrappers if t["full_name"] == wanted_wrappers[1]), {"methods": []})
    playback_method_names = [m["name"] for m in playback_wrapper.get("methods", [])]
    match_dump = subs["subsystem_1_match_engine_and_pkm_bridge"]
    match_methods = [r for r in match_dump.get("cross_validation", [])
                     if any(k in r.get("symbol", "").casefold() for k in ("playback", "match", "animation", "replay"))]
    return {
        "scope": "managed FM.Match + SI.Match/SI.Anim metadata declarations and generated wrapper method names; no runtime frame capture",
        "counts": {"FM.Match_usym_distinct_methods_T06": 1308,
                   "T14_struct_catalog_total": len(core["structs"]),
                   "selected_SI_Match_or_SI_Anim_type_record_count": len(data_structs),
                   "selected_match_enum_count": len(match_enums)},
        "frame_and_event_data_types_and_fields": data_structs,
        "match_and_animation_enums": match_enums,
        "unity_match_runtime_types": types,
        "unity_match_runtime_method_source_mappings": sources,
        "T06_match_USYM_cross_validation_samples": match_methods,
        "plugin_interface_wrappers_full_method_tables": wrappers,
        "playback_interface_methods_relevant_to_frame_access": [n for n in playback_method_names if any(k in n.casefold() for k in
            ("ball", "entity", "camera", "event", "tick", "time", "playback", "sync", "seek"))],
        "known_static_dataflow": [
            {"stage": "setup / identity", "evidence": "SI.Match.PluginMatchSetup, MatchInfo, UniqueIds, MatchEntitySetup, MatchStadiumSetup and environment/lighting/weather setup records"},
            {"stage": "playback state", "evidence": "SI.Match.MatchState fields Flags, TimeSlice, CatchingUpToTimeSlice, Time, InjuryTime, HomeGoals, AwayGoals, ClockMinutes, ClockSeconds, matchEventsUpdateSize and matchStopTimeInfosUpdateSize"},
            {"stage": "event/commentary", "evidence": "SI.Match.MatchEventsUpdate, MatchEvent, StopTimeInfo and commentary enums; FM.Match MatchEventData/List and MatchPlaybackController.OnEventFromPlugin are separately present"},
            {"stage": "3D objects / animation", "evidence": "SI.Match.Anim.MatchObjectState(transform, visible), BallContact(time, position, id), BallVelocity(incoming, outgoing); SI_Match_Anim_IMatches methods include UpdateToTime/GetObjectsStates/UpdateNetsToTime; SI_Anim_ICharacters exposes character setup/animation methods"},
            {"stage": "playback accessors", "evidence": "IPluginMatchPlaybackInterface wrapper method names include GetBallPosition, GetBallWorldTransform, GetEntityWorldTransform, GetCameraFocalPoint, RequestMatchEventsUpdate, RequestMatchStopTimeInfosUpdate and Tick; names establish access points, not return structure layout"},

            {"stage": "camera / weather", "evidence": "SI.Match.CameraFocalPoint(position, type), FM.Match.Camera types and MatchLightingAndWeatherSetup fields are present; camera/environment values are setup/control records, not proof of one frame packet layout"},
        ],
        "explicitly_unresolved": [
            "No fixed 22-player array is demonstrated: MatchEntitySetup is one declaration, and PluginMatchSetup carries entityCount; the managed declarations do not prove an exactly-22 packet.",
            "No complete per-frame player position/orientation/action-ID table is available in these managed declarations. MatchObjectState exposes a transform and visibility; identity/index mapping and native per-entity packet layout remain outside the evidence.",
            "Ball position/rotation is not a field of SI.Match.MatchState; only BallContact.position and BallVelocity incoming/outgoing are named here. Do not conflate setup, event data and continuous frame state.",
            "Raw T14 type_tag values are retained but not decoded into sizes/ABI offsets; SI.Match/SI.Anim structs do not establish native packing by themselves.",
            "Weather is established by MatchLightingAndWeatherSetup at match setup level. A per-frame weather update feed is not evidenced.",
        ],
        "protocol_caveat": "This is the maximal managed-side schema visible in metadata and USYM, not a reconstruction of hidden native game_plugin/game engine code or captured live traffic.",
    }


def report_text(abi: dict[str, Any], ui: dict[str, Any], match: dict[str, Any]) -> str:
    raw = ui["gameassembly_rdata_scan"]
    ui_counts = raw["ui_keyword_counts"]
    exp = abi["counts"]
    relevant_groups = ui["addressables_inventory"]["group_counts_relevant"]
    group_lines = "\n".join(f"- `{name}`：{count} bundle" for name, count in relevant_groups.items()) or "- 未发现以 ui-/graphics 开头的 bundle 组。"
    matches = abi["exact_export_rdata_name_matches"]
    exp_examples = "、".join(f"`{n}`" for n in matches[:8]) or "（无精确匹配）"
    class_names = [t["full_name"] for t in ui["ui_skin_hook_types_methods"]]
    chosen_ui = "、".join(f"`{n}`" for n in class_names[:18])
    type_names = [s["full_name"] for s in match["frame_and_event_data_types_and_fields"]]
    match_examples = "、".join(f"`{n}`" for n in type_names[:18])
    return f"""# T16 — GameAssembly 双工 ABI、UI/Skin 与 Match 3D 静态深度逆向

> 只读源 `{GAME}`；使用 `py -V:3.12 -B`；未启动游戏、未动态调试。`game_plugin.dll` 只读 PE 导出**名称表**，不读代码、入口 RVA 或节内容。每个 JSON 都由 `scripts/t16_verify.py` 从静态输入重建并自检。

## 1. 取证基线与方法

- `GameAssembly.dll`：{abi['sources']['GameAssembly.dll']['size']:,} bytes，SHA-256 `{abi['sources']['GameAssembly.dll']['sha256']}`；`.rdata` 字符串扫描限 ASCII NUL 终止、最短 4 字节，记录 raw file offset 与 RVA。
- `global-metadata.dat` / `il2cpp.usym` 的 SHA-256 分别为 `{abi['sources']['global-metadata.dat']['sha256']}` / `{abi['sources']['il2cpp.usym']['sha256']}`。托管方法/类型/USYM 来自 T06 验证工具 `UnityFrontend`；结构字段/枚举来自 T14 的 800 条类型/字段记录及枚举产物。
- `game_plugin.dll`：脚本只 seek 读取定位 PE 导出名称所需的头部/节映射、导出名称数组与具名字符串；不读取整个 DLL、不取导出 RVA/序数/机器码、不计算 DLL 全文件 hash。具名导出数为 {abi['counts']['plugin_named_exports_read']}。

## 2. Unity ↔ Plugin 双工 C ABI

### 2.1 可观察边界

T06 记录托管侧原生桥接方法 **{exp['managed_native_methods_from_T06']}**（`Marshal_*` **{exp['managed_Marshal_methods_from_T06']}**），自动生成 marshalling 类型 **{exp['autogen_marshalling_types_from_T06']}**；本脚本另从 global-metadata 直接展开每个 `_NativeWrapper` 的完整方法名表，避免 T06 展示层的 24 项截断。本次在 `.rdata` 命中 {exp['GameAssembly_rdata_symbol_strings']} 个 `game_plugin` / `marshalling_` / `si_` / `fm_` 名族字符串；从 plugin 导出表读出 {exp['plugin_named_exports_read']} 个名称，其中 {exp['exact_plugin_export_to_rdata_name_matches']} 个与 `.rdata` 名称精确相同（例如 {exp_examples}）。完整偏移、RVA、名称及未匹配项见 `gameplugin_abi_protocol.json`。

### 2.2 双向方向

- **Unity → plugin（托管发起）**：导出名称存在 `i_game_plugin_initialise/shutdown/tick/send_event/send_sicore_event/open_channels/perform_channel_actions/update_channel_data/handle_input_method_change`；T06/T14 元数据可见 `EventToPlugin`、`EventToPluginContext`、`EventToPluginBoundIdContext`、`UiRecordID` 等数据类型/字段。这里只把符号与字段清单作为接口证据，不把名字扩张成未经验证的参数 ABI。
- **plugin → Unity（回调/数据返回）**：导出名称存在 `IPluginDataReceiver_*_set_func_ptr`，托管端有逆向 P/Invoke delegate 类型；结合 T06 `InteropDataHandler.BindingTree`、`OnBindingTreeOnOnChanged`、`UpdateChannel`、`OnChannelDataChanged`，可确认回调注册与绑定树更新的托管边界。
- **layout**：`*_layout_signature`、`*_pod_signature` 名称以及 `*_Extras.CheckLayoutSignature` 显示生成绑定具备布局一致性校验入口；T06 列出的 9 个 marshalling wrapper struct 与本次从 metadata 展开的全部 `_NativeWrapper` 方法表见 JSON。当前证据没有给出字段字节偏移、具体 calling convention、native 参数宽度或完整签名，故不输出虚构的 C struct 布局。

### 2.3 取证边界

`GameAssembly.dll` 的 import 表不含 `game_plugin.dll`（T06 已验证），所以可见的是 Unity/IL2CPP 的包装器、字符串和 plugin 的公开导出名，不能据此还原插件内部实现。导出名只读扫描，不对 Denuvo 段做任何操作。

## 3. UI / Skin / 用户目录 / Addressables

### 3.1 实证 hook

元数据与 T03 USYM 源路径指向 `SkinCatalog`、`SkinManifest`、`SkinReloadInput/Report`、`StyleSheetLocalResourceProvider`、`FileSkinAssetLoader`、`ConfinedSkinResolver`、`SIStylesheetParser`、`UssAssetResolver`、`FM.UI.GameUISkinManager`、binding/language/panel stylesheet config。`SkinCatalog` 具有 `Resolve/Rescan/CollectSkin`，`FileSkinAssetLoader` 具有 `Load/LoadTexture/LoadFont/IsSupportedImage/IsSupportedFont`，`ConfinedSkinResolver` 具有 `TryConfinePath/IsWithin`；具体 RVA 与能关联到 USYM 的源码路径/行号见 `ui_skin_mod_hooks.json`。源码路径可定位到 Lattice `SkinCatalog.cs`、`SkinReloadInput.cs`、`FileSkinAssetLoader.cs` 和 `ConfinedSkinResolver.cs`。

### 3.2 文件覆盖能力：不把“存在字符串”误写成“支持覆盖”

GameAssembly `.rdata` 对目标关键词的命中计数（均为字符串子串匹配，不等同于运行时分支）：`skins={ui_counts['skins']}`、`graphics={ui_counts['graphics']}`、`panels={ui_counts['panels']}`、`languages={ui_counts['languages']}`、`tactics={ui_counts['tactics']}`、`editor data={ui_counts['editor data']}`、`matches={ui_counts['matches']}`、`games={ui_counts['games']}`、`user_folder={ui_counts['user_folder']}`、`StreamingAssets={ui_counts['streamingassets']}`、`config.xml={ui_counts['config.xml']}`、`StyleSheet={ui_counts['stylesheet']}`、`ThemeStyleSheet={ui_counts['themestylesheet']}`、`override={ui_counts['override']}`。另附 metadata string pool 的独立扫描结果；零命中只表示该字符串字面量未命中，不证明没有动态拼接路径。

安装目录 `data/game_simulation/templates` 实际包含 user/shared_user_folder 的 `editor data`、`games`、`matches` 模板，以及 `user_folder/languages/example.zip`、`user_folder/crash dumps`；其 `config.xml` 包含 `dont_scan` / `dont_recurse` 配置。它们支持的是模拟数据/用户目录布局结论，不能直接等同于 UI 素材覆盖路径。

### 3.3 UI 资源交付路径和保守优先级结论

`fm_Data/StreamingAssets/aa/StandaloneWindows64` 实际 bundle 数 {ui['addressables_inventory']['aa_bundle_count_on_disk']}，T03 catalog 计数 {ui['addressables_inventory']['t03_catalog_bundle_count']}；相关 bundle 组：
{group_lines}

可证实的 hook 包含本地 skin 文件资源 loader、受限 resolver、USS parser，以及按 binding/selection/language/panel 状态处理 stylesheet 的组件。Addressables/catalog 提供内置 UI 资源集合。现有静态数据**没有证明完整的目录搜索优先级或通用 Addressables 覆盖 precedence**，因此报告不臆造启动调用链，不声称任意图标、UXML、字体或背景均能靠本地文件替换。证据不足的 skins/graphics/panels/tactics 路径结论列在 JSON 的 `override_conclusion.not_proven`。

## 4. Match 3D 回放与 SIAnim

T06 的 USYM 统计给出 `FM.Match` 1,308 个不同方法；此产物把 managed controller、T14 中 SI.Match/SI.Anim 字段类型记录（含 enum 项）和匹配枚举按原始声明输出。重点托管端类型包括 `FM.Match.MatchPlaybackController`、`Match3DBuilder`、`Match3DAnimation`、`MatchScene`、`MatchFrame`、`FM.UI.MatchStateCache`；T14 可见的数据类型样例：{match_examples}（完整字段顺序与 raw type tag 见 JSON）。Playback wrapper 的完整托管方法表还明确包括 `GetBallPosition`、`GetBallWorldTransform`、`GetEntityWorldTransform`、`GetCameraFocalPoint`、`RequestMatchEventsUpdate`、`RequestMatchStopTimeInfosUpdate` 与 `Tick`；这些是 accessors/操作名，并不解出返回缓冲区布局。

静态数据流可以落到如下接口层次：

1. **setup**：`SI.Match.PluginMatchSetup` 的 `entityCount`；`MatchInfo`、`UniqueIds`、`MatchEntitySetup` 和 stadium/environment/lighting/weather setup 结构。
2. **playback cursor/state**：`SI.Match.MatchState` 中 time slice、catch-up、time/injury、比分、时钟、事件更新尺寸和 stop-time 更新尺寸；`MatchEventsUpdate` 给出 `FirstEventIndex` 与 `TacticalChange`。
3. **events/commentary**：`MatchEvent` / `StopTimeInfo`，配合 `FM.Match.MatchEventData/List` 与控制器的 `OnEventFromPlugin`。
4. **3D/SIAnim**：`MatchObjectState(transform, visible)`、`BallContact(time, position, id)`、`BallVelocity(incoming, outgoing)`；`IPluginMatchPlaybackInterface` 有 playback initialization/data update/tick，`SI_Match_Anim_IMatches` 有 `UpdateToTime`、`GetObjectsStates`、`UpdateNetsToTime` 等，`SI_Anim_ICharacters` 暴露创建/角色骨架/LOD/动作相关接口。
5. **摄像机/环境**：`CameraFocalPoint(position,type)`、FM.Match Camera 类，以及 setup 级 `MatchLightingAndWeatherSetup` 字段。

### 4.1 明确未知，而非伪造“全帧表”

`entityCount` 是变量字段，证据没有固定 22 的常量/数组；因此不宣称固定 22 球员包。托管声明也没有完整的每帧球员 position/orientation/action ID 映射表。`MatchObjectState.transform` 不足以确定对象 ID 索引关系；`BallContact.position` 不是连续球坐标帧字段；天气为 setup 配置证据而非每帧更新证据。T14 `type_tag` 原样保留但没有在本任务中解码成 native 大小/偏移。

## 5. 复现与验证

```text
py -V:3.12 -B scripts/t16_verify.py --build
py -V:3.12 -B scripts/t16_verify.py --selftest
```

自检会重新解析 GameAssembly、global-metadata、USYM 和 game_plugin 的**导出名称表**，与 T06/T14/T03 上游证据重建三个 JSON 及本报告，逐项比较输出；任何源文件缺失、结构/名称/计数变化或产物不一致都会非零退出。`game_plugin.dll` 仅读导出名；未触碰其代码实现。
"""


def build_outputs() -> dict[str, str]:
    required = (GA, MD, USYM, PLUGIN,
                T06 / "native_bridge_full.json", T06 / "subsystems_dump.json",
                T14 / "core_structs_fields.json", T14 / "all_fm_si_enums.json", T03_UI)
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise FileNotFoundError("missing required evidence inputs: " + ", ".join(missing))
    native = load_json(T06 / "native_bridge_full.json")
    subs = load_json(T06 / "subsystems_dump.json")
    core = load_json(T14 / "core_structs_fields.json")
    enums = load_json(T14 / "all_fm_si_enums.json")
    t03 = load_json(T03_UI)
    frontend = UnityFrontend(MD, GA, USYM)
    abi = abi_artifact(frontend, native, core)
    ui = ui_artifact(frontend, subs, t03)
    match = match_artifact(frontend, native, core, enums, subs)

    # Hard assertions tie derived results to upstream verified counts and concrete records.
    assert native["native_method_count"] == 108 and native["marshal_method_count"] == 99
    assert len(core["structs"]) == 800
    assert t03["addressables"]["bundles"]["count"] == 537
    assert ui["addressables_inventory"]["aa_bundle_count_on_disk"] == 537
    assert any(s["full_name"] == "SI.Match.MatchState" for s in match["frame_and_event_data_types_and_fields"])
    assert any(s["full_name"] == "SI.Match.Anim.MatchObjectState" for s in match["frame_and_event_data_types_and_fields"])
    assert any(t["full_name"] == "SI_Match_IPluginMatchPlaybackInterface_NativeWrapper"
               and any(m["name"] == "SI_Match_IPluginMatchPlaybackInterface_GetEntityWorldTransform" for m in t["methods"])
               for t in match["plugin_interface_wrappers_full_method_tables"])
    assert abi["counts"]["exact_plugin_export_to_rdata_name_matches"] > 0
    assert any("FileSkinAssetLoader" in p for p in ui["t06_ui_source_paths"] +
               t03["addressables"].get("catalog", {}).get("file", "").splitlines()) or any(
                   "FileSkinAssetLoader" in str(t) for t in ui["t03_skin_loader_classes"])

    return {
        ARTIFACTS[0]: dump_json(abi),
        ARTIFACTS[1]: dump_json(ui),
        ARTIFACTS[2]: dump_json(match),
        ARTIFACTS[3]: report_text(abi, ui, match),
        ARTIFACTS[4]: "# T16 完成标记\n\n- 三份 JSON 证据产物及 `REPORT.md` 已生成。\n- 静态离线；只读安装目录；未启动或调试游戏。\n- `game_plugin.dll` 仅读取 PE 导出名称表，未分析其代码。\n- 验证：`py -V:3.12 -B scripts/t16_verify.py --selftest`。\n",
    }


def build() -> int:
    outputs = build_outputs()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in outputs.items():
        (OUT / name).write_text(text, encoding="utf-8")
    print(f"T16 BUILD OK -> {OUT}")
    for name in ARTIFACTS[:3]:
        print(f"  {name}: {(OUT / name).stat().st_size:,} bytes")
    return 0


def selftest() -> int:
    failures = []
    try:
        expected = build_outputs()
    except Exception as exc:
        print(f"T16 SELFTEST FAILED: source rebuild failed: {exc}")
        return 1
    for name, text in expected.items():
        path = OUT / name
        if not path.is_file():
            failures.append(f"missing output: {name}")
            continue
        actual = path.read_text(encoding="utf-8")
        if actual != text:
            failures.append(f"output differs from rebuilt static evidence: {name}")
    if failures:
        print("T16 SELFTEST FAILED:")
        for failure in failures:
            print("  - " + failure)
        return 1
    abi = json.loads(expected[ARTIFACTS[0]])
    ui = json.loads(expected[ARTIFACTS[1]])
    match = json.loads(expected[ARTIFACTS[2]])
    print("T16 SELFTEST PASS")
    print(f"  exports={abi['counts']['plugin_named_exports_read']}; exact name joins={abi['counts']['exact_plugin_export_to_rdata_name_matches']}; "
          f".rdata ABI strings={abi['counts']['GameAssembly_rdata_symbol_strings']}")
    print(f"  UI bundles={ui['addressables_inventory']['aa_bundle_count_on_disk']}; skin hooks={len(ui['ui_skin_hook_types_methods'])}; "
          f"SI.Match/SI.Anim type records={match['counts']['selected_SI_Match_or_SI_Anim_type_record_count']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="T16 FM27 static deep reverse-engineering verifier")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", action="store_true", help="rebuild the evidence reports")
    group.add_argument("--selftest", action="store_true", help="rebuild from sources and compare all outputs")
    args = parser.parse_args()
    return build() if args.build else selftest()


if __name__ == "__main__":
    sys.exit(main())
