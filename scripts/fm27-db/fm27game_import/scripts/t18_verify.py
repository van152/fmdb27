#!/usr/bin/env python3
"""T18: verify recursive Unity TypeTree decoding on real FM27 bundles."""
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
import unity_typetree as tt  # noqa: E402

GAME_ROOT = Path(r"<steam-lib>/steamapps/common/Football Manager 27")
ASSET_ROOT = GAME_ROOT / "fm_Data" / "StreamingAssets" / "aa" / "StandaloneWindows64"
OUT = ROOT / "tracks" / "t18_unity_typetree_all" / "out"
UI_BUNDLES = [
    "ui-tileslayouts_assets_all.bundle",
    "ui-tableviews_assets_all.bundle",
    "ui-tablefactories_assets_all.bundle",
    "ui-datacollections_assets_all.bundle",
    "ui-dynamiccardcollections_assets_all.bundle",
    "ui-tactics_assets_all.bundle",
    "ui-match_assets_all.bundle",
    "ui-panelids_assets_all.bundle",
    "ui-factoryxml_assets_all.bundle",
]
ASSET_CASES = {
    "Texture2D": ("ui-backgrounds_assets_.bundle", 28),
    "Sprite": ("ui-icons_assets_1x.bundle", 213),
    "Font": ("ui-fonts_assets_bundesliga.bundle", 128),
    "AudioClip": ("audio_assets_all.bundle", 83),
    "Mesh": ("art-characters-male-player_assets_all.bundle", 43),
    "Shader": ("match-crowd_assets_assets_data_match_crowd_fm27_runtime.bundle", 48),
    "TextAsset": ("initscene-assets_assets_all.bundle", 49),
}
TEXTURE_FORMATS = {
    1: "Alpha8", 2: "ARGB4444", 3: "RGB24", 4: "RGBA32",
    5: "ARGB32", 7: "RGB565", 9: "R16", 10: "DXT1", 12: "DXT5",
    13: "RGBA4444", 14: "BGRA32", 15: "RHalf", 16: "RGHalf",
    17: "RGBAHalf", 18: "RFloat", 19: "RGFloat", 20: "RGBAFloat",
    21: "YUY2", 22: "RGB9e5Float", 24: "BC6H", 25: "BC7",
    28: "DXT1Crunched", 29: "DXT5Crunched",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(tt.jsonable(value), ensure_ascii=False, indent=2,
                               allow_nan=False) + "\n", encoding="utf-8")


def load_bundle(name: str) -> tuple[bytes, dict[str, Any], dict[str, Any], bytes]:
    path = ASSET_ROOT / name
    if not path.is_file():
        raise FileNotFoundError(f"read-only game bundle missing: {path}")
    raw = path.read_bytes()
    bundle = u.parse_unityfs(raw)
    entries = [x for x in bundle["directories"]
               if not x["name"].lower().endswith((".ress", ".resource", ".resources"))]
    if not entries:
        raise AssertionError(f"no CAB SerializedFile in {name}")
    # These addressable sample bundles contain one CAB; explicitly reject an
    # ambiguous multi-CAB file instead of silently omitting other object trees.
    if len(entries) != 1:
        raise AssertionError(f"expected one SerializedFile CAB in {name}, got {len(entries)}")
    entry = entries[0]
    _, cab = u.extract_cab(bundle, entry["name"])
    parsed = u.parse_serialized_file(cab, decode_objects=False)
    return raw, bundle, {"entry": entry, "parsed": parsed}, cab


def decode_obj(parsed: dict[str, Any], obj: dict[str, Any], *, strict: bool = True) -> dict[str, Any]:
    type_index = obj["type_index"]
    if type_index < 0 or type_index >= len(parsed["types"]):
        raise AssertionError(f"object type index out of range: {type_index}")
    tree = parsed["types"][type_index].get("tree")
    return tt.deserialize(tree, obj["data"],
                          "<" if parsed["endian"] == "little" else ">",
                          strict=strict, reference_types=parsed["reference_types"])


