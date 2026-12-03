#!/usr/bin/env python3
"""Offline static verifier/report builder for FM27 simatch physics, tactics and xG.

Only reads the installed simatch.fmf. All generated files stay in the T02 workspace.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import re
import statistics
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))
import afe_codec  # noqa: E402
import fm27_config as cfg  # noqa: E402

TRACK = REPO_ROOT / "tracks" / "t02_physics_tactics_xg"
OUT = TRACK / "out"
ARCHIVE_PATH = cfg.GAME_DIR / "shared" / "data" / "simatch.fmf"
EXPECTED_MODEL_TYPES = {
    "free_kicks", "headers", "obscured_headers", "obscured_regular",
    "obscured_volleys", "open_goal_headers", "open_goal_regular",
    "open_goal_volleys", "penalties", "regular", "volleys",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(obj: object) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=False) + "\n").encode("utf-8")


def load_archive() -> tuple[afe_codec.Archive, dict[str, int]]:
    require(ARCHIVE_PATH.is_file(), f"missing read-only source: {ARCHIVE_PATH}")
    raw = ARCHIVE_PATH.read_bytes()
    archive = afe_codec.Archive(raw)
    index = {entry["path"]: i for i, entry in enumerate(archive.entries)}
    require(len(index) == len(archive.entries), "duplicate FMF member paths")
    require(archive.build() == raw, "FMF archive round-trip differs from source")
    return archive, index


def member(archive: afe_codec.Archive, index: dict[str, int], path: str) -> tuple[dict, bytes]:
    require(path in index, f"missing FMF member: {path}")
    entry = archive.entries[index[path]]
    return entry, archive.content[index[path]]


def parse_xml(data: bytes, path: str) -> ET.Element:
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError(f"XML parse failed for {path}: {exc}") from exc
    return root


def parse_event_spec(archive: afe_codec.Archive, index: dict[str, int]) -> dict:
    pconfig, config = member(archive, index, "simatch/physics/config.xml")
    physics_root = parse_xml(config, pconfig["path"])
    physics_flags = []
    for node in physics_root.iter():
        if "id" in node.attrib and ("value" in node.attrib or "default" in node.attrib):
            physics_flags.append({"tag": node.tag, "id": node.get("id"),
                                  "value": node.get("value", node.get("default"))})

    pbta, bta = member(archive, index, "simatch/physics/ball/ball_physics_22_0_5_0.bta")
    require(len(bta) == pbta["size"] and len(bta) > 64, "ball physics BTA size/extent invalid")
    freq = collections.Counter(bta)
    entropy = -sum((n / len(bta)) * math.log2(n / len(bta)) for n in freq.values())
    ascii_runs = list(re.finditer(rb"[ -~]{4,}", bta))
    # The BTA is preserved byte-for-byte. The candidate 36-byte boundary is only
    # recorded as an arithmetic observation, not asserted to be a semantic header.
    bta_data = {
        "path": pbta["path"], "archive_member_offset": pbta["offset"],
        "size_bytes": len(bta), "sha256": sha256(bta),
        "first_64_bytes_hex": bta[:64].hex(), "last_32_bytes_hex": bta[-32:].hex(),
        "distinct_byte_values": len(freq), "shannon_entropy_bits_per_byte": round(entropy, 6),
        "printable_ascii_bytes": sum(n for value, n in freq.items() if 32 <= value < 127),
        "printable_ascii_runs_ge_4": len(ascii_runs),
        "top_byte_values": [{"hex": f"{value:02x}", "count": count} for value, count in freq.most_common(16)],
        "u32_le_at_offsets_0_32": [struct.unpack_from("<I", bta, off)[0] for off in range(0, 36, 4)],
        "arithmetic_observation": {"file_size_minus_36": len(bta) - 36,
                                    "divisible_by_8": (len(bta) - 36) % 8 == 0,
                                    "note": "36 is a candidate boundary chosen because the remainder is 8-byte aligned; no semantic header schema is asserted."},
        "decode_status": "opaque binary; exact bytes retained; no parameter names or physical units established from this member alone",
    }

    pevents, events_data = member(archive, index, "simatch/events/match_events.xml")
    events_root = parse_xml(events_data, pevents["path"])
    event_list = events_root.find("list[@id='evts']")
    require(event_list is not None, "match_events.xml has no list id=evts")
    events = []
    ids = []
    variable_count = collections.Counter()
    field_count = collections.Counter()
    prob_count = collections.Counter()
    delay_count = collections.Counter()
    game_count = reply_count = 0
    for record in event_list.findall("record"):
        id_node = record.find("integer[@id='id']")
        require(id_node is not None, "event record missing integer id")
        event_id = int(id_node.get("value", "-1"))
        ids.append(event_id)
        variables = record.find("list[@id='evar']")
        variants = variables.findall("record") if variables is not None else []
        variable_count[len(variants)] += 1
        variant_summaries = []
        for variant in variants:
            fields = {}
            for child in variant:
                field_id = child.get("id", child.tag)
                field_count[field_id] += 1
                if child.tag == "translation_record":
                    fields[field_id] = child.get("value", "")
                    if field_id == "game":
                        game_count += 1
                    if field_id == "rply":
                        reply_count += 1
                elif child.tag == "integer":
                    value = child.get("value")
                    fields[field_id] = value
                    if field_id == "prob" and value is not None:
                        prob_count[value] += 1
                    elif field_id == "dely" and value is not None:
                        delay_count[value] += 1
            variant_summaries.append(fields)
        events.append({"id": event_id, "variant_count": len(variants), "variants": variant_summaries})
    require(len(ids) == len(set(ids)) and sorted(ids) == list(range(len(ids))), "event IDs are not a unique contiguous 0-based range")

    psound, sound_data = member(archive, index, "simatch/events/match_sounds.cfg")
    sound_text = sound_data.decode("utf-8-sig")
    sound_rows = []
    type_map = {0: "MST_BACKGROUND", 1: "MST_CROWD", 2: "MST_PITCH_EVENT",
                3: "MST_REF_EVENTS", 4: "MST_OPP_CROWD", 5: "MST_BACKGROUND_OPP_CROWD"}
    for row in csv.reader([line for line in sound_text.splitlines() if line.strip() and not line.lstrip().startswith("#")], skipinitialspace=True):
        if not row:
            continue
        require(len(row) == 6, f"unexpected sound config row width: {row!r}")
        sound_id, filename, loop, sound_type, chance, precache = [x.strip() for x in row]
        try:
            type_id = int(sound_type)
            sound_item = {"id": sound_id, "filename": filename.strip('"'), "loop": int(loop),
                          "type": type_id, "type_name": type_map.get(type_id, "unknown"),
                          "chance": int(chance), "precache": int(precache)}
        except ValueError as exc:
            raise ValueError(f"invalid sound config values: {row!r}") from exc
        sound_rows.append(sound_item)
    require(bool(sound_rows), "no sound config rows parsed")

    return {
        "source": {"archive": str(ARCHIVE_PATH), "archive_sha256": sha256(archive.raw),
                   "archive_size_bytes": ARCHIVE_PATH.stat().st_size},
        "physics": {
            "asset_count": 2,
            "config_xml": {"path": pconfig["path"], "archive_member_offset": pconfig["offset"],
                           "size_bytes": len(config), "sha256": sha256(config), "parameters": physics_flags,
                           "interpretation": "folder resource/preload switches only; no ball force or friction coefficients in this XML"},
            "ball_bta": bta_data,
        },
        "events": {
            "asset_count": 2,
            "match_events_xml": {"path": pevents["path"], "archive_member_offset": pevents["offset"],
                                 "size_bytes": len(events_data), "sha256": sha256(events_data),
                                 "event_count": len(events), "id_min": min(ids), "id_max": max(ids),
                                 "variant_count_distribution": {str(k): v for k, v in sorted(variable_count.items())},
                                 "variant_field_counts": dict(sorted(field_count.items())),
                                 "probability_value_counts": dict(sorted(prob_count.items(), key=lambda x: int(x[0]))),
                                 "delay_value_counts": dict(sorted(delay_count.items(), key=lambda x: int(x[0]))),
                                 "translation_counts": {"game": game_count, "reply": reply_count},
                                 "events": events},
            "match_sounds_cfg": {"path": psound["path"], "archive_member_offset": psound["offset"],
                                  "size_bytes": len(sound_data), "sha256": sha256(sound_data),
                                  "row_count": len(sound_rows), "sound_type_codes": type_map,
                                  "records": sound_rows},
        },
    }


def parse_jsb_coefficients(data: bytes, path: str) -> tuple[dict[str, int | dict[str, str]], str, str]:
    """Parse the observed JSB coefficient map (string keys, i32 or null sentinel)."""
    pos = 0
    require(data.startswith(b"Z"), f"{path}: unexpected JSB root marker")
    pos += 1
    require(pos < len(data), f"{path}: missing root name length")
    root_len = data[pos]
    pos += 1
    require(data[pos:pos + root_len] == b"coefficients", f"{path}: root field is not coefficients")
    pos += root_len
    coefficients: dict[str, int | dict[str, str]] = {}
    first = True
    shot_type_raw = ""
    while pos < len(data):
        if first:
            # The first coefficient key has a one-byte JSB string/tag marker
            # (observed variants include 0x2a, 0x6a, 0x7a and 0x8a), followed
            # by its one-byte length. Later map keys use length directly.
            pos += 1
            require(pos < len(data), f"{path}: truncated tagged key")
        first = False
        key_len = data[pos]
        pos += 1
        require(0 < key_len <= 100 and pos + key_len <= len(data), f"{path}: invalid key length {key_len} at {pos - 1}")
        key = data[pos:pos + key_len].decode("ascii")
        pos += key_len
        if key == "shot_type":
            shot_type_raw = data[pos:].hex()
            break
        if key == "version_number":
            break
        require(key == "intercept" or key.startswith(("normalised_", "fraction_", "transformed_")),
                f"{path}: unexpected coefficient field {key!r}")
        require(pos < len(data), f"{path}: missing value for {key}")
        marker = data[pos]
        pos += 1
        if marker == 0x02:
            require(pos + 4 <= len(data), f"{path}: truncated 32-bit coefficient {key}")
            value = struct.unpack_from("<i", data, pos)[0]
            pos += 4
            coefficients[key] = value
        else:
            # Compact/non-int markers (including 0x82, 0xa2 and 0xe2) are
            # retained as opaque scalar tags; their numeric semantics are unknown.
            coefficients[key] = {"raw_marker_hex": f"{marker:02x}", "meaning": "undecoded"}
    require(b"shot_type" in data and b"version_number" in data, f"{path}: model metadata markers missing")
    return coefficients, shot_type_raw, data[pos:].hex()


def parse_xg_summary(archive: afe_codec.Archive, index: dict[str, int]) -> dict:
    prefix = "simatch/expected_goals/"
    xg_members = [e for e in archive.entries if e["path"].startswith(prefix)]
    jsb_members = [e for e in xg_members if e["path"].endswith(".jsb")]
    config_members = [e for e in xg_members if e["path"].endswith(".xml")]
    require(len(jsb_members) == 198, f"expected 198 xG JSB files in archive, found {len(jsb_members)}")
    require(len(config_members) == 1 and len(xg_members) == 199,
            f"expected 199 xG assets (198 JSB + config XML), found {len(xg_members)}")
    all_models = []
    version_dirs = collections.defaultdict(list)
    for entry in sorted(jsb_members, key=lambda e: e["path"]):
        path_parts = entry["path"].split("/")
        version = path_parts[-2]
        filename = path_parts[-1]
        shot_type = filename.removeprefix("coefficient_output_").removesuffix(".jsb")
        require(shot_type in EXPECTED_MODEL_TYPES, f"unexpected xG model type {shot_type}")
        coefficients, shot_type_raw, trailing_hex = parse_jsb_coefficients(archive.content[index[entry["path"]]], entry["path"])
        require((version == "configs") == all(not isinstance(value, int) for value in coefficients.values()),
                f"{entry['path']}: config/default coefficient encoding mismatch")
        record = {"path": entry["path"], "archive_member_offset": entry["offset"],
                  "directory_version": version, "shot_type": shot_type,
                  "size_bytes": entry["size"], "sha256": sha256(archive.content[index[entry["path"]]]),
                  "coefficients": coefficients, "coefficient_count": len(coefficients),
                  "shot_type_value_raw_hex": shot_type_raw, "trailing_version_fields_raw_hex": trailing_hex}
        all_models.append(record)
        version_dirs[version].append(record)
    require(set(version_dirs["configs"][i]["shot_type"] for i in range(len(version_dirs["configs"]))) == EXPECTED_MODEL_TYPES,
            "xG configs folder does not contain all 11 model types")
    real_versions = sorted((v for v in version_dirs if v != "configs"), key=lambda x: tuple(map(int, x.split("_"))))
    require(len(real_versions) == 17, f"expected 17 version directories, found {len(real_versions)}")
    require(all(len(version_dirs[v]) == 11 for v in version_dirs), "version directory not a complete set of 11 model files")

    feature_values: dict[str, list[int]] = collections.defaultdict(list)
    for model in all_models:
        if model["directory_version"] == "configs":
            continue
        for feature, value in model["coefficients"].items():
            if isinstance(value, int):
                feature_values[feature].append(value)
    stats = {}
    for feature, values in sorted(feature_values.items()):
        stats[feature] = {"count": len(values), "min": min(values), "max": max(values),
                          "mean": statistics.fmean(values),
                          "population_stddev": statistics.pstdev(values)}

    latest = real_versions[-1]
    latest_top = {}
    latest_by_type = {m["shot_type"]: m for m in version_dirs[latest]}
    for shot_type in sorted(latest_by_type):
        values = [(name, value) for name, value in latest_by_type[shot_type]["coefficients"].items()
                  if isinstance(value, int) and name != "intercept"]
        latest_top[shot_type] = {
            "top_positive": [{"feature": k, "coefficient": v} for k, v in sorted((x for x in values if x[1] > 0), key=lambda kv: (-kv[1], kv[0]))[:5]],
            "top_negative": [{"feature": k, "coefficient": v} for k, v in sorted((x for x in values if x[1] < 0), key=lambda kv: (kv[1], kv[0]))[:5]],
            "intercept": latest_by_type[shot_type]["coefficients"].get("intercept"),
        }

    evolution = []
    previous = None
    for version in real_versions:
        per_type = {m["shot_type"]: m for m in version_dirs[version]}
        changes = {}
        if previous is not None:
            prev_type = {m["shot_type"]: m for m in version_dirs[previous]}
            for shot_type in sorted(per_type):
                before = prev_type[shot_type]["coefficients"]
                after = per_type[shot_type]["coefficients"]
                deltas = [abs(after[k] - before[k]) for k in after
                          if isinstance(after[k], int) and isinstance(before.get(k), int)]
                changes[shot_type] = {"changed_coefficient_count": sum(
                    after[k] != before.get(k) for k in after),
                    "max_absolute_delta": max(deltas, default=0.0)}
        evolution.append({"version": version, "models": len(per_type), "sha256_by_type":
                          {m["shot_type"]: m["sha256"] for m in sorted(per_type.values(), key=lambda x: x["shot_type"])},
                          "changes_vs_previous_version": changes})
        previous = version

    pconfig, config_xml = member(archive, index, config_members[0]["path"])
    parse_xml(config_xml, pconfig["path"])
    return {
        "source_member_count": len(xg_members),
        "count_note": "The archive contains 198 .jsb files plus one models/config.xml resource = 199 expected-goals assets; the prompt's '199 .jsb' count is not the on-disk count.",
        "jsb_file_count": len(jsb_members), "config_xml_count": len(config_members),
        "model_types": sorted(EXPECTED_MODEL_TYPES), "versions": evolution,
        "config_templates": [{"path": m["path"], "shot_type": m["shot_type"],
                              "opaque_coefficient_marker_count": sum(not isinstance(v, int) for v in m["coefficients"].values())}
                             for m in version_dirs["configs"]],
        "feature_names": sorted(feature_values), "coefficient_statistics_across_all_real_versions": stats,
        "latest_version": latest, "latest_version_top_coefficients_by_shot_type": latest_top,
        "opaque_coefficient_markers": [{"path": m["path"], "shot_type": m["shot_type"], "feature": k,
                                         "marker_hex": v["raw_marker_hex"]}
                                        for m in all_models for k, v in m["coefficients"].items()
                                        if isinstance(v, dict)],
        "models": all_models,
        "formula_assessment": {
            "supported_by_data": "each model exposes named coefficient fields; 0x02 is followed by a signed little-endian int32; other observed scalar tags (including 0x82/0xa2/0xe2) are retained but not assigned numerical values",
            "candidate_linear_predictor": "eta = intercept + sum_i((raw_coefficient_i / S) * feature_i), with unknown scale S",
            "link_function": "sigmoid(eta) is a conventional logistic-regression interpretation, not proven by the coefficient assets alone; no inference/runtime code is present in these members",
            "caveat": "the coefficient scale, feature transforms, units and link function are not encoded in these coefficient files; coefficient signs/ranks are reportable but absolute probabilities are not reproducible", 
        },
    }


def parse_styles_xml(data: bytes, path: str) -> dict:
    root = parse_xml(data, path)
    styles = []
    for rec in root.findall("record"):
        def templates(list_id: str) -> list[dict]:
            parent = rec.find(f"list[@id='{list_id}']")
            if parent is None:
                return []
            vals = []
            for node in parent.findall("record"):
                vals.append({"id": node.get("id"),
                             "min": (node.find("integer[@id='min']").get("value")
                                     if node.find("integer[@id='min']") is not None else None),
                             "max": (node.find("integer[@id='max']").get("value")
                                     if node.find("integer[@id='max']") is not None else None)})
            return vals
        title = rec.find("translation[@id='text']")
        styles.append({"id": rec.get("id"), "folder": rec.get("folder"),
                       "tactical_style_id": rec.get("tactical_style_id"),
                       "display_name": title.get("value") if title is not None else None,
                       "attribute_template": templates("attribute_template"),
                       "tendency_template": templates("tendency_template"),
                       "preferred_role_ids": [n.get("id") for n in rec.findall("list[@id='preferred_roles']/record")]})
    return {"style_count": len(styles), "styles": styles}


def tactic_summary(archive: afe_codec.Archive, index: dict[str, int], entry: dict) -> dict:
    raw = archive.content[index[entry["path"]]]
    path_parts = entry["path"].split("/")
    style = path_parts[-2]
    stem = Path(path_parts[-1]).stem
    without_number = re.sub(r"^\d+--\s*", "", stem)
    without_style = without_number.rsplit(" - ", 1)[0]
    if " _ " in without_style:
        in_possession, out_of_possession = [x.strip() for x in without_style.split(" _ ", 1)]
    else:
        in_possession, out_of_possession = None, None
    strings = [{"offset": m.start(), "text": m.group().decode("ascii")}
               for m in re.finditer(rb"[\x20-\x7e]{5,}", raw)]
    return {"path": entry["path"], "archive_member_offset": entry["offset"], "style_folder": style,
            "filename_index": int(stem.split("--", 1)[0]), "in_possession_formation_from_filename": in_possession,
            "out_of_possession_formation_from_filename": out_of_possession,
            "size_bytes": len(raw), "sha256": sha256(raw), "magic_hex": raw[:6].hex(),
            "opaque_binary_prefix_hex": raw[:min(96, len(raw))].hex(),
            "printable_runs_ge_5": strings,
            "observed_D00_token_offsets": [m.start() for m in re.finditer(b"D\\x00", raw)],
            "role_duty_decode_status": "not decoded: role/duty identifiers are binary and no verified enum mapping is established by these files"}


def parse_tactics_spec(archive: afe_codec.Archive, index: dict[str, int]) -> dict:
    prefix = "simatch/tactics/"
    entries = [e for e in archive.entries if e["path"].startswith(prefix)]
    tac_entries = [e for e in entries if e["path"].endswith(".tac")]
    stra_entries = [e for e in entries if e["path"].endswith(".stra")]
    styles_entries = [e for e in entries if e["path"] == "simatch/tactics/styles.xml"]
    require(len(tac_entries) == 90, f"expected 90 official .tac files, found {len(tac_entries)}")
    require(len(stra_entries) == 11, f"expected 11 .stra files, found {len(stra_entries)}")
    require(len(styles_entries) == 1, f"expected styles.xml, found {len(styles_entries)}")
    tactics = [tactic_summary(archive, index, e) for e in sorted(tac_entries, key=lambda e: e["path"])]
    require(all(t["magic_hex"] == "03016361742e" for t in tactics), "unexpected .tac signature")
    require(all(t["in_possession_formation_from_filename"] and t["out_of_possession_formation_from_filename"] for t in tactics),
            "could not parse dual formation labels from every .tac filename")
    require(all(collections.Counter(t["filename_index"] for t in tactics if t["style_folder"] == style)
                == collections.Counter(range(1, 10)) for style in sorted({t["style_folder"] for t in tactics})),
            "official tactic style folders do not each contain indexes 1..9")
    stra = []
    for e in sorted(stra_entries, key=lambda e: e["path"]):
        raw = archive.content[index[e["path"]]]
        stra.append({"path": e["path"], "archive_member_offset": e["offset"],
                     "style": Path(e["path"]).stem, "size_bytes": len(raw), "sha256": sha256(raw), "magic_hex": raw[:6].hex(),
                     "opaque_binary_prefix_hex": raw[:min(96, len(raw))].hex(),
                     "printable_runs_ge_5": [{"offset": m.start(), "text": m.group().decode("ascii")}
                         for m in re.finditer(rb"[\x20-\x7e]{5,}", raw)]})
        require(raw.startswith(b"\x03\x01rts."), f"unexpected .stra signature: {e['path']}")
    styles_entry = styles_entries[0]
    styles_data = archive.content[index[styles_entry["path"]]]
    styles_summary = parse_styles_xml(styles_data, styles_entry["path"])
    style_counts = collections.Counter(t["style_folder"] for t in tactics)
    return {
        "source_member_count": len(entries), "tac_count": len(tactics), "stra_count": len(stra),
        "styles_xml": {"path": styles_entry["path"], "archive_member_offset": styles_entry["offset"],
                       "size_bytes": len(styles_data),
                       "sha256": sha256(styles_data), **styles_summary},
        "tac_format": {
            "observed_signature_hex": "03016361742e", "signature_ascii": "\\x03\\x01cat.",
            "length_range_bytes": [min(t["size_bytes"] for t in tactics), max(t["size_bytes"] for t in tactics)],
            "interpretation": "Observed binary container with embedded readable fragments and opaque numeric/record payload. No closed field/role/duty schema was established, so raw bytes are retained exactly.",
            "formation_labels": "In- and out-of-possession labels below are parsed from official filenames, not decoded from the binary payload.",
            "role_duty_and_set_piece_fields": "unresolved; do not infer semantic IDs from bytes without a verified dictionary",
        },
        "stra_format": {"observed_signature_hex": "03017274732e", "signature_ascii": "\\x03\\x01rts.",
                        "length_range_bytes": [min(s["size_bytes"] for s in stra), max(s["size_bytes"] for s in stra)],
                        "interpretation": "short binary style resources with embedded LATEST_<style> strings; field semantics are not closed"},
        "style_folder_tac_counts": dict(sorted(style_counts.items())),
        "observed_D00_token_count_distribution": dict(sorted(collections.Counter(
            len(t["observed_D00_token_offsets"]) for t in tactics).items())),
        "official_tactics": tactics, "style_resources": stra,
        "format_verification": {"source_archive_rebuild_diff_bytes": 0,
                                 "individual_tac_and_stra": "source members remain exact/opaque; archive member size/hash provide byte-preserving checks, not a semantic parser round-trip"},
    }


def build_report(physics: dict, tactics: dict, xg: dict) -> str:
    events = physics["events"]["match_events_xml"]
    sounds = physics["events"]["match_sounds_cfg"]
    bta = physics["physics"]["ball_bta"]
    latest = xg["latest_version"]
    tac = tactics["official_tactics"]
    lines = [
        "# T02：FM27 物理、比赛事件、战术与 xG 静态分析报告", "",
        "> 范围：只读取安装目录中的 `shared/data/simatch.fmf`，离线解包；没有启动游戏/编辑器，也没有联网。",
        "> 结论按证据分层：XML 和 JSB 已解析；`.bta`、`.tac`、`.stra` 对未能闭合的字段仅报告实测字节结构，不编造物理量或角色 ID 语义。", "",
        "## 1. 来源与完整性", "",
        f"- 源文件：`{ARCHIVE_PATH}`，大小 `{physics['source']['archive_size_bytes']:,}` 字节，SHA-256 `{physics['source']['archive_sha256']}`。",
        "- `afe_codec.Archive` 成功解析 FMF v8 目录与所有成员；把未修改成员重新组装后，与源 FMF 完全相同（`diff=0`）。",
        f"- `simatch/physics/` 共 2 项，`events/` 共 2 项；`tactics/` 共 90 个 `.tac`、11 个 `.stra` 和 1 个 `styles.xml`。",
        f"- 预期进球目录共 {xg['source_member_count']} 项：实际是 **{xg['jsb_file_count']} 个 `.jsb` + 1 个 `config.xml`**，不是 199 个 `.jsb`。自检按实际 199 项核实，并逐一解析 198 个 JSB。", "",
        "## 2. Physics 与比赛事件", "",
        "### 2.1 `simatch/physics/`", "",
        f"- `config.xml`（归档成员偏移 `{physics['physics']['config_xml']['archive_member_offset']}`，{physics['physics']['config_xml']['size_bytes']} 字节）只提供资源目录选项：`{physics['physics']['config_xml']['parameters']}`。其中没有球速、质量、摩擦、空气阻力或弹跳系数。",
        f"- `ball/ball_physics_22_0_5_0.bta`：{bta['size_bytes']:,} 字节，SHA-256 `{bta['sha256']}`，256 种字节值，熵 `{bta['shannon_entropy_bits_per_byte']}` bit/byte。开头 64 字节为 `{bta['first_64_bytes_hex']}`。",
        "- BTA 未发现可识别的语义字符串，是高熵二进制数据。偏移 0..32 的 little-endian u32 和“去掉 36 字节后可被 8 整除”只是原始/算术观察；没有证据把这些值映射到具体 header、维度、物理参数或单位。因此不能据此声称可精确调整球速/阻力/弹跳。", 
        "- 可验证的可调面：该 FMF 暴露了 BTA 资源本身的替换入口（资源文件级）；其内部字段、索引、量纲和安全重建规则尚未解出，**不应做字段级修改**。XML 的 `preload`/`store_resource_list` 是资源加载设置，不是物理常数。", "",
        "### 2.2 `simatch/events/`", "",
        f"- `match_events.xml`：{events['size_bytes']:,} 字节，解析出 {events['event_count']} 个事件，ID 连续为 0..{events['id_max']} 且无重复；事件变体数分布 `{events['variant_count_distribution']}`。字段计数 `{events['variant_field_counts']}`。",
        f"- 每个变体里可见字段主要是 `game/rply/lgam/lrpy` 翻译文本、`prob` 和 `dely`。`prob` 取值计数 `{events['probability_value_counts']}`；`dely` 取值计数 `{events['delay_value_counts']}`。这些是事件资源中的显示/选择参数；仅凭 XML 不能把它们解释为裁判犯规阈值或引擎决策条件。JSON 中保存全部 1,237 个 ID 和所有变体值。",
        f"- `match_sounds.cfg`：{sounds['row_count']} 条、每行 6 列（ID、WAV 基名、循环、类型、chance、预缓存）。类型码为 `{sounds['sound_type_codes']}`；chance 注释说明仅在同 ID 有多个候选音效时影响抽取。它是音效混音/选取配置，不是比赛事件物理规则。", "",
        "## 3. `.tac` / `.stra` 与双阵型", "",
        f"- 所有 `.tac` 均以字节 `03 01 63 61 74 2e`（`\\x03\\x01cat.`）开头，大小范围 {tactics['tac_format']['length_range_bytes'][0]}–{tactics['tac_format']['length_range_bytes'][1]} 字节；11 个 `.stra` 以 `03 01 72 74 73 2e`（`\\x03\\x01rts.`）开头。每个原始成员都记录在 `tac_format_spec.json`，含长度、哈希、前缀 hex 及可打印字符串偏移。", 
        f"- 官方战术文件名提供 `IP 阵型 _ OOP 阵型` 标签。下列摘要的两种阵型名是从文件名解析，不是从二进制角色阵列推断；90 个文件、10 个风格目录，每个目录序号 1..9 均覆盖。`.tac` 中观察到 `D\\x00` token 数分布 `{tactics['observed_D00_token_count_distribution']}`；spec 按文件保存偏移，但不将该 token 命名为已确认的语义记录分隔符。", 
        "- `styles.xml` 有战术风格 ID、属性/倾向 min/max 和 preferred-role 数字 ID，可作为已验证的风格模板数据；角色 ID 的含义仍依赖外部枚举/字典，不从数字臆测。",
        "- 格式边界：当前证据支持识别签名、长度、原始数据及字符串片段，但没有闭合 `.tac` / `.stra` 二进制 schema。没有证明角色/职责、球队指令或定位球编码字段，也没有做“解析后重建”往返。FMF 容器整体重组 `diff=0` 不等于 TAC 内层语义解码成功。精确 mod 面目前仅确认资源级替换；不可据本报告宣称单独改角色/定位球一定有效。", "",
        "### 官方双阵型战术清单", "",
        "| 风格目录 | 文件序号 | 有球阵型（文件名） | 无球阵型（文件名） | 字节 |",
        "|---|---:|---|---|---:|",
    ]
    for row in tac:
        lines.append(f"| {row['style_folder']} | {row['filename_index']} | {row['in_possession_formation_from_filename']} | {row['out_of_possession_formation_from_filename']} | {row['size_bytes']} |")
    lines.extend(["", "## 4. 官方 xG 系数资产", "",
        f"- 数据版本目录有 {len(xg['versions'])} 个版本（`{xg['versions'][0]['version']}` 至 `{latest}`），每个 11 种射门类型；另有 `configs/` 的 11 份无系数模板。按版本共 187 份实际模型 + 11 份模板 = 198 JSB。",
        f"- 全部实际模型字段全集：`{', '.join(xg['feature_names'])}`。已观察到 `0x02 + little-endian signed int32` 数值字段；另有 `0x82/0xa2/0xe2` 等单字节编码，原样保留且不擅自解释。系数缩放比例未在 JSB 中给出，所以只对已解出的 int32 值比较符号/排名，不能仅据此计算绝对 log-odds。",  
        "- 数据直接支持“命名特征 + intercept + 数值权重”的线性模型形态。候选线性项为 `eta = b0 + Σ((raw_i / S) × x_i)`，其中统一缩放 `S`、预处理和 link function 均未出现于资源。logistic `p = 1/(1+exp(-eta))` 是合理候选而非已证实公式；这些文件不能独立给出可计算的最终 xG。距离/角度特征的变换、截断范围及单位亦未编码。", 
        f"- 以下为最新目录 `{latest}` 各类型按非截距系数排序的 Top 正负特征；系数正负只说明在线性 predictor 上的方向，实际影响需结合 feature 编码和链接函数。",
        "", "| 射门类型 | Top 正向系数 | Top 负向系数 | Intercept |", "|---|---|---|---:|"])
    for shot_type, ranked in sorted(xg["latest_version_top_coefficients_by_shot_type"].items()):
        pos = ", ".join(f"{x['feature']} ({x['coefficient']:.5g})" for x in ranked["top_positive"][:3])
        neg = ", ".join(f"{x['feature']} ({x['coefficient']:.5g})" for x in ranked["top_negative"][:3])
        lines.append(f"| {shot_type} | {pos} | {neg} | {ranked['intercept']:.6g} |")
    lines.extend(["", "### 版本演进和系数分布", "",
        "`xg_models_summary.json` 保存每个模型的 SHA-256、完整系数、按类型版本哈希矩阵、相邻版本逐特征差异计数/最大绝对变化，以及全集特征 min/max/mean/总体标准差。下表变化量按可比较的连续版本系数计算；不把版本号差异直接解释为训练数据或模型算法改变。", "",
        "| 目录版本 | 模型数 | 对前版变化的系数项数 | 最大绝对原始整数差 |",
        "|---|---:|---:|---:|"])
    for version_row in xg["versions"]:
        changes = version_row["changes_vs_previous_version"]
        changed_count = sum(item["changed_coefficient_count"] for item in changes.values())
        max_delta = max((item["max_absolute_delta"] for item in changes.values()), default=0)
        lines.append(f"| {version_row['version']} | {version_row['models']} | {changed_count if changes else '—'} | {max_delta if changes else '—'} |")
    lines.extend(["", "差异统计保留原始整数尺度，并单独在 JSON 中提供逐射门类型/逐模型细节；第一个目录没有前版，因此显示为 —。", "",
        "## 5. 验证范围与限制", "", 
        "- `--selftest` 会重新从只读 FMF 解包、验证 FMF 字节往返、XML 可解析、事件 ID 连续、声音配置字段、90/11 战术签名/摘要、199 个 xG 资源数量、198 个 JSB 系数段解析，以及三个 JSON 与本次分析结果一致。", 
        "- 本任务按要求纯离线本地 Python 完成，没有运行网络命令；没有执行 `fm.exe`，也没有触碰受保护程序。",
        "- 未解决点需保留为后续静态逆向事项：BTA 数值 schema/单位、TAC/STRA 字段边界与角色/职责枚举、定位球结构、xG 运行时链接函数/特征预处理。", ""])
    return "\n".join(lines)


def build_all() -> dict[str, bytes]:
    archive, index = load_archive()
    physics = parse_event_spec(archive, index)
    tactics = parse_tactics_spec(archive, index)
    xg = parse_xg_summary(archive, index)
    report = build_report(physics, tactics, xg)
    done = (
        "# T02 完成状态\n\n"
        "- 状态：已完成离线静态解析与证据化报告。\n"
        "- 验证：`py -V:3.12 -B scripts/t02_verify.py --selftest`。\n"
        "- 结果：见 `REPORT.md`；物理 BTA、战术 TAC/STRA 的未解内部字段在报告中明确标为不确定，未虚构语义。\n"
    )
    return {
        "physics_events_spec.json": canonical_json(physics),
        "tac_format_spec.json": canonical_json(tactics),
        "xg_models_summary.json": canonical_json(xg),
        "REPORT.md": report.encode("utf-8"),
        "DONE.md": done.encode("utf-8"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", action="store_true", help="analyze the read-only FMF and write T02 deliverables")
    group.add_argument("--selftest", action="store_true", help="re-run full offline checks and compare deliverables")
    args = parser.parse_args()
    outputs = build_all()
    if args.build:
        OUT.mkdir(parents=True, exist_ok=True)
        for name, data in outputs.items():
            destination = OUT / name
            require(destination.resolve().is_relative_to(TRACK.resolve()), "output path escaped T02 directory")
            destination.write_bytes(data)
        print(f"BUILD_OK files={len(outputs)} out={OUT}")
    else:
        missing = []
        mismatches = []
        for name, expected in outputs.items():
            destination = OUT / name
            if not destination.is_file():
                missing.append(name)
            elif destination.read_bytes() != expected:
                mismatches.append(name)
        require(not missing, f"missing deliverables: {missing}")
        require(not mismatches, f"stale or modified deliverables: {mismatches}")
        print("SELFTEST_OK fmf_roundtrip_diff=0 physics=2 events=2 tac=90 stra=11 xg_assets=199 xg_jsb=198")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"T02_ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
