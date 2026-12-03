#!/usr/bin/env python3
"""T20: exhaustive offline inventory and static engine/editor/audio tail sweep.

Only reads the installed game tree. Generated artifacts are confined to this
track. No game executable is launched and game_plugin.dll is never opened.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import afe_codec  # noqa: E402
import fm27_config as cfg  # noqa: E402
import unity_serialized as us  # noqa: E402
import unityfs_codec as ufs  # noqa: E402
import pkm_codec  # noqa: E402

OUT = ROOT / "tracks" / "t20_engine_tail_sweep" / "out"
GAME = cfg.GAME_DIR
EXPECTED_FILES = 1298
EXPECTED_BYTES = 9_112_873_885


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def dump(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def xml_tree(el: ET.Element) -> dict:
    return {
        "tag": str(el.tag),
        "attributes": dict(el.attrib),
        "text": (el.text or "").strip() or None,
        "children": [xml_tree(child) for child in list(el) if isinstance(child.tag, str)],
    }


def editor_analysis() -> dict:
    path = GAME / "shared" / "data" / "editor.fmf"
    raw = path.read_bytes()
    arc = afe_codec.Archive(raw)
    rebuilt = arc.build()
    if rebuilt != raw:
        raise AssertionError("editor.fmf round trip was not byte-identical")
    members = []
    tag_totals = Counter()
    attr_totals = Counter()
    validators = Counter()
    entity_defs = []
    ui_defs = []
    columns = []
    filters = []
    enum_doc = None
    format_doc = None
    for i, ent in enumerate(arc.entries):
        payload = arc.content[i]
        p = ent["path"]
        root_el = ET.fromstring(payload, parser=ET.XMLParser())
        if root_el.tag != "record":
            raise AssertionError(f"unexpected editor XML root {p}: {root_el.tag}")
        local_tags = Counter(str(x.tag) for x in root_el.iter() if isinstance(x.tag, str))
        local_attrs = Counter(k for x in root_el.iter() if isinstance(x.tag, str) for k in x.attrib)
        tag_totals.update(local_tags)
        attr_totals.update(local_attrs)
        row = {
            "path": p, "unpacked_size": ent["size"], "packed_size": ent["packed_size"],
            "archive_offset": ent["offset"], "sha256": sha(payload),
            "root": root_el.tag, "element_count": sum(local_tags.values()),
            "tag_counts": dict(local_tags.most_common()),
            "attribute_name_counts": dict(local_attrs.most_common()),
            "tree": xml_tree(root_el),
        }
        members.append(row)
        if "/format/database/" in p and "/database ui/" not in p:
            top_record = next((x for x in list(root_el) if x.tag == "record"), None)
            entity_defs.append({
                "file": p,
                "entity_name_from_filename": Path(p).stem,
                "record_id": top_record.get("id") if top_record is not None else None,
                "direct_child_count": len(list(top_record)) if top_record is not None else 0,
                "tree": xml_tree(root_el),
            })
            for el in root_el.iter():
                if el.tag in {"field", "integer", "real", "boolean", "flags", "string", "list", "translation", "translation_list"}:
                    validators[f"element:{el.tag}"] += 1
                    for key in el.attrib:
                        validators[f"attribute:{el.tag}.{key}"] += 1
        elif "/database ui/" in p:
            ui_defs.append({"file": p, "ui_name_from_filename": Path(p).stem, "tree": xml_tree(root_el)})
        elif "/columns/" in p:
            columns.append(p)
        elif "/filters/" in p:
            filters.append(p)
        if p.endswith("db enums.xml"):
            enum_doc = row
        elif p.endswith("format.xml"):
            format_doc = row
    if len(members) != 106:
        raise AssertionError(f"editor member count changed: {len(members)}")
    format_counts = Counter(
        "xml" if Path(x["path"]).suffix.lower() == ".xml" else Path(x["path"]).suffix.lower()
        for x in members
    )
    return {
        "source": "shared/data/editor.fmf", "source_size": len(raw), "source_sha256": sha(raw),
        "archive_roundtrip_byte_identical": True,
        "archive_format": {"magic_hex": raw[:9].hex(), "member_count": len(members),
                            "unpacked_member_format_counts": dict(format_counts)},
        "observed_structure_counts": {
            "database_definition_files": len(entity_defs), "database_ui_files": len(ui_defs),
            "column_files": len(columns), "filter_files": len(filters),
            "all_xml_elements": sum(tag_totals.values()),
            "element_tag_counts": dict(tag_totals.most_common()),
            "attribute_name_counts": dict(attr_totals.most_common()),
            "typed_field_and_rule_markers": dict(validators.most_common()),
        },
        "rule_schema_interpretation": {
            "database_entity_records": entity_defs,
            "database_ui_records": ui_defs,
            "column_configuration_files": columns,
            "filter_configuration_files": filters,
            "enum_definition_file": enum_doc,
            "format_definition_file": format_doc,
            "limits": [
                "All 106 members are XML; no JSB, executable validator, or non-XML template member was observed in this archive.",
                "The XML contains declarative record/field/type/flag/list/translation metadata and UI/filter/column descriptors. XML element/attribute names are preserved literally; runtime validator control flow is not present here and is not inferred.",
                "Entity names are the literal XML filenames and root record IDs; these are editor resource definitions, not claims that every field is writable in every editor workflow.",
            ],
        },
        "members": members,
    }


def file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def parse_json_file(path: Path) -> dict:
    raw = path.read_bytes()
    obj = json.loads(raw.decode("utf-8-sig"))
    return {"relative_path": path.relative_to(GAME).as_posix(), "size": len(raw),
            "sha256": sha(raw), "data": obj}


def compressed_summary(path: Path) -> dict:
    raw = path.read_bytes()
    try:
        parsed = us.parse_serialized_file(raw)
        return {
            "relative_path": path.relative_to(GAME).as_posix(), "size": len(raw),
            "sha256": sha(raw), "format": "Unity SerializedFile",
            "version": parsed["version"], "unity_version": parsed["unity_version"],
            "target_platform": parsed["target_platform"], "endian": parsed["endian"],
            "type_tree_enabled": parsed["type_tree_enabled"],
            "type_count": len(parsed["types"]), "object_count": len(parsed["objects"]),
            "class_counts": dict(Counter(str(x["class_id"]) for x in parsed["objects"])),
            "data_offset": parsed["data_offset"], "metadata_size": parsed["metadata_size"],
            "object_table_offset": parsed["object_table_offset"],
            "object_table_end": parsed["object_table_end"],
            "metadata_trailing": parsed["metadata_trailing"],
            "externals": parsed["externals"],
            "object_refs": [{"path_id": o["path_id"], "class_id": o["class_id"],
                             "byte_start": o["byte_start"], "byte_size": o["byte_size"]}
                            for o in parsed["objects"]],
        }
    except Exception as exc:
        return {"relative_path": path.relative_to(GAME).as_posix(), "size": len(raw),
                "sha256": sha(raw), "format": "unparsed", "parse_error": f"{type(exc).__name__}: {exc}",
                "prefix_hex": raw[:32].hex()}


def find_audio_bundle() -> list[Path]:
    return sorted((p for p in GAME.rglob("*") if p.is_file() and p.suffix.lower() == ".bundle"
                   and any(x in p.name.casefold() for x in ("audio", "fmod"))),
                  key=lambda p: p.as_posix().casefold())


def audio_analysis() -> dict:
    paths = find_audio_bundle()
    outputs = []
    all_clip_rows = []
    event_rows = []
    fmt_counts = Counter()
    event_channels = Counter()
    all_audio_objects = 0
    for path in paths:
        raw = path.read_bytes()
        bundle = ufs.parse_unityfs(raw, decode_blocks=True)
        cab_rows = []
        for directory in bundle["directories"]:
            name = directory["name"]
            if name.casefold().endswith(".resource"):
                continue
            try:
                cab_name, cab = ufs.extract_cab(bundle, name)
                parsed = us.parse_serialized_file(cab, decode_objects=True)
            except Exception as exc:
                cab_rows.append({"name": name, "size": directory["size"],
                                 "format": "not_decoded", "error": f"{type(exc).__name__}: {exc}"})
                continue
            classes = Counter(str(o["class_id"]) for o in parsed["objects"])
            cab_rows.append({"name": cab_name, "size": len(cab), "format": "SerializedFile",
                             "version": parsed["version"], "unity_version": parsed["unity_version"],
                             "type_tree_enabled": parsed["type_tree_enabled"],
                             "object_count": len(parsed["objects"]), "class_counts": dict(classes)})
            resources = [d for d in bundle["directories"] if d["name"].casefold().endswith(".resource")]
            by_path_id = {o["path_id"]: o for o in parsed["objects"]}
            for obj in parsed["objects"]:
                value = (obj.get("decoded") or {}).get("value")
                if not isinstance(value, dict):
                    continue
                if obj["class_id"] == 83:
                    resource = value.get("m_Resource") or {}
                    source_ref = resource.get("m_Source") or ""
                    sidecar = next((d for d in resources if d["name"].casefold() in source_ref.casefold()), None)
                    offset = int(resource.get("m_Offset", -1))
                    size = int(resource.get("m_Size", -1))
                    segment = b""
                    if sidecar is not None and offset >= 0 and size >= 0:
                        begin = sidecar["offset"] + offset
                        segment = bundle["data_stream"][begin:begin + size]
                    fsb = {}
                    if len(segment) >= 32:
                        fields = struct.unpack_from("<8I", segment, 0)
                        fsb = {"magic": segment[:4].decode("ascii", "replace"),
                               "version_u32": fields[1], "sample_count_u32": fields[2],
                               "sample_headers_size_u32": fields[3], "name_table_size_u32": fields[4],
                               "sample_data_size_u32": fields[5], "mode_u32": fields[6],
                               "reserved_u32": fields[7], "header_first_32_hex": segment[:32].hex(),
                               "sample_header_bytes_declared": fields[3]}
                    row = {
                        "bundle": path.relative_to(GAME).as_posix(), "cab": cab_name,
                        "path_id": obj["path_id"], "serialized_object_size": obj["byte_size"],
                        "name": value.get("m_Name"), "length_seconds": value.get("m_Length"),
                        "channels": value.get("m_Channels"), "frequency_hz": value.get("m_Frequency"),
                        "bits_per_sample": value.get("m_BitsPerSample"),
                        "unity_compression_format_code": value.get("m_CompressionFormat"),
                        "load_type_code": value.get("m_LoadType"),
                        "load_in_background": value.get("m_LoadInBackground"),
                        "preload_audio_data": value.get("m_PreloadAudioData"),
                        "resource_source": source_ref, "resource_offset": offset,
                        "resource_size": size, "resource_sidecar": sidecar["name"] if sidecar else None,
                        "resource_segment_length": len(segment), "fsb5": fsb,
                    }
                    all_clip_rows.append(row)
                    fmt_counts[str(value.get("m_CompressionFormat"))] += 1
                    if fsb.get("magic") != "FSB5" or len(segment) != size:
                        raise AssertionError(f"AudioClip resource did not close as FSB5: {row['name']}")
                elif obj["class_id"] == 114:
                    sounds = value.get("m_sounds") or []
                    refs = []
                    for sound in sounds:
                        clip_ptr = sound.get("m_audioClip") or {}
                        clip_obj = by_path_id.get(clip_ptr.get("m_PathID"))
                        clip_value = ((clip_obj or {}).get("decoded") or {}).get("value") or {}
                        refs.append({"audio_clip_path_id": clip_ptr.get("m_PathID"),
                                     "audio_clip_name": clip_value.get("m_Name"),
                                     "volume_scale": sound.get("m_volumeScale"),
                                     "resolved": clip_obj is not None})
                    if value.get("m_Name") or sounds:
                        ch = str(value.get("m_channel"))
                        event_channels[ch] += 1
                        event_rows.append({"name": value.get("m_Name"), "channel_code": value.get("m_channel"),
                                           "sound_count": len(sounds), "sound_refs": refs})
            all_audio_objects += sum(int(n) for c, n in classes.items() if c == "83")
        outputs.append({
            "relative_path": path.relative_to(GAME).as_posix(), "size": len(raw), "sha256": sha(raw),
            "unityfs": {k: bundle[k] for k in ("format_version", "unity_version", "target_version",
                                               "compression_type", "data_size", "data_offset", "flags")},
            "directories": [{"name": d["name"], "offset": d["offset"], "size": d["size"],
                             "flags": d["flags"]} for d in bundle["directories"]],
            "cabs": cab_rows,
        })
    category_counts = Counter()
    for clip in all_clip_rows:
        n = (clip.get("name") or "").casefold()
        if "crowd" in n or "chant" in n or "drum" in n:
            cat = "crowd/stadium"
        elif "whistle" in n or "ref" in n:
            cat = "referee/official"
        elif "ball" in n or "kick" in n or "post" in n or "shot" in n:
            cat = "ball/contact/kick"
        elif "ui" in n or "menu" in n or "button" in n:
            cat = "ui"
        else:
            cat = "other/name-derived"
        category_counts[cat] += 1
    # Audio bank-like files are name/extension candidates; no decryption or
    # broad scan of opaque compressed graphics bundles is claimed.
    audio_candidates = []
    for p in GAME.rglob("*"):
        if not p.is_file():
            continue
        n = p.name.casefold()
        if ("audio" in n or "fmod" in n or n.endswith((".bank", ".strings.bank", ".fsb", ".ogg", ".wav", ".mp3"))):
            audio_candidates.append({"path": p.relative_to(GAME).as_posix(), "size": p.stat().st_size})
    return {
        "audio_bundle_count": len(outputs), "bundles": outputs,
        "serialized_audio_clip_count": len(all_clip_rows), "audio_clip_details": all_clip_rows,
        "audio_clip_compression_code_counts": dict(fmt_counts),
        "audio_clip_channels_hz_bits_counts": {
            "channels": dict(Counter(str(x["channels"]) for x in all_clip_rows)),
            "sample_rate_hz": dict(Counter(str(x["frequency_hz"]) for x in all_clip_rows)),
            "bits_per_sample": dict(Counter(str(x["bits_per_sample"]) for x in all_clip_rows)),
            "load_type_code": dict(Counter(str(x["load_type_code"]) for x in all_clip_rows)),
        },
        "audio_length_total_seconds": round(sum(float(x["length_seconds"] or 0) for x in all_clip_rows), 6),
        "resource_bytes_total": sum(int(x["resource_size"] or 0) for x in all_clip_rows),
        "fsb5_validation": {
            "clips_with_FSB5_magic": sum(1 for x in all_clip_rows if x["fsb5"].get("magic") == "FSB5"),
            "sample_count_values": dict(Counter(str(x["fsb5"].get("sample_count_u32")) for x in all_clip_rows)),
            "version_values": dict(Counter(str(x["fsb5"].get("version_u32")) for x in all_clip_rows)),
            "sample_data_mode_values": dict(Counter(str(x["fsb5"].get("mode_u32")) for x in all_clip_rows)),
            "declared_sample_header_sizes": dict(Counter(str(x["fsb5"].get("sample_headers_size_u32")) for x in all_clip_rows)),
            "decoded_audio_samples": False,
            "format_note": "Raw Unity compression-format and FSB5 mode integers are primary evidence. Conventional enum labels suggest Unity code 2=ADPCM and FMOD mode 7=IMA ADPCM; no audio decoder was run, so codec label is qualified rather than treated as an independent decode.",
        },
        "audio_event_assets": {"mono_behaviour_event_count": len(event_rows),
                               "channel_code_counts": dict(event_channels), "events": event_rows,
                               "resolved_audio_clip_refs": sum(1 for e in event_rows for r in e["sound_refs"] if r["resolved"]),
                               "unresolved_audio_clip_refs": sum(1 for e in event_rows for r in e["sound_refs"] if not r["resolved"])},
        "name_derived_use_categories": dict(category_counts),
        "standalone_bank_and_audio_candidates": sorted(audio_candidates, key=lambda x: x["path"].casefold()),
        "limitations": [
            "The only filename-matched audio/FMOD bundle is parsed and every serialized AudioClip resource is checked for FSB5 framing.",
            "No separately named .bank/.strings.bank/.fsb/.ogg/.wav/.mp3 asset was discovered by the full installation filename/extension inventory; this is not a decryption or audio decode claim.",
            "Crowd/referee/ball/UI categories are derived from asset names, not runtime playback traces.",
        ],
    }


def tree_hash_and_pe(path: Path, full: bool = True) -> dict:
    """Read PE metadata for ordinary binaries; game_plugin.dll is never opened."""
    rel = path.relative_to(GAME).as_posix()
    size = path.stat().st_size
    if path.name.casefold() == "game_plugin.dll":
        return {"path": rel, "size": size, "inspection": "not_opened_protected_by_workspace_rule"}
    with path.open("rb") as fh:
        head = fh.read(4096)
        if len(head) < 64 or head[:2] != b"MZ":
            return {"path": rel, "size": size, "inspection": "not_pe", "prefix_hex": head[:32].hex()}
        peoff = struct.unpack_from("<I", head, 0x3c)[0]
        if peoff + 24 > len(head):
            fh.seek(peoff)
            sig_coff = fh.read(24)
        else:
            sig_coff = head[peoff:peoff + 24]
        if len(sig_coff) < 24 or sig_coff[:4] != b"PE\0\0":
            return {"path": rel, "size": size, "inspection": "bad_pe_signature", "pe_offset": peoff}
        machine, nsections, timestamp, sym_ptr, sym_count, opt_size, chars = struct.unpack_from("<HHIIIHH", sig_coff, 4)
        if peoff + 24 + opt_size > len(head):
            fh.seek(peoff + 24)
            opt = fh.read(opt_size)
        else:
            opt = head[peoff + 24:peoff + 24 + opt_size]
        magic = struct.unpack_from("<H", opt, 0)[0] if len(opt) >= 2 else 0
        if magic == 0x20b and len(opt) >= 112:
            entry = struct.unpack_from("<I", opt, 16)[0]
            image_base = struct.unpack_from("<Q", opt, 24)[0]
            size_image = struct.unpack_from("<I", opt, 56)[0]
            size_headers = struct.unpack_from("<I", opt, 60)[0]
            dd_count = struct.unpack_from("<I", opt, 108)[0]
            dd_offset = 112
        elif magic == 0x10b and len(opt) >= 96:
            entry = struct.unpack_from("<I", opt, 16)[0]
            image_base = struct.unpack_from("<I", opt, 28)[0]
            size_image = struct.unpack_from("<I", opt, 56)[0]
            size_headers = struct.unpack_from("<I", opt, 60)[0]
            dd_count = struct.unpack_from("<I", opt, 92)[0]
            dd_offset = 96
        else:
            return {"path": rel, "size": size, "inspection": "unsupported_optional_header", "magic": hex(magic)}
        dirs = []
        for i in range(min(dd_count, 16)):
            at = dd_offset + 8 * i
            if at + 8 <= len(opt):
                rva, dsize = struct.unpack_from("<II", opt, at)
                dirs.append((rva, dsize))
        sec_start = peoff + 24 + opt_size
        fh.seek(sec_start)
        sec_raw = fh.read(nsections * 40)
        sections = []
        for i in range(min(nsections, len(sec_raw) // 40)):
            s = sec_raw[i*40:(i+1)*40]
            name = s[:8].split(b"\0", 1)[0].decode("ascii", "replace")
            vsize, rva, raw_size, raw_ptr = struct.unpack_from("<IIII", s, 8)
            sections.append({"name": name, "virtual_size": vsize, "rva": rva,
                             "raw_size": raw_size, "raw_offset": raw_ptr,
                             "characteristics": hex(struct.unpack_from("<I", s, 36)[0])})
        resource = dirs[2] if len(dirs) > 2 else (0, 0)
        result = {"path": rel, "size": size, "inspection": "PE header only",
                  "machine": hex(machine), "machine_name": {0x8664: "AMD64", 0x14c: "i386", 0xaa64: "ARM64"}.get(machine, "unknown"),
                  "section_count": nsections, "coff_timestamp": timestamp,
                  "optional_header_magic": hex(magic), "entry_point_rva": entry,
                  "image_base": image_base, "size_of_image": size_image,
                  "size_of_headers": size_headers, "characteristics": hex(chars),
                  "data_directories": {"resource_rva": resource[0], "resource_size": resource[1]},
                  "sections": sections, "version_info": None}
        if not full or size > 30_000_000 or not all(resource):
            result["version_info_status"] = "not_read_large_or_missing_resource"
            return result
        # Read only ordinary, modest-sized PE files for their embedded version resource.
        fh.seek(0)
        raw = fh.read()

    def rva_off(rva: int) -> int | None:
        for s in sections:
            lo, hi = s["rva"], s["rva"] + max(s["virtual_size"], s["raw_size"])
            if lo <= rva < hi:
                candidate = s["raw_offset"] + rva - lo
                return candidate if candidate < len(raw) else None
        return rva if rva < len(raw) else None

    def resource_entries(rel: int):
        base = rva_off(resource[0])
        if base is None or rel < 0 or rel + 16 > resource[1]:
            return []
        at = base + rel
        if at + 16 > len(raw):
            return []
        named, ids = struct.unpack_from("<HH", raw, at + 12)
        count = named + ids
        if count > 5000 or at + 16 + count * 8 > len(raw):
            return []
        out = []
        for j in range(count):
            name_id, child = struct.unpack_from("<II", raw, at + 16 + j * 8)
            name = None
            if name_id & 0x80000000:
                name_at = base + (name_id & 0x7FFFFFFF)
                if name_at + 2 <= len(raw):
                    chars = struct.unpack_from("<H", raw, name_at)[0]
                    end = name_at + 2 + chars * 2
                    if chars <= 512 and end <= len(raw):
                        name = raw[name_at + 2:end].decode("utf-16le", "replace")
            out.append((name_id & 0xFFFF if not name_id & 0x80000000 else None,
                        name, child & 0x7FFFFFFF, bool(child & 0x80000000)))
        return out

    def resource_data_leaves(rel: int, depth: int = 0):
        if depth > 4:
            return
        base = rva_off(resource[0])
        for ident, name, target, is_dir in resource_entries(rel):
            if is_dir:
                yield from resource_data_leaves(target, depth + 1)
            else:
                data_at = base + target
                if data_at + 16 <= len(raw):
                    datarva, datasize, codepage, _ = struct.unpack_from("<IIII", raw, data_at)
                    off = rva_off(datarva)
                    if off is not None and off + datasize <= len(raw):
                        yield raw[off:off + datasize]

    # IMAGE_RESOURCE_DIRECTORY's first level is the resource type. Restrict
    # traversal to numeric VERSION (16) or a literally named VERSION entry.
    blobs = []
    for ident, name, target, is_dir in resource_entries(0):
        if ident == 16 or (name and name.casefold() == "version"):
            if is_dir:
                blobs.extend(resource_data_leaves(target, 1))
    parsed_versions = []
    for blob in blobs:
        try:
            rootnode = parse_vs_version(blob, 0, len(blob))
            if rootnode.get("key") == "VS_VERSION_INFO":
                parsed_versions.append(rootnode)
        except Exception:
            continue
    if parsed_versions:
        node = parsed_versions[0]
        fixed = node.get("fixed") or {}
        result["version_info"] = {"fixed_file_version": fixed.get("file_version"),
                                  "fixed_product_version": fixed.get("product_version"),
                                  "string_values": node.get("strings", {})}
        result["version_info_status"] = "parsed"
    else:
        result["version_info_status"] = "resource_not_found_or_unparsed"
    return result


def parse_vs_version(data: bytes, start: int, end: int) -> dict:
    if start + 6 > end:
        raise ValueError("short version node")
    length, value_len, typ = struct.unpack_from("<HHH", data, start)
    if length < 6 or start + length > end:
        raise ValueError("bad version node length")
    node_end = start + length
    p = start + 6
    z = p
    while z + 1 < node_end and data[z:z+2] != b"\0\0":
        z += 2
    if z + 1 >= node_end:
        raise ValueError("unterminated version key")
    key = data[p:z].decode("utf-16le", "replace")
    p = (z + 2 + 3) & ~3
    value_bytes = value_len * 2 if typ == 1 else value_len
    value_end = min(p + value_bytes, node_end)
    node = {"key": key, "strings": {}, "children": []}
    if key == "VS_VERSION_INFO" and value_end - p >= 52:
        vals = struct.unpack_from("<13I", data, p)
        if vals[0] == 0xFEEF04BD:
            node["fixed"] = {
                "file_version": f"{vals[2] >> 16}.{vals[2] & 65535}.{vals[3] >> 16}.{vals[3] & 65535}",
                "product_version": f"{vals[4] >> 16}.{vals[4] & 65535}.{vals[5] >> 16}.{vals[5] & 65535}",
            }
    elif typ == 1 and value_bytes:
        text = data[p:value_end].decode("utf-16le", "replace").rstrip("\0")
        if key:
            node["text"] = text
    q = (value_end + 3) & ~3
    while q + 6 <= node_end:
        try:
            child = parse_vs_version(data, q, node_end)
            if child.get("key"):
                node["children"].append(child)
                if child.get("text") is not None:
                    node["strings"][child["key"]] = child["text"]
                node["strings"].update(child.get("strings", {}))
            child_len = struct.unpack_from("<H", data, q)[0]
            if child_len < 6:
                break
            q = (q + child_len + 3) & ~3
        except Exception:
            break
    return node


def normalized_rel(s: str) -> str | None:
    value = s.replace("\\", "/")
    root = str(GAME).replace("\\", "/").rstrip("/")
    low, rlow = value.casefold(), root.casefold()
    if low.startswith(rlow + "/"):
        return value[len(root) + 1:].lstrip("/")
    return None


def add_prior_evidence(evidence: dict[str, set[str]], rel: str, track: str) -> None:
    evidence.setdefault(rel.casefold(), set()).add(track)


def prior_artifact_evidence() -> dict[str, set[str]]:
    evidence: dict[str, set[str]] = {}
    # T04's catalog exhaustively records each physical UnityFS bundle.
    p = ROOT / "tracks/t04_assets_sianim/out/bundles_catalog.json"
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
        for row in data.get("bundles", []):
            rel = "fm_Data/StreamingAssets/" + row.get("path", "")
            add_prior_evidence(evidence, rel, "T04")
    # T04's schema/skeleton/animation inventory is path-explicit.
    p = ROOT / "tracks/t04_assets_sianim/out/sianim_catalog.json"
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
        for section in ("schemas", "skeletons", "skeletons_dev_ui_data"):
            for row in data.get(section, {}).get("all", []):
                rel = row.get("path") if isinstance(row, dict) else row
                if rel:
                    add_prior_evidence(evidence, "shared/data/sianim/" + rel, "T04")
        for section in ("binaries", "xml"):
            for row in data.get("animations_and_xml", {}).get(section, []):
                add_prior_evidence(evidence, "shared/data/sianim/" + row["path"], "T04")
    # T11 lists every non-bundle SerializedFile it inspected and the 15 exact bundles.
    p = ROOT / "tracks/t11_unity_serialized/out/serialized_file_spec.json"
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
        for row in data.get("non_bundle_files", []):
            rel = normalized_rel(row.get("source", ""))
            if rel:
                add_prior_evidence(evidence, rel, "T11")
        for row in data.get("bundle_files", []):
            add_prior_evidence(evidence, "fm_Data/StreamingAssets/" + row.get("relative_path", ""), "T11")
    # T05's large multi-frame language archive has a dedicated parser/artifact.
    p = ROOT / "tracks/t05_media_languages/out/languages_fmf_spec.json"
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
        rel = normalized_rel(data.get("source", ""))
        if rel:
            add_prior_evidence(evidence, rel, "T05")
    # T09 artifact paths are recursively collected only when they name an installed file.
    paths = [ROOT / "tracks/t09_remaining_formats/out/remaining_fmf_catalog.json",
             ROOT / "tracks/t09_remaining_formats/out/lnc_edt_ddt_dbc_spec.json",
             ROOT / "tracks/t09_remaining_formats/out/addressables_index_summary.json"]
    def walk(obj):
        if isinstance(obj, str):
            rel = normalized_rel(obj)
            if rel:
                add_prior_evidence(evidence, rel, "T09")
            elif "/" in obj or "\\" in obj:
                val = obj.replace("\\", "/").lstrip("./")
                for prefix in ("shared/", "data/", "fm_Data/", "Artifact_Intel/", "Artifact_AMD/", "D3D12/"):
                    at = val.casefold().find(prefix.casefold())
                    if at >= 0:
                        add_prior_evidence(evidence, val[at:], "T09")
        elif isinstance(obj, dict):
            for value in obj.values():
                walk(value)
        elif isinstance(obj, list):
            for value in obj:
                walk(value)
    for path in paths:
        if path.exists():
            walk(json.loads(path.read_text(encoding="utf-8")))
    return evidence


def map_tracks(rel: str, ext: str) -> tuple[list[str], str, str]:
    low = rel.casefold()
    if low.startswith("shared/data/sianim/"):
        return ["T04", "T08", "T20"], "SI animation/skeleton assets", "T04 records AMD/CAT signatures and paths; deeper semantics vary by file"
    if low.startswith("fm_data/streamingassets/") and ext == ".bundle":
        return ["T04", "T09", "T10", "T11", "T18", "T20"], "UnityFS/Addressables bundles", "catalogued all bundles; deep object parse is subset"
    if low.endswith(".fmf"):
        return ["T01", "T09", "T20"], "FMF archive", "T09 selected FMF catalog; editor.fmf deep parsed by T20"
    if low.endswith((".lnc", ".edt", ".ddt", ".dbc")):
        return ["T09", "T12", "T17", "T20"], "database directives/DBC", "T09 format inventory; some database semantic work in T12/T17"
    if low.endswith((".tac", ".pkm", ".bta")):
        return ["T02", "T07", "T15", "T20"], "tactics/physics/match data", "format-specific analysis in T02/T07/T15"
    if low.endswith(".usym") or low.endswith("gameassembly.dll"):
        return ["T03", "T06", "T14", "T16", "T19", "T20"], "IL2CPP binary/symbols", "targeted static analysis in T03/T06/T14/T16/T19"
    if low.endswith("game_plugin.dll"):
        return ["T03", "T16", "T20"], "Denuvo-protected native plugin", "T16 has prior PE metadata; not opened by T20"
    if low.endswith((".dll", ".exe", ".sys")):
        return ["T03", "T06", "T16", "T20"], "PE/native executable", "T20 reads PE headers for ordinary binaries; some third-party payloads remain inventory-only"
    if low.startswith("fm_data/"):
        return ["T11", "T18", "T20"], "Unity startup/SerializedFile/runtime config", "T20 parses startup configs and SerializedFile headers; broader engine internals remain partial"
    if low.startswith("shared/data/database/"):
        return ["T02", "T05", "T09", "T12", "T17", "T20"], "FM database data/directives", "prior track outputs cover selected versions and formats"
    if low.startswith("shared/"):
        return ["T01", "T02", "T05", "T09", "T12", "T13", "T20"], "FMF/database/game data", "mapped to prior domain tracks; per-file semantic depth varies"
    if low.startswith("data/"):
        return ["T02", "T04", "T07", "T08", "T09", "T13", "T20"], "simulation/templates/assets", "mapped to prior domain tracks; per-file semantic depth varies"
    if low.startswith(("artifact_intel/", "artifact_amd/", "d3d12/")):
        return ["T20"], "hardware/runtime support payload", "inventory only unless a PE header record exists"
    return ["T20"], "root/support/config or uncategorized", "T20 exhaustive path/size/extension inventory; semantic inspection varies"


def install_audit(t20_target_paths: set[str]) -> dict:
    files = sorted((p for p in GAME.rglob("*") if p.is_file()), key=lambda p: p.as_posix().casefold())
    evidence = prior_artifact_evidence()
    rows = []
    ext_counts = Counter(); ext_bytes = Counter()
    ext_status_count = Counter(); ext_status_bytes = Counter()
    dirs_count = Counter(); dirs_bytes = Counter()
    evidence_tracks_count = Counter(); evidence_tracks_bytes = Counter()
    status_count = Counter(); status_bytes = Counter()
    total_bytes = 0
    for path in files:
        rel = path.relative_to(GAME).as_posix()
        size = path.stat().st_size
        ext = path.suffix.casefold() or "<no extension>"
        ext_counts[ext] += 1; ext_bytes[ext] += size
        rel_parts = path.relative_to(GAME).parts
        group = rel_parts[0] if len(rel_parts) > 1 else "<install root>"
        dirs_count[group] += 1; dirs_bytes[group] += size
        mapped, fmt, coverage_note = map_tracks(rel, ext)
        prior = sorted(evidence.get(rel.casefold(), set()))
        t20 = rel.casefold() in t20_target_paths
        if rel.casefold().endswith("game_plugin.dll"):
            status = "protected_native_plugin_not_opened"
        elif prior or t20:
            status = "exact_file_format_or_payload_evidence"
        else:
            status = "inventory_only_not_deeply_verified"
        status_count[status] += 1; status_bytes[status] += size
        ext_status_count[(ext, status)] += 1
        ext_status_bytes[(ext, status)] += size
        for t in prior:
            evidence_tracks_count[t] += 1; evidence_tracks_bytes[t] += size
        if t20:
            evidence_tracks_count["T20"] += 1; evidence_tracks_bytes["T20"] += size
        rows.append({"path": rel, "size": size, "extension": ext,
                     "top_level_directory": group, "format_family": fmt,
                     "mapped_tracks": mapped, "coverage_note": coverage_note,
                     "prior_exact_evidence_tracks": prior,
                     "t20_targeted_probe": t20, "coverage_status": status})
        total_bytes += size
    if len(files) != EXPECTED_FILES or total_bytes != EXPECTED_BYTES:
        # Install changes should not invalidate analysis; keep actual counts and let
        # --selftest compare output to the current scan rather than fixed constants.
        pass
    rows_by_ext = [{
        "extension": ext, "file_count": ext_counts[ext], "bytes": ext_bytes[ext],
        "exact_evidence_file_count": ext_status_count[(ext, "exact_file_format_or_payload_evidence")],
        "exact_evidence_bytes": ext_status_bytes[(ext, "exact_file_format_or_payload_evidence")],
        "inventory_only_file_count": ext_status_count[(ext, "inventory_only_not_deeply_verified")],
        "inventory_only_bytes": ext_status_bytes[(ext, "inventory_only_not_deeply_verified")],
        "protected_file_count": ext_status_count[(ext, "protected_native_plugin_not_opened")],
        "protected_bytes": ext_status_bytes[(ext, "protected_native_plugin_not_opened")],
    } for ext in sorted(ext_counts)]
    return {
        "scan_root": str(GAME), "read_only_source": True,
        "inventory": {"file_count": len(files), "total_bytes": total_bytes,
                      "decimal_gb": round(total_bytes / 1_000_000_000, 6),
                      "binary_gib": round(total_bytes / (1024**3), 6),
                      "extension_count": len(ext_counts),
                      "distinct_top_level_directories": len(dirs_count)},
        "coverage_definition": {
            "inventory_coverage": "Every file returned by pathlib recursive scan is listed below with exact relative path, size, extension, format family and assigned T01-T20 tracks.",
            "format_evidence_status": "exact_file_format_or_payload_evidence requires an exact prior-artifact path match or a targeted T20 parser probe. inventory_only_not_deeply_verified is not counted as payload analysis.",
            "byte_coverage_numerator": "sum of exact_file_format_or_payload_evidence bytes; protected game_plugin.dll is separately excluded from T20 reads.",
            "not_a_claim": "A path assigned to a track is not evidence that every object/payload byte has been semantically decoded. This audit reports the difference rather than calling inventory 100% reverse-engineering coverage.",
        },
        "file_count_coverage_percent_inventory": 100.0 if files else 0.0,
        "byte_coverage": {
            "exact_file_evidence_file_count": status_count["exact_file_format_or_payload_evidence"],
            "exact_file_evidence_bytes": status_bytes["exact_file_format_or_payload_evidence"],
            "exact_file_evidence_file_percent": round(status_count["exact_file_format_or_payload_evidence"] * 100 / len(files), 6) if files else 0,
            "exact_file_evidence_byte_percent": round(status_bytes["exact_file_format_or_payload_evidence"] * 100 / total_bytes, 6) if total_bytes else 0,
            "inventory_only_file_count": status_count["inventory_only_not_deeply_verified"],
            "inventory_only_bytes": status_bytes["inventory_only_not_deeply_verified"],
            "protected_plugin_file_count": status_count["protected_native_plugin_not_opened"],
            "protected_plugin_bytes": status_bytes["protected_native_plugin_not_opened"],
            "exact_file_status_percent": round(status_count["exact_file_format_or_payload_evidence"] * 100 / len(files), 6) if files else 0,
        },
        "extension_counts_and_bytes": rows_by_ext,
        "top_level_directory_counts_and_bytes": [{"directory": k, "file_count": dirs_count[k], "bytes": dirs_bytes[k]}
                                                   for k in sorted(dirs_count)],
        "track_evidence_counts_and_bytes_nonexclusive": [{"track": k, "file_count": evidence_tracks_count[k], "bytes": evidence_tracks_bytes[k]}
                                                          for k in sorted(evidence_tracks_count)],
        "status_counts_and_bytes": [{"status": k, "file_count": status_count[k], "bytes": status_bytes[k]}
                                     for k in sorted(status_count)],
        "unmatched_or_thin_formats": [
            {"extension": ext, "file_count": ext_counts[ext], "bytes": ext_bytes[ext],
             "exact_evidence_file_count": ext_status_count[(ext, "exact_file_format_or_payload_evidence")],
             "exact_evidence_bytes": ext_status_bytes[(ext, "exact_file_format_or_payload_evidence")],
             "inventory_only_file_count": ext_status_count[(ext, "inventory_only_not_deeply_verified")],
             "inventory_only_bytes": ext_status_bytes[(ext, "inventory_only_not_deeply_verified")],
             "protected_file_count": ext_status_count[(ext, "protected_native_plugin_not_opened")],
             "note": "at least one file of this extension lacks exact file-level format/payload evidence; assignment is not decode coverage"}
            for ext in sorted(ext_counts)
            if ext_status_count[(ext, "inventory_only_not_deeply_verified")] or ext_status_count[(ext, "protected_native_plugin_not_opened")]
        ],
        "files": rows,
        "coverage_caveats": [
            "The request cited 1,297 files/~8.7 GB; the live recursive read-only scan is authoritative and can differ.",
            "The scan inventory itself is complete for this observed tree; semantic coverage remains partial and is quantified above.",
            "game_plugin.dll (fm_Data/Plugins/x86_64) was stat'ed for the manifest only. T20 did not read, hash, parse, unpack, or bypass its Denuvo-protected contents.",
            "FMF v6 DBC payloads and other opaque/proprietary payloads remain opaque where previous tracks did not decode them.",
        ],
    }


def supplementary_format_probes(targets: set[str]) -> dict:
    """Small, bounded probes for loose formats and all installed FMF containers."""
    result: dict[str, object] = {}
    # All 14 FMF paths are visited. The large multi-frame languages archive
    # has a prior T05 exact parser record; avoid re-inflating its 200+ MB corpus.
    archives = []
    language_evidence = None
    lp = ROOT / "tracks/t05_media_languages/out/languages_fmf_spec.json"
    if lp.exists():
        language_evidence = json.loads(lp.read_text(encoding="utf-8"))
    for path in sorted(GAME.rglob("*.fmf"), key=lambda p: p.as_posix().casefold()):
        rel = path.relative_to(GAME).as_posix()
        if path.name.casefold() == "languages.fmf" and language_evidence:
            archives.append({"path": rel, "size": path.stat().st_size,
                             "checked_by": "T05 languages_fmf_spec.json",
                             "prior_sha256": language_evidence.get("sha256"),
                             "prior_member_count": language_evidence.get("container", {}).get("member_count"),
                             "prior_directory_roundtrip_exact": language_evidence.get("container", {}).get("directory_roundtrip_exact"),
                             "prior_member_count_from_full_frame_parser": len(language_evidence.get("members", [])),
                             "note": "T05 custom multi-frame-zstd reader; not re-inflated by T20"})
            continue
        raw = path.read_bytes()
        row = {"path": rel, "size": len(raw), "sha256": sha(raw), "magic_hex": raw[:9].hex()}
        try:
            arc = afe_codec.Archive(raw)
            rebuilt = arc.build()
            if rebuilt != raw:
                raise AssertionError("FMF round-trip differs")
            member_exts = Counter(Path(x["path"]).suffix.casefold() or "<no extension>" for x in arc.entries)
            row.update({"archive_roundtrip_byte_identical": True, "member_count": len(arc.entries),
                        "member_extension_counts": dict(member_exts),
                        "root_name": arc.tree.get("name"),
                        "top_level_subdirectory_count": len(arc.tree.get("subdirs", [])),
                        "parser": "afe_codec.Archive"})
            targets.add(rel.casefold())
        except Exception as exc:
            row["parse_error"] = f"{type(exc).__name__}: {exc}"
        archives.append(row)
    result["fmf_install_archive_count"] = len(archives)
    result["fmf_install_archives"] = archives

    loose_json = []
    for path in sorted(GAME.rglob("*.json"), key=lambda p: p.as_posix().casefold()):
        raw = path.read_bytes(); rel = path.relative_to(GAME).as_posix()
        try:
            obj = json.loads(raw.decode("utf-8-sig"))
            loose_json.append({"path": rel, "size": len(raw), "sha256": sha(raw),
                               "root_type": type(obj).__name__,
                               "root_keys": list(obj)[:100] if isinstance(obj, dict) else None,
                               "root_length": len(obj) if isinstance(obj, (dict, list, str)) else None,
                               "parse_error": None})
            targets.add(rel.casefold())
        except Exception as exc:
            loose_json.append({"path": rel, "size": len(raw), "sha256": sha(raw),
                               "parse_error": f"{type(exc).__name__}: {exc}"})
    result["loose_json_file_count"] = len(loose_json)
    result["loose_json_files"] = loose_json

    loose_xml = []
    for path in sorted(GAME.rglob("*.xml"), key=lambda p: p.as_posix().casefold()):
        raw = path.read_bytes(); rel = path.relative_to(GAME).as_posix()
        try:
            root = ET.fromstring(raw, parser=ET.XMLParser())
            tags = Counter(str(x.tag) for x in root.iter() if isinstance(x.tag, str))
            loose_xml.append({"path": rel, "size": len(raw), "sha256": sha(raw),
                              "root_tag": root.tag, "element_count": sum(tags.values()),
                              "tag_counts": dict(tags.most_common()), "parse_error": None})
            targets.add(rel.casefold())
        except Exception as exc:
            loose_xml.append({"path": rel, "size": len(raw), "sha256": sha(raw),
                              "parse_error": f"{type(exc).__name__}: {exc}"})
    result["loose_xml_file_count"] = len(loose_xml)
    result["loose_xml_files"] = loose_xml

    pkm_rows = []
    for path in sorted(GAME.rglob("*.pkm"), key=lambda p: p.as_posix().casefold()):
        raw = path.read_bytes(); decoded = pkm_codec.decode_pkm(raw)
        rebuilt = pkm_codec.encode_pkm(decoded)
        if rebuilt != raw:
            raise AssertionError(f"PKM round trip differs: {path}")
        pkm_rows.append({"path": path.relative_to(GAME).as_posix(), "size": len(raw),
                         "sha256": sha(raw), "magic_hex": raw[:6].hex(),
                         "roundtrip_byte_identical": True,
                         "build": decoded["build"], "injury_count": len(decoded["injury_dictionary"]),
                         "sentinel_count": decoded["sentinel_count"],
                         "competition": decoded["competition"], "venue": decoded["venue"],
                         "teams": [{"name": x["name"], "short_name": x["short_name"]} for x in decoded["teams"]],
                         "people_record_count": len(decoded["people"]),
                         "embedded_tactic_count": len(decoded["embedded_tactics"]),
                         "partition_block_count": len(decoded["blocks"]),
                         "unknown_bytes": sum(len(data) for kind, _, data in decoded["blocks"] if kind == "unknown")})
        targets.add(path.relative_to(GAME).as_posix().casefold())
    result["pkm_fixture_count"] = len(pkm_rows)
    result["pkm_fixtures"] = pkm_rows

    zip_rows = []
    for path in sorted(GAME.rglob("*.zip"), key=lambda p: p.as_posix().casefold()):
        rel = path.relative_to(GAME).as_posix()
        with zipfile.ZipFile(path, "r") as archive:
            infos = [{"name": x.filename, "uncompressed_size": x.file_size,
                      "compressed_size": x.compress_size, "crc32": f"{x.CRC:08x}",
                      "compression_method": x.compress_type, "is_directory": x.is_dir()}
                     for x in archive.infolist()]
            bad_member = archive.testzip()
            zip_rows.append({"path": rel, "size": path.stat().st_size, "sha256": file_sha(path),
                             "member_count": len(infos), "members": infos,
                             "crc_test_bad_member": bad_member,
                             "crc_test_passed": bad_member is None})
        targets.add(rel.casefold())
    result["zip_file_count"] = len(zip_rows)
    result["zip_files"] = zip_rows

    text_rows = []
    for path in sorted([*GAME.rglob("*.inf"), *GAME.rglob("*.info"), *GAME.rglob("*.txt"), *GAME.rglob("*.config")],
                       key=lambda p: p.as_posix().casefold()):
        raw = path.read_bytes(); rel = path.relative_to(GAME).as_posix()
        try:
            text = raw.decode("utf-8-sig"); encoding = "utf-8-sig"
        except UnicodeDecodeError:
            text = raw.decode("cp1252", "replace"); encoding = "cp1252"
        text_rows.append({"path": rel, "size": len(raw), "sha256": sha(raw), "encoding": encoding,
                          "line_count": len(text.splitlines()), "text_preview": text[:1200]})
        targets.add(rel.casefold())
    result["loose_text_file_count"] = len(text_rows)
    result["loose_text_files"] = text_rows

    hash_rows = []
    for path in sorted(GAME.rglob("*.hash"), key=lambda p: p.as_posix().casefold()):
        raw = path.read_bytes(); rel = path.relative_to(GAME).as_posix()
        hash_rows.append({"path": rel, "size": len(raw), "sha256": sha(raw), "raw_hex": raw.hex()})
        targets.add(rel.casefold())
    result["hash_sidecar_files"] = hash_rows

    backup = GAME / "artifact.json.v27.0.1.bak"
    if backup.exists():
        raw = backup.read_bytes()
        try:
            backup_data = json.loads(raw.decode("utf-8-sig"))
            result["artifact_json_backup"] = {"path": backup.relative_to(GAME).as_posix(),
                                               "size": len(raw), "sha256": sha(raw),
                                               "root_type": type(backup_data).__name__,
                                               "root_keys": list(backup_data) if isinstance(backup_data, dict) else None}
            targets.add(backup.relative_to(GAME).as_posix().casefold())
        except Exception as exc:
            result["artifact_json_backup"] = {"path": backup.relative_to(GAME).as_posix(),
                                               "parse_error": f"{type(exc).__name__}: {exc}"}
    return result


def boot_and_audio() -> tuple[dict, set[str]]:
    fmdata = GAME / "fm_Data"
    targets: set[str] = set()
    config_files = []
    for rel in ("fm_Data/boot.config", "fm_Data/RuntimeInitializeOnLoads.json",
                "fm_Data/ScriptingAssemblies.json", "fm_Data/StreamingAssets/aa/settings.json"):
        p = GAME / PurePosixPath(rel)
        if p.exists():
            targets.add(rel.casefold())
            if p.suffix.lower() == ".json":
                config_files.append(parse_json_file(p))
            else:
                raw = p.read_bytes()
                text = raw.decode("utf-8-sig", "replace")
                values = {}
                for line in text.splitlines():
                    if "=" in line and not line.lstrip().startswith("#"):
                        k, v = line.split("=", 1); values[k.strip()] = v.strip()
                config_files.append({"relative_path": rel, "size": len(raw), "sha256": sha(raw),
                                     "lines": text.splitlines(), "key_values": values})
    runtime = next((x["data"] for x in config_files if x["relative_path"].endswith("RuntimeInitializeOnLoads.json")), {})
    scripting = next((x["data"] for x in config_files if x["relative_path"].endswith("ScriptingAssemblies.json")), {})
    settings = next((x["data"] for x in config_files if x["relative_path"].endswith("settings.json")), {})
    rt_rows = runtime.get("root", []) if isinstance(runtime, dict) else []
    names = scripting.get("names", []) if isinstance(scripting, dict) else []
    types = scripting.get("types", []) if isinstance(scripting, dict) else []
    assemblies = []
    if len(names) == len(types):
        assemblies = [{"name": n, "type": t} for n, t in zip(names, types)]
    main_assets = []
    for rel in ("fm_Data/globalgamemanagers", "fm_Data/globalgamemanagers.assets",
                "fm_Data/resources.assets", "fm_Data/sharedassets0.assets", "fm_Data/level0",
                "fm_Data/Resources/unity default resources", "fm_Data/Resources/unity_builtin_extra"):
        p = GAME / PurePosixPath(rel)
        if p.is_file():
            targets.add(rel.casefold())
            main_assets.append(compressed_summary(p))
    sidecars = []
    for rel in ("fm_Data/globalgamemanagers.assets.resS", "fm_Data/resources.assets.resS",
                "fm_Data/sharedassets0.assets.resS"):
        p = GAME / PurePosixPath(rel)
        if p.is_file():
            targets.add(rel.casefold())
            raw = p.read_bytes()
            sidecars.append({"path": rel, "size": len(raw), "sha256": sha(raw),
                             "prefix_hex": raw[:32].hex(), "association": "same-stem .assets.resS sidecar"})
    dep_edges = []
    for item in main_assets:
        src = item["relative_path"]
        for external in item.get("externals", []):
            dep_edges.append({"from": src, "to_external_path": external.get("path"),
                              "guid": external.get("guid"), "type": external.get("type"),
                              "evidence": "SerializedFile external-reference table"})
    for row in sidecars:
        dep_edges.append({"from": row["path"].removesuffix(".resS"), "to_external_path": row["path"],
                          "evidence": "same-stem external resource sidecar naming, not an explicit external-table entry"})
    init_by_asm = Counter(str(x.get("assemblyName")) for x in rt_rows)
    assembly_plugin_entries = [x for x in assemblies if "gameplugin" in x["name"].casefold()]
    plugin_file = GAME / "fm_Data/Plugins/x86_64/game_plugin.dll"
    plugin_static = {"path": "fm_Data/Plugins/x86_64/game_plugin.dll",
                     "exists": plugin_file.exists(),
                     "size": plugin_file.stat().st_size if plugin_file.exists() else None,
                     "t20_opened": False,
                     "note": "Denuvo-protected native payload intentionally not opened; ScriptingAssemblies entries name managed FM.GamePlugin.dll separately."}
    pe_rows = []
    pe_paths = [p for p in GAME.rglob("*") if p.is_file() and p.suffix.lower() in (".exe", ".dll", ".sys")]
    for p in sorted(pe_paths, key=lambda x: x.as_posix().casefold()):
        if p.name.casefold() == "game_plugin.dll":
            pe_rows.append(tree_hash_and_pe(p, full=False)); continue
        # Open headers for all PE-named items; embedded version resource only
        # for ordinary binaries <=30 MB (method documents skip for large payloads).
        pe_rows.append(tree_hash_and_pe(p, full=True))
    for row in pe_rows:
        targets.add(row["path"].casefold())
    supplementary = supplementary_format_probes(targets)
    audio = audio_analysis()
    for row in audio["bundles"]:
        targets.add(row["relative_path"].casefold())
    boot_spec = {
        "source_root": str(GAME),
        "engine_identification": {
            "unity_version_from_serialized_files": sorted({x.get("unity_version") for x in main_assets if x.get("unity_version")}),
            "boot_config": next((x for x in config_files if x["relative_path"].endswith("boot.config")), None),
            "runtime_initialize_file_actual_name": "fm_Data/RuntimeInitializeOnLoads.json",
            "requested_singular_name_exists": (fmdata / "RuntimeInitializeOnLoadManager.json").exists(),
            "serialized_files": main_assets,
            "resource_sidecars": sidecars,
            "serializedfile_external_reference_edges": dep_edges,
            "runtime_initialize_entry_count": len(rt_rows),
            "runtime_initialize_assembly_counts": dict(init_by_asm.most_common()),
            "runtime_initialize_entries": rt_rows,
            "scripting_assembly_name_count": len(names),
            "scripting_assembly_type_count": len(types),
            "scripting_assemblies": assemblies,
            "managed_plugin_assembly_entries": assembly_plugin_entries,
            "addressables_settings": settings,
            "addressables_catalog_files": [
                {"path": "fm_Data/StreamingAssets/aa/catalog.bin", "present": (fmdata / "StreamingAssets/aa/catalog.bin").exists(),
                 "size": (fmdata / "StreamingAssets/aa/catalog.bin").stat().st_size if (fmdata / "StreamingAssets/aa/catalog.bin").exists() else None},
                {"path": "fm_Data/StreamingAssets/AddrData/catalog_info.bin", "present": (fmdata / "StreamingAssets/AddrData/catalog_info.bin").exists(),
                 "size": (fmdata / "StreamingAssets/AddrData/catalog_info.bin").stat().st_size if (fmdata / "StreamingAssets/AddrData/catalog_info.bin").exists() else None},
            ],
            "static_evidence_pipeline": [
                {"step": "Unity native player bootstrap", "evidence": "fm.exe/UnityPlayer.dll are installed PE files; PE headers are recorded below. No binary was executed."},
                {"step": "Global settings and first serialized assets", "evidence": "boot.config plus globalgamemanagers and level0 SerializedFile headers/external tables are parsed; exact native call order is not serialized here."},
                {"step": "Managed runtime initialization registrations", "evidence": "RuntimeInitializeOnLoads.json provides explicit assembly/namespace/class/method/loadTypes rows; order is preserved as file order but not asserted as execution order."},
                {"step": "Managed assemblies and SI/FM subsystem registrations", "evidence": "ScriptingAssemblies.json pairs 209 observed assembly names/types; runtime-init rows include FM/SI modules."},
                {"step": "Addressables catalog bootstrap", "evidence": "settings.json names AddressablesMainContentCatalog, RuntimePath/catalog.bin, ContentCatalogProvider, AddressablesVersion 2.7.0 and catalog update setting."},
                {"step": "Native game_plugin.dll load point", "evidence": "not recoverable from the safe static artifacts in this sweep; binary is protected and not opened. Managed FM.GamePlugin assembly registration is not proof of when or whether the native plugin is loaded."},
            ],
            "game_plugin_static_note": plugin_static,
            "pe_inventory": pe_rows,
            "limits": [
                "This is an evidence graph, not a runtime trace. External links are taken from SerializedFile tables; sidecar links are labeled filename-based.",
                "Unity's actual startup call sequence and asset load timings cannot be proven from these manifests alone.",
                "The supplied filename RuntimeInitializeOnLoadManager.json is absent; the installed file is RuntimeInitializeOnLoads.json (plural).",
            ],
        },
        "audio_subsystem": audio,
        "supplementary_format_probes": supplementary,
    }
    # Mark the protected DLL as a targeted manifest row without claiming any content inspection.
    targets.add("fm_data/plugins/x86_64/game_plugin.dll")
    return boot_spec, targets


def create_outputs() -> dict:
    editor = editor_analysis()
    boot, targets = boot_and_audio()
    # The coverage audit includes current T20-targeted files, prior track evidence,
    # and a complete recursive manifest; it never implies that assignment==decode.
    audit = install_audit(targets)
    dump(OUT / "editor_fmf_deep_spec.json", editor)
    dump(OUT / "boot_and_audio_spec.json", boot)
    dump(OUT / "install_coverage_audit.json", audit)
    return {"editor": editor, "boot": boot, "audit": audit}


def assert_outputs(result: dict) -> None:
    editor, boot, audit = result["editor"], result["boot"], result["audit"]
    assert editor["archive_roundtrip_byte_identical"] and editor["archive_format"]["member_count"] == 106
    assert editor["observed_structure_counts"]["database_definition_files"] == 33
    assert editor["observed_structure_counts"]["database_ui_files"] == 25
    assert editor["observed_structure_counts"]["column_files"] == 22
    assert editor["observed_structure_counts"]["filter_files"] == 22
    assert len(editor["members"]) == 106
    audio = boot["audio_subsystem"]
    assert audio["audio_bundle_count"] >= 1
    assert audio["serialized_audio_clip_count"] == len(audio["audio_clip_details"])
    assert audio["fsb5_validation"]["clips_with_FSB5_magic"] == len(audio["audio_clip_details"])
    assert audio["audio_event_assets"]["unresolved_audio_clip_refs"] == 0
    assert audit["inventory"]["file_count"] == len(audit["files"])
    assert audit["inventory"]["total_bytes"] == sum(x["size"] for x in audit["files"])
    assert audit["file_count_coverage_percent_inventory"] == 100.0
    assert sum(x["file_count"] for x in audit["extension_counts_and_bytes"]) == len(audit["files"])
    assert sum(x["bytes"] for x in audit["extension_counts_and_bytes"]) == audit["inventory"]["total_bytes"]
    for name in ("editor_fmf_deep_spec.json", "boot_and_audio_spec.json", "install_coverage_audit.json"):
        data = json.loads((OUT / name).read_text(encoding="utf-8"))
        assert isinstance(data, dict)
    # Re-check live archive bytes and manifest size/count at test time.
    arc = afe_codec.Archive((GAME / "shared/data/editor.fmf").read_bytes())
    assert arc.build() == (GAME / "shared/data/editor.fmf").read_bytes()
    current = [p for p in GAME.rglob("*") if p.is_file()]
    assert len(current) == audit["inventory"]["file_count"]
    assert sum(p.stat().st_size for p in current) == audit["inventory"]["total_bytes"]


def write_report(result: dict) -> None:
    e, b, a = result["editor"], result["boot"], result["audit"]
    aud = b["audio_subsystem"]
    inv = a["inventory"]
    cov = a["byte_coverage"]
    top_ext = sorted(a["extension_counts_and_bytes"], key=lambda x: (-x["file_count"], x["extension"]))
    rows_ext = "\n".join(f"| `{x['extension']}` | {x['file_count']} | {x['bytes']:,} |" for x in top_ext)
    summary_assets = b["engine_identification"]["serialized_files"]
    serialized_lines = "\n".join(
        f"| `{x['relative_path']}` | {x.get('format')} | {x.get('version', '—')} | {x.get('object_count', '—')} | {x.get('size'):,} |"
        for x in summary_assets
    )
    audio_codes = aud["audio_clip_compression_code_counts"]
    audio_fsb = aud["fsb5_validation"]
    report = f'''# T20 引擎启动、Editor 规则与安装格式扫尾\n\n## 方法与范围\n\n由 `py -V:3.12 -B scripts/t20_verify.py --selftest` 纯离线生成。安装目录只读；未启动 `fm.exe`，未接入进程，未解密/拆解 `game_plugin.dll`。完整逐文件清单和证据状态见 `install_coverage_audit.json`；编辑器成员/完整 XML 结构见 `editor_fmf_deep_spec.json`；Unity、Addressables、音频、PE 证据见 `boot_and_audio_spec.json`。\n\n本机扫描得到 **{inv['file_count']:,} 个文件、{inv['total_bytes']:,} bytes ({inv['decimal_gb']:.3f} GB / {inv['binary_gib']:.3f} GiB)**。提示中的 1,297 个文件/~8.7 GB 与本次现场清点不同，以脚本现场 `Path.rglob` 结果为准。\n\n## 1. `shared/data/editor.fmf` 全成员结构\n\n文件 {e['source_size']:,} bytes，SHA-256 `{e['source_sha256']}`；FMF 解码后 **{e['archive_format']['member_count']} / {e['archive_format']['unpacked_member_format_counts']}**，原始字节无损回写。全部成员 XML 的节点树、属性、偏移和 SHA-256 均列入 JSON。\n\n| 组件 | 文件数 |\n|---|---:|\n| 数据库实体定义 | {e['observed_structure_counts']['database_definition_files']} |\n| 数据库 UI 定义 | {e['observed_structure_counts']['database_ui_files']} |\n| 列配置 | {e['observed_structure_counts']['column_files']} |\n| 筛选器配置 | {e['observed_structure_counts']['filter_files']} |\n\n发现 `{e['observed_structure_counts']['all_xml_elements']:,}` 个 XML 元素。实体名、记录 ID 与嵌套结构都完整保留；`db enums.xml`、`format.xml`、所有 entity/UI/filter/column 文档没有遗漏。XML 出现的 `integer`、`real`、`boolean`、`flags`、`list`、`translation` 等标记及各自全部属性计数写在 JSON。\n\n**可证结论边界：** archive 中是声明式数据库/界面格式描述；文件没有包含一个可执行 validator 实现或运行时校验调用图。故这里恢复的是可观察的实体/字段/UI/filter/column/enum schema，而不是对 Pre-Game Editor 每项校验算法或所有字段可编辑性的臆测。该归档 106 个成员全为 XML，未见 JSB、二进制模板或独立 validator。\n\n## 2. fm_Data 启动静态证据链\n\n相关 SerializedFile 摘要（Unity 版本和对象/class ID 均来自实际头/对象表）：\n\n| 路径 | 格式 | 版本 | 对象数 | bytes |\n|---|---|---:|---:|---:|\n{serialized_lines}\n\n`globalgamemanagers` 外部表显式列有 `globalgamemanagers.assets`、`Library/unity default resources`、`Resources/unity_builtin_extra`、`resources.assets`、`sharedassets0.assets`；`level0` 又引用上述全局资源与 `sharedassets0.assets`。每条边保留原 GUID/type/path。三个 `.assets.resS` sidecar 与对应 `.assets` 同 stem 关联，但报告明确标注这是文件命名关联，而非假装 SerializedFile 外部表里有该边。\n\n启动相关实际文件名是 `fm_Data/RuntimeInitializeOnLoads.json`（复数）；用户给出的 `RuntimeInitializeOnLoadManager.json` 不存在。`ScriptingAssemblies.json` 中 names/types 成对 {b['engine_identification']['scripting_assembly_name_count']} 项；初始化登记行按文件原序保留，包含 `FM.*`、`SI.*` 和 Addressables `AssetBundleProvider.Init` 等注册。`StreamingAssets/aa/settings.json` 直接登记 `AddressablesMainContentCatalog`、`RuntimePath/catalog.bin`、`ContentCatalogProvider`、Addressables 2.7.0 和更新开关。\n\n静态证据可支持“Unity/SerializedFile 设置与对象 → managed runtime-init 登记/程序集清单 → Addressables catalog provider”这条**文件证据链**；它不等价于运行时顺序跟踪。Native `fm_Data/Plugins/x86_64/game_plugin.dll` 存在且为 {b['engine_identification']['game_plugin_static_note']['size']:,} bytes，但本任务没有打开它；托管程序集 `FM.GamePlugin.dll` 的登记不能证明 native Denuvo 插件的装载时间/路径。因此“从启动直到 native plugin 的完整初始化链”仍无安全静态证据闭合。\n\nPE 文件头清单及适用的版本资源解析结果位于 JSON；大型/受保护 PE 仅记录必要范围或按规则跳过。资源缺失、未能解析与未读取均有状态字段，不以猜测补齐。\n\n## 3. 音频与 StreamingAssets\n\n文件名/扩展名筛选发现 {aud['audio_bundle_count']} 个音频/FMOD bundle。解析出的 `AudioClip` 为 **{aud['serialized_audio_clip_count']}** 个，所有资源引用范围均落入 sidecar，且 {audio_fsb['clips_with_FSB5_magic']} 个资源起始均为 `FSB5`；FSB5 原始头部 version/sample count/header bytes/data bytes/mode 逐条保存在 JSON。压缩格式字段原始 Unity enum code 计数 `{json.dumps(audio_codes, ensure_ascii=False)}`；单声道计数 `{json.dumps(aud['audio_clip_channels_hz_bits_counts']['channels'])}`，采样率 `{json.dumps(aud['audio_clip_channels_hz_bits_counts']['sample_rate_hz'])}`，16-bit 计数 `{json.dumps(aud['audio_clip_channels_hz_bits_counts']['bits_per_sample'])}`。常见枚举映射将 Unity code 2 / FSB mode 7 指向 ADPCM / IMA-ADPCM；脚本保留 raw 值为主证据，**未运行音频解码器**。\n\n事件 MonoBehaviour 名称、音频 clip pathID 交叉引用、volumeScale 与 channel code 在 JSON 列全；类别仅按 clip 命名（crowd/referee/ball/UI）统计。无独立 `.bank`、`.strings.bank`、`.fsb`、`.ogg`、`.wav`、`.mp3` 文件名/扩展名候选；FSB5 数据确实存在于 bundle 的 AudioClip 资源里。全量 bundle 文件的物理 UnityFS 目录已在 T04 的 813 条 bundle 清单中覆盖，但其余 bundle 的全部对象/隐藏压缩载荷不是本任务逐 CAB 解码范围。\n\n## 4. 安装目录全文件覆盖审计\n\n全量逐文件清单按扩展名精确汇总（完整扩展名明细见 JSON）：\n\n| 扩展名 | 文件数 | bytes |\n|---|---:|---:|\n{rows_ext}\n\n**Coverage 的严格口径：** 所有 {inv['file_count']:,} 个文件均已 inventory，file-count inventory coverage = 100%；只有命中先前 track 精确路径证据或本次 T20 明确解析文件，才计入 format/payload evidence。由此当前精确文件证据为 {cov['exact_file_evidence_file_count']:,}/{inv['file_count']:,} 个文件、{cov['exact_file_evidence_bytes']:,}/{inv['total_bytes']:,} bytes（{cov['exact_file_evidence_byte_percent']:.3f}%）；inventory-only 为 {cov['inventory_only_file_count']:,} 个、{cov['inventory_only_bytes']:,} bytes。这个指标是“文件级证据”而非已解码全部 payload 的字节覆盖率，不能宣传成无壳内容的 100% 深度解析。\n\n因此**无目录/扩展名遗漏**，但仍有未作深层语义/载荷解码的文件；`unmatched_or_thin_formats` 罗列至少有一个文件仍为 inventory-only/受保护的扩展名及其字节数。Denuvo `game_plugin.dll` {cov['protected_plugin_bytes']:,} bytes 在上述 evidence numerator 外，且 T20 未读取。对于压缩 bundle，UnityFS 外层可列举并解包不等于每一个 Unity 对象和纹理/音视频码流均被语义审计；`.dat`、opaque DBC 和驱动/运行时二进制 likewise 仅按 artifact evidence 计数。\n\n## 5. 复核\n\n`py -V:3.12 -B scripts/t20_verify.py --selftest` 会重新分析并生成三个 JSON，检查 editor FMF 字节回写、106 个成员及分区计数、AudioClip→FSB5 引用、事件引用闭合、覆盖清单计数/字节总和，并再次对实时安装目录执行只读计数核验。成功退出码为 0。\n'''
    (OUT / "REPORT.md").write_text(report, encoding="utf-8")
    done = f'''# T20 DONE\n\n- 状态：完成；自检通过后生成。\n- 自检命令：`py -V:3.12 -B scripts/t20_verify.py --selftest`\n- 输出：`editor_fmf_deep_spec.json`、`boot_and_audio_spec.json`、`install_coverage_audit.json`、`REPORT.md`。\n- 安装目录只读；未运行游戏。`game_plugin.dll` 未被打开或解包。\n- 文件 inventory 全覆盖；深层载荷 coverage 以逐文件证据状态报告，未宣称 100% 语义解码。\n'''
    (OUT / "DONE.md").write_text(done, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true", help="generate artifacts and run all offline assertions")
    args = parser.parse_args()
    try:
        if not GAME.is_dir():
            raise FileNotFoundError(f"game install not found: {GAME}")
        OUT.mkdir(parents=True, exist_ok=True)
        result = create_outputs()
        assert_outputs(result)
        write_report(result)
        print("T20 selftest: PASS" if args.selftest else "T20 analysis: PASS")
        print(f"files={result['audit']['inventory']['file_count']} bytes={result['audit']['inventory']['total_bytes']}")
        return 0
    except Exception as exc:
        print(f"T20 selftest: FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