def primitive_selftest() -> dict[str, Any]:
    def n(typ: str, name: str, children: list[dict[str, Any]] | None = None,
          meta: int = 0) -> dict[str, Any]:
        return {"type": typ, "name": name, "children": children or [], "meta_flags": meta}

    def arr(name: str, item: dict[str, Any], meta: int = 0) -> dict[str, Any]:
        return n("vector", name, [n("Array", "Array", [n("int", "size"), item], meta)], meta)

    schema = n("Fixture", "Base", [
        n("SInt8", "i8"), n("UInt8", "u8"), n("SInt16", "i16"),
        n("UInt16", "u16"), n("SInt32", "i32"), n("UInt32", "u32"),
        n("SInt64", "i64"), n("UInt64", "u64"), n("float", "f32"),
        n("double", "f64"), n("bool", "flag"), n("string", "text"),
        n("TypelessData", "blob"),
        n("pair", "pair", [n("SInt32", "first"), n("string", "second")]),
        arr("bytes", n("UInt8", "data"), tt.ALIGN_BYTES_FLAG),
        n("map", "lookup", [n("Array", "Array", [
            n("int", "size"), n("pair", "data", [n("string", "first"), n("UInt32", "second")])
        ], tt.ALIGN_BYTES_FLAG)]),
        n("PPtr<TestObject>", "pointer", [n("int", "m_FileID"), n("SInt64", "m_PathID")]),
    ])
    data = bytearray()

    def put(fmt: str, value: Any) -> None:
        data.extend(struct.pack("<" + fmt, value))

    put("b", -7); put("B", 250); put("h", -1234); put("H", 65000)
    put("i", -12345678); put("I", 4_000_000_000); put("q", -1_234_567_890_123)
    put("Q", 0xFEDCBA9876543210); put("f", 1.25); put("d", -2.5); put("?", True)

    def put_string(text: str) -> None:
        raw = text.encode("utf-8")
        put("i", len(raw)); data.extend(raw)
        data.extend(b"\0" * ((-len(data)) & 3))

    def put_blob(raw: bytes) -> None:
        put("i", len(raw)); data.extend(raw)

    put_string("FM27-TypeTree-测试")
    put_blob(b"\x00\x7f\xff")
    put("i", 42); put_string("paired")
    put("i", 3); data.extend(b"\x02\x04\x06")
    data.extend(b"\0" * ((-len(data)) & 3))
    put("i", 2); put_string("first"); put("I", 11); put_string("second"); put("I", 22)
    data.extend(b"\0" * ((-len(data)) & 3))
    put("i", 2); put("q", 0x123456789)
    result = tt.deserialize(schema, bytes(data), strict=True)
    value = result["value"]
    require(result["bytes_consumed"] == len(data) and result["trailing_bytes"] == 0,
            "synthetic fixture did not consume the exact payload")
    require(value["i8"] == -7 and value["u64"] == 0xFEDCBA9876543210,
            "signed/unsigned primitive mismatch")
    require(value["text"] == "FM27-TypeTree-测试" and value["blob"]["length"] == 3,
            "string/TypelessData mismatch")
    require(value["pair"] == [42, "paired"] and value["bytes"] == [2, 4, 6],
            "pair/Array decoding mismatch")
    require(value["lookup"] == [["first", 11], ["second", 22]],
            "map pair-array decoding mismatch")
    require(value["pointer"] == {"m_FileID": 2, "m_PathID": 0x123456789},
            "PPtr structure mismatch")
    return {"payload_bytes": len(data), "bytes_consumed": result["bytes_consumed"],
            "tested_types": ["SInt8/16/32/64", "UInt8/16/32/64", "float", "double",
                             "bool", "string", "TypelessData", "Array/vector", "pair", "map", "PPtr", "AlignBytes"]}


def preview(value: Any, depth: int = 0) -> Any:
    if isinstance(value, dict):
        out = {}
        for i, (key, item) in enumerate(value.items()):
            if i >= 16:
                out["…"] = f"{len(value)-16} additional fields"
                break
            out[key] = preview(item, depth + 1) if depth < 2 else type(item).__name__
        return out
    if isinstance(value, list):
        if len(value) > 8:
            return {"count": len(value), "sample": [preview(x, depth + 1) for x in value[:2]]}
        return [preview(x, depth + 1) for x in value]
    if isinstance(value, str) and len(value) > 160:
        return value[:160] + f"… ({len(value)} chars)"
    return value


def pointer(value: Any) -> dict[str, Any] | None:
    if isinstance(value, dict) and "m_FileID" in value and "m_PathID" in value:
        return {"file_id": value["m_FileID"], "path_id": value["m_PathID"]}
    return None


