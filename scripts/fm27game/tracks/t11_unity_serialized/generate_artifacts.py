#!/usr/bin/env python3
"""T11 artifact generator: reproducible pure-offline dumps from local game files."""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "lib"))

import unity_serialized as us  # noqa: E402

GAME_DATA = Path(r"<steam-lib>/steamapps/common/Football Manager 27\fm_Data")
ASSETS_DIR = GAME_DATA / "StreamingAssets" / "aa" / "StandaloneWindows64"
OUT_DIR = REPO_ROOT / "tracks" / "t11_unity_serialized" / "out"

NON_BUNDLE_FILES = [
    "globalgamemanagers.assets",
    "resources.assets",
    "sharedassets0.assets",
    "globalgamemanagers",
    "level0",
]

BUNDLE_FILES = [
    "ui-styles_assets_.bundle",
    "ui-styles_assets_match.bundle",
    "ui-styles_assets_common.bundle",
    "ui-styles_assets_default.bundle",
    "ui-styles_assets_1x.bundle",
    "ui-fonts_assets_bundesliga.bundle",
    "ui-backgrounds_assets_.bundle",
    "performance_assets_all.bundle",
    "sibindable_assets_all.bundle",
    "projectconfigurationassets_assets_all.bundle",
    "graphics_assets_all.bundle",
    "shaders_assets_shadermanagerdata.bundle",
    "gamemodules_assets_.bundle",
    "ui-bounds_assets_all.bundle",
    "ui-factoryxml_assets_all.bundle",
]

