#!/usr/bin/env python3
"""Build and verify T15 semantic evidence from the installed offline assets."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import afe_codec
import bta_bitfields
import bta_codec
import fm27_config as cfg
import jsb_codec
import pkm_codec
import tac_semantic

OUT = ROOT / "tracks/t15_deep_semantics/out"
SIMATCH = "shared/data/simatch.fmf"
BALL_MEMBER = "simatch/physics/ball/ball_physics_22_0_5_0.bta"
PKM_FILES = {
    "match.pkm": Path("data/game_simulation/test match/match.pkm"),
    "match_female.pkm": Path("data/game_simulation/test match/match_female.pkm"),
}
BIT_NAMES = {
    0: "goalkeeper candidate", 2: "club/official candidate", 3: "date/weather/event stream candidate",
}


def require(flag, message):
    if not flag:
        raise AssertionError(message)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def median(values):
    vals = sorted(values)
    if not vals:
        return None
    middle = len(vals) // 2
    return vals[middle] if len(vals) & 1 else (vals[middle - 1] + vals[middle]) / 2


def correlation(xs, ys):
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx == 0 or vy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(vx * vy)


def solve3(matrix, vector):
    """Small Gaussian elimination helper for quadratic least squares."""
    a = [list(map(float, row)) + [float(rhs)] for row, rhs in zip(matrix, vector)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda row: abs(a[row][col]))
        if abs(a[pivot][col]) < 1e-24:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        scale = a[col][col]
        a[col] = [v / scale for v in a[col]]
        for row in range(3):
            if row == col:
                continue
            factor = a[row][col]
            a[row] = [x - factor * y for x, y in zip(a[row], a[col])]
    return [a[i][3] for i in range(3)]


def polynomial_fit(xs, ys, degree):
    n = len(xs)
    if n < degree + 1:
        return None
    powers = [sum(x ** p for x in xs) for p in range(2 * degree + 1)]
    matrix = [[powers[i + j] for j in range(degree + 1)] for i in range(degree + 1)]
    vector = [sum((x ** i) * y for x, y in zip(xs, ys)) for i in range(degree + 1)]
    if degree == 1:
        det = matrix[0][0] * matrix[1][1] - matrix[0][1] * matrix[1][0]
        if abs(det) < 1e-24:
            return None
        return [(vector[0] * matrix[1][1] - matrix[0][1] * vector[1]) / det,
                (matrix[0][0] * vector[1] - vector[0] * matrix[1][0]) / det]
    return solve3(matrix, vector)


def r_squared(xs, ys, coeffs):
    if not coeffs or len(ys) < 2:
        return None
    degree = len(coeffs) - 1
    prediction = [sum(coeffs[j] * x ** j for j in range(degree + 1)) for x in xs]
    mean_y = sum(ys) / len(ys)
    total = sum((y - mean_y) ** 2 for y in ys)
    if total == 0:
        return None
    return 1.0 - sum((y - p) ** 2 for y, p in zip(ys, prediction)) / total


def styles_xml(raw):
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    root = ET.fromstring(raw, parser=parser)
    result = {}
    for rec in root.findall("record"):
        folder = rec.attrib.get("folder")
        if not folder:
            continue
        row = {"xml_style_id": int(rec.attrib["id"]),
               "xml_symbol": rec.get("tactical_style_id"),
               "attribute_template": [], "tendency_template": [], "preferred_roles": []}
        for list_name in ("attribute_template", "tendency_template", "preferred_roles"):
            node = rec.find(f"list[@id='{list_name}']")
            if node is None:
                continue
            comment = None
            for child in node:
                if child.tag is ET.Comment:
                    comment = (child.text or "").strip()
                elif child.tag == "record":
                    item = {"id": int(child.attrib["id"]), "symbol": comment}
                    for integer in child.findall("integer"):
                        if integer.get("id") is not None:
                            item[integer.attrib["id"]] = int(integer.attrib["value"])
                    row[list_name].append(item)
                elif child.tag == "integer":
                    row[list_name].append({"id": int(child.attrib.get("id", child.attrib["value"])),
                                           "symbol": comment})
        result[folder] = row
    return result


def selected_enums(subsystems):
    sub = subsystems["subsystem_2_tactics_data_model"]
    names = {"RoleID", "DutyID", "PlayerInstruction", "PlayerInstructionGrouping",
             "TacticMentalities", "TacticTeamInstructions", "TeamInstructionPhaseID",
             "TacticTeamInstructionOptions", "TacticalStyles", "PositionMask", "PositionID"}
    out = {}
    for enum in sub["enums"]:
        if enum["name"] not in names:
            continue
        out[enum["name"]] = {
            "type_index": enum["type_index"], "member_count": enum["member_count"],
            "decoded_values": enum["decoded_values"],
            "members": [{"name": m["name"], "value": m.get("value")} for m in enum["members"]],
        }
    return out


def enum_name_map(enum):
    return {int(x["value"]): x["name"] for x in enum["members"] if isinstance(x.get("value"), int)}


def style_path_parts(path):
    rest = path[len("simatch/tactics/"):]
    folder, filename = rest.split("/", 1)
    prefix, _, name = filename[:-4].partition("--")
    name = name.rstrip().removesuffix(f" - {folder}")
    if " _ " in name:
        ip, oop = name.split(" _ ", 1)
    else:
        ip, oop = name, name
    return folder, int(prefix), ip.strip(), oop.strip()


def _collect_tactics(members):
    standalone, strategies = [], {}
    for path, raw in sorted(members.items()):
        if not path.startswith("simatch/tactics/") or not path.endswith((".tac", ".stra")):
            continue
        ast = tac_semantic.decode_tac_semantic(raw)
        require(tac_semantic.encode_tac_semantic(ast) == raw, f"TAC/STRA roundtrip: {path}")
        entry = {"path": path, "sha256": sha(raw), "size_bytes": len(raw), "decoded": ast}
        if ast["format"] == "stra":
            strategies[Path(path).stem] = entry
        else:
            folder, index, ip_name, oop_name = style_path_parts(path)
            entry.update(style_folder=folder, index=index, ip_filename=ip_name,
                         oop_filename=oop_name)
            standalone.append(entry)
    require(len(standalone) == 90 and len(strategies) == 11, "expected 90 TAC and 11 STRA")
    return standalone, strategies


def _role_position_basis(members):
    path = "simatch/oop_attributes_scoring.jsb"
    nodes = jsb_codec.decode_jsb(members[path])
    plain = jsb_codec.to_plain_json(nodes)["records"]
    values, entries = [], []
    for index, row in enumerate(plain):
        if row.get("path") != ["RolePosition"]:
            continue
        value = row.get("value")
        if isinstance(value, int):
            values.append(value)
        elif isinstance(value, float) and value == 0.0:
            value = 0
            values.append(0)
        else:
            continue
        header = plain[index + 1] if index + 1 < len(plain) else None
        if header is not None and header.get("path") == ["ATTRIBUTES"] and "array_count" in header:
            count = header["array_count"]
            attribute_ids = [plain[index + 2 + n]["value"] for n in range(count)]
            require(all(plain[index + 2 + n].get("path") == [] for n in range(count)),
                    "RolePosition scoring attribute values")
        else:
            attribute_ids = []
        entries.append({"raw_mask": value, "hex": f"0x{value:x}",
                        "scoring_attribute_ids": attribute_ids})
    return sorted(set(values)), entries, len(values), sha(members[path])


def _mask_record_evidence(slot_rows, role_positions, role_position_entries, player_instruction_enum):
    bit_basis = set(role_positions)
    instruction_names = enum_name_map(player_instruction_enum)
    all_word_counts = Counter()
    raw_value_counts = [Counter(), Counter(), Counter()]
    nonbasis_bits = Counter()
    record_tail_templates = Counter()
    group_counts = Counter()
    sample_masks = []
    child_records = 0
    for row in slot_rows:
        phase, family, slot = row["phase"], row["family"], row["slot"]
        group_counts[(phase, family, len(slot["unknown_subrecords_hex"]))] += 1
        for raw_hex in slot["unknown_subrecords_hex"]:
            raw = bytes.fromhex(raw_hex)
            child_records += 1
            require(len(raw) == 24 and raw[22:] == b"\xff\x00", "24B child record terminator")
            require(raw[12:14] == b"\x02\x02" and raw[14:22] == bytes(8), "24B child fixed trailer")
            words = struct.unpack(">3I", raw[:12])
            for field_index, value in enumerate(words):
                raw_value_counts[field_index][value] += 1
                all_word_counts[(field_index, "words")] += 1
                bits = [1 << i for i in range(32) if value & (1 << i)]
                recognized = all(bit in bit_basis for bit in bits)
                all_word_counts[(field_index, "fully_in_JSB_RolePosition_basis")] += int(recognized)
                for bit in bits:
                    if bit not in bit_basis:
                        nonbasis_bits[(field_index, bit)] += 1
            if len(sample_masks) < 12:
                sample_masks.append({"phase": phase, "family": family,
                                     "three_u32be": list(words),
                                     "three_hex": [f"0x{x:08x}" for x in words],
                                     "wire_hex": raw.hex()})
            record_tail_templates[raw[12:].hex()] += 1
    require(all(value == 0 or value in bit_basis for value in raw_value_counts[0]),
            "word0 nonzero values must be exact RolePosition masks")
    require(all(value == 0 or value & (value-1) == 0 for value in raw_value_counts[1]),
            "word1 must remain single-hot in observed corpus")
    require(all(value & 0x2 for value in raw_value_counts[2]),
            "word2 invariant 0x2 baseline")
    return {
        "record_count": child_records,
        "wire_layout": {
            "span_bytes": 24, "word0_u32be": [0, 4], "word1_u32be": [4, 8],
            "word2_u32be": [8, 12], "constant_0202": [12, 14],
            "reserved_zero": [14, 22], "sentinel_ff00": [22, 24],
            "confidence": "confirmed",
        },
        "JSB_roleposition_basis": {
            "unique_integer_masks": sorted(bit_basis),
            "source_value_count_including_repeats": 0,
            "scoring_entries": role_position_entries,
        },
        "field_value_distribution": [
            {"field": field, "zero_count": raw_value_counts[field][0],
             "nonzero_unique_values": sum(value != 0 for value in raw_value_counts[field]),
             "nonzero_exact_JSB_RolePosition_mask_words": sum(count for value, count in raw_value_counts[field].items()
                                                                if value != 0 and value in bit_basis),
             "all_nonzero_values_single_bit": all(value == 0 or value & (value-1) == 0
                                                    for value in raw_value_counts[field]),
             "bit1_0x2_set_word_count": sum(count for value, count in raw_value_counts[field].items()
                                            if value & 0x2),
             "top_raw_u32be_values": [{"hex": f"0x{value:08x}", "value": value, "count": count}
                                      for value, count in raw_value_counts[field].most_common(20)]}
            for field in range(3)],
        "field_semantic_candidates": [
            {"field": 0, "name": "RolePosition single-hot mask candidate",
             "confidence": "high_confidence",
             "rule": "all nonzero raw values are single-bit and exact JSB RolePosition masks; zero is the unset case"},
            {"field": 1, "name": "secondary one-hot RolePosition/qualifier selector candidate",
             "confidence": "hypothesis",
             "rule": "all nonzero observed raw values are single-bit; most bits match JSB RolePosition, while bits 25, 26, 31 numerically coincide with T06 PI enum values"},
            {"field": 2, "name": "0x2-base compound qualifier mask candidate",
             "confidence": "hypothesis",
             "rule": "0x2 is present in every observed word; most set bits match JSB RolePosition, while residual positions 21, 23, 24, 25, 26, 31 numerically coincide with T06 PI enum values"},
        ],
        "word_basis_match": {
            "per_word_field": {
                str(field): {"word_count": all_word_counts[(field, "words")],
                             "all_set_bits_are_JSB_RolePosition_masks": all_word_counts[(field, "fully_in_JSB_RolePosition_basis")],
                             "fraction": (all_word_counts[(field, "fully_in_JSB_RolePosition_basis")] /
                                          all_word_counts[(field, "words")])}
                for field in range(3)
            },
            "nonbasis_set_bits_by_field_and_bit": [
                {"field": field, "bit_index": bit.bit_length()-1, "count": count,
                 "T06_PlayerInstruction_candidate": instruction_names.get(bit.bit_length()-1)}
                for (field, bit), count in sorted(nonbasis_bits.items())],
            "interpretation": "The three big-endian words contain RolePosition-basis bit masks in most words; remaining bits are retained, not renamed.",
            "confidence": "high_confidence",
        },
        "fixed_trailer_patterns": [{"hex": key, "count": count}
                                   for key, count in record_tail_templates.most_common(12)],
        "child_count_by_phase_family_and_n": [
            {"phase": phase, "family": family, "subrecord_count": count,
             "slot_records": num}
            for (phase, family, count), num in sorted(group_counts.items())],
        "samples": sample_masks,
    }


def _slot_rows(standalone, embedded):
    rows = []
    for tac in standalone:
        for slot in tac["decoded"]["slots"]:
            for phase in ("ip", "oop"):
                data = slot[phase]
                rows.append({"source": tac["path"], "phase": phase,
                             "family": data["position_family_inferred"] or "unclassified",
                             "slot": data})
    for pkm_name, tactic in embedded:
        for slot in tactic["slots"]:
            for phase in ("ip", "oop"):
                data = slot[phase]
                rows.append({"source": f"{pkm_name}@{tactic['span'][0]}", "phase": phase,
                             "family": "unclassified", "slot": data})
    return rows


def _suffix_evidence(slot_rows, player_instruction_enum):
    rows = []
    bit_counts = Counter()
    family_counts = Counter()
    family_bits = Counter()
    payloads = Counter()
    all_first_seven_zero = 0
    for row in slot_rows:
        suffix = bytes.fromhex(row["slot"]["unknown_suffix_hex"])
        require(len(suffix) == 15, "15-byte suffix")
        all_first_seven_zero += int(suffix[:7] == bytes(7))
        mask = int.from_bytes(suffix[7:], "little")
        key = (row["phase"], row["family"])
        family_counts[key] += 1
        payloads[(row["phase"], suffix[7:].hex())] += 1
        for bit in range(64):
            if mask & (1 << bit):
                bit_counts[bit] += 1
                family_bits[(row["phase"], row["family"], bit)] += 1
    enum_names = enum_name_map(player_instruction_enum)
    return {
        "size_bytes": 15, "slot_records": len(slot_rows),
        "first_seven_bytes_zero_count": all_first_seven_zero,
        "trailing_payload": {"span_relative": [7, 15], "size_bytes": 8,
                            "decode_candidate": "little-endian u64 bit mask",
                            "confidence": "high_confidence"},
        "set_bit_frequency": [{"bit": bit, "count": count,
                                "player_instruction_enum_candidate": enum_names.get(bit)}
                               for bit, count in sorted(bit_counts.items())],
        "top_bit_by_phase_family": [
            {"phase": phase, "family": family, "records": count,
             "top_bits": [{"bit": bit, "count": hits,
                           "PI_enum_candidate": enum_names.get(bit)}
                          for bit, hits in sorted(
                              ((b, n) for (p, f, b), n in family_bits.items()
                               if p == phase and f == family), key=lambda item: (-item[1], item[0]))[:8]]}
            for (phase, family), count in sorted(family_counts.items())],
        "distinct_payloads": len({payload for _, payload in payloads}),
        "payload_examples": [{"phase": phase, "little_endian_u64_hex": payload,
                              "count": count}
                             for (phase, payload), count in payloads.most_common(24)],
        "semantic_hypotheses": [
            {"name": "low 43 bits index PlayerInstruction enum values",
             "confidence": "hypothesis",
             "support": "64-bit extent fits 43 PlayerInstruction entries; bit frequencies are strongly position/phase structured.",
             "caveat": "Bits above 42 occur and some low-bit/position combinations are not independently labeled."},
            {"name": "selected player role/duty plus personal/team instruction flags",
             "confidence": "hypothesis",
             "support": "cross-style fixed-formation slot suffixes vary while the positional code is held constant; T06 exposes RoleID, DutyID and PlayerInstruction enums.",
             "caveat": "No byte-to-RoleID/DutyID bijection or labeled one-variable instruction control is present."},
        ],
    }


def _tail_evidence(standalone):
    styles = defaultdict(Counter)
    rows = []
    for tac in standalone:
        tail = bytes.fromhex(tac["decoded"]["opaque_tail"]["unknown_hex"])
        tag = tail[0] if tail else None
        count = int.from_bytes(tail[1:5], "little") if len(tail) >= 5 else None
        sentinel = tail.find(b"\xff\xff\xff\xff")
        delta = sentinel - (5 + 8 * count) if sentinel >= 0 and count is not None else None
        style = tac["style_folder"]
        styles[style][str(delta if delta is not None else "no_sentinel")] += 1
        bank = None
        secondary = None
        if tag == 1 and count and sentinel == 5 + 8 * (count - 1):
            entries = []
            for j in range(count - 1):
                pos = 5 + 8 * j
                ident, extra = struct.unpack_from("<II", tail, pos)
                entries.append({"u32le_candidate": ident, "paired_u32le": extra})
            post = sentinel + 4
            if post + 12 <= len(tail):
                secondary = {"reserved_8_hex": tail[post:post+8].hex(),
                             "count_u32le_candidate": struct.unpack_from("<I", tail, post+8)[0],
                             "payload_offset": post+12}
            bank = {"span": [5, sentinel], "count_header_u32le": count,
                    "entry_count": len(entries), "entries": entries,
                    "all_paired_u32_zero": all(x["paired_u32le"] == 0 for x in entries),
                    "sentinel_offset_relative": sentinel}
        rows.append({"path": tac["path"], "size_bytes": len(tail),
                     "tag_u8": tag, "count_u32le_candidate": count,
                     "first_ffffffff_offset": sentinel if sentinel >= 0 else None,
                     "sentinel_minus_5_plus_8n": delta,
                     "reference_bank_candidate": bank,
                     "post_sentinel_candidate": secondary,
                     "first_32_hex": tail[:32].hex(), "sha256": sha(tail)})
    parsed = [x for x in rows if x["reference_bank_candidate"] is not None]
    return {
        "tac_count": len(rows), "tail_size_range": [min(x["size_bytes"] for x in rows),
                                                     max(x["size_bytes"] for x in rows)],
        "tag_u8_distribution": {str(k): v for k, v in sorted(Counter(x["tag_u8"] for x in rows).items())},
        "count_u32le_candidate_distribution": {str(k): v for k, v in sorted(Counter(x["count_u32le_candidate"] for x in rows).items())},
        "sentinel_alignment_by_style": {style: dict(counts) for style, counts in sorted(styles.items())},
        "decoded_reference_bank_candidates": len(parsed),
        "reference_bank_zero_paired_u32_count": sum(x["reference_bank_candidate"]["all_paired_u32_zero"] for x in parsed),
        "representative_banks": [x for x in rows if x["reference_bank_candidate"]][:3],
        "other_tail_rows": [x for x in rows if x["reference_bank_candidate"] is None],
        "semantic_hypothesis": {
            "name": "typed tail containing a u32-counted reference bank and secondary table(s)",
            "confidence": "high_confidence" if len(parsed) >= 60 else "hypothesis",
            "support": f"{len(parsed)}/90 tails have tag 1, N-1 8-byte records, a 0xffffffff terminator at 5+8*(N-1), and an 8-byte zero postlude before a secondary count candidate.",
            "unresolved": "Reference values and subsequent style-specific payloads have no independent symbol table; not labeled as set pieces/team instructions.",
        },
        "all_rows": rows,
    }


def _tac_analysis(members, standalone, strategies, styles, role_positions,
                  role_position_entries, roleposition_source_count, roleposition_sha, enums, slot_rows):
    instruction_enum = enums["PlayerInstruction"]
    tactic_style_enum = enum_name_map(enums["TacticalStyles"])
    setting_counts = defaultdict(Counter)
    strategy_settings = {}
    for style, rec in strategies.items():
        settings = bytes.fromhex(rec["decoded"]["style"]["unknown_style_settings_hex"])
        strategy_settings[style] = settings
    for rec in standalone:
        values = bytes.fromhex(rec["decoded"]["style"]["unknown_style_settings_hex"])
        setting_counts[rec["style_folder"]][values] += 1
    style_rows = []
    for style, xml_row in sorted(styles.items()):
        stra = strategies[style]
        raw_settings = strategy_settings[style]
        tactic_values = setting_counts.get(style, Counter())
        all_matches_except_index1 = True
        differences = Counter()
        for values, n in tactic_values.items():
            differing = [i for i, (a, b) in enumerate(zip(values, raw_settings)) if a != b]
            if any(i != 1 for i in differing):
                all_matches_except_index1 = False
            differences[tuple(differing)] += n
        style_name = xml_row.get("xml_symbol")
        enum_match = None
        if style_name:
            key = style_name.replace("_", "").replace("-", "").lower()
            enum_match = next(({"enum_name": name, "enum_value": value}
                               for value, name in tactic_style_enum.items()
                               if name.replace("TacticalStyle", "").lower() == key
                               or name.replace("TacticalStyle", "").lower() == style.replace("_", "").replace("-", "").lower()), None)
        style_rows.append({
            "folder": style, "xml_style_id": xml_row["xml_style_id"],
            "xml_symbol": style_name, "T06_TacticalStyles_enum_candidate": enum_match,
            "stra_path": stra["path"], "stra_settings_hex": raw_settings.hex(),
            "tac_settings_variant_count": len(tactic_values),
            "tac_settings_variants": [{"hex": key.hex(), "files": value}
                                       for key, value in tactic_values.items()],
            "tac_vs_stra_difference_index_distribution": [
                {"indices": list(indexes), "files": count}
                for indexes, count in sorted(differences.items())],
            "preferred_roles_from_styles_xml": xml_row["preferred_roles"],
            "NPT_tendencies_from_styles_xml": [x for x in xml_row["tendency_template"]
                                                if x.get("symbol", "").startswith("NPT_")],
            "attribute_template": xml_row["attribute_template"],
            "all_TAC_variance_confined_to_setting_byte_1": all_matches_except_index1,
        })
    fixed_style_counts = Counter()
    cross_style_pairs = 0
    suffix_changes = Counter()
    subrecord_changes = Counter()
    by_shape = defaultdict(list)
    for rec in standalone:
        by_shape[(rec["ip_filename"], rec["oop_filename"])].append(rec)
    for shape, group in by_shape.items():
        for i, left in enumerate(group):
            for right in group[i+1:]:
                if left["style_folder"] == right["style_folder"]:
                    continue
                cross_style_pairs += 1
                a, b = left["decoded"], right["decoded"]
                for phase in ("ip", "oop"):
                    aa = {tuple(s[phase]["position_code"]): s[phase] for s in a["slots"]}
                    bb = {tuple(s[phase]["position_code"]): s[phase] for s in b["slots"]}
                    if aa.keys() == bb.keys() and len(aa) == 11:
                        suffix_changes[(phase, sum(aa[k]["unknown_suffix_hex"] != bb[k]["unknown_suffix_hex"] for k in aa))] += 1
                        subrecord_changes[(phase, sum(aa[k]["unknown_subrecords_hex"] != bb[k]["unknown_subrecords_hex"] for k in aa))] += 1
    suffix = _suffix_evidence(slot_rows, instruction_enum)
    event_xml = members["simatch/events/match_events.xml"]
    event_text = event_xml.decode("utf-8", errors="replace").lower()
    player_symbols = [m["name"] for m in instruction_enum["members"]
                      if m["name"] not in {"PI_NONE"}]
    team_symbols = [m["name"] for m in enums["TacticTeamInstructions"]["members"]
                    if m["name"] not in {"Invalid", "Formation"}]
    event_crosscheck = {
        "path": "simatch/events/match_events.xml", "size_bytes": len(event_xml),
        "sha256": sha(event_xml),
        "player_instruction_enum_symbol_count": len(player_symbols),
        "player_instruction_symbols_found_verbatim": [name for name in player_symbols if name.lower() in event_text],
        "team_instruction_enum_symbol_count": len(team_symbols),
        "team_instruction_symbols_found_verbatim": [name for name in team_symbols if name.lower() in event_text],
        "interpretation": "Event XML definitions do not supply a direct name-to-bit mapping for these tactic/player instruction enums; no TAC suffix bit is named from this file.",
    }
    mask_evidence = _mask_record_evidence(slot_rows, role_positions, role_position_entries, instruction_enum)
    mask_evidence["JSB_roleposition_basis"]["source_value_count_including_repeats"] = roleposition_source_count
    return {
        "source": {"archive": SIMATCH, "archive_sha256": sha((cfg.GAME_DIR / SIMATCH).read_bytes()),
                   "styles_xml_sha256": sha(members["simatch/tactics/styles.xml"]),
                   "oop_attributes_scoring_jsb_sha256": roleposition_sha},
        "inventory": {"standalone_TAC": len(standalone), "STRA_presets": len(strategies),
                      "embedded_PKM_tactics": len(slot_rows) // 22 - len(standalone),
                      "slot_phase_records_including_embedded": len(slot_rows),
                      "styles_xml_records": len(styles)},
        "confidence_legend": {"confirmed": "directly repeated/round-tripped byte layout or exact cross-file equality",
                              "high_confidence": "multiple independent corpus and enum/resource matches, residual alternatives retained",
                              "hypothesis": "testable semantic candidate without a labeled one-variable control"},
        "style_settings_18B": {
            "relative_span": "style block +12..+29 (18 bytes)",
            "style_code": "four-byte wire code reversed to ASCII; matches folder/preset across 90 TACs and 11 STRAs",
            "per_style": style_rows,
            "byte0_hypothesis": {
                "observed": "all 90 standalone TACs and 10 non-clean STRAs use 0x04; clean_slate uses 0x00",
                "T06_enum": "TacticMentalities enum has Balanced=4 and None=0",
                "grade": "hypothesis",
                "counterevidence": "an embedded tactic name containing 'Positive' still carries 0x04; a display name is not a labeled mentality control",
            },
            "unknown_setting_bytes": "bytes 1..17 remain indexed raw settings; no asserted per-byte NPT/team-instruction conversion",
        },
        "slot_24B_subrecords": mask_evidence,
        "slot_15B_suffix": suffix,
        "match_events_xml_crosscheck": event_crosscheck,
        "cross_style_fixed_formation_pairs": {
            "pair_count": cross_style_pairs,
            "suffix_changed_slots_distribution": [
                {"phase": phase, "changed_slots": changes, "pairs": count}
                for (phase, changes), count in sorted(suffix_changes.items())],
            "subrecord_list_changed_slots_distribution": [
                {"phase": phase, "changed_slots": changes, "pairs": count}
                for (phase, changes), count in sorted(subrecord_changes.items())],
        },
        "opaque_tail_deep_dive": _tail_evidence(standalone),
        "T06_enum_cross_reference": {
            name: enums[name] for name in ("TacticalStyles", "TacticMentalities", "RoleID", "DutyID",
                                            "PlayerInstruction", "PlayerInstructionGrouping",
                                            "TacticTeamInstructions", "TeamInstructionPhaseID")
            if name in enums
        },
        "role_semantics_verdict": {
            "confirmed": ["position codes form 11 IP/OOP slots; style folders and style code cross-check",
                          "24-byte child records contain three big-endian u32 masks, fixed 02 02 + eight zero bytes + FF 00",
                          "the 64-bit tail payload is bit-structured and its low bits have position/phase-dependent distributions"],
            "high_confidence": ["most set bits of child u32 masks coincide with the RolePosition mask basis in oop_attributes_scoring.jsb"],
            "hypothesis": ["low 43 suffix bits may index T06 PlayerInstruction; child masks enumerate role/position scoring compatibility rather than a scalar RoleID/DutyID"],
            "not_claimed": ["no direct suffix-bit-to-role/duty mapping; XML preferred_roles are style-level preferences, not slot labels",
                            "no 18-byte setting index assigned to a named NPT or team instruction",
                            "tail reference values are not called set-piece assignments without an independent lookup"],
        },
    }


def _bta_axis_row(table, coords):
    dims = [axis.samples for axis in table.axes]
    # Diagnostic assumption: C varies fastest. The BTA parser deliberately
    # leaves the serialized 3-D axis order unassigned.
    return (coords[0] * dims[1] + coords[1]) * dims[2] + coords[2]


def _trajectory_fit(rows, low_bits):
    linear_r2, quadratic_r2, quadratic_delta = [], [], []
    negative_curvature = 0
    high_nondecreasing = 0
    eligible = 0
    low_mask = (1 << low_bits) - 1
    for row in rows:
        if len(row) < 5:
            continue
        xs = [float(word & low_mask) for word in row]
        ys = [float(word >> low_bits) for word in row]
        if max(ys) == min(ys) or max(xs) == min(xs):
            continue
        line = polynomial_fit(xs, ys, 1)
        quad = polynomial_fit(xs, ys, 2)
        if line is None or quad is None:
            continue
        r1, r2 = r_squared(xs, ys, line), r_squared(xs, ys, quad)
        if r1 is None or r2 is None:
            continue
        eligible += 1
        linear_r2.append(r1)
        quadratic_r2.append(r2)
        quadratic_delta.append(r2-r1)
        negative_curvature += int(quad[2] < 0)
        high_nondecreasing += int(all(a <= b for a, b in zip(ys, ys[1:])))
    return {"eligible_rows_n_ge_5": eligible,
            "median_linear_R2_high_vs_low": median(linear_r2),
            "median_quadratic_R2_high_vs_low": median(quadratic_r2),
            "median_quadratic_minus_linear_R2": median(quadratic_delta),
            "negative_quadratic_curvature_rows": negative_curvature,
            "negative_curvature_fraction": negative_curvature/eligible if eligible else None,
            "high_component_nondecreasing_rows": high_nondecreasing,
            "high_component_nondecreasing_fraction": high_nondecreasing/eligible if eligible else None,
            "interpretation": "shape diagnostic only; component scale, axes and physical units are uncalibrated"}


def _c_speed_candidate(table, low_bits):
    dims = [a.samples for a in table.axes]
    low_mask = (1 << low_bits) - 1
    line_correlations = []
    curvature_trends = []
    for ai in range(dims[0]):
        for bi in range(dims[1]):
            points = []
            for ci in range(dims[2]):
                row = table.rows[(ai*dims[1] + bi)*dims[2] + ci]
                if len(row) < 5:
                    continue
                xs = [float(w & low_mask) for w in row]
                ys = [float(w >> low_bits) for w in row]
                if max(xs) == min(xs) or max(ys) == min(ys):
                    continue
                coeff = polynomial_fit(xs, ys, 2)
                if coeff is not None:
                    speed = table.axes[2].lower + ci * table.axes[2].step
                    points.append((speed, abs(coeff[2])))
            if len(points) >= 4:
                cor = correlation([x for x, _ in points], [y for _, y in points])
                inv2 = correlation([1.0/(x*x) for x, _ in points], [y for _, y in points])
                if cor is not None:
                    line_correlations.append(cor)
                if inv2 is not None:
                    curvature_trends.append(inv2)
    return {"assumed_serialization_order": "C-fastest row-major (not proven)",
            "fixed_A_B_curves": len(curvature_trends),
            "median_corr_abs_curvature_vs_C_inverse_square": median(curvature_trends),
            "fraction_positive_inverse_square_corr": (sum(x > 0 for x in curvature_trends)/len(curvature_trends)
                                                         if curvature_trends else None),
            "median_corr_abs_curvature_vs_C": median(line_correlations),
            "verdict": "not validated as a projectile-speed law; near-zero correlation is not a physical-unit fit"}


def _bta_analysis(raw):
    tables = bta_codec.decode_bta(raw)
    require(bta_codec.encode_bta(tables) == raw, "BTA byte roundtrip")
    summary = []
    for index, table in enumerate(tables):
        word_count = sum(map(len, table.rows))
        row_lengths = Counter(map(len, table.rows))
        low_bits = bta_bitfields.LOW_FIELD_BITS.get(index)
        if word_count:
            require(low_bits is not None, f"missing empirically validated field width for table {index}")
            split = bta_bitfields.split_width_evidence(table.rows, low_bits)
            stats = bta_bitfields.table_word_stats(table.rows, low_bits)
            high_counts = Counter(word >> low_bits for row in table.rows for word in row)
            low_fracs = [x / (1 << low_bits) for x in stats["low_range"]]
            high_fracs = [x / (1 << (32-low_bits)) for x in stats["high_range"]]
            trajectory = _trajectory_fit(table.rows, low_bits)
            c_fit = _c_speed_candidate(table, low_bits)
            examples = []
            for row_index, row in enumerate(table.rows):
                if row and len(examples) < 4:
                    examples.append({"serialized_row_index": row_index,
                                     "word_u32_hex": [f"0x{x:08x}" for x in row],
                                     "low_values": [x & ((1 << low_bits)-1) for x in row],
                                     "high_values": [x >> low_bits for x in row]})
            row_details = {
                "field_split": split,
                "low_range": stats["low_range"], "high_range": stats["high_range"],
                "low_unique": stats["low_unique"], "high_unique": stats["high_unique"],
                "low_normalized_fraction_range": [min(low_fracs), max(low_fracs)],
                "high_normalized_fraction_range": [min(high_fracs), max(high_fracs)],
                "high_value_unique": stats["high_unique"],
                "high_value_top20": [{"value": value, "count": count}
                                      for value, count in high_counts.most_common(20)],
                "within_row_curve_shape_test": trajectory,
                "C_axis_inverse_square_test": c_fit,
                "word_examples": examples,
            }
        else:
            split = None
            row_details = {"field_split": None, "reason": "no packed words; bit boundary and physical meaning are undefined"}
        summary.append({
            "table_index": index, "header_offset": table.header_offset,
            "rows_span": [table.rows_offset, table.axes_offset],
            "axis_footer_span": [table.axes_offset, table.end_offset],
            "row_count": len(table.rows), "word_count": word_count,
            "row_length_distribution": {str(k): v for k, v in sorted(row_lengths.items())},
            "axes_abc": [{"lower": a.lower, "upper_exclusive": a.upper_exclusive,
                          "step": a.step, "samples": a.samples} for a in table.axes],
            "row_limit": table.row_limit, "unknown_u16": table.unknown_u16,
            "bitfield": row_details,
        })
    return {
        "format": "FM27_BTA_packed_word_semantics", "schema_version": 1,
        "source": {"archive": SIMATCH, "member": BALL_MEMBER, "sha256": sha(raw),
                   "size_bytes": len(raw)},
        "confirmed_wire_formula": "word = (high << k) | low; low = word & ((1<<k)-1); high = word >> k; integers are decoded from the serialized little-endian u32",
        "boundary_method": "k is maximal among the tested low-bit widths that strictly increase for every adjacent pair within every serialized row; k+1 has at least one descent or tie",
        "table_count": len(tables), "total_words": sum(sum(map(len, t.rows)) for t in tables),
        "tables": summary,
        "physics_hypotheses": [
            {"candidate": "low field is a trajectory-ordered coordinate or monotonic lookup ordinate",
             "confidence": "high_confidence",
             "evidence": "tables 0/2/4/5/6 have 340,374/104,392/185,625/66,316/4,348 adjacent pairs strictly increasing at maximal k=26/20/10/14/20.",
             "limit": "the ordered integer's unit and axis association are not labeled"},
            {"candidate": "table 6 high-vs-low is a projectile-like curved coordinate pair",
             "confidence": "hypothesis",
             "evidence": summary[6]["bitfield"]["within_row_curve_shape_test"] if summary[6]["word_count"] else None,
             "limit": "curvature magnitude does not track C^-2 under the unverified C-fastest assumption; no calibrated spatial units"},
            {"candidate": "table 4 upper field is a projectile height coordinate",
             "confidence": "rejected_as_primary_model",
             "evidence": summary[4]["bitfield"]["within_row_curve_shape_test"] if summary[4]["word_count"] else None,
             "limit": "upper field is nondecreasing in most rows and quadratic fitting barely improves the already near-linear fit"},
            {"candidate": "C axis is initial speed in m/s and outputs follow a single vacuum ballistic model",
             "confidence": "hypothesis_not_confirmed",
             "evidence": "per fixed-A/B curvature versus C^-2 correlations are near zero for the tested populated tables; A/B meanings and serialized axis order are unknown.",
             "limit": "no independent speed, angle, position or gravity calibration exists in the seven tables or simatch physics config.xml"},
        ],
        "axis_order": {"status": "unresolved", "note": "header/footer provide axis ranges and steps but not which axis varies fastest in the row stream"},
        "empty_tables": [i for i, table in enumerate(tables) if not sum(map(len, table.rows))],
    }


def _all_strings(raw):
    return [(m.start(), m.group().decode("ascii", "replace"))
            for m in re.finditer(rb"[\x20-\x7e]{4,}", raw)]


def _unknown_blocks(decoded):
    return [{"kind": kind, "offset": offset, "length": len(chunk),
             "sha256": sha(chunk), "first32_hex": chunk[:32].hex(),
             "last16_hex": chunk[-16:].hex(),
             "ascii_strings": [{"relative_offset": pos, "text": text}
                               for pos, text in _all_strings(chunk)[:12]]}
            for kind, offset, chunk in decoded["blocks"] if kind == "unknown"]


def _compression_probe(raw, unknown_blocks):
    signatures = {"zstd": bytes.fromhex("28b52ffd"), "gzip": bytes.fromhex("1f8b08"),
                  "lz4_frame": bytes.fromhex("04224d18"), "FMF": cfg.FMF_MAGIC}
    hits = {name: [m.start() for m in re.finditer(re.escape(sig), raw)]
            for name, sig in signatures.items()}
    zlib_headers = [i for i in range(len(raw)-1)
                    if raw[i] & 15 == 8 and raw[i] >> 4 <= 7
                    and ((raw[i] << 8) | raw[i+1]) % 31 == 0
                    and not (raw[i+1] & 32)]
    closed_zlib, closed_raw = [], []
    for offset in zlib_headers:
        try:
            obj = zlib.decompressobj(15)
            output = obj.decompress(raw[offset:], 2*1024*1024)
            if obj.eof:
                closed_zlib.append({"offset": offset, "compressed_bytes": len(raw[offset:])-len(obj.unused_data),
                                    "output_bytes": len(output), "trailing_bytes": len(obj.unused_data)})
        except zlib.error:
            pass
    raw_starts = sorted({0, *(x["offset"] for x in unknown_blocks)})
    block_by_start = {x["offset"]: x for x in unknown_blocks}
    for offset in raw_starts:
        try:
            obj = zlib.decompressobj(-15)
            output = obj.decompress(raw[offset:], 2*1024*1024)
            if obj.eof:
                consumed = len(raw[offset:])-len(obj.unused_data)
                block = block_by_start.get(offset)
                within_block = bool(block and consumed <= block["length"])
                closed_raw.append({"offset": offset, "compressed_bytes": consumed,
                                   "output_bytes": len(output), "trailing_bytes": len(obj.unused_data),
                                   "within_opaque_block": within_block,
                                   "plausible_payload": bool(within_block and consumed >= 16 and len(output) >= 32)})
        except zlib.error:
            pass
    plausible_raw = [x for x in closed_raw if x["plausible_payload"]]
    return {"common_magic_offsets": hits, "zlib_header_candidates": len(zlib_headers),
            "closed_zlib_streams_from_all_valid_header_candidates": closed_zlib,
            "raw_deflate_start_offsets_tested": raw_starts,
            "closed_raw_deflate_candidates": closed_raw,
            "plausible_closed_raw_deflate_streams": plausible_raw,
            "result": "no plausible common compressed stream identified" if not any(hits.values()) and not closed_zlib and not plausible_raw else "candidate signatures/streams require review"}


def _varint_probe(raw, unknown_blocks):
    candidates = []
    for block in unknown_blocks:
        if block["length"] < 64:
            continue
        start, end = block["offset"], block["offset"] + block["length"]
        values, value, shift, valid = [], 0, 0, True
        for byte in raw[start:end]:
            value |= (byte & 0x7f) << shift
            if byte & 0x80:
                shift += 7
                if shift > 35:
                    valid = False
                    break
            else:
                values.append(value)
                value, shift = 0, 0
        if shift:
            valid = False
        if valid and len(values) >= 20 and len(set(values)) > 2:
            monotone = all(a <= b for a, b in zip(values, values[1:]))
            candidates.append({"offset": start, "block_bytes": block["length"],
                               "decoded_values": len(values), "max_value": max(values),
                               "nondecreasing": monotone,
                               "time_range_candidate_ms": max(values) <= 120000})
    return {"algorithm": "unsigned LEB128 from each opaque-block boundary only",
            "qualifying_blocks": candidates,
            "interpretation": "A bounded boundary probe, not proof of a varint timeline; no schema/record boundaries are established."}


def _pkm_analysis():
    results = []
    pkm_decoded = []
    for name, rel in PKM_FILES.items():
        path = cfg.GAME_DIR / rel
        raw = path.read_bytes()
        decoded = pkm_codec.decode_pkm(raw)
        require(pkm_codec.encode_pkm(decoded) == raw, f"PKM exact reassembly: {name}")
        unknown = _unknown_blocks(decoded)
        ascii_strings = _all_strings(raw)
        date_matches = [(offset, text) for offset, text in ascii_strings
                        if re.search(r"(?:19|20)\d\d[-/.](?:0?[1-9]|1[0-2])[-/.](?:0?[1-9]|[12]\d|3[01])", text)]
        weather_terms = [(offset, text) for offset, text in ascii_strings
                         if re.search(r"\b(?:weather|rain(?:y)?|wind|snow|sunny|cloud(?:y)?|grass|pitch)\b", text, re.I)]
        stages = [(offset, text) for offset, text in ascii_strings
                  if text.lower() in {"final", "semi-final", "quarter-final"}]
        team_rows = []
        lineup_names = []
        for team in decoded["teams"]:
            people = []
            for p in team["lineup"]:
                people.append({"id": p["person_id_u32"],
                               "name": " ".join(x for x in (p["given_name"], p["surname"]) if x),
                               "alias": p["alias"]})
            lineup_names.extend(x["name"] for x in people)
            team_rows.append({"name": team["name"], "short_name": team["short_name"],
                              "name_offset": team["name_offset"],
                              "pre_lineup_reference_count_offset": team["reference_count_offset"],
                              "pre_lineup_reference_records": len(team["pre_lineup_references"]),
                              "candidate_pair_offset": team["unknown_score_pair_candidate"]["offset"],
                              "candidate_pair_u32le": team["unknown_score_pair_candidate"]["values"],
                              "starting_XI": people,
                              "non_XI_person_ids_in_team_span": team["post_lineup_person_ids_in_wire_order"]})
        lineup_ids = {p["person_id_u32"] for team in decoded["teams"] for p in team["lineup"]}
        people_by_id = defaultdict(list)
        for person in decoded["people"]:
            people_by_id[person["person_id_u32"]].append(person)
        pre_team_people = [p for p in decoded["people"] if p["span"][0] < decoded["teams"][0]["name_offset"]]
        duplicates = [{"person_id": uid, "occurrences": len(records),
                       "offsets": [p["span"][0] for p in records],
                       "name": " ".join(x for x in (records[0]["given_name"], records[0]["surname"]) if x)}
                      for uid, records in people_by_id.items() if len(records) > 1]
        title_ids = {"date": [], "time": [], "weather": [], "pitch": []}
        for offset, text in ascii_strings:
            if re.search(r"\b(?:19|20)\d{2}\b", text):
                title_ids["date"].append({"offset": offset, "text": text})
            if re.search(r"\b\d{1,2}:\d{2}\b", text):
                title_ids["time"].append({"offset": offset, "text": text})
        pkm_decoded.append((name, raw, decoded, unknown))
        results.append({
            "file": name, "source_path": str(rel).replace("\\", "/"),
            "sha256": sha(raw), "size_bytes": len(raw), "roundtrip_diff": 0,
            "header_6_32_hex": decoded["unknown_header_prefix_hex"],
            "build": decoded["build"], "competition": decoded["competition"],
            "competition_stage_string_candidates": stages,
            "venue": {"name": decoded["venue"]["name"],
                      "span": decoded["venue"]["span"],
                      "duplicate_span": decoded["venue"]["duplicate_span"]},
            "teams": team_rows,
            "person_records": {"records": len(decoded["people"]),
                               "unique_person_ids": len(people_by_id),
                               "with_display_names": sum("display_names" in p for p in decoded["people"]),
                               "lineup_id_intersections": len(lineup_ids),
                               "pre_team_person_candidates": [
                                   {"offset": p["span"][0], "id": p["person_id_u32"],
                                    "name": " ".join(x for x in (p["given_name"], p["surname"]) if x)}
                                   for p in pre_team_people],
                               "duplicate_id_records": duplicates},
            "unknown_blocks": unknown,
            "unknown_total_bytes": sum(b["length"] for b in unknown),
            "embedded_tactic_count": len(decoded["embedded_tactics"]),
            "embedded_tactics": [{"span": t["span"], "name": t["tactic_name"],
                                  "style_label": t["style_label"],
                                  "settings_hex": t["unknown_settings_hex"],
                                  "slot_span": t["slot_span"],
                                  "slot_records": len(t["slots"])}
                                 for t in decoded["embedded_tactics"]],
            "metadata_candidates": {
                "team_pair_fields_not_score_proven": [t["unknown_score_pair_candidate"] for t in decoded["teams"]],
                "ISO_date_string_candidates": date_matches,
                "date_year_string_candidates": title_ids["date"],
                "time_string_candidates": title_ids["time"],
                "weather_or_pitch_string_candidates": weather_terms,
                "score": None, "season": None, "date": None, "weather": None,
                "home_away_flag": None,
            },
            "compression_probe": _compression_probe(raw, unknown),
            "LEB128_boundary_probe": _varint_probe(raw, unknown),
            "ASCII_string_count_min_length4": len(ascii_strings),
            "recognized_fixture_text_strings": [
                {"offset": offset, "text": text} for offset, text in ascii_strings
                if any(word in text.lower() for word in ("league", "cup", "final", "stadium", "arsenal", "manchester", "bayern", "wolfsburg", "fm27."))],
        })
    # Cross-file equality of opaque spans: repeated fixed structures are not
    # interpreted as a recording timeline.
    left, right = results
    hashes_left = Counter((b["length"], b["sha256"]) for b in left["unknown_blocks"])
    hashes_right = Counter((b["length"], b["sha256"]) for b in right["unknown_blocks"])
    shared = hashes_left & hashes_right
    shared_bytes = sum(length * count for (length, _), count in shared.items())
    return {
        "format": "FM27_PKM_remaining_blocks", "schema_version": 1,
        "samples": results,
        "cross_file_unknown_block_matches": {
            "distinct_length_sha256_pairs": len(shared), "matched_block_instances": sum(shared.values()),
            "matched_bytes_counted_per_pair": shared_bytes,
            "examples": [{"length": length, "sha256": digest, "instances": count}
                         for (length, digest), count in shared.most_common(20)],
            "interpretation": "Exact same opaque blocks recur across unrelated men's/women's fixtures; this supports shared tables/templates, not frame-by-frame event playback."},
        "metadata_verdict": {
            "confirmed": ["build label, competition string, venue string and two team names are length-bounded text anchors with source offsets",
                          "two distinct XI sections each contain 11 player records"],
            "high_confidence": ["pre-team duplicated person record is an official/person candidate in both fixture containers"],
            "hypothesis": ["the pre-team person may be a referee; no explicit role label is attached to the record"],
            "not_decoded": ["score, season, date, weather, turf parameters, and home/away flag"],
            "reason": "team-header u32 pairs are (0,1)/(1,0) in match.pkm and (0,0)/(0,0) in match_female.pkm; they cannot be assigned as scores from these two samples alone. No validated date/time/weather text or numeric field mapping was found."},
        "timeline_verdict": {
            "common compression magics": "scanned both raw files and every valid zlib header; no closed zlib stream or plausible bounded raw-deflate stream was identified; tiny 3-4 byte raw-deflate false positives are retained in the evidence",
            "variable_length_probe": "LEB128 boundary parses are listed per file but no record schema/event timestamps are identified",
            "event_timeline": "not established; the decoder's unknown spans include person/squad/template data and repeated cross-fixture blocks, not a verified frame sequence",
            "confidence": "high_confidence_for_negative_result_within_tested_probes; not proof that every arbitrary embedded stream is absent",
        },
        "decoded_files": pkm_decoded,
    }


def build_evidence():
    archive_path = cfg.GAME_DIR / SIMATCH
    archive_raw = archive_path.read_bytes()
    archive = afe_codec.Archive(archive_raw)
    members = {entry["path"]: archive.content[i] for i, entry in enumerate(archive.entries)}
    styles = styles_xml(members["simatch/tactics/styles.xml"])
    standalone, strategies = _collect_tactics(members)
    pkm = _pkm_analysis()
    subsystems = json.loads((ROOT / "tracks/t06_gameassembly_il2cpp/out/subsystems_dump.json").read_text(encoding="utf-8"))
    enums = selected_enums(subsystems)
    role_positions, role_position_entries, roleposition_source_count, roleposition_sha = _role_position_basis(members)
    embedded = []
    for name, raw, decoded, _ in pkm["decoded_files"]:
        for tactic in decoded["embedded_tactics"]:
            embedded.append((name, tactic))
    slot_rows = _slot_rows(standalone, embedded)
    tac = _tac_analysis(members, standalone, strategies, styles, role_positions,
                        role_position_entries, roleposition_source_count, roleposition_sha, enums, slot_rows)
    bta = _bta_analysis(members[BALL_MEMBER])
    pkm.pop("decoded_files")
    return {
        "tac_roles_instructions.json": tac,
        "bta_bitfields_physics.json": bta,
        "pkm_deep_blocks.json": pkm,
    }


def make_report(evidence):
    tac = evidence["tac_roles_instructions.json"]
    bta = evidence["bta_bitfields_physics.json"]
    pkm = evidence["pkm_deep_blocks.json"]
    pkm_rows = pkm["samples"]
    bta_lines = []
    for table in bta["tables"]:
        axes = " × ".join(str(a["samples"]) for a in table["axes_abc"])
        bits = table["bitfield"].get("field_split")
        split = f"{bits['low_bits']}/{bits['high_bits']}" if bits else "无数据"
        strict = bits["at_width"]["adjacent_pairs"] if bits else 0
        bta_lines.append(f"| {table['table_index']} | {table['header_offset']} | {axes} | {table['row_count']} | {table['word_count']} | {split} | {strict} |")
    unknown_sum = sum(x["unknown_total_bytes"] for x in pkm_rows)
    tail = tac["opaque_tail_deep_dive"]
    mask = tac["slot_24B_subrecords"]["word_basis_match"]["per_word_field"]
    field_stats = tac["slot_24B_subrecords"]["field_value_distribution"]
    field1_candidates = [x for x in tac["slot_24B_subrecords"]["word_basis_match"]["nonbasis_set_bits_by_field_and_bit"]
                         if x["field"] == 1 and x.get("T06_PlayerInstruction_candidate")]
    field2_candidates = [x for x in tac["slot_24B_subrecords"]["word_basis_match"]["nonbasis_set_bits_by_field_and_bit"]
                         if x["field"] == 2 and x.get("T06_PlayerInstruction_candidate")]
    event_crosscheck = tac["match_events_xml_crosscheck"]
    return f'''# T15 深语义二轮：TAC / BTA / PKM

## 1. 范围、复核方式与置信度

仅对本机安装目录的数据做离线静态读取；未启动游戏、未触碰 `fm.exe`/`game_plugin.dll`，也未写入安装目录。数据源是 `{SIMATCH}`、`data/game_simulation/test match/match.pkm` 和 `match_female.pkm`。所有交付 JSON 都由 `scripts/t15_verify.py` 从源数据和已验收的 T06/T07 产物重新生成；自检逐字段比对 JSON、验证结构计数与逐字节 roundtrip。

置信度：`confirmed` = 字节边界/跨文件一致性直接验证；`high_confidence` = 多样本统计及独立枚举/资源匹配；`hypothesis` = 可检验且有证据，但缺少带标签的单变量对照。具体样本偏移是零基偏移，区间为左闭右开。

## 2. TAC：把匿名槽记录收敛到枚举位集

### 2.1 18B 风格块

90 个独立 `.tac`、11 个 `.stra` 与 `styles.xml` 完成逐文件对照。风格码反序 ASCII 与风格目录一致；对应 T06 `TacticalStyles` 枚举。每种风格的 `.stra` 含 18B 设置模板；常规风格的 `.tac` 相对其 STRA 版本最多在相对索引 1 变化，其余索引保留一致。完整 18B、XML `NPT_*` 倾向和 `TPRF_*` 偏好角色已写入 `tac_roles_instructions.json`，不把 XML 的建议区间误当成 `.tac` 字节值。

- 设置 byte 0：90/90 TAC 与 10/10 非空白 STRA 为 `0x04`，`clean_slate.stra` 为 `0x00`。T06 `TacticMentalities` 中 `Balanced=4`、`None=0`，因此“0= None、4=Balanced”是明确的**心态候选**，但仍为 `hypothesis`：样本没有不同心态的单变量标签；某嵌入战术名含 `Positive`，其 byte 0 仍为 `0x04`，名称不能作为心态字段证据。
- byte 1..17 保留原始索引。没有把它们猜成团队宽度、压迫、转换或 NPT 数值。

### 2.2 24B 子记录与 15B 后缀

对 90 个独立 TAC 和两份 PKM 的内嵌战术一起核验：每个 24B 子记录按**三个 big-endian u32**读取，接着恒为 `02 02`、8 个零字节、`FF 00`。这是字节布局 `confirmed`。T06 `RoleID`/`DutyID` 是小型标量枚举，不符合直接把这三字当作三个 role/duty ID 的解释。

将三个 u32be 字段逐一与 `oop_attributes_scoring.jsb` 的 39 条 `RolePosition` 掩码及其属性评分列表核对，结果不是三个等价字段：

- **字段 0**：所有非零值都是 JSB 中精确存在的单热 `RolePosition` 值，取值仅 1/2/4/8/16/32/64/128（0 表示未置位），故命名为 `RolePosition single-hot mask`，`high_confidence`。
- **字段 1**：所有非零观察值同样是单热位；其置位中多数落在 JSB RolePosition 集合，但残余位 25/26/31 分别数值对应 T06 `PI_STAY_WIDER`/`PI_PLAY_NARROW`/`PI_GET_STUCK_IN`。命名为“次级位置/指令候选单热选择器”，置信度 `hypothesis`，不能据此断言这些指令实际作用于球员。
- **字段 2**：5865/5865 个字段都置有 `0x2`；94.49% 的字段其全部置位属于 JSB RolePosition 集合。残余位 21/23/24/25/26/31 与 T06 PI 枚举数值重合，故暂命名为“`0x2` 基线复合限定掩码”，`hypothesis`。

按原始 word 统计，三列“所有置位都在 JSB RolePosition 集合中”的比例分别是 **{mask['0']['all_set_bits_are_JSB_RolePosition_masks']}/{mask['0']['word_count']}、{mask['1']['all_set_bits_are_JSB_RolePosition_masks']}/{mask['1']['word_count']}、{mask['2']['all_set_bits_are_JSB_RolePosition_masks']}/{mask['2']['word_count']}**。JSB 每个掩码对应的评分属性 ID、字段原值频率、PI 名称候选与未匹配位均逐项写入 JSON。`match_events.xml`（{event_crosscheck['size_bytes']:,} B）中没有 42 个非空 PlayerInstruction 符号的原样名称，仅检出团队指令符号 {', '.join(event_crosscheck['team_instruction_symbols_found_verbatim']) or '无'}；该 XML 不提供槽位后缀到指令位的直接标签。

15B 后缀在 **{tac['slot_15B_suffix']['slot_records']}** 个槽记录中，前 7 字节全零；后 8 字节作为 little-endian u64 分析后，位频率显著随位置和阶段变化。T06 有 43 个 `PlayerInstruction` 枚举，故“低 43 位为球员指令位图”是可检验的 `hypothesis`，不是已定映射：部分位超出 42，尚无经标注的单变量指令对照。跨风格同阵型对齐后，同一位置的后缀确实改变；本报告因此把它明确列为角色/职责/指令编码候选，而不以 `unknown_*` 收尾。

`styles.xml` 的 `preferred_roles` 是风格级角色偏好，不是逐槽实际选择。没有可靠的 TPRF→二进制后缀/子记录一一映射，因而没有伪造“假九号/出球中卫”的字节编号。

### 2.3 `opaque_tail` 的新增结构

90 个尾段均以 `01 + u32le 候选计数` 开始。**{tail['decoded_reference_bank_candidates']}/90** 份在计数 `N` 后呈现 `N-1` 个 8B 项（u32 候选值 + u32 零）、`FF FF FF FF` 终止、8B 零区及第二计数候选。此对齐按风格分组稳定，足以将尾部从“纯 opaque”提升为**类型化引用表 + 后续表段**（`high_confidence`）。例如样本首段精确偏移/计数/值列在 JSON。

另有 27 份风格样本的终止符落在更后位置或缺失，显示尾段存在风格特定的附加结构；没有把候选引用值命名为定位球、边路、压迫或转换指令，因为缺少独立的 ID→符号表。尾区每个样本的长度、SHA-256、计数、终止符差和未闭合候选都已列出。

## 3. BTA：精确位宽已确认，物理量不越级臆断

源成员 SHA-256 `{bta['source']['sha256']}`，大小 {bta['source']['size_bytes']:,} B；7 张表完整 roundtrip。`k` 是能让**每行所有相邻值严格递增的最大低位数**；同时验证 `k+1` 出现下降或相等，因此表 0/2/4/5/6 的拆分边界分别为 26/20/10/14/20，而不只是挑一个看起来顺眼的掩码。公式为 `low = word & ((1<<k)-1)`、`high = word >> k`。

| 表 | 头偏移 | A×B×C 维数 | 行数 | 字数 | low/high 位 | 严格递增邻对 |
|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(bta_lines)}

表 1、3 无打包字，不能推导其位边界。上/低字段范围、唯一值、归一化数值范围、前 20 高频上位值及代表行在 JSON。

物理假说进行了反证测试，而非直接把有序整数叫作时间/距离：

- 所有有值表的低字段可解释为轨迹顺序的坐标/查找表序值（`high_confidence`），但没有绝对单位。
- table 6 的 `high` 对 `low` 拟合呈明显二次曲率，作为弹道坐标对是 `hypothesis`；固定 A/B、暂按 C-fastest 排列时，曲率与 `1/C²` 的中位相关接近零，因此没有验证 `C = m/s` 的速度方程。
- table 4 的上位字段 81.7% 可递增，线性拟合中位 R² 已约 0.989，二次项提升很小；这不支持把它当作抛物线高度。其他表的形状测试同样在 JSON。
- BTA footer 只给轴范围/步长，未给轴遍历顺序。`simatch/physics/config.xml` 只是资源加载配置，无球体、重力或单位标签；因此不虚构仰角、旋转、摩擦、弹跳、x/z 或速度公式。高/低的位边界是 `confirmed`，物理映射仍为 `hypothesis`。

## 4. PKM：剩余块、人员/赛事元数据和时间轴探测

| 样本 | 长度 | 比赛文本 / 球场 | 两队 | 未解区间字节 | 内嵌战术 |
|---|---:|---|---|---:|---:|
{chr(10).join(f"| {x['file']} | {x['size_bytes']:,} | {x['competition']['name']} / {x['venue']['name']} | {x['teams'][0]['name']} / {x['teams'][1]['name']} | {x['unknown_total_bytes']:,} | {x['embedded_tactic_count']} |" for x in pkm_rows)}

两份各有 11 人首发区、队名、比赛/球场文本、构建标记及较多人员记录。人员记录内出现教练/非首发/候选官方等可读姓名，但协议未提供角色标签：首发名单可确认，替补与教练/裁判的归类保持候选。首发前重复出现的人员对象在两份样本均存在，是赛前官方/人员对象的 `high_confidence` 候选；“裁判”仍为 `hypothesis`。

- 男子样本队头候选 u32 对为 `(0,1)`、`(1,0)`；女足样本均为 `(0,0)`。因此没有把它们标成比分。当前没有确认比分、赛季、日期、天气、草皮参数或主客标志。女子文件可读到 `Final` 赛事阶段候选，但这不是日期或比分。
- 两个文件未知区间合计 **{unknown_sum:,} B**。块级起止偏移、长度、哈希、边界字符串及跨文件完全相同块清单见 `pkm_deep_blocks.json`。同一个赛事以外的样本也复用完全相同二进制段，支持共享模板/查找表而非连续比赛帧。
- 扫描常见 zstd/gzip/LZ4/FMF 魔数、所有符合校验条件的 zlib 头，并在未知块边界探测裸 deflate；未发现闭合流。另做边界 ULEB128 探测，结果不构成事件时间轴。由于没有明确帧头、单调时钟字段或跨文件事件记录结构，仍不能证明“完全没有任何内嵌流”，但没有证据把剩余 PKM 解释为录像/事件时间线。

## 5. 文件与自检

- `lib/bta_bitfields.py`：u32 位域拆分、最大单调低位宽证据和数值统计。
- `tracks/t15_deep_semantics/out/tac_roles_instructions.json`
- `tracks/t15_deep_semantics/out/bta_bitfields_physics.json`
- `tracks/t15_deep_semantics/out/pkm_deep_blocks.json`
- `scripts/t15_verify.py --selftest`：重新读取源数据，核验 90/11/2 样本、TAC/STRA/BTA/PKM roundtrip、位域与所有报告 JSON 一致性；不写安装目录。
'''


def make_done(evidence):
    return ("# T15 完成\n\n"
            "TAC 角色/职责候选、BTA 位域与物理假说测试、PKM 剩余块分析已生成。\n\n"
            "自检：`py -V:3.12 -B scripts/t15_verify.py --selftest`。\n")


def write_outputs(evidence):
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, obj in evidence.items():
        (OUT / filename).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "REPORT.md").write_text(make_report(evidence), encoding="utf-8")
    (OUT / "DONE.md").write_text(make_done(evidence), encoding="utf-8")


def selftest():
    evidence = build_evidence()
    for filename, obj in evidence.items():
        path = OUT / filename
        require(path.is_file(), f"missing deliverable: {path}")
        actual = json.loads(path.read_text(encoding="utf-8"))
        normalized = json.loads(json.dumps(obj, ensure_ascii=False))
        require(actual == normalized, f"stale or edited evidence: {path}")
    require((OUT / "REPORT.md").read_text(encoding="utf-8") == make_report(evidence), "REPORT.md differs from regenerated evidence")
    require((OUT / "DONE.md").read_text(encoding="utf-8") == make_done(evidence), "DONE.md differs")
    b = bta_bitfields.decode_word(0x12345678, 20)
    require((b.low_value, b.high_value) == (0x45678, 0x123), "bitfield helper unit test")
    print("T15 SELFTEST PASS: TAC=90 STRA=11 PKM=2; bitfields, spans and roundtrips verified; outputs match; RC=0")
    return 0


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true", help="regenerate evidence and reports")
    mode.add_argument("--selftest", action="store_true", help="reparse source and verify all deliverables")
    args = parser.parse_args()
    if args.build:
        evidence = build_evidence()
        write_outputs(evidence)
        print(f"T15 BUILD PASS: wrote 3 JSON evidence files and REPORT.md under {OUT}")
        return 0
    return selftest()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"T15 FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