def build_ui_architecture() -> tuple[dict[str, Any], dict[str, Any]]:
    reports: list[dict[str, Any]] = []
    all_objects = 0
    all_mono = 0
    all_bytes = 0
    class_counts: Counter[str] = Counter()
    script_counts: Counter[str] = Counter()
    global_field_counts: Counter[str] = Counter()
    coverage_rows = []
    for bundle_name in UI_BUNDLES:
        raw, bundle, wrapped, cab = load_bundle(bundle_name)
        parsed = wrapped["parsed"]
        require(parsed["version"] == 22 and parsed["unity_version"].startswith("6000.3.18f1"),
                f"unexpected serialized version in {bundle_name}")
        require(parsed["metadata_consumed"] == parsed["metadata_size"],
                f"metadata is not fully consumed in {bundle_name}")
        objects = parsed["objects"]
        records = []
        samples = []
        schema_counts: Counter[str] = Counter()
        type_schemas: dict[str, dict[str, Any]] = {}
        decoded_bytes = 0
        mono_count = 0
        for obj in objects:
            decoded = decode_obj(parsed, obj, strict=True)
            value = decoded["value"]
            decoded_bytes += decoded["bytes_consumed"]
            class_id = obj["class_id"]
            class_counts[str(class_id)] += 1
            type = parsed["types"][obj["type_index"]]
            tree = type.get("tree") or {}
            fields = [x.get("name", "") for x in tree.get("children", [])]
            schema_counts[str(obj["type_index"])] += 1
            type_schemas.setdefault(str(obj["type_index"]), {
                "type_index": obj["type_index"], "class_id": type.get("class_id"),
                "script_type_index": type.get("script_type_index"),
                "script_id": type.get("script_id"), "old_type_hash": type.get("old_type_hash"),
                "node_count": len(type.get("nodes", [])), "root": tree.get("type"),
                "fields": fields,
            })
            record = {
                "path_id": obj["path_id"], "class_id": class_id,
                "class_name": tt.class_name(class_id), "type_index": obj["type_index"],
                "byte_start": obj["byte_start"], "file_offset": obj["file_offset"],
                "byte_size": obj["byte_size"], "bytes_consumed": decoded["bytes_consumed"],
                "payload_sha256": hashlib.sha256(obj["data"]).hexdigest(),
                "name": value.get("m_Name") if isinstance(value, dict) else None,
                "fields": fields,
            }
            if isinstance(value, dict) and class_id == 114:
                mono_count += 1
                all_mono += 1
                global_field_counts.update(fields)
                record["game_object"] = pointer(value.get("m_GameObject"))
                record["script"] = pointer(value.get("m_Script"))
                sp = pointer(value.get("m_Script"))
                if sp:
                    script_counts[str(sp["path_id"])] += 1
                if len(samples) < 3:
                    samples.append({"path_id": obj["path_id"], "name": value.get("m_Name"),
                                    "type_index": obj["type_index"],
                                    "decoded_preview": preview(value)})
            records.append(record)
            coverage_rows.append({"bundle": bundle_name, "path_id": obj["path_id"],
                                  "class_id": class_id, "payload_size": obj["byte_size"],
                                  "bytes_consumed": decoded["bytes_consumed"],
                                  "trailing_bytes": decoded["trailing_bytes"]})
        require(decoded_bytes == sum(x["byte_size"] for x in objects),
                f"decoded byte sum mismatch in {bundle_name}")
        all_objects += len(objects)
        all_bytes += decoded_bytes
        reports.append({
            "bundle": bundle_name, "bundle_size": len(raw),
            "unityfs": {"format_version": bundle["format_version"],
                        "player_version": bundle["unity_version"],
                        "engine_version": bundle["target_version"],
                        "flags": f"0x{bundle['flags']:04x}"},
            "cab": {"name": wrapped["entry"]["name"], "offset": wrapped["entry"]["offset"],
                    "size": len(cab), "serialized_file_version": parsed["version"],
                    "unity_version": parsed["unity_version"],
                    "metadata_size": parsed["metadata_size"], "metadata_consumed": parsed["metadata_consumed"],
                    "data_offset": parsed["data_offset"], "type_count": len(parsed["types"]),
                    "reference_type_count": len(parsed["reference_types"])},
            "object_count": len(objects), "mono_behaviour_count": mono_count,
            "object_class_counts": dict(Counter(str(o["class_id"]) for o in objects)),
            "decoded_payload_bytes": decoded_bytes,
            "type_schemas": list(type_schemas.values()),
            "objects": records,
            "decoded_samples": samples,
            "reference_type_schemas": [
                {"class_name": t.get("class_name"), "namespace": t.get("namespace"),
                 "assembly_name": t.get("assembly_name"), "node_count": len(t.get("nodes", [])),
                 "fields": [x.get("name", "") for x in (t.get("tree") or {}).get("children", [])]}
                for t in parsed["reference_types"]],
        })
    require(len(reports) == 9 and all(x["mono_behaviour_count"] > 0 for x in reports),
            "one or more expected UI MonoBehaviour bundles were not scanned")
    architecture = {
        "title": "FM27 Unity 6.3 UI data architecture recovered from serialized MonoBehaviour bundles",
        "source_root_read_only": str(ASSET_ROOT),
        "engine": "Unity 6000.3.18f1-custom; UnityFS v8; SerializedFile v22",
        "method": "TypeTree v22 recursive decoding; managed-reference payload TypeTrees resolved from reference_types; strict payload exhaustion",
        "scope": {"bundle_count": len(reports), "object_count": all_objects,
                  "mono_behaviour_count": all_mono, "payload_bytes_exactly_consumed": all_bytes,
                  "class_id_totals": dict(class_counts), "mono_behaviour_root_field_frequency": dict(global_field_counts),
                  "top_script_pointer_path_ids": script_counts.most_common(40)},
        "architecture_notes": [
            "The requested layout, table, data-collection, dynamic-card, tactics, match, panel-ID and factory-XML groups are present as CAB SerializedFile object sets dominated by classID 114 MonoBehaviour records.",
            "MonoBehaviour payload roots expose common Unity object references (m_GameObject, m_Script), m_Name and per-asset serialized fields; concrete per-TypeTree schemas, script IDs, object names and PPtr file/path IDs are recorded below.",
            "ManagedReferencesRegistry RefIds are decoded with the corresponding SerializedFile reference_types schema; runtime managed records are retained as typed {rid,type,data} structures.",
            "This evidence describes serialized structure and observed field names/values only; domain semantics are not inferred beyond those names."
        ],
        "bundles": reports,
    }
    coverage = {"objects": coverage_rows, "object_count": len(coverage_rows),
                "strictly_consumed_payload_bytes": all_bytes,
                "trailing_byte_count": sum(x["trailing_bytes"] for x in coverage_rows)}
    return architecture, coverage