GLOBAL_OBJECT_NAMES = {
    0: "PlayerSettings", 1: "InputManager", 2: "TagManager",
    3: "BuildSettings", 4: "GraphicsSettings", 5: "ShaderManager",
    6: "Physics2DSettings", 7: "CameraSettings", 8: "AudioManager",
    9: "UnityConnectSettings", 10: "BuildTargetSettings",
    11: "QualitySettings", 12: "ResourceManager",
    13: "NavMeshProjectSettings", 14: "PhysicsManager",
    15: "GridSettings", 16: "ClusterInputManager",
    17: "VFXManager", 18: "XRSettings",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def jsonable(value):
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    return value


def compact_type(t: dict) -> dict:
    return {
        "class_id": t.get("class_id"),
        "stripped": t.get("stripped"),
        "script_type_index": t.get("script_type_index"),
        "script_id": t.get("script_id"),
        "old_type_hash": t.get("old_type_hash"),
        "node_count": len(t.get("nodes", [])),
        "tree_root": (t.get("tree") or {}).get("name"),
        "type_dependencies": t.get("type_dependencies", []),
        "class_name": t.get("class_name"),
        "namespace": t.get("namespace"),
        "assembly_name": t.get("assembly_name"),
    }


def compact_object(o: dict, *, with_strings: bool = False,
                   with_decoded: bool = False) -> dict:
    out = {k: o.get(k) for k in (
        "index", "path_id", "byte_start", "byte_size", "type_index",
        "class_id", "file_offset", "sha256")}
    if with_strings:
        payload_size = min(o["byte_size"], 4096)
        # Recover the payload from file_offset via source file in caller instead.
    if with_decoded and "decoded" in o:
        out["decoded"] = jsonable(o["decoded"])
    return out


def dump_non_bundles(spec: dict) -> None:
    parsed_files: dict[str, dict] = {}
    summaries = []
    for name in NON_BUNDLE_FILES:
        path = GAME_DATA / name
        result = us.parse_file(path)
        parsed = result["serialized"]
        parsed_files[name] = parsed
        summary = result["summary"]
        summary["file_sha256"] = sha256_file(path)
        summary["file_size_on_disk"] = path.stat().st_size
        summary["object_table"] = {
            "first_entry_offset": parsed["object_table_offset"],
            "last_entry_end": parsed["object_table_end"],
            "record_size": 24,
            "fields": ["path_id:i64", "byte_start:u64", "byte_size:u32",
                       "type_index:i32"],
            "first_object": {k: parsed["objects"][0][k] for k in
                             ("path_id", "byte_start", "byte_size", "type_index")},
            "last_object": {k: parsed["objects"][-1][k] for k in
                            ("path_id", "byte_start", "byte_size", "type_index")},
        }
        summaries.append(summary)
    spec["non_bundle_files"] = summaries

    # Global manager objects: class names are derived from Unity built-in class
    # IDs verified by the actual payload strings; raw strings/sha256 are kept
    # as evidence because these files are built without embedded TypeTrees.
    gm_path = GAME_DATA / "globalgamemanagers"
    gm = parsed_files["globalgamemanagers"]
    gm_data = gm_path.read_bytes()
    global_objects = []
    for o in gm["objects"]:
        payload = gm_data[o["file_offset"]:o["file_offset"] + o["byte_size"]]
        global_objects.append({
            **compact_object(o),
            "unity_class_name": GLOBAL_OBJECT_NAMES.get(o["index"], "Unknown"),
            "printable_strings": us.extract_strings(payload, min_len=4, max_items=120),
        })
    ga = parsed_files["globalgamemanagers.assets"]
    ga_data = (GAME_DATA / "globalgamemanagers.assets").read_bytes()
    selected = []
    wanted = ["Sprite", "Texture2D", "MonoBehaviour"]
    for o in ga["objects"]:
        if o["class_id"] not in (28, 114, 213) or o["byte_size"] < 64:
            continue
        payload = ga_data[o["file_offset"]:o["file_offset"] + o["byte_size"]]
        name = us.extract_strings(payload, min_len=3, max_items=1)
        if o["class_id"] in (28, 114) and not name:
            continue
        selected.append({
            **compact_object(o),
            "unity_class_name": {28: "Texture2D", 114: "MonoBehaviour",
                                 213: "Sprite"}[o["class_id"]],
            "first_string": name[0] if name else None,
            "printable_strings": us.extract_strings(payload, min_len=4, max_items=40),
        })
    dump = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_root": str(GAME_DATA),
        "method": "pure offline v22 SerializedFile header/table parsing; "
                  "TypeTree-stripped objects reported as raw strings+sha256",
        "globalgamemanagers": {
            "source": str(gm_path), "file_sha256": sha256_file(gm_path),
            "summary": us.summarize_serialized_file(gm),
            "types": [compact_type(t) for t in gm["types"]],
            "script_types": gm["script_types"],
            "externals": gm["externals"],
            "objects": global_objects,
        },
        "globalgamemanagers_assets": {
            "source": str(GAME_DATA / "globalgamemanagers.assets"),
            "file_sha256": sha256_file(GAME_DATA / "globalgamemanagers.assets"),
            "summary": us.summarize_serialized_file(ga),
            "object_count": len(ga["objects"]),
            "selected_named_objects": selected[:400],
        },
        "resources_and_shared": {
            name: {"summary": us.summarize_serialized_file(parsed_files[name]),
                   "externals": parsed_files[name]["externals"],
                   "type_counts": len(parsed_files[name]["types"]),
                   "object_count": len(parsed_files[name]["objects"]),
                   "class_counts": us.summarize_serialized_file(parsed_files[name])["object_class_counts"]}
            for name in ("resources.assets", "sharedassets0.assets", "level0")
        },
        "external_resource_files": [
            {"path": str(GAME_DATA / n), "size": (GAME_DATA / n).stat().st_size,
             "sha256": sha256_file(GAME_DATA / n)}
            for n in ("globalgamemanagers.assets.resS", "resources.assets.resS")
        ],
    }
    (OUT_DIR / "global_managers_dump.json").write_text(
        json.dumps(jsonable(dump), ensure_ascii=False, indent=2), encoding="utf-8")


def find_stylesheet_object(path: Path, *, prefer_name: str | None = None) -> dict | None:
    result = us.parse_file(path)
    fallback = None
    for cab in result["bundle"]["cabs"]:
        if cab.get("kind") != "serialized_file" or "error" in cab:
            continue
        # Reload only the CAB SerializedFile with decoded objects.
        from unityfs_codec import extract_cab, parse_unityfs  # local helper
        bundle = parse_unityfs(path.read_bytes())
        name, cab_bytes = extract_cab(bundle, cab["name"])
        parsed = us.parse_serialized_file(cab_bytes, source=f"{path}::{name}")
        for o in parsed["objects"]:
            value = (o.get("decoded") or {}).get("value")
            if isinstance(value, dict) and "m_Rules" in value and "strings" in value:
                record = {"name": value.get("m_Name"), "path": path,
                          "bundle_result": result, "cab": cab, "cab_name": name,
                          "object": o, "value": value}
                if prefer_name and value.get("m_Name") == prefer_name:
                    return record
                if fallback is None:
                    fallback = record
    if fallback is not None:
        return fallback
    return None


