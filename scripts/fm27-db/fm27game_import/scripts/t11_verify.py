#!/usr/bin/env python3
"""T11 self-test: independently verify local SerializedFile/UnityFS artifacts.

Usage:
  py -V:3.12 -B scripts\\t11_verify.py --selftest

The test is strictly offline.  It reads only files under the workspace and the
read-only game installation; it never writes to the game directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))

import unity_serialized as us  # noqa: E402
from unityfs_codec import extract_cab, parse_unityfs  # noqa: E402

GAME_DATA = Path(r"<steam-lib>/steamapps/common/Football Manager 27\fm_Data")
ASSETS_DIR = GAME_DATA / "StreamingAssets" / "aa" / "StandaloneWindows64"
OUT_DIR = REPO_ROOT / "tracks" / "t11_unity_serialized" / "out"

FAILURES: list[str] = []
CHECKS = 0


def require(condition: bool, message: str) -> None:
    global CHECKS
    CHECKS += 1
    if not condition:
        FAILURES.append(message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(name: str) -> dict[str, Any]:
    path = OUT_DIR / name
    require(path.exists(), f"missing artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def manual_header(data: bytes) -> dict[str, Any]:
    """Read only the fixed v22 header without using the high-level parser."""
    require(len(data) >= 48, "SerializedFile shorter than v22 header")
    version = struct.unpack_from(">I", data, 8)[0]
    endian_flag = data[16]
    metadata_size = struct.unpack_from(">I", data, 20)[0]
    file_size = struct.unpack_from(">Q", data, 24)[0]
    data_offset = struct.unpack_from(">Q", data, 32)[0]
    return {"version": version, "endian_flag": endian_flag,
            "metadata_size": metadata_size, "file_size": file_size,
            "data_offset": data_offset, "metadata_end": 48 + metadata_size}


def verify_non_bundle(spec: dict[str, Any]) -> None:
    files = spec["non_bundle_files"]
    require(len(files) >= 3, "spec must list at least three non-bundle files")
    for entry in files:
        path = Path(entry["source"])
        require(path.exists(), f"source missing: {path}")
        data = path.read_bytes()
        h = manual_header(data)
        require(h["version"] == 22, f"{path.name}: version {h['version']} != 22")
        require(h["endian_flag"] == 0, f"{path.name}: expected little endian")
        require(h["file_size"] == len(data), f"{path.name}: fileSize mismatch")
        require(h["metadata_size"] == entry["metadata_size"],
                f"{path.name}: metadataSize mismatch")
        require(h["data_offset"] == entry["data_offset"],
                f"{path.name}: dataOffset mismatch")
        require(h["metadata_end"] == entry["metadata_end"],
                f"{path.name}: metadataEnd mismatch")
        parsed = us.parse_serialized_file(data, decode_objects=False, source=str(path))
        summary = us.summarize_serialized_file(parsed)
        for key in ("version", "unity_version", "target_platform",
                    "type_tree_enabled", "endian", "type_count", "object_count",
                    "script_type_count", "external_count", "reference_type_count",
                    "metadata_size", "file_size", "data_offset", "metadata_end",
                    "metadata_consumed", "metadata_trailing"):
            require(summary[key] == entry[key],
                    f"{path.name}: artifact field {key} mismatch "
                    f"({summary[key]!r} != {entry[key]!r})")
        require(summary["unity_version"] == "6000.3.18f1-custom",
                f"{path.name}: unexpected Unity version")
        require(summary["target_platform"] == 19,
                f"{path.name}: unexpected target platform")
        require(summary["metadata_consumed"] == summary["metadata_size"],
                f"{path.name}: metadata parser did not consume exactly metadata_size")
        require(summary["metadata_trailing"] == "",
                f"{path.name}: unexpected trailing metadata bytes")
        require(len(parsed["objects"]) == entry["object_count"],
                f"{path.name}: object count mismatch")

        obj_table = entry["object_table"]
        require(obj_table["first_entry_offset"] == parsed["object_table_offset"],
                f"{path.name}: object table offset mismatch")
        require(obj_table["last_entry_end"] == parsed["object_table_end"],
                f"{path.name}: object table end mismatch")
        require(obj_table["last_entry_end"] - obj_table["first_entry_offset"]
                == entry["object_count"] * 24,
                f"{path.name}: object table record size mismatch")
        for obj in parsed["objects"]:
            end = h["data_offset"] + obj["byte_start"] + obj["byte_size"]
            require(end <= len(data),
                    f"{path.name}: object {obj['index']} payload outside file")
            require(0 <= obj["type_index"] < len(parsed["types"]),
                    f"{path.name}: object {obj['index']} bad type index")
        require(parsed["objects"][0]["path_id"] == obj_table["first_object"]["path_id"],
                f"{path.name}: first object path mismatch")
        require(parsed["objects"][-1]["path_id"] == obj_table["last_object"]["path_id"],
                f"{path.name}: last object path mismatch")
        require(sha256(data) == entry["file_sha256"],
                f"{path.name}: file sha256 mismatch")
        require(len(parsed["script_types"]) == entry["script_type_count"],
                f"{path.name}: script type count mismatch")
        require(len(parsed["externals"]) == entry["external_count"],
                f"{path.name}: external count mismatch")

    # Explicitly prove the global managers dump is backed by the source object table.
    dump = load_json("global_managers_dump.json")
    gm = dump["globalgamemanagers"]
    gm_path = Path(gm["source"])
    gm_data = gm_path.read_bytes()
    parsed = us.parse_serialized_file(gm_data, decode_objects=False, source=str(gm_path))
    require(len(gm["objects"]) == len(parsed["objects"]) == 19,
            "globalgamemanagers object count must be 19")
    expected_classes = {0: 129, 1: 13, 2: 78, 4: 94, 10: 141,
                        11: 47, 12: 147, 13: 126, 14: 19}
    for idx, class_id in expected_classes.items():
        obj = parsed["objects"][idx]
        require(obj["class_id"] == class_id,
                f"globalgamemanagers object {idx}: class {obj['class_id']} != {class_id}")
        dumped = gm["objects"][idx]
        require(dumped["byte_start"] == obj["byte_start"] and
                dumped["file_offset"] == obj["file_offset"] and
                dumped["sha256"] == obj["sha256"],
                f"globalgamemanagers object {idx}: dump/source mismatch")
        payload = gm_data[obj["file_offset"]:obj["file_offset"] + obj["byte_size"]]
        strings = us.extract_strings(payload, min_len=4, max_items=120)
        require(strings == dumped["printable_strings"],
                f"globalgamemanagers object {idx}: string evidence mismatch")
    player_strings = gm["objects"][0]["printable_strings"]
    require("Sports Interactive" in player_strings and
            "Football Manager 27" in player_strings,
            "PlayerSettings strings missing company/product evidence")
    require(any(s.startswith("27.") for s in player_strings),
            "PlayerSettings version string not found")
    tag_strings = gm["objects"][2]["printable_strings"]
    require("Default" in tag_strings and "TransparentFX" in tag_strings,
            "TagManager builtin layer strings not found")


def verify_bundles(spec: dict[str, Any]) -> None:
    bundles = spec["bundle_files"]
    require(len(bundles) >= 10, "spec must list at least ten bundles")
    checked = 0
    serialized_cabs = 0
    class_ids: set[int] = set()
    for entry in bundles:
        path = Path(entry["path"])
        # Keep the self-test practical: resource-heavy bundles above 20 MB are
        # still catalogued, but the required >=10 bundle verification uses the
        # complete small/medium sample set below that threshold.
        if path.stat().st_size > 20 * 1024 * 1024:
            continue
        require(path.exists(), f"bundle missing: {path}")
        data = path.read_bytes()
        require(data[:8] == b"UnityFS\0", f"{path.name}: not UnityFS")
        require(sha256(data) == entry["file_sha256"],
                f"{path.name}: bundle sha256 mismatch")
        bundle = us.parse_file(path, decode_objects=False)["bundle"]
        require(bundle["format_version"] == 8,
                f"{path.name}: UnityFS format version != 8")
        require(bundle["target_version"] == "6000.3.18f1-custom",
                f"{path.name}: target Unity version mismatch")
        require(bundle["file_size"] == len(data),
                f"{path.name}: UnityFS fileSize mismatch")
        require(len(bundle["directories"]) == entry["directory_count"],
                f"{path.name}: directory count mismatch")
        require(len(bundle["blocks"]) == entry["block_count"],
                f"{path.name}: block count mismatch")
        for expected, actual in zip(entry["cabs"], bundle["cabs"]):
            require(expected["name"] == actual["name"],
                    f"{path.name}: CAB name mismatch")
            require(expected["kind"] == actual["kind"],
                    f"{path.name}: CAB kind mismatch")
            if actual["kind"] == "external_resource_stream":
                require(actual["size"] == expected["size"],
                        f"{path.name}: external resource size mismatch")
                continue
            require("error" not in actual,
                    f"{path.name}/{actual['name']}: CAB parse error {actual.get('error')}")
            require(actual["object_count"] == expected["object_count"],
                    f"{path.name}/{actual['name']}: object count mismatch")
            require(actual["metadata_consumed"] == actual["metadata_size"],
                    f"{path.name}/{actual['name']}: metadata not fully consumed")
            require(actual["metadata_trailing"] == "",
                    f"{path.name}/{actual['name']}: trailing metadata bytes")
            require(actual["object_table_end"] == expected["object_table_end"],
                    f"{path.name}/{actual['name']}: object table end mismatch")
            serialized_cabs += 1
            for cls in actual["object_class_counts"]:
                class_ids.add(int(cls))
        checked += 1
    require(checked >= 10, f"only {checked} bundles verified, need >=10")
    require(serialized_cabs >= checked,
            f"only {serialized_cabs} CAB SerializedFiles verified")
    require(len(class_ids) >= 5,
            f"bundles covered only {len(class_ids)} distinct Unity class IDs")


def verify_stylesheet(spec: dict[str, Any]) -> None:
    sample = load_json("ui_styles_parsed_sample.json")
    path = Path(sample["source_bundle"])
    require(path.exists(), f"stylesheet bundle missing: {path}")
    data = path.read_bytes()
    require(sha256(data) == sample["bundle_sha256"],
            "stylesheet bundle sha256 mismatch")
    bundle = parse_unityfs(data)
    cab_name, cab_data = None, None
    for directory in bundle["directories"]:
        name, blob = extract_cab(bundle, directory["name"])
        if name == sample["cab_name"]:
            cab_name, cab_data = name, blob
            break
    require(cab_data is not None, "stylesheet CAB not found in bundle")
    parsed = us.parse_serialized_file(cab_data, source=f"{path}::{cab_name}")
    target = None
    for obj in parsed["objects"]:
        value = (obj.get("decoded") or {}).get("value")
        if isinstance(value, dict) and "m_Rules" in value and "strings" in value:
            target = (obj, value)
            break
    require(target is not None, "decoded StyleSheet MonoBehaviour not found")
    obj, value = target
    require(obj["path_id"] == sample["object"]["path_id"],
            "stylesheet object path ID mismatch")
    require(obj["sha256"] == sample["object"]["sha256"],
            "stylesheet object sha256 mismatch")
    require(obj["decoded"]["bytes_consumed"] == obj["byte_size"],
            "stylesheet TypeTree decode did not consume full object payload")
    require(obj["decoded"]["trailing_bytes"] == 0,
            "stylesheet TypeTree decode left trailing bytes")
    summary = sample["extracted_summary"]
    require(value["m_Name"] == summary["stylesheet_name"] == "MatchUIStyles",
            "unexpected StyleSheet name")
    require(len(value["m_Rules"]) == summary["rule_count"] == 171,
            "StyleSheet rule count mismatch")
    require(len(value["floats"]) == summary["float_count"] == 223,
            "StyleSheet float pool count mismatch")
    require(len(value["dimensions"]) == summary["dimension_count"] == 259,
            "StyleSheet dimension pool count mismatch")
    require(len(value["strings"]) == summary["string_count"] == 175,
            "StyleSheet string pool count mismatch")
    require(len(value["assets"]) == summary["asset_reference_count"] == 11,
            "StyleSheet asset reference count mismatch")
    selectors = []
    properties = 0
    for rule in value["m_Rules"]:
        for complex_sel in rule.get("m_ComplexSelectors", []):
            for selector in complex_sel.get("m_Selectors", []):
                for part in selector.get("m_Parts", []):
                    if part.get("m_Value"):
                        selectors.append(part["m_Value"])
        properties += len(rule.get("m_Properties", []))
    require(properties == summary["property_count"] == 589,
            "StyleSheet property count mismatch")
    require(len(selectors) == summary["selector_part_count"] == 207,
            "StyleSheet selector count mismatch")
    require(sorted(set(selectors)) == summary["unique_selectors"],
            "StyleSheet selector strings mismatch")
    require("fm-scoreboard" in summary["unique_selectors"] and
            "world_cup-penalties-team-text" in summary["unique_selectors"],
            "expected real FM27 selector names missing")
    require(summary["property_value_type_counts"].get("3") == 259 and
            summary["property_value_type_counts"].get("7") == 108 and
            summary["property_value_type_counts"].get("2") == 223,
            "StyleSheet property value type histogram mismatch")

    # Independently decode a stylesheet with a non-empty color pool.  The
    # MatchUIStyles sample genuinely has zero colors, so this second object
    # proves that color decoding is exercised as well.
    extra = sample["additional_color_sample"]
    extra_path = Path(extra["source_bundle"])
    require(extra_path.exists() and sha256(extra_path.read_bytes()) == extra["bundle_sha256"],
            "additional color sample bundle sha256 mismatch")
    extra_bundle = parse_unityfs(extra_path.read_bytes())
    extra_cab = None
    for directory in extra_bundle["directories"]:
        name, blob = extract_cab(extra_bundle, directory["name"])
        if name == extra["cab_name"]:
            extra_cab = blob
            break
    require(extra_cab is not None, "additional color sample CAB not found")
    extra_parsed = us.parse_serialized_file(extra_cab, source=extra_path.name)
    extra_obj = extra_parsed["objects"][extra["object"]["index"]]
    require(extra_obj["path_id"] == extra["object"]["path_id"] and
            extra_obj["sha256"] == extra["object"]["sha256"],
            "additional color sample object identity mismatch")
    extra_value = extra_obj["decoded"]["value"]
    require(extra_value["m_Name"] == extra["stylesheet_name"] == "default",
            "additional color sample stylesheet name mismatch")
    require(len(extra_value["colors"]) == extra["color_count"] == 359,
            "additional color sample color count mismatch")
    require(extra["decoded_bytes_consumed"] == extra_obj["byte_size"] and
            extra_obj["decoded"]["trailing_bytes"] == 0,
            "additional color sample was not fully decoded")
    require(extra["first_colors"] == extra_value["colors"][:24],
            "additional color sample RGBA values mismatch")
    for color in extra_value["colors"][:24]:
        require(set(color) == {"r", "g", "b", "a"} and
                all(isinstance(color[k], float) and 0.0 <= color[k] <= 1.0
                    for k in ("r", "g", "b", "a")),
                "decoded RGBA color outside normalized range")


def verify_spec(spec: dict[str, Any]) -> None:
    require(spec["engine"] == "Unity 6.3 6000.3.18f1-custom",
            "spec engine field mismatch")
    layout = spec["header_layout"]
    require(layout["version"] == "u32 BE @8", "spec version layout mismatch")
    require(layout["metadata_size"] == "u32 BE @20", "spec metadataSize layout mismatch")
    require(layout["file_size"] == "u64 BE @24", "spec fileSize layout mismatch")
    require(layout["data_offset"] == "u64 BE @32", "spec dataOffset layout mismatch")
    require(layout["metadata_start"] == 48, "spec metadata start mismatch")
    for path in spec["artifact_paths"]:
        rel = Path(path)
        if rel.parts[0] == "out":
            require((REPO_ROOT / "tracks" / "t11_unity_serialized" / rel).exists(),
                    f"declared artifact missing: {path}")
        else:
            require((REPO_ROOT / rel).exists(), f"declared artifact missing: {path}")


def selftest() -> int:
    require((REPO_ROOT / "lib" / "unity_serialized.py").exists(),
            "lib/unity_serialized.py missing")
    spec = load_json("serialized_file_spec.json")
    verify_spec(spec)
    verify_non_bundle(spec)
    verify_bundles(spec)
    verify_stylesheet(spec)
    if FAILURES:
        print(f"SELFTEST FAILED: {len(FAILURES)} failures / {CHECKS} checks")
        for failure in FAILURES[:50]:
            print(f"  - {failure}")
        return 1
    print(f"SELFTEST PASSED: {CHECKS} checks, "
          f"{len(spec['non_bundle_files'])} SerializedFiles, "
          f"{spec['bundle_count']} catalogued bundles")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--selftest", action="store_true",
                        help="verify all T11 artifacts against local game bytes")
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