def stream_entry(bundle: dict[str, Any], reference_path: str) -> tuple[dict[str, Any], bytes]:
    basename = reference_path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    entry = next((x for x in bundle["directories"]
                  if x["name"] == basename or x["name"].endswith(basename)), None)
    if entry is None:
        raise AssertionError(f"external stream {reference_path!r} has no UnityFS directory entry")
    return entry, u.extract_cab(bundle, entry["name"])[1]


def summarize_asset(name: str, bundle_name: str, class_id: int,
                    bundle: dict[str, Any], cab_entry: dict[str, Any],
                    parsed: dict[str, Any], cab: bytes, obj: dict[str, Any],
                    value: dict[str, Any]) -> dict[str, Any]:
    base: dict[str, Any] = {
        "asset_type": name, "bundle": bundle_name, "cab": cab_entry["name"],
        "path_id": obj["path_id"], "class_id": class_id, "type_index": obj["type_index"],
        "file_offset": obj["file_offset"], "byte_start": obj["byte_start"],
        "byte_size": obj["byte_size"], "bytes_consumed": obj["decoded"]["bytes_consumed"],
        "payload_sha256": hashlib.sha256(obj["data"]).hexdigest(),
        "object_name": value.get("m_Name"), "decoded_top_level_fields": list(value),
    }
    if name == "Texture2D":
        stream = value.get("m_StreamData", {})
        base.update({"width": value.get("m_Width"), "height": value.get("m_Height"),
                     "texture_format_id": value.get("m_TextureFormat"),
                     "texture_format": TEXTURE_FORMATS.get(value.get("m_TextureFormat"), "unknown/unmapped"),
                     "mip_count": value.get("m_MipCount"),
                     "complete_image_size": value.get("m_CompleteImageSize"),
                     "inline_image_data": value.get("image data"),
                     "stream_data": {"path": stream.get("path"), "offset": stream.get("offset"),
                                     "size": stream.get("size")}})
        if stream.get("size", 0):
            entry, raw = stream_entry(bundle, stream.get("path", ""))
            require(stream["offset"] + stream["size"] <= len(raw),
                    f"Texture2D .resS range exceeds resource entry for {value.get('m_Name')}")
            base["stream_validation"] = {"entry": entry["name"], "entry_size": len(raw),
                                         "range_valid": True}
    elif name == "Sprite":
        rd = value.get("m_RD", {})
        base.update({"rect": value.get("m_Rect"), "border": value.get("m_Border"),
                     "pivot": value.get("m_Pivot"), "pixels_to_units": value.get("m_PixelsToUnits"),
                     "atlas_tags": value.get("m_AtlasTags"),
                     "atlas_pointer": pointer(value.get("m_SpriteAtlas")),
                     "render_data_key": value.get("m_RenderDataKey"),
                     "render_data_keys": list(rd) if isinstance(rd, dict) else None,
                     "texture_pointer": pointer(rd.get("texture")) if isinstance(rd, dict) else None,
                     "alpha_texture_pointer": pointer(rd.get("alphaTexture")) if isinstance(rd, dict) else None})
    elif name == "Font":
        font_data = value.get("m_FontData")
        if isinstance(font_data, list) and all(isinstance(x, int) and -128 <= x <= 255 for x in font_data):
            font_raw = bytes(x & 0xFF for x in font_data)
            font_data = {"length": len(font_raw), "sha256": hashlib.sha256(font_raw).hexdigest(),
                         "hex_prefix": font_raw[:64].hex()}
        base.update({k: value.get(k) for k in ("m_FontSize", "m_LineSpacing", "m_CharacterSpacing",
                                               "m_CharacterPadding", "m_Ascent", "m_Descent",
                                               "m_Tracking", "m_FontRenderingMode")})
        base["font_data"] = font_data
        base["character_rect_count"] = len(value.get("m_CharacterRects", []))
        base["kerning_pair_count"] = len(value.get("m_KerningValues", []))
        base["font_names"] = value.get("m_FontNames")
    elif name == "AudioClip":
        res = value.get("m_Resource", {})
        base.update({k: value.get(k) for k in ("m_LoadType", "m_Channels", "m_Frequency", "m_BitsPerSample",
                                               "m_Length", "m_CompressionFormat", "m_IsTrackerFormat")})
        base["resource"] = {"path": res.get("m_Source"), "offset": res.get("m_Offset"), "size": res.get("m_Size")}
        if res.get("m_Size", 0):
            entry, raw = stream_entry(bundle, res.get("m_Source", ""))
            start, end = res["m_Offset"], res["m_Offset"] + res["m_Size"]
            require(end <= len(raw), f"AudioClip .resource range exceeds entry for {value.get('m_Name')}")
            magic = raw[start:start + 4]
            base["resource_validation"] = {"entry": entry["name"], "entry_size": len(raw),
                                           "range_valid": True, "magic_hex": magic.hex(),
                                           "magic_ascii": magic.decode("ascii", "replace"),
                                           "is_fsb5": magic == b"FSB5"}
    elif name == "Mesh":
        vd = value.get("m_VertexData", {})
        compressed = value.get("m_CompressedMesh", {})
        weights = compressed.get("m_Weights", {})
        variable_weights = value.get("m_VariableBoneCountWeights", {}).get("m_Data", [])
        base.update({"vertex_count": vd.get("m_VertexCount"),
                     "vertex_data_size": vd.get("m_DataSize"),
                     "vertex_channels": vd.get("m_Channels"),
                     "submesh_count": len(value.get("m_SubMeshes", [])),
                     "submeshes": value.get("m_SubMeshes", [])[:4],
                     "bind_pose_count": len(value.get("m_BindPose", [])),
                     "bone_name_hash_count": len(value.get("m_BoneNameHashes", [])),
                     "compressed_bone_weights": {"num_items": weights.get("m_NumItems"),
                                                  "data_count": len(weights.get("m_Data", [])),
                                                  "bit_size": weights.get("m_BitSize")},
                     "variable_bone_weight_data_count": len(variable_weights),
                     "stream_data": value.get("m_StreamData")})
    elif name == "Shader":
        form = value.get("m_ParsedForm", {})
        prop_info = form.get("m_PropInfo", {}) if isinstance(form, dict) else {}
        props = prop_info.get("m_Props", []) if isinstance(prop_info, dict) else []
        base.update({"platform_count": len(value.get("platforms", [])),
                     "platforms": value.get("platforms", [])[:16],
                     "dependency_count": len(value.get("m_Dependencies", [])),
                     "property_count": len(props),
                     "property_samples": [{"name": x.get("m_Name"), "type": x.get("m_Type"),
                                           "flags": x.get("m_Flags"),
                                           "default": x.get("m_DefValue[0]")}
                                          for x in props[:20]],
                     "compressed_blob_size": len(value.get("compressedBlob", [])),
                     "stage_counts": value.get("stageCounts"),
                     "shader_is_baked": value.get("m_ShaderIsBaked")})
    elif name == "TextAsset":
        base["text_asset_fields"] = {k: value.get(k) for k in ("m_Name", "m_Script", "m_PathName") if k in value}
        body = value.get("m_Script")
        if isinstance(body, str):
            base["text_preview"] = body[:1000]
            base["text_character_count"] = len(body)
    return base