def stylesheet_record_to_sample(rec: dict) -> dict:
    path = rec["path"]
    result = rec["bundle_result"]
    cab = rec["cab"]
    name = rec["cab_name"]
    o = rec["object"]
    value = rec["value"]
    return {
        "source_bundle": str(path),
        "bundle_file_size": path.stat().st_size,
        "bundle_sha256": sha256_file(path),
        "unityfs": {k: result["bundle"][k] for k in (
            "format_version", "unity_version", "target_version",
            "flags", "compression_type", "file_size", "data_offset",
            "data_size", "trailing_size")},
        "cab_name": name,
        "cab_summary": cab,
        "object": compact_object(o),
        "decoded_object": jsonable(value),
        "decoded_bytes_consumed": o["decoded"]["bytes_consumed"],
        "decoded_trailing_bytes": o["decoded"]["trailing_bytes"],
    }


def dump_ui_styles(spec: dict) -> None:
    path = ASSETS_DIR / "ui-styles_assets_match.bundle"
    record = find_stylesheet_object(path, prefer_name="MatchUIStyles")
    if record is None:
        raise RuntimeError("stylesheet sample not found")
    sample = stylesheet_record_to_sample(record)
    # Prove pooled colors as well: MatchUIStyles has an empty color pool in the
    # real bytes, so include one independently decoded stylesheet with colors.
    color_path = ASSETS_DIR / "ui-styles_assets_default.bundle"
    color_rec = find_stylesheet_object(color_path, prefer_name="default")
    if color_rec is None:
        raise RuntimeError("colored stylesheet sample not found")
    color_sample = stylesheet_record_to_sample(color_rec)
    color_value = color_rec["value"]
    sample["additional_color_sample"] = {
        "source_bundle": color_sample["source_bundle"],
        "bundle_sha256": color_sample["bundle_sha256"],
        "cab_name": color_sample["cab_name"],
        "stylesheet_name": color_value["m_Name"],
        "object": color_sample["object"],
        "decoded_bytes_consumed": color_sample["decoded_bytes_consumed"],
        "decoded_trailing_bytes": color_sample["decoded_trailing_bytes"],
        "color_count": len(color_value["colors"]),
        "first_colors": color_value["colors"][:24],
        "rule_count": len(color_value["m_Rules"]),
        "float_count": len(color_value["floats"]),
        "dimension_count": len(color_value["dimensions"]),
        "string_count": len(color_value["strings"]),
    }
    value = sample["decoded_object"]
    selectors: list[str] = []
    rule_count = len(value["m_Rules"])
    property_count = 0
    value_type_counts: dict[str, int] = {}
    for rule in value["m_Rules"]:
        for complex_sel in rule.get("m_ComplexSelectors", []):
            for selector in complex_sel.get("m_Selectors", []):
                for part in selector.get("m_Parts", []):
                    if part.get("m_Value"):
                        selectors.append(part["m_Value"])
        for prop in rule.get("m_Properties", []):
            property_count += 1
            for handle in prop.get("m_Values", []):
                key = str(handle.get("m_ValueType"))
                value_type_counts[key] = value_type_counts.get(key, 0) + 1
    sample["extracted_summary"] = {
        "stylesheet_name": value["m_Name"],
        "rule_count": rule_count,
        "property_count": property_count,
        "selector_part_count": len(selectors),
        "unique_selectors": sorted(set(selectors)),
        "float_count": len(value["floats"]),
        "dimension_count": len(value["dimensions"]),
        "color_count": len(value["colors"]),
        "string_count": len(value["strings"]),
        "asset_reference_count": len(value["assets"]),
        "property_value_type_counts": value_type_counts,
    }
    # A compact, human-inspectable slice of real rules and pooled values.
    sample["first_rules"] = value["m_Rules"][:5]
    sample["pool_samples"] = {
        "floats": value["floats"][:32],
        "dimensions": value["dimensions"][:32],
        "colors": value["colors"][:16],
        "strings": value["strings"][:64],
        "assets": value["assets"][:16],
    }
    sample["generation_method"] = "TypeTree v22 decode of MonoBehaviour StyleSheet from LZ4HC UnityFS v8 CAB"
    (OUT_DIR / "ui_styles_parsed_sample.json").write_text(
        json.dumps(jsonable(sample), ensure_ascii=False, indent=2), encoding="utf-8")


