#!/usr/bin/env python3
"""T10 offline UnityFS / Unity 6.x SerializedFile parser and repack verifier."""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import unityfs_codec as u  # noqa: E402

GAME_ROOT = Path(r"<steam-lib>/steamapps/common/Football Manager 27")
ASSET_ROOT = GAME_ROOT / "fm_Data" / "StreamingAssets" / "aa" / "StandaloneWindows64"
OUT = ROOT / "tracks" / "t10_unityfs_repack" / "out"

CLASS_NAMES = {
    1: "GameObject", 21: "Material", 28: "Texture2D", 49: "TextAsset",
    83: "AudioClip", 114: "MonoBehaviour", 115: "MonoScript",
    128: "Font", 142: "AssetBundle", 213: "Sprite",
}
STYLE_ARRAYS = (
    "m_Rules", "floats", "dimensions", "colors", "strings", "assets",
    "imports", "m_FlattenedImportedStyleSheets", "scalableImages",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def json_write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def source_bundle(name: str) -> bytes:
    path = ASSET_ROOT / name
    if not path.is_file():
        raise FileNotFoundError(f"read-only source bundle not found: {path}")
    return path.read_bytes()


def payload_name(obj: dict[str, Any]) -> str | None:
    decoded = obj.get("decoded", {})
    value = decoded.get("value") if isinstance(decoded, dict) else None
    if isinstance(value, dict):
        name = value.get("m_Name")
        return name if isinstance(name, str) else None
    return None


def cab_entry(bundle: dict[str, Any]) -> dict[str, Any]:
    candidates = [d for d in bundle["directories"]
                  if not d["name"].lower().endswith((".ress", ".resource"))]
    if not candidates:
        raise AssertionError("no serialized CAB directory entry")
    return candidates[0]


def object_dump(bundle_name: str, bundle: dict[str, Any], entry: dict[str, Any],
                parsed: dict[str, Any]) -> dict[str, Any]:
    objects = []
    for obj in parsed["objects"]:
        value = (obj.get("decoded") or {}).get("value")
        record: dict[str, Any] = {
            "path_id": obj["path_id"],
            "class_id": obj["class_id"],
            "class_name": CLASS_NAMES.get(obj["class_id"], "unknown"),
            "type_index": obj["type_index"],
            "byte_start": obj["byte_start"],
            "file_offset": obj["file_offset"],
            "byte_size": obj["byte_size"],
            "name": payload_name(obj),
            "payload_sha256": hashlib.sha256(obj["data"]).hexdigest(),
        }
        if "decode_error" in obj:
            record["decode_error"] = obj["decode_error"]
        if isinstance(value, dict):
            if "m_Rules" in value:
                record["style_sheet"] = {
                    "m_ImportedWithErrors": value.get("m_ImportedWithErrors"),
                    "m_ImportedWithWarnings": value.get("m_ImportedWithWarnings"),
                    "content_hash": value.get("m_ContentHash"),
                    "array_counts": {key: len(value[key]) if isinstance(value.get(key), list) else None
                                     for key in STYLE_ARRAYS},
                }
            elif "m_stylesheetData" in value:
                record["style_sheet_config"] = {
                    "binding_count": len(value.get("m_binding", [])),
                    "stylesheet_data": value.get("m_stylesheetData", []),
                }
            if obj["class_id"] == 28:
                record["texture"] = {
                    "width": value.get("m_Width"), "height": value.get("m_Height"),
                    "format": value.get("m_TextureFormat"),
                    "inline_image_data": value.get("image data"),
                    "stream_data": value.get("m_StreamData"),
                }
            if obj["class_id"] == 128:
                record["font"] = {k: value[k] for k in value if k in
                                   ("m_Name", "m_LineSpacing", "m_FontSize", "m_CharacterSpacing")}
        objects.append(record)
    types = []
    for typ in parsed["types"]:
        nodes = typ.get("nodes", [])
        types.append({
            "class_id": typ["class_id"],
            "class_name": CLASS_NAMES.get(typ["class_id"], "unknown"),
            "script_type_index": typ.get("script_type_index"),
            "old_type_hash": typ.get("old_type_hash"),
            "node_count": len(nodes),
            "type_dependencies": typ.get("type_dependencies", []),
            "tree_root": (nodes[0]["type"] + " " + nodes[0]["name"]) if nodes else None,
            "tree_fields": [f"{n['type']} {n['name']}" for n in nodes if n["level"] == 1],
        })
    return {
        "bundle": bundle_name,
        "bundle_unity_player_version": bundle["unity_version"],
        "bundle_target_version": bundle["target_version"],
        "bundle_size": bundle["file_size"],
        "bundle_flags": f"0x{bundle['flags']:04x}",
        "bundle_block_count": len(bundle["blocks"]),
        "blocks_info_offset": bundle["info_offset"],
        "blocks_info_compressed_size": bundle["info_compressed_size"],
        "blocks_data_offset": bundle["data_offset"],
        "cab": {"name": entry["name"], "offset": entry["offset"],
                "size": entry["size"], "flags": entry["flags"]},
        "serialized_file": {
            "version": parsed["version"], "unity_version": parsed["unity_version"],
            "target_platform": parsed["target_platform"], "endian": parsed["endian"],
            "metadata_size": parsed["metadata_size"], "data_offset": parsed["data_offset"],
            "metadata_consumed": parsed["metadata_consumed"],
            "type_count": len(parsed["types"]), "object_count": len(parsed["objects"]),
            "script_type_count": len(parsed["script_types"]),
            "external_count": len(parsed["externals"]),
            "reference_type_count": len(parsed["reference_types"]),
            "class_counts": dict(Counter(str(o["class_id"]) for o in parsed["objects"])),
            "types": types,
            "externals": parsed["externals"],
        },
        "objects": objects,
    }


def style_sheet_summary(parsed: dict[str, Any]) -> list[dict[str, Any]]:
    result = []
    for obj in parsed["objects"]:
        value = (obj.get("decoded") or {}).get("value")
        if not isinstance(value, dict):
            continue
        if "m_Rules" in value:
            result.append({
                "path_id": obj["path_id"], "name": value.get("m_Name"),
                "class_id": obj["class_id"],
                "imported_with_errors": value.get("m_ImportedWithErrors"),
                "imported_with_warnings": value.get("m_ImportedWithWarnings"),
                "content_hash": value.get("m_ContentHash"),
                "array_counts": {k: len(value[k]) if isinstance(value.get(k), list) else None
                                 for k in STYLE_ARRAYS},
            })
        elif "m_stylesheetData" in value:
            result.append({
                "path_id": obj["path_id"], "name": value.get("m_Name"),
                "class_id": obj["class_id"], "kind": "stylesheet_config",
                "binding_count": len(value.get("m_binding", [])),
                "stylesheet_data": value.get("m_stylesheetData", []),
            })
    return result


def _patch_object_name(cab: bytes, obj: dict[str, Any], old: str, new: str) -> tuple[bytes, int]:
    require(len(old.encode("utf-8")) == len(new.encode("utf-8")), "patch must preserve string length")
    raw = obj["data"]
    old_b = old.encode("utf-8")
    new_b = new.encode("utf-8")
    pos = raw.find(old_b)
    require(pos >= 0 and raw.find(old_b, pos + 1) < 0, "object name bytes must occur exactly once")
    changed = bytearray(cab)
    absolute = obj["file_offset"] + pos
    require(changed[absolute:absolute + len(old_b)] == old_b, "object file offset does not address name")
    changed[absolute:absolute + len(old_b)] = new_b
    return bytes(changed), absolute + len(old_b) - 1


def run_selftest() -> dict[str, Any]:
    OUT.mkdir(parents=True, exist_ok=True)
    # Raw LZ4 block closure, including repetitive, high-entropy, and long-literal inputs.
    lz4_vectors = [b"", b"a", b"a" * 10000, bytes(range(256)) * 400,
                   bytes((i * 37 + 11) & 0xff for i in range(12000)),
                   b"FM27 UnityFS SerializedFile" * 300]
    for vector in lz4_vectors:
        packed = u.lz4_compress_block(vector)
        require(u.lz4_decompress_block(packed, len(vector)) == vector,
                f"LZ4 round-trip failed at input size {len(vector)}")

    style_paths = sorted(ASSET_ROOT.glob("ui-styles_assets_*.bundle"))
    require(len(style_paths) == 8, f"expected 8 UI style bundles, found {len(style_paths)}")
    style_records = []
    all_styles: list[dict[str, Any]] = []
    class_totals: Counter[str] = Counter()
    style_object_count = 0
    primary_bundle = None
    primary_cab = None
    primary_entry = None
    for path in style_paths:
        name = path.name
        bundle = u.parse_unityfs(path.read_bytes())
        entry = cab_entry(bundle)
        _, cab = u.extract_cab(bundle, entry["name"])
        parsed = u.parse_serialized_file(cab, decode_objects=True)
        require(parsed["version"] == 22 and parsed["unity_version"].startswith("6000.3.18f1"),
                f"unexpected SerializedFile header in {name}")
        require(parsed["metadata_consumed"] == parsed["metadata_size"],
                f"unconsumed metadata in {name}")
        require(not any("decode_error" in o for o in parsed["objects"]),
                f"TypeTree object decoding failed in {name}")
        require(bundle["format_version"] == 8 and bundle["flags"] == 0x243,
                f"unexpected UnityFS header in {name}")
        summary = object_dump(name, bundle, entry, parsed)
        style_records.append(summary)
        sheets = style_sheet_summary(parsed)
        style_object_count += len(parsed["objects"])
        class_totals.update(str(o["class_id"]) for o in parsed["objects"])
        all_styles.extend({"bundle": name, **sheet} for sheet in sheets)
        if name == "ui-styles_assets_.bundle":
            primary_bundle, primary_cab, primary_entry = bundle, cab, entry

    require(primary_bundle is not None and primary_cab is not None and primary_entry is not None,
            "mutation sample bundle not found")
    require(style_object_count == 153, f"style object total changed: {style_object_count}")
    require(class_totals["114"] > 0 and class_totals["28"] > 0,
            "UI style MonoBehaviour/Texture2D object evidence missing")
    require(any(x.get("name") == "UnityDefaultRuntimeTheme" for x in all_styles),
            "UnityDefaultRuntimeTheme style-sheet tree not found")
    require(any(x.get("name") == "SIStyles" and x.get("array_counts", {}).get("m_Rules", 0) > 0
                for x in all_styles), "SIStyles rule array not decoded")

    # Deeply parse every UI background CAB; validate external .resS slices.
    background_name = "ui-backgrounds_assets_.bundle"
    background_paths = sorted(ASSET_ROOT.glob("ui-backgrounds_assets_*.bundle"))
    require(len(background_paths) == 6, f"expected 6 UI background bundles, got {len(background_paths)}")
    background_bundle_records = []
    background_class_totals: Counter[str] = Counter()
    background_total_objects = 0
    texture_records = []
    background_bundle = background_entry = background_cab = background_parsed = None
    textures = []
    res_entry = None
    for path in background_paths:
        bundle = u.parse_unityfs(path.read_bytes())
        entry = cab_entry(bundle)
        _, cab = u.extract_cab(bundle, entry["name"])
        parsed = u.parse_serialized_file(cab, decode_objects=True)
        require(parsed["version"] == 22 and not any("decode_error" in o for o in parsed["objects"]),
                f"UI background TypeTree decode failed in {path.name}")
        counts = Counter(o["class_id"] for o in parsed["objects"])
        background_class_totals.update(str(o["class_id"]) for o in parsed["objects"])
        background_total_objects += len(parsed["objects"])
        texture_objs = [o for o in parsed["objects"] if o["class_id"] == 28]
        for obj in texture_objs:
            value = obj["decoded"]["value"]
            stream = value.get("m_StreamData", {})
            stream_path = stream.get("path", "")
            if stream.get("size", 0):
                referenced_name = stream_path.rsplit("/", 1)[-1]
                referenced_entry = next((d for d in bundle["directories"] if d["name"] == referenced_name), None)
                require(referenced_entry is not None, f"Texture2D resource path missing from directory: {stream_path}")
                require(stream.get("offset", 0) + stream["size"] <= referenced_entry["size"],
                        f"Texture2D stream range exceeds CAB: {value.get('m_Name')}")
            texture_records.append({
                "bundle": path.name, "path_id": obj["path_id"], "name": value.get("m_Name"),
                "width": value.get("m_Width"), "height": value.get("m_Height"),
                "texture_format": value.get("m_TextureFormat"),
                "stream_offset": stream.get("offset"), "stream_size": stream.get("size"),
                "stream_path": stream_path,
            })
        background_bundle_records.append({
            "bundle": path.name, "cab": entry["name"], "cab_size": entry["size"],
            "serialized_version": parsed["version"], "object_count": len(parsed["objects"]),
            "class_counts": {str(k): v for k, v in counts.items()},
            "texture_names": [o["decoded"]["value"].get("m_Name") for o in texture_objs],
        })
        if path.name == background_name:
            background_bundle, background_entry, background_cab = bundle, entry, cab
            background_parsed, textures = parsed, texture_objs
            res_entry = next(d for d in bundle["directories"] if d["name"].endswith(".resS"))
    require(background_bundle is not None and background_entry is not None and background_cab is not None
            and background_parsed is not None and res_entry is not None,
            "primary UI background bundle missing")
    require(background_total_objects == 153 and background_class_totals["28"] == 147
            and background_class_totals["213"] == 0,
            f"unexpected UI background object/type totals: {background_total_objects}, {background_class_totals}")
    require(len(textures) == 45, f"expected 45 Texture2D objects in primary bundle, got {len(textures)}")
    texture_sample = (textures[0].get("decoded") or {}).get("value", {})
    sample_stream = texture_sample.get("m_StreamData", {})
    require(sample_stream.get("size", 0) > 0 and sample_stream.get("path", "").endswith(".resS"),
            "Texture2D external stream reference missing")
    require(sample_stream.get("offset", 0) + sample_stream["size"] <= res_entry["size"],
            "Texture2D stream range exceeds resS CAB")

    # AudioClip object trees carry file/resource pointers and exact byte ranges.
    audio_name = "audio_assets_all.bundle"
    audio_bundle = u.parse_unityfs(source_bundle(audio_name))
    audio_entry = cab_entry(audio_bundle)
    _, audio_cab = u.extract_cab(audio_bundle, audio_entry["name"])
    audio_parsed = u.parse_serialized_file(audio_cab, decode_objects=True)
    require(not any("decode_error" in o for o in audio_parsed["objects"]),
            "AudioClip/MonoBehaviour TypeTree decode failed")
    clips = [o for o in audio_parsed["objects"] if o["class_id"] == 83]
    require(len(clips) == 205, f"expected 205 AudioClip objects, got {len(clips)}")
    audio_resource = next(d for d in audio_bundle["directories"] if d["name"].endswith(".resource"))
    audio_examples = []
    for obj in clips:
        value = obj["decoded"]["value"]
        res = value.get("m_Resource", {})
        require(res.get("m_Size", 0) > 0 and res.get("m_Offset", 0) + res["m_Size"] <= audio_resource["size"],
                f"AudioClip resource range invalid for {value.get('m_Name')}")
        if len(audio_examples) < 8:
            audio_examples.append({"name": value.get("m_Name"), "load_type": value.get("m_LoadType"),
                                   "channels": value.get("m_Channels"), "frequency": value.get("m_Frequency"),
                                   "length_seconds": value.get("m_Length"),
                                   "resource_offset": res.get("m_Offset"), "resource_size": res.get("m_Size"),
                                   "resource_path": res.get("m_Source")})
    common_bundle_record = next(x for x in style_records if x["bundle"] == "ui-styles_assets_common.bundle")
    font_objects = [o for o in common_bundle_record["objects"] if o["class_id"] == 128]
    require(len(font_objects) == 1 and font_objects[0]["name"] == "NotInter-Regular",
            "Font object evidence missing from ui-styles common")

    # Mutate one byte in a decoded MonoBehaviour m_Name (same-size CAB), then
    # LZ4-repack and reopen the entire bundle; every other object must be equal.
    sample_parsed = u.parse_serialized_file(primary_cab, decode_objects=True)
    config_obj = next(o for o in sample_parsed["objects"]
                      if o["class_id"] == 114 and payload_name(o) == "MatchWCCompetitionStylesheetConfig")
    old_name = "MatchWCCompetitionStylesheetConfig"
    new_name = old_name[:-1] + "G"
    mutated_cab, cab_changed_absolute = _patch_object_name(primary_cab, config_obj, old_name, new_name)
    cab_diff = [i for i, (a, b) in enumerate(zip(primary_cab, mutated_cab)) if a != b]
    require(len(cab_diff) == 1 and cab_diff[0] == cab_changed_absolute,
            "in-memory CAB edit is not a single verified byte")
    modified_stream = bytearray(primary_bundle["data_stream"])
    stream_changed_at = primary_entry["offset"] + cab_changed_absolute
    modified_stream[stream_changed_at] = mutated_cab[cab_changed_absolute]
    repacked = u.pack_unityfs(primary_bundle, bytes(modified_stream))
    repacked_bundle = u.parse_unityfs(repacked)
    _, reopened_cab = u.extract_cab(repacked_bundle, primary_entry["name"])
    require(reopened_cab == mutated_cab, "repacked CAB does not exactly match edited in-memory CAB")
    reopened = u.parse_serialized_file(reopened_cab, decode_objects=True)
    require(not any("decode_error" in o for o in reopened["objects"]), "reopened CAB object parse failed")
    require([(o["path_id"], o["class_id"], o["byte_start"], o["byte_size"])
             for o in reopened["objects"]] ==
            [(o["path_id"], o["class_id"], o["byte_start"], o["byte_size"])
             for o in sample_parsed["objects"]], "object table changed during same-size patch")
    for before, after in zip(sample_parsed["objects"], reopened["objects"]):
        if before["path_id"] == config_obj["path_id"]:
            require(payload_name(after) == new_name, "modified MonoBehaviour name did not survive repack")
            diff = [i for i, (a, b) in enumerate(zip(before["data"], after["data"])) if a != b]
            require(len(diff) == 1, "modified object data differs by more than one byte")
        else:
            require(before["data"] == after["data"], f"unmodified object {before['path_id']} changed")
    output_bundle = OUT / "t10_repacked_style_probe.bundle"
    output_bundle.write_bytes(repacked)
    require(output_bundle.resolve().is_relative_to(OUT.resolve()), "repack output escaped owned output directory")

    style_dump = {
        "format": "FM27 UnityFS / Unity SerializedFile object dump",
        "source_root": str(ASSET_ROOT),
        "style_bundle_count": len(style_records),
        "style_object_count": style_object_count,
        "style_sheet_and_config_count": len(all_styles),
        "class_id_totals": dict(class_totals),
        "style_sheet_objects": all_styles,
        "bundles": style_records,
        "adjacent_asset_samples": {
            "ui_backgrounds": {
                "bundle_count": len(background_bundle_records),
                "total_object_count": background_total_objects,
                "class_id_totals": dict(background_class_totals),
                "texture2d_count": background_class_totals["28"],
                "sprite_count": background_class_totals["213"],
                "bundles": background_bundle_records,
                "textures": texture_records,
                "representative_bundle": background_name,
                "representative_cab": background_entry["name"],
                "representative_resource_name": res_entry["name"],
                "representative_resource_size": res_entry["size"],
            },
            "audio": {
                "bundle": audio_name, "cab": audio_entry["name"],
                "serialized_version": audio_parsed["version"],
                "object_count": len(audio_parsed["objects"]), "audio_clip_count": len(clips),
                "resource_name": audio_resource["name"], "resource_size": audio_resource["size"],
                "audio_clip_examples": audio_examples,
            },
        },
    }
    json_write(OUT / "ui_styles_objects_dump.json", style_dump)

    spec = {
        "title": "UnityFS v8 + Unity 6000.3.18f1 SerializedFile / TypeTree reverse-engineering",
        "implementation": "lib/unityfs_codec.py",
        "runtime_dependencies": "Python standard library only",
        "source_read_only": str(GAME_ROOT),
        "unityfs": {
            "supported_format_versions": [6, 7, 8],
            "signature": {"offset": 0, "bytes": "UnityFS\\0"},
            "header": [
                {"field": "format_version", "offset": 8, "format": ">I"},
                {"field": "player_version", "offset": 12, "format": "NUL-terminated UTF-8"},
                {"field": "engine_version", "format": "NUL-terminated UTF-8"},
                {"field": "file_size, blocks_info_compressed_size, blocks_info_uncompressed_size, flags", "format": ">QIII"},
            ],
            "flag_interpretation": {
                "compression_mask": "flags & 0x3f (0=None, 1=LZMA, 2=LZ4, 3=LZ4HC raw LZ4 block)",
                "blocks_info_at_end": "0x80",
                "block_info_need_padding_at_start": "0x200; align data-block start to 16 bytes after BlocksInfo; format >=7 aligns header end to 16 independently",
                "sample_flags": "0x0243",
            },
            "blocks_info": {
                "block_hash": "16 bytes",
                "block_count": ">I",
                "block_record": ">IIH (uncompressed size, compressed size, flags)",
                "directory_count": ">I",
                "directory_record": ">QQI + NUL-terminated UTF-8 (offset, size, flags, name)",
                "directory_offsets": "relative to concatenated uncompressed block stream",
            },
            "sample_bundle": {
                "path": "ui-styles_assets_.bundle", "format_version": 8,
                "flags": "0x0243", "blocks_info_offset": 64,
                "blocks_info_compressed_size": 65, "blocks_info_uncompressed_size": 91,
                "data_offset_after_0x200_alignment": 144,
                "cab_name": primary_entry["name"], "cab_size": len(primary_cab),
            },
        },
        "serialized_file": {
            "tested_version": 22,
            "endian_byte": "offset 16; 0=little, 1=big",
            "v22_extended_header": [
                {"offset": 20, "field": "metadata_size", "format": ">I"},
                {"offset": 24, "field": "file_size", "format": ">Q"},
                {"offset": 32, "field": "data_offset", "format": ">Q"},
                {"offset": 40, "field": "unknown_header_value", "format": ">Q"},
            ],
            "v22_header_size": 48,
            "metadata": "starts at 0x30; fields follow the file endian; the 16-byte v22 type-tree node stores ref_type_hash",
            "type_tree_node": "hBBIIiiiQ (32 bytes for version >=19); local string offsets use node string buffer, high-bit offsets use Unity common strings",
            "version_21_plus_type_fields": "regular types carry int32 dependency arrays; reference types carry class/namespace/assembly NUL strings",
            "object_info_v22": "align metadata cursor to 4; int64 pathID; uint64 byteStart; uint32 byteSize; int32 typeIndex",
            "object_data_offset": "CAB data_offset + object byteStart",
            "script_types": "count; int32 local file index; for v14+ align4 + int64 local identifier",
            "externals": "for v6+ temp string; for v5+ 16-byte GUID + int32 type; NUL path string",
            "type_tree_decode": "primitive scalars, aligned strings, nested arrays/maps, typeless image data summaries and generic structs; exact original payload bytes retained",
            "sample_cab": {
                "bundle": "ui-styles_assets_.bundle", "version": 22,
                "unity_version": "6000.3.18f1-custom", "target_platform": 19,
                "endian": "little", "file_size": len(primary_cab),
                "metadata_size": sample_parsed["metadata_size"], "data_offset": sample_parsed["data_offset"],
                "types": len(sample_parsed["types"]), "objects": len(sample_parsed["objects"]),
                "object_records": [{k: o[k] for k in ("path_id", "class_id", "byte_start", "byte_size", "file_offset")}
                                   for o in sample_parsed["objects"]],
            },
        },
        "verified_samples": {
            "ui_style_bundles": len(style_records), "ui_style_objects": style_object_count,
            "ui_style_sheet_or_config_objects": len(all_styles),
            "background_bundles": len(background_bundle_records),
            "background_texture2d_objects": background_class_totals["28"],
            "background_sprite_objects": background_class_totals["213"],
            "audio_clip_objects": len(clips),
            "common_font": font_objects[0]["name"],
            "lz4_vectors": [len(x) for x in lz4_vectors],
            "repack_output": str(output_bundle.relative_to(ROOT)),
        },
    }
    json_write(OUT / "unityfs_serialized_spec.json", spec)

    closure = {
        "source_bundle": "ui-styles_assets_.bundle (read-only source)",
        "output_bundle": str(output_bundle.relative_to(ROOT)),
        "source_bundle_sha256": hashlib.sha256(source_bundle("ui-styles_assets_.bundle")).hexdigest(),
        "repacked_bundle_sha256": hashlib.sha256(repacked).hexdigest(),
        "source_cab": primary_entry["name"],
        "source_cab_sha256": hashlib.sha256(primary_cab).hexdigest(),
        "modified_cab_sha256": hashlib.sha256(mutated_cab).hexdigest(),
        "cab_size_before_after": [len(primary_cab), len(mutated_cab)],
        "single_changed_cab_byte_offset": cab_changed_absolute,
        "single_changed_uncompressed_stream_offset": stream_changed_at,
        "mutated_path_id": config_obj["path_id"],
        "object_name_before_after": [old_name, new_name],
        "object_table_unchanged": True,
        "all_other_object_payloads_unchanged": True,
        "reopened_unityfs_format": repacked_bundle["format_version"],
        "reopened_flags": f"0x{repacked_bundle['flags']:04x}",
        "reopened_cab_objects": len(reopened["objects"]),
        "all_assertions_passed": True,
    }
    json_write(OUT / "repack_closure.json", closure)

    style_class_counts = dict(class_totals)
    style_name_samples = [x["name"] for x in all_styles if x.get("name")]
    common_styles = next(x for x in style_records if x["bundle"] == "ui-styles_assets_common.bundle")
    common_sheets = [o for o in common_styles["objects"] if "style_sheet" in o]
    common_si = next(o["style_sheet"] for o in common_sheets if o["name"] == "SIStyles")
    background_first = texture_records[0]
    report = [
        "# T10：UnityFS / SerializedFile 深度解析与重打包验证",
        "",
        "## 1. 范围与安全边界",
        "",
        f"- 外部样本只读自 `{ASSET_ROOT}`；所有产物均写入仓库内 `tracks/t10_unityfs_repack/out/`。",
        "- 未启动游戏、未访问网络、未使用第三方解析/压缩库；实现仅依赖 Python 标准库。",
        "- 解压、修改、压缩均在内存/仓库输出副本执行，安装目录源文件保持只读。",
        "",
        "## 2. UnityFS v8 容器结构与实测",
        "",
        "- `lib/unityfs_codec.py` 解析 UnityFS 头、压缩的 BlocksInfo、16 字节 block hash、block 记录、DirectoryInfo 和各压缩数据块；支持 None/LZMA/LZ4/LZ4HC（LZ4HC 使用同格式 raw LZ4 block 编码）。",
        "- 0x0243 的低 6 位为 3（LZ4HC）；format>=7 会先将 header 末尾对齐到 16 字节，0x0200（BlockInfoNeedPaddingAtStart）再将 BlocksInfo 后的数据块起点对齐到 16 字节。若只将 info 长度直接加到 info 偏移，会错读 15 字节 padding；本实现按 `align16(info_offset + info_size)` 取 data 起点。",

        f"- 实测 `{primary_entry['name']}` 所在 `ui-styles_assets_.bundle`：format=8，header flags=0x{primary_bundle['flags']:04x}，header 结束偏移={primary_bundle['header_end']}，BlocksInfo offset={primary_bundle['info_offset']}、压缩/解压尺寸={primary_bundle['info_compressed_size']}/{primary_bundle['info_uncompressed_size']}，对齐后数据 offset={primary_bundle['data_offset']}；1 个 data block，CAB={primary_entry['name']}，size={len(primary_cab)}。",
        "- DirectoryInfo 的 offset/size 作用于连接后的未压缩块流；`.resS`/`.resource` 是同一目录表下独立 CAB 区段，可由 Texture2D/AudioClip 的 stream path 与 offset/size 交叉验证。",
        "",
        "## 3. SerializedFile v22 / TypeTree 与对象树",
        "",
        f"- 样本 CAB `{primary_entry['name']}`：长度 {len(primary_cab)}；SerializedFile version={sample_parsed['version']}，Unity=`{sample_parsed['unity_version']}`，platform={sample_parsed['target_platform']}，endian={sample_parsed['endian']}，v22 header=48 bytes，metadata size={sample_parsed['metadata_size']}，dataOffset={sample_parsed['data_offset']}；metadata parser 消耗 {sample_parsed['metadata_consumed']} bytes，与声明大小完全相等。",
        f"- 该 CAB 解析出 {len(sample_parsed['types'])} 个类型、{len(sample_parsed['objects'])} 个对象、{len(sample_parsed['script_types'])} 个 ScriptType、{len(sample_parsed['externals'])} 个 External、{len(sample_parsed['reference_types'])} 个 ReferenceType。对象记录：{[(o['path_id'],o['class_id'],o['byte_start'],o['byte_size'],o['file_offset']) for o in sample_parsed['objects']]}。",
        "- v22 header 中 metadata_size/file_size/dataOffset/unknown 分别由偏移 0x14/0x18/0x20/0x28 的大端数值给出；metadata 内容由 endian byte 决定字节序。ObjectInfo 按 4 字节对齐后读取 pathID(i64)、byteStart(u64)、byteSize(u32)、typeIndex(i32)。",
        "- TypeTree v19+ node record 为 32 字节 (`hBBIIiiiQ`)；v21+ SerializedType 末尾依类型追加 dependency 数组（reference type 则追加类名/namespace/assembly）；脚本索引、外部 GUID/path 和 Unity common strings 均被解析。",
        "- TypeTree 解码器递归解释 primitive、对齐字符串、数组/映射、TypelessData 和普通结构。所有 8 个 UI style CAB、背景贴图 CAB、audio CAB 对象均逐对象成功解码，没有 `decode_error`。",
        "",
        "## 4. UI Styles / StyleSheet 数据",
        "",
        f"- 共读取 {len(style_records)} 个 `ui-styles_assets_*.bundle`：对象合计 {style_object_count}；classID 分布 `{style_class_counts}`；其中 {len(all_styles)} 个 object 的 TypeTree 解出 StyleSheet 字段或 stylesheet config 字段。",
        f"- `ui-styles_assets_common.bundle` 的 `SIStyles` classID=114 对象：m_Rules={common_si['array_counts']['m_Rules']}、floats={common_si['array_counts']['floats']}、dimensions={common_si['array_counts']['dimensions']}、colors={common_si['array_counts']['colors']}、strings={common_si['array_counts']['strings']}、assets={common_si['array_counts']['assets']}、imports={common_si['array_counts']['imports']}；`m_ImportedWithErrors=0`、warnings={common_si['m_ImportedWithWarnings']}。",
        f"- 同 CAB 中解出 `UnityDefaultRuntimeTheme`，以及 Font classID=128 的 `{font_objects[0]['name']}`；样本 `ui-styles_assets_.bundle` 中 config 对象名为 `MatchWCCompetitionStylesheetConfig`，字段树包含 `m_binding` 和 `m_stylesheetData`，均有具体数组/StyleSheetRef 值。",
        f"- 已解出 StyleSheet/config 名称样本：{', '.join(style_name_samples[:24])}。对象表、类型树字段、pathID、payload SHA256 和核心数组计数详见 `ui_styles_objects_dump.json`。",
        "",
        "## 5. 背景贴图与音频样本",
        "",
        f"- 全部 {len(background_bundle_records)} 个 `ui-backgrounds_assets_*.bundle` 共解析 {background_total_objects} 个对象：Texture2D={background_class_totals['28']}，Sprite(classID=213)={background_class_totals['213']}；所有 TypeTree 均成功。代表 `{background_name}` 的 CAB `{background_entry['name']}` 中有 {len(background_parsed['objects'])} 个对象、45 个 Texture2D。首个纹理 `{background_first['name']}` 解出 {background_first['width']}×{background_first['height']}、format={background_first['texture_format']}；inline image data 长度为 0，外置到 `{res_entry['name']}`，offset={background_first['stream_offset']}、size={background_first['stream_size']}，范围校验通过。",
        "",
        f"- `{audio_name}`：CAB `{audio_entry['name']}` 含 {len(audio_parsed['objects'])} 个对象，其中 AudioClip classID=83 有 {len(clips)} 个；所有 StreamedResource 的 offset+size 均不越过 `{audio_resource['name']}`（{audio_resource['size']} bytes）。样本：`{audio_examples[0]['name']}`，offset={audio_examples[0]['resource_offset']}，size={audio_examples[0]['resource_size']}。",
        "",
        "## 6. 修改对象 → UnityFS LZ4 重打包 → 读回闭环",
        "",
        f"- 内存中仅将 pathID={config_obj['path_id']} 的 MonoBehaviour `m_Name` 从 `{old_name}` 改为 `{new_name}`：CAB 固定长度 {len(primary_cab)} bytes，仅 CAB offset 0x{cab_changed_absolute:x} 一个字节改变。",
        f"- 通过纯 Python LZ4 block encoder 按原 block 分块重压缩，输出 `{output_bundle.relative_to(ROOT).as_posix()}`；再解析整个输出 UnityFS 和 SerializedFile，读回 CAB 与修改后的内存 CAB 逐字节相等。",
        f"- 读回对象表仍为 {len(reopened['objects'])} 个，pathID/classID/byteStart/byteSize 全部一致；变更对象仅有 1 byte 差异、解码名称为 `{payload_name(next(o for o in reopened['objects'] if o['path_id']==config_obj['path_id']))}`，另一个 AssetBundle 对象 payload 完全未变。源文件未被写入。闭环证据见 `repack_closure.json`。",
        "",
        "## 7. 自检与文件",
        "",
        f"- LZ4 raw block 编解码自测输入长度：`{[len(x) for x in lz4_vectors]}`，均精确 round-trip。",
        "- `py -V:3.12 -B scripts/t10_verify.py --selftest`：全部断言通过。",
        "- 产物：`lib/unityfs_codec.py`、`scripts/t10_verify.py`、`out/unityfs_serialized_spec.json`、`out/ui_styles_objects_dump.json`、`out/repack_closure.json`、`out/t10_repacked_style_probe.bundle`。",
        "",
        "## 8. 解析边界",
        "",
        "- 本次深解析实测 UnityFS v8、flags=0x0243 与 Unity SerializedFile v22（Unity 6000.3.18f1）；TypeTree value decoder 针对上述真实 assets 做了逐对象验证。代码对 UnityFS 6–8 和 CAB 版本 9–30 保留通用结构分支，但旧式非 blob TypeTree（v<12 且非 v10）明确报 unsupported，不宣称对所有历史 Unity 序列化版本完全覆盖。",
        "- 本次样本无 CRC：block hash 原样保留（测试样本为零值）；LZ4HC 是压缩器选择，LZ4 block 编码格式相同。本次重新压缩后文件大小可与原包不同，验证依据是完整容器重读、CAB 字节精确相等、对象表/对象 payload 级断言，而不是压缩字节相等。",
    ]
    (OUT / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    done = (
        "# T10 DONE\n\n"
        "- UnityFS v8 blocks/header/directory + raw LZ4/LZ4HC parser and writer implemented in `lib/unityfs_codec.py`.\n"
        "- Unity SerializedFile v22 header, TypeTree, ObjectInfo, ScriptTypes, Externals, ReferenceTypes and generic object tree decoding verified against local UI, texture and audio bundles.\n"
        "- Repacked modified MonoBehaviour sample to `out/t10_repacked_style_probe.bundle`; round-trip CAB and object-level assertions pass.\n"
        "- UI 背景 6 个 bundle：147 Texture2D、0 Sprite；AudioClip 205 个，音频资源区间全部验证通过。\n"
        "- Run: `py -V:3.12 -B scripts/t10_verify.py --selftest` (RC=0).\n"
        "- No install-directory writes; every generated artifact is inside this repository.\n"
    )
    (OUT / "DONE.md").write_text(done, encoding="utf-8")
    return {
        "status": "PASS", "style_bundles": len(style_records),
        "style_objects": style_object_count, "style_sheets_and_configs": len(all_styles),
        "background_bundles": len(background_bundle_records),
        "background_textures": background_class_totals["28"],
        "background_sprites": background_class_totals["213"], "audio_clips": len(clips),
        "font": font_objects[0]["name"], "modified_object": [old_name, new_name],
        "repack_output": str(output_bundle.relative_to(ROOT)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true", help="run offline binary verification and generate T10 outputs")
    args = parser.parse_args()
    if not args.selftest:
        parser.error("use --selftest")
    try:
        result = run_selftest()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print("T10_SELFTEST_RC=0")
        return 0
    except Exception as exc:
        print(f"T10_SELFTEST_FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