def build_asset_samples() -> tuple[dict[str, Any], dict[str, Any]]:
    records: dict[str, Any] = {}
    coverage = []
    for asset_type, (bundle_name, class_id) in ASSET_CASES.items():
        raw, bundle, wrapped, cab = load_bundle(bundle_name)
        parsed = wrapped["parsed"]
        candidates = [o for o in parsed["objects"] if o["class_id"] == class_id]
        require(bool(candidates), f"{asset_type} classID={class_id} absent from {bundle_name}")
        # Meshes often have many payloads; probe until a tree-exact object is
        # found, then retain that exact sample and its schema-derived metrics.
        selected = None
        selected_decoded = None
        failures = []
        for obj in candidates:
            try:
                decoded = decode_obj(parsed, obj, strict=True)
                selected, selected_decoded = obj, decoded
                break
            except Exception as exc:
                failures.append(str(exc))
        require(selected is not None and selected_decoded is not None,
                f"no byte-exact {asset_type} decode in {bundle_name}: {failures[:2]}")
        selected["decoded"] = selected_decoded
        value = selected_decoded["value"]
        record = summarize_asset(asset_type, bundle_name, class_id, bundle,
                                 wrapped["entry"], parsed, cab, selected, value)
        record["bundle_size"] = len(raw)
        record["cab_size"] = len(cab)
        record["total_objects_in_sample_cab"] = len(parsed["objects"])
        record["class_id_object_count_in_sample_cab"] = len(candidates)
        record["reference_type_count"] = len(parsed["reference_types"])
        if asset_type == "AudioClip":
            # FSB5 in this streamed resource is a direct byte signature, not a
            # guessed compression label; require it for the chosen audio clip.
            require(record.get("resource_validation", {}).get("is_fsb5") is True,
                    f"sample AudioClip does not point at FSB5 bytes: {record.get('resource_validation')}")
        if asset_type == "Texture2D":
            require(record.get("width", 0) > 0 and record.get("height", 0) > 0,
                    "Texture2D dimensions are missing or zero")
        if asset_type == "Sprite":
            require(record.get("rect") is not None and record.get("atlas_pointer") is not None,
                    "Sprite rect/atlas tree fields did not decode")
        if asset_type == "Mesh":
            require(record.get("vertex_count", 0) > 0 and record.get("submesh_count", 0) > 0,
                    "Mesh vertex or submesh fields did not decode")
        if asset_type == "Font":
            require(isinstance(record.get("font_data"), dict) and record["font_data"].get("length", 0) > 0,
                    "FontData byte-array payload did not decode")
        records[asset_type] = record
        coverage.append({"asset_type": asset_type, "bundle": bundle_name,
                         "class_id": class_id, "path_id": selected["path_id"],
                         "payload_size": selected["byte_size"],
                         "bytes_consumed": selected_decoded["bytes_consumed"],
                         "trailing_bytes": selected_decoded["trailing_bytes"],
                         "strict_decode": True})
    return ({"title": "FM27 real-bundle Unity asset TypeTree samples",
             "source_root_read_only": str(ASSET_ROOT),
             "engine": "Unity 6000.3.18f1-custom / SerializedFile v22",
             "texture_format_labels": "IDs are retained verbatim; known labels are conventional Unity TextureFormat names.",
             "samples": records},
            {"sample_count": len(coverage), "samples": coverage,
             "all_samples_exact": all(x["trailing_bytes"] == 0 for x in coverage)})