def dump_bundles(spec: dict) -> None:
    bundles = []
    for rel in BUNDLE_FILES:
        path = ASSETS_DIR / rel
        result = us.parse_file(path, decode_objects=False)
        bundle = result["bundle"]
        cabs = []
        for cab in bundle["cabs"]:
            if cab.get("kind") == "serialized_file":
                cabs.append({k: cab.get(k) for k in (
                    "name", "kind", "size", "version", "unity_version",
                    "target_platform", "endian", "type_tree_enabled",
                    "type_count", "object_count", "object_class_counts",
                    "script_type_count", "external_count", "reference_type_count",
                    "data_offset", "metadata_size", "file_size", "metadata_end",
                    "object_table_offset", "object_table_end",
                    "metadata_consumed", "metadata_trailing")})
            else:
                cabs.append({k: cab.get(k) for k in (
                    "name", "kind", "size", "directory_offset",
                    "directory_flags", "sha256")})
        bundles.append({
            "path": str(path),
            "relative_path": f"aa/StandaloneWindows64/{rel}",
            "file_size": path.stat().st_size,
            "file_sha256": sha256_file(path),
            "unityfs": {k: bundle.get(k) for k in (
                "format_version", "unity_version", "target_version", "file_size",
                "header_end", "info_offset", "info_compressed_size",
                "info_uncompressed_size", "flags", "compression_type",
                "info_at_end", "block_hash", "data_offset", "data_size",
                "trailing_size")},
            "directory_count": len(bundle["directories"]),
            "block_count": len(bundle["blocks"]),
            "cabs": cabs,
        })
    spec["bundle_files"] = bundles
    spec["bundle_count"] = len(bundles)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    spec = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "engine": "Unity 6.3 6000.3.18f1-custom",
        "method": "pure offline Python SerializedFile v22 + UnityFS v8 parser",
        "source_root": str(GAME_DATA),
        "header_layout": {
            "version": "u32 BE @8", "endian_flag": "u8 @16 (0=little,1=big)",
            "metadata_size": "u32 BE @20", "file_size": "u64 BE @24",
            "data_offset": "u64 BE @32", "reserved_u64": "u64 BE @40",
            "metadata_start": 48,
            "metadata_fields": [
                "unity_version:C string", "target_platform:i32",
                "enable_type_tree:u8", "type_count:i32", "SerializedType[]",
                "big_id_enabled:i32 (old versions)", "object_count:i32",
                "aligned object table", "script_types", "externals",
                "reference_types (v20+)", "user_info:C string",
            ],
            "serialized_type_v22": "class_id:i32, stripped:u8, script_type_index:i16, "
                                   "script_id:16B (class 114), old_type_hash:16B, "
                                   "[TypeTree when enabled], [ref strings when is_ref]",
            "type_tree_node_v22": "hBBIIiiiQ (version,level,flags,type_off,name_off,"
                                  "byte_size,index,meta_flags,ref_hash)",
            "object_record_v22": "align4, path_id:i64, byte_start:u64, byte_size:u32, "
                                 "type_index:i32, class_id:u16, script_type_index:i16",
        },
    }
    dump_non_bundles(spec)
    dump_bundles(spec)
    dump_ui_styles(spec)
    spec["artifact_paths"] = [
        "lib/unity_serialized.py", "out/serialized_file_spec.json",
        "out/global_managers_dump.json", "out/ui_styles_parsed_sample.json",
        "out/REPORT.md", "out/DONE.md", "scripts/t11_verify.py",
    ]
    (OUT_DIR / "serialized_file_spec.json").write_text(
        json.dumps(jsonable(spec), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"spec bytes={ (OUT_DIR/'serialized_file_spec.json').stat().st_size }")
    print(f"global bytes={ (OUT_DIR/'global_managers_dump.json').stat().st_size }")
    print(f"ui bytes={ (OUT_DIR/'ui_styles_parsed_sample.json').stat().st_size }")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