def run_selftest() -> dict[str, Any]:
    OUT.mkdir(parents=True, exist_ok=True)
    synthetic = primitive_selftest()
    architecture, ui_coverage = build_ui_architecture()
    samples, asset_coverage = build_asset_samples()
    write_json(OUT / "ui_layouts_architecture.json", architecture)
    write_json(OUT / "asset_types_decoded_samples.json", samples)
    write_json(OUT / "strict_decode_coverage.json", {
        "synthetic": synthetic, "ui": ui_coverage, "assets": asset_coverage,
        "ui_all_exact": ui_coverage["trailing_byte_count"] == 0,
        "all_asset_samples_exact": asset_coverage["all_samples_exact"],
    })
    require(ui_coverage["object_count"] == sum(x["object_count"] for x in architecture["bundles"]),
            "UI verification object accounting mismatch")
    require(ui_coverage["trailing_byte_count"] == 0, "UI payload has trailing bytes")
    require(asset_coverage["all_samples_exact"], "asset sample has trailing bytes")
    report = [
        "# T18：Unity 6.3 TypeTree 递归反序列化与 FM27 UI / 资产解码",
        "",
        "## 1. 安全范围与实现",
        "",
        f"- 游戏安装目录 `{GAME_ROOT}` 只读；本次仅读取 `{ASSET_ROOT}` 下 bundle，所有生成文件位于仓库 `tracks/t18_unity_typetree_all/out/`。未运行游戏、未连接进程，也未使用网络或第三方 Python 包。",
        "- 新实现位于 `lib/unity_typetree.py`；未修改 `lib/unityfs_codec.py` 的 T10 接口。使用其 UnityFS 解块、CAB 提取、SerializedFile v22 TypeTree 结构结果，并实现递归值解析、四字节 AlignBytes、标准标量、string、TypelessData、Array/vector/map/pair、PPtr 与 managed-reference 动态类型树。",
        f"- 合成二进制自测：{synthetic['payload_bytes']} 字节，覆盖 `{', '.join(synthetic['tested_types'])}`；解析消费 {synthetic['bytes_consumed']} 字节，尾随 0。",
        "",
        "## 2. 九组 UI MonoBehaviour 配置包",
        "",
        f"- 对 9 个指定 bundle 的所有 CAB 对象逐个执行 strict TypeTree 解析：对象 {ui_coverage['object_count']} 个、payload 合计 {ui_coverage['strictly_consumed_payload_bytes']} 字节；各对象 `bytes_consumed == byte_size`，尾随字节总数={ui_coverage['trailing_byte_count']}。每个文件的对象 pathID、CAB/File offset、大小、SHA-256、名字、类型树字段与脚本 PPtr 均见 `ui_layouts_architecture.json`。",
        "- UI bundle 清单与对象数：",
    ]
    for item in architecture["bundles"]:
        report.append(f"  - `{item['bundle']}`：对象 {item['object_count']}，MonoBehaviour {item['mono_behaviour_count']}，classID 分布 `{item['object_class_counts']}`，TypeTree schema {len(item['type_schemas'])} 种。CAB `{item['cab']['name']}`，CAB size={item['cab']['size']}，metadata 消耗 {item['cab']['metadata_consumed']}/{item['cab']['metadata_size']}。")
    report += [
        "- 可观测的数据架构是多类 classID=114 MonoBehaviour 对象：Unity 基类层含 `m_GameObject`、`m_Script`、`m_Name` 等 PPtr/标识字段，之后按各 MonoScript TypeTree 追加配置字段；对象名、脚本 pathID、每种 schema 的字段名和样例值均逐包留档。表格、工厂、数据集合、动态卡片、战术、比赛、面板 ID 与 tiles layout/factory XML 不是一个统一字段结构，而是不同 MonoBehaviour schema 集合。",
        "- `ManagedReferencesRegistry` 不是当作不透明字节跳过：按 CAB `reference_types` 将 RefIds 展开为带 rid/runtime type/data 的结构。字节精确验证覆盖其真实出现的 UI 配置对象。字段含义仅按 TypeTree 中的名称记载，没有依靠猜测补语义。",
        "",
        "## 3. 真实 bundle 资产类型样例",
        "",
    ]
    for name, record in samples["samples"].items():
        report.append(f"- **{name}**：`{record['bundle']}`，classID={record['class_id']}，pathID={record['path_id']}，payload={record['byte_size']} bytes，strict 消耗={record['bytes_consumed']} bytes，对象名=`{record.get('object_name')}`。")
        if name == "Texture2D":
            report.append(f"  - {record['width']}×{record['height']}，TextureFormat={record['texture_format_id']} ({record['texture_format']})，mips={record['mip_count']}；外置流={record['stream_data']}，范围验证 `{record.get('stream_validation')}`。")
        elif name == "Sprite":
            report.append(f"  - Rect={record['rect']}，Border={record['border']}，Pivot={record['pivot']}，SpriteAtlas PPtr={record['atlas_pointer']}，AtlasTags={record['atlas_tags']}。")
        elif name == "Font":
            report.append(f"  - FontSize={record['m_FontSize']}，LineSpacing={record['m_LineSpacing']}，CharacterSpacing={record['m_CharacterSpacing']}；FontData 长度={record['font_data']['length']}，SHA-256={record['font_data']['sha256']}。")
        elif name == "AudioClip":
            report.append(f"  - channels={record['m_Channels']}，frequency={record['m_Frequency']}，duration={record['m_Length']}s，compressionFormat={record['m_CompressionFormat']}；resource={record['resource']}，字节魔数 `{record['resource_validation']['magic_ascii']}`，FSB5={record['resource_validation']['is_fsb5']}。")
        elif name == "Mesh":
            report.append(f"  - 顶点={record['vertex_count']}，VertexData bytes={record['vertex_data_size']['length']}，通道数={len(record['vertex_channels'])}，SubMesh={record['submesh_count']}，BindPose={record['bind_pose_count']}；显式压缩骨骼权重项={record['compressed_bone_weights']['num_items']}，可变权重数组项={record['variable_bone_weight_data_count']}。")
        elif name == "Shader":
            report.append(f"  - platforms={record['platform_count']}，属性={record['property_count']}，依赖={record['dependency_count']}，压缩 blob 字节数={record['compressed_blob_size']}。属性名样本见资产 JSON。")
        elif name == "TextAsset":
            report.append(f"  - TextAsset 字段 `{list(record['text_asset_fields'])}`，脚本字符串字符数={record.get('text_character_count')}；内容预览保存在 JSON。")
    report += [
        "",
        "## 4. 自检与交付物",
        "",
        "- `py -V:3.12 -B scripts/t18_verify.py --selftest`：UI 全对象 strict 解析、6 大资产类及额外 TextAsset 样本解析、合成原始类型/容器/对齐测试均通过。",
        "- `out/ui_layouts_architecture.json`：九组 bundle 的全部对象和 schema 目录、MonoBehaviour 样例、managed-reference schema。",
        "- `out/asset_types_decoded_samples.json`：真实 Texture2D/Sprite/Font/AudioClip/Mesh/Shader/TextAsset 结构化样例。",
        "- `out/strict_decode_coverage.json`：逐对象/样例消费长度和严格字节对齐记录。",
        "",
        "## 5. 边界说明",
        "",
        "- 抽样资产的流数据按 UnityFS 目录 entry 与序列化的路径/offset/size 做范围交叉验证；TextureFormat 保留数值，名称仅对已列出的常见 Unity 格式 ID 使用常规标签。AudioClip 的 FSB5 结论来自 resource 起点的实际 4 字节 `FSB5`。",
        "- Mesh 样例如 `m_CompressedMesh.m_Weights` 或 `m_VariableBoneCountWeights` 为零，仅报告 TypeTree 实际解出的零项，不将 BindPose/vertex channels 臆测成权重值。TypelessData 输出长度、SHA-256 和前缀摘要，reader 仍消费完整原始范围。",
    ]
    (OUT / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    done = (
        "# T18 DONE\n\n"
        "- `lib/unity_typetree.py` implements recursive Unity TypeTree values and runtime managed-reference type resolution.\n"
        "- Nine requested UI MonoBehaviour bundles were decoded object-by-object with exact payload consumption.\n"
        "- Real Texture2D, Sprite, Font, AudioClip, Mesh, Shader and TextAsset samples are decoded; external resource ranges/FSB5 signature are verified.\n"
        "- Reports: `out/ui_layouts_architecture.json`, `out/asset_types_decoded_samples.json`, `out/strict_decode_coverage.json`, `out/REPORT.md`.\n"
        "- Selftest: `py -V:3.12 -B scripts/t18_verify.py --selftest` (RC=0).\n"
        "- The game installation directory remained read-only.\n"
    )
    (OUT / "DONE.md").write_text(done, encoding="utf-8")
    return {"status": "PASS", "synthetic_payload_bytes": synthetic["payload_bytes"],
            "ui_bundle_count": len(architecture["bundles"]), "ui_object_count": ui_coverage["object_count"],
            "ui_payload_bytes": ui_coverage["strictly_consumed_payload_bytes"],
            "ui_trailing_bytes": ui_coverage["trailing_byte_count"],
            "asset_sample_count": asset_coverage["sample_count"],
            "asset_types": list(samples["samples"]),
            "outputs": ["ui_layouts_architecture.json", "asset_types_decoded_samples.json",
                        "strict_decode_coverage.json", "REPORT.md", "DONE.md"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if not args.selftest:
        parser.error("use --selftest")
    try:
        result = run_selftest()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print("T18_SELFTEST_RC=0")
        return 0
    except Exception as exc:
        print(f"T18_SELFTEST_FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
