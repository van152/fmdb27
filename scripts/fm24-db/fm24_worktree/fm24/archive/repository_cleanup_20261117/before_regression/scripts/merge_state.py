#!/usr/bin/env python3
"""Deterministic candidate overlay for decoded FM24 editor-data DBCs.

This models db_changes operations, not the game's base database.  Archive order
is explicit input (or the documented candidate default); only the narrowly
identified scalar/item rules below are materialized.  Unresolved repeated keys
remain ordered operation streams rather than being silently collapsed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DECODED = ROOT / "reports" / "editor_fmf" / "dbc_decoded"
WORLD_SERIES = [
    "世界0.25.json",
    "世界0.25a.json",
    "世界0.26.json",
    "世界0.26.1.json",
    "世界0.26.2-test.json",
    "世界0.26.2.json",
    "世界0.3.json",
    "世界0.3.1.json",
    "世界0.3.2.json",
]
STANDALONE = [
    "中国入欧洲.json",
    "英格兰入欧+无劳工证+12-5.json",
    "工农杯.json",
]
DEFAULT_FILES = WORLD_SERIES + STANDALONE


def inside_root(path: Path) -> bool:
    try:
        path.resolve().relative_to(ROOT)
        return True
    except ValueError:
        return False


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def field_name(field: dict[str, Any]) -> str | None:
    return field.get("field_code_reversed_candidate") or field.get("field_code_raw")


def field_map(node: Any) -> dict[str, Any]:
    if not isinstance(node, dict):
        return {}
    result: dict[str, Any] = {}
    for field in node.get("fields", []):
        name = field_name(field)
        if name:
            result[name] = field.get("value")
    return result


def scalar(node: Any) -> Any:
    return node.get("value") if isinstance(node, dict) else None


def semantic_value(node: Any) -> Any:
    """Retain wire types and ordered nested values; discard decoder offsets."""
    if not isinstance(node, dict):
        if isinstance(node, list):
            return [semantic_value(item) for item in node]
        return node
    wire = node.get("wire_type")
    if wire == "0x0a" or "fields" in node:
        return {
            "wire_type": wire,
            "fields": [
                {"code": field_name(field), "value": semantic_value(field.get("value"))}
                for field in node.get("fields", [])
            ],
        }
    if wire == "0x0b" or "items" in node:
        return {"wire_type": wire, "items": [semantic_value(item) for item in node.get("items", [])]}
    if "raw_hex" in node:
        return {"wire_type": wire, "raw_hex": node["raw_hex"]}
    if "value" in node:
        return {"wire_type": wire, "value": semantic_value(node["value"])}
    ignored = {"offset", "index", "field_count", "item_count", "byte_length"}
    return {key: semantic_value(value) for key, value in sorted(node.items()) if key not in ignored}


def fourcc(value: Any) -> str:
    try:
        raw = int(value).to_bytes(4, "big", signed=False)
        text = raw.decode("latin-1")
        return text if all(32 <= ord(char) < 127 for char in text) else f"0x{int(value):08x}"
    except (OverflowError, TypeError, ValueError):
        return str(value)


def nested_fields(node: Any, *path: str) -> dict[str, Any]:
    current = node
    for part in path:
        current = field_map(current).get(part)
    return field_map(current)


def _values_from_nodes(nodes: list[Any]) -> list[Any] | None:
    # A decoded null value is a present field; only a missing field is invalid.
    if any(node is None for node in nodes):
        return None
    return [scalar(node) for node in nodes]


def item_identity(key: tuple[int, int, int], new_value: Any) -> tuple[str, tuple[Any, ...]] | None:
    """Observed inner identity candidates for repeated/list-like outer keys."""
    dtty, _duni, prty = key
    property_name = fourcc(prty)
    nwvl = field_map(new_value)
    olvl = field_map(nwvl.get("olvl"))
    valu = field_map(nwvl.get("valu"))

    if dtty == 21 and property_name == "Ssds":
        packed = _values_from_nodes([valu.get("indx")])
        return ("valu.indx", tuple(packed)) if packed is not None else None
    if dtty == 10 and property_name == "Nntp":
        nati = field_map(olvl.get("nati"))
        packed = _values_from_nodes([nwvl.get("id"), nati.get("Nnat")])
        return ("nwvl.id+olvl.nati.Nnat", tuple(packed)) if packed is not None else None
    if dtty == 10 and property_name == "Ntxr":
        packed = _values_from_nodes([
            nwvl.get("id"), olvl.get("lowa"), olvl.get("uppa"), olvl.get("year"),
            olvl.get("ppty"), olvl.get("txty"), olvl.get("leve"),
        ])
        return ("nwvl.id+olvl.interval", tuple(packed)) if packed is not None else None
    if dtty == 55 and property_name == "ADDR":
        packed = _values_from_nodes([nwvl.get("dtty"), nwvl.get("dcty"), nwvl.get("duni")])
        return ("nwvl.dtty+dcty+duni", tuple(packed)) if packed is not None else None
    if dtty == 0 and property_name == "COPY":
        packed = _values_from_nodes([nwvl.get("dtty"), nwvl.get("dcty"), nwvl.get("duni")])
        return ("nwvl.dtty+dcty+duni", tuple(packed)) if packed is not None else None
    if dtty == 25 and property_name == "ctms":
        packed = _values_from_nodes([
            field_map(valu.get("nwvl")).get("Ttea"),
            field_map(valu.get("odvl")).get("Ttea"),
        ])
        return ("valu.nwvl.Ttea+odvl.Ttea", tuple(packed)) if packed is not None else None
    return None


def record_has_children(value: Any) -> bool:
    return isinstance(value, dict) and ("fields" in value or "items" in value or value.get("wire_type") in ("0x0a", "0x0b"))


def rule_for_group(key: tuple[int, int, int], rows: list[dict[str, Any]]) -> dict[str, Any]:
    dtty, _duni, prty = key
    prop = fourcc(prty)
    ids = [item_identity(key, row["raw_new_value"]) for row in rows]
    present = [identity for identity in ids if identity is not None]
    distinct = len({(identity[0], canonical_json(identity[1])) for identity in present})
    identity_collisions = len(present) - distinct

    if dtty == 21 and prop == "Ssds":
        rule_id = "INDEXED_CHILD"
        description = "Each new_value.valu is a nested Ssds child snapshot; indx is unique within the outer key (observed 1,3,5,7). Merge at child-slot identity, not whole outer group."
    elif dtty == 10 and prop == "Nntp":
        rule_id = "NESTED_CHILD_SEQUENCE"
        description = "Rows identify nested items by nwvl.id + olvl.nati.Nnat; repeated identity is a sequential update. Keep distinct items and let the later row win only for that child."
    elif dtty == 10 and prop == "Ntxr":
        rule_id = "RANGE_CHILD_SEQUENCE"
        description = "Rows identify interval children by nwvl.id + olvl range/type fields; repeated identity is a sequential update (old perc=45 -> new 90 -> next old 90 -> new 99)."
    elif dtty == 55 and prop == "ADDR":
        rule_id = "RELATION_SET_APPEND"
        description = "nwvl carries a relation target (dtty,dcty,duni); observed targets are unique. Preserve/append relation rows by target identity, not whole-key LWW."
    elif dtty == 0 and prop == "COPY":
        rule_id = "COPY_TARGET_SET"
        description = "Each nwvl is a distinct copy target triple (dtty,dcty,duni); preserve all three operations in file order."
    elif dtty == 25 and prop == "ctms":
        rule_id = "OLD_NEW_PAIR_SET"
        description = "Each row carries a distinct old/new Ttea pair; preserve pair operations in order."
    elif all(not record_has_children(row["raw_new_value"]) for row in rows):
        rule_id = "SCALAR_SEQUENCE_LWW"
        description = "Repeated scalar writes have no nested item key; candidate replay is record-order last-write-wins for this scalar outer key."
    else:
        rule_id = "ORDERED_EXCEPTION"
        description = "No stable child identity was recovered; preserve every operation in source record order and do not collapse the group."

    identity_status = "not_applicable"
    if ids and all(identity is not None for identity in ids):
        identity_status = "unique" if identity_collisions == 0 else "has_repeated_child_identity"
    elif present:
        identity_status = "partially_missing"
    else:
        identity_status = "unavailable"
    return {
        "rule_id": rule_id,
        "candidate_rule": description,
        "identity_field": present[0][0] if present else None,
        "identity_status": identity_status,
        "candidate_child_identity_count": distinct,
        "rows_without_candidate_identity": len(rows) - len(present),
        "extra_rows_on_repeated_child_identity": identity_collisions,
    }


def flatten_paths(node: Any, prefix: str = "") -> dict[str, list[Any]]:
    result: dict[str, list[Any]] = defaultdict(list)
    if not isinstance(node, dict):
        result[prefix or "$"].append(node)
        return result
    if node.get("wire_type") == "0x0a" or "fields" in node:
        for field in node.get("fields", []):
            name = field_name(field) or "?"
            path = f"{prefix}.{name}" if prefix else name
            for nested_path, values in flatten_paths(field.get("value"), path).items():
                result[nested_path].extend(values)
    elif node.get("wire_type") == "0x0b" or "items" in node:
        for index, item in enumerate(node.get("items", [])):
            path = f"{prefix}[{index}]"
            for nested_path, values in flatten_paths(item, path).items():
                result[nested_path].extend(values)
    else:
        result[prefix or "$"].append({"wire_type": node.get("wire_type"), "value": node.get("value")})
    return result


def summarize_field_variation(rows: list[dict[str, Any]]) -> dict[str, Any]:
    values_by_path: dict[str, list[Any]] = defaultdict(list)
    for row in rows:
        for path, values in flatten_paths(row["raw_new_value"]).items():
            values_by_path[path].extend(values)
    summary = {}
    for path, values in sorted(values_by_path.items()):
        unique: dict[str, Any] = {}
        for value in values:
            encoded = canonical_json(semantic_value(value) if isinstance(value, dict) else value)
            unique.setdefault(encoded, value)
        examples = [semantic_value(value) if isinstance(value, dict) else value for value in list(unique.values())[:4]]
        summary[path] = {"value_observations": len(values), "distinct_values": len(unique), "examples": examples}
    return summary


def load_archive(path: Path, archive_order_index: int) -> dict[str, Any]:
    if not inside_root(path):
        raise ValueError(f"Input must be inside the workspace: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = (data.get("db_changes_table") or {}).get("records") or []
    by_key: dict[tuple[int, int, int], list[dict[str, Any]]] = defaultdict(list)
    missing = 0
    for fallback_index, row in enumerate(rows):
        fields = field_map(row)
        key_values = tuple(scalar(fields.get(name)) for name in ("dtty", "duni", "prty"))
        if len(key_values) != 3 or any(not isinstance(value, int) for value in key_values):
            missing += 1
            continue
        key = (key_values[0], key_values[1], key_values[2])
        new_value = fields.get("nwvl")
        semantic = semantic_value(new_value)
        item = {
            "archive": path.stem,
            "archive_order_index": archive_order_index,
            "record_index": row.get("index", fallback_index),
            "outer_key": key,
            "raw_new_value": new_value,
            "new_value": semantic,
            "new_value_sha256": digest(semantic),
            "inner_identity": item_identity(key, new_value),
        }
        by_key[key].append(item)
    return {
        "path": path,
        "name": path.stem,
        "record_count": len(rows),
        "missing_identity_fields": missing,
        "by_key": dict(by_key),
    }


def key_object(key: tuple[int, int, int]) -> dict[str, Any]:
    return {"dtty": key[0], "duni": key[1], "prty": key[2], "prty_fourcc_candidate": fourcc(key[2])}


def sequence_values(archive: dict[str, Any], key: tuple[int, int, int]) -> list[Any]:
    return [item["new_value"] for item in archive["by_key"].get(key, [])]


def sequence_hash(archive: dict[str, Any], key: tuple[int, int, int]) -> str:
    return digest(sequence_values(archive, key))


def summarize_archive(archive: dict[str, Any]) -> dict[str, Any]:
    duplicate = {key: rows for key, rows in archive["by_key"].items() if len(rows) > 1}
    record_counts = Counter(str(row["outer_key"][0]) for rows in archive["by_key"].values() for row in rows)
    return {
        "archive": archive["name"],
        "dbc_record_count": archive["record_count"],
        "keyed_record_count": sum(len(rows) for rows in archive["by_key"].values()),
        "unique_outer_keys": len(archive["by_key"]),
        "repeated_outer_key_groups": len(duplicate),
        "extra_rows_in_repeated_groups": sum(len(rows) - 1 for rows in duplicate.values()),
        "missing_identity_fields": archive["missing_identity_fields"],
        "record_count_by_dtty": dict(sorted(record_counts.items())),
    }


def merge_state(archives: list[dict[str, Any]], embed_values: bool) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    appearances: dict[tuple[int, int, int], list[dict[str, Any]]] = defaultdict(list)
    per_archive_rows: dict[tuple[int, int, int], dict[str, list[dict[str, Any]]]] = defaultdict(dict)
    for archive in archives:
        for key, rows in archive["by_key"].items():
            appearances[key].extend(rows)
            per_archive_rows[key][archive["name"]] = rows

    states: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    for key in sorted(appearances):
        occurrences = appearances[key]
        by_archive = per_archive_rows[key]
        duplicate_in_any_source = any(len(rows) > 1 for rows in by_archive.values())
        identity_rows = [row for row in occurrences if row["inner_identity"] is not None]
        all_rows_have_identity = len(identity_rows) == len(occurrences)
        all_scalar = all(not record_has_children(row["raw_new_value"]) for row in occurrences)

        if not duplicate_in_any_source and all(len(rows) == 1 for rows in by_archive.values()):
            resolution = "singleton_lww_candidate"
            selected = occurrences[-1]
            final = {"winner": _occurrence_ref(selected, embed_values)}
        elif all_scalar:
            resolution = "scalar_sequence_lww_candidate"
            selected = occurrences[-1]
            final = {"winner": _occurrence_ref(selected, embed_values), "intra_archive_order_is_significant": True}
        elif all_rows_have_identity:
            resolution = "child_identity_lww_candidate"
            item_state: dict[str, dict[str, Any]] = {}
            item_order: list[str] = []
            for row in occurrences:
                identity_name, identity_value = row["inner_identity"]
                identity_key = canonical_json([identity_name, identity_value])
                if identity_key not in item_state:
                    item_order.append(identity_key)
                item_state[identity_key] = {
                    "identity_field": identity_name,
                    "identity": identity_value,
                    "final_occurrence": _occurrence_ref(row, embed_values),
                    "source_order": row["archive_order_index"],
                }
            final = {"items": [item_state[item_key] for item_key in item_order], "absence_is_noop_assumption": True}
        else:
            resolution = "ordered_operations_preserved"
            final = {"operations": [_occurrence_ref(row, embed_values) for row in occurrences]}

        state = {
            **key_object(key),
            "resolution": resolution,
            "source_archives": list(by_archive),
            "occurrence_count": len(occurrences),
            "occurrences": [_occurrence_ref(row, False) for row in occurrences],
            "candidate_final_state": final,
        }
        states.append(state)

        if len(by_archive) > 1:
            hashes = {name: sequence_hash(next(a for a in archives if a["name"] == name), key) for name in by_archive}
            if len(set(hashes.values())) > 1:
                conflicts.append({
                    **key_object(key),
                    "archives": list(by_archive),
                    "occurrence_counts": {name: len(by_archive[name]) for name in by_archive},
                    "ordered_new_value_sequence_sha256": hashes,
                    "candidate_resolution": resolution,
                    "candidate_source": occurrences[-1]["archive"],
                })
    return states, conflicts


def _occurrence_ref(row: dict[str, Any], embed_value: bool) -> dict[str, Any]:
    result = {
        "archive": row["archive"],
        "record_index": row["record_index"],
        "new_value_sha256": row["new_value_sha256"],
    }
    if row["inner_identity"] is not None:
        result["inner_identity"] = {"field": row["inner_identity"][0], "value": row["inner_identity"][1]}
    if embed_value:
        result["new_value"] = row["new_value"]
    return result


def candidate_value_signature(states: list[dict[str, Any]]) -> dict[tuple[int, int, int], Any]:
    signatures = {}
    for state in states:
        key = (state["dtty"], state["duni"], state["prty"])
        final = state["candidate_final_state"]
        if "winner" in final:
            value = ("winner", final["winner"]["new_value_sha256"])
        elif "items" in final:
            value = ("items", tuple(
                (canonical_json(item["identity"]), item["final_occurrence"]["new_value_sha256"])
                for item in final["items"]
            ))
        else:
            value = ("operations", tuple(item["new_value_sha256"] for item in final.get("operations", [])))
        signatures[key] = (state["resolution"], value)
    return signatures


def compare_order_hypotheses(archives: list[dict[str, Any]], states: list[dict[str, Any]]) -> dict[str, Any] | None:
    expected = {Path(name).stem for name in DEFAULT_FILES}
    present = {archive["name"] for archive in archives}
    if present != expected:
        return None
    rank = {Path(name).stem: index for index, name in enumerate(DEFAULT_FILES)}
    alternate = sorted(archives, key=lambda archive: rank[archive["name"]])
    alternate_states, _ = merge_state(alternate, False)
    left = candidate_value_signature(states)
    right = candidate_value_signature(alternate_states)
    different = [key for key in left if left[key] != right.get(key)]
    return {
        "comparison": "current input order vs world-version-chain + standalone order",
        "keys_compared": len(left),
        "candidate_value_differences": len(different),
        "sample_different_keys": [key_object(key) for key in different[:20]],
        "interpretation": "agreement is sample-specific candidate insensitivity, not proof of runtime load order",
    }


def pairwise_matrix(archives: list[dict[str, Any]]) -> list[dict[str, Any]]:
    matrix = []
    for index, left in enumerate(archives):
        for right in archives[index + 1:]:
            left_keys = set(left["by_key"])
            right_keys = set(right["by_key"])
            shared = left_keys & right_keys
            changed = sum(sequence_values(left, key) != sequence_values(right, key) for key in shared)
            matrix.append({
                "left": left["name"], "right": right["name"],
                "shared_outer_keys": len(shared),
                "same_ordered_new_value_sequence": len(shared) - changed,
                "different_ordered_new_value_sequence": changed,
                "left_only_keys": len(left_keys - right_keys),
                "right_only_keys": len(right_keys - left_keys),
            })
    return matrix


def duplicate_history(world_archives: list[dict[str, Any]]) -> dict[str, Any]:
    if not world_archives:
        return {"status": "world-series inputs not present", "groups": []}
    latest = next((archive for archive in reversed(world_archives) if archive["name"] == "世界0.3.2"), world_archives[-1])
    final_duplicates = {key: rows for key, rows in latest["by_key"].items() if len(rows) > 1}
    groups = []
    rule_summary = Counter()
    for key, final_rows in sorted(final_duplicates.items()):
        rule = rule_for_group(key, final_rows)
        rule_summary[rule["rule_id"]] += 1
        field_variation = summarize_field_variation(final_rows)
        identity_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in final_rows:
            if row["inner_identity"] is not None:
                identity_groups[canonical_json([row["inner_identity"][0], row["inner_identity"][1]])].append(row)
        repeated_inner = []
        for identity, inner_rows in identity_groups.items():
            if len(inner_rows) < 2:
                continue
            first_nwvl = field_map(inner_rows[0]["raw_new_value"])
            id_code = fourcc(scalar(first_nwvl.get("id")))
            second_old = field_map(field_map(inner_rows[1]["raw_new_value"]).get("olvl"))
            prior_new = scalar(first_nwvl.get("valu"))
            next_old = scalar(second_old.get(id_code)) if id_code != str(scalar(first_nwvl.get("id"))) else None
            repeated_inner.append({
                "identity": json.loads(identity),
                "record_indices": [row["record_index"] for row in inner_rows],
                "new_values": [scalar(field_map(row["raw_new_value"]).get("valu")) for row in inner_rows],
                "first_field_id_fourcc": id_code,
                "previous_new_equals_next_old_value": prior_new == next_old,
                "next_old_value": next_old,
            })

        history = []
        previous_present: dict[str, Any] | None = None
        for archive in world_archives:
            rows = archive["by_key"].get(key, [])
            if not rows:
                history.append({"archive": archive["name"], "present": False})
                continue
            current_hash = sequence_hash(archive, key)
            history.append({
                "archive": archive["name"], "present": True,
                "record_count": len(rows),
                "record_indices": [row["record_index"] for row in rows],
                "ordered_new_value_sequence_sha256": current_hash,
                "same_sequence_as_previous_present_archive": current_hash == previous_present["hash"] if previous_present else None,
                "inner_identity_count": len({
                    (row["inner_identity"][0], canonical_json(row["inner_identity"][1]))
                    for row in rows if row["inner_identity"] is not None
                }),
            })
            previous_present = {"hash": current_hash}

        groups.append({
            **key_object(key),
            "final_archive_record_count": len(final_rows),
            "record_indices_in_source_order": [row["record_index"] for row in final_rows],
            "record_index_span": [final_rows[0]["record_index"], final_rows[-1]["record_index"]],
            "indices_are_contiguous": all(
                final_rows[i]["record_index"] + 1 == final_rows[i + 1]["record_index"]
                for i in range(len(final_rows) - 1)
            ),
            **rule,
            "distinct_full_new_value_payloads": len({row["new_value_sha256"] for row in final_rows}),
            "field_difference_pattern": field_variation,
            "repeated_inner_identity_sequences": repeated_inner,
            "version_history": history,
        })
    transition_summary = []
    for left, right in zip(world_archives, world_archives[1:]):
        left_duplicates = {key for key, rows in left["by_key"].items() if len(rows) > 1}
        right_duplicates = {key for key, rows in right["by_key"].items() if len(rows) > 1}
        transition_summary.append({
            "from": left["name"], "to": right["name"],
            "repeated_key_groups_from": len(left_duplicates),
            "repeated_key_groups_to": len(right_duplicates),
            "added_repeated_groups": len(right_duplicates - left_duplicates),
            "removed_repeated_groups": len(left_duplicates - right_duplicates),
            "extra_rows_from": sum(len(rows) - 1 for rows in left["by_key"].values() if len(rows) > 1),
            "extra_rows_to": sum(len(rows) - 1 for rows in right["by_key"].values() if len(rows) > 1),
        })
    return {
        "latest_archive_analyzed": latest["name"],
        "group_count": len(groups),
        "all_groups_have_a_candidate_rule_or_exception": all(group["rule_id"] for group in groups),
        "rule_counts": dict(sorted(rule_summary.items())),
        "transitions": transition_summary,
        "groups": groups,
    }


def make_manual_samples(archives: list[dict[str, Any]], state_by_key: dict[tuple[int, int, int], dict[str, Any]], duplicate_report: dict[str, Any]) -> list[dict[str, Any]]:
    by_name = {archive["name"]: archive for archive in archives}
    appearances: dict[tuple[int, int, int], dict[str, list[dict[str, Any]]]] = defaultdict(dict)
    for archive in archives:
        for key, rows in archive["by_key"].items():
            appearances[key][archive["name"]] = rows
    samples = []
    for key in sorted(appearances):
        by_archive = appearances[key]
        if len(by_archive) < 2 or any(len(rows) != 1 for rows in by_archive.values()):
            continue
        if len({rows[0]["new_value_sha256"] for rows in by_archive.values()}) < 2:
            continue
        state = state_by_key.get(key)
        if not state or state["resolution"] != "singleton_lww_candidate":
            continue
        winner = state["candidate_final_state"]["winner"]
        row = by_name[winner["archive"]]["by_key"][key][0]
        samples.append({
            "sample_type": "singleton_cross_archive_last_source_candidate",
            **key_object(key),
            "source_archive": row["archive"],
            "source_record_index": row["record_index"],
            "final_new_value_sha256": row["new_value_sha256"],
            "final_new_value": row["new_value"],
            "matches_selected_source_payload": row["new_value_sha256"] == winner["new_value_sha256"],
        })
        if len(samples) == 20:
            break

    group_lookup = {tuple((group["dtty"], group["duni"], group["prty"])): group for group in duplicate_report.get("groups", [])}
    ssds_keys = [key for key, group in sorted(group_lookup.items()) if group["prty_fourcc_candidate"] == "Ssds"]
    for key in ssds_keys[:10]:
        state = state_by_key.get(key)
        if not state or state["resolution"] != "child_identity_lww_candidate":
            continue
        slots = []
        for item in state["candidate_final_state"]["items"]:
            ref = item["final_occurrence"]
            archive = by_name[ref["archive"]]
            row = next(row for row in archive["by_key"][key] if row["record_index"] == ref["record_index"])
            child = field_map(row["raw_new_value"])
            values = field_map(child.get("valu"))
            slots.append({
                "indx": scalar(values.get("indx")),
                "source_archive": row["archive"],
                "source_record_index": row["record_index"],
                "exis": scalar(values.get("exis")),
                "capc": scalar(values.get("capc")),
                "seat": scalar(values.get("seat")),
                "new_value_sha256": row["new_value_sha256"],
                "matches_selected_source_payload": row["new_value_sha256"] == ref["new_value_sha256"],
            })
        samples.append({
            "sample_type": "indexed_repeated_group_child_identity_candidate",
            **key_object(key),
            "source_archives": state["source_archives"],
            "child_slots": slots,
            "all_child_payloads_match_selected_source_rows": all(slot["matches_selected_source_payload"] for slot in slots),
        })
        if len(samples) >= 30:
            break
    return samples


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", help="dbc_decoded JSONs; positional order is the candidate archive order")
    parser.add_argument("--sort", choices=("explicit", "filename"), default="explicit", help="explicit preserves input order; filename sorts basenames ordinally (candidate only)")
    parser.add_argument("--output", default="reports/merge_state_results.json", help="workspace-relative result JSON")
    parser.add_argument("--embed-values", action="store_true", help="embed every operation value (large); default stores replayable source references + hashes")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_paths = [Path(value) for value in args.files] if args.files else [DECODED / name for name in DEFAULT_FILES]
    normalized_paths = []
    for path in input_paths:
        path = path if path.is_absolute() else ROOT / path
        resolved = path.resolve()
        if not inside_root(resolved):
            raise SystemExit(f"input outside workspace refused: {resolved}")
        if not resolved.is_file():
            raise SystemExit(f"input not found: {resolved}")
        normalized_paths.append(resolved)
    if args.sort == "filename":
        normalized_paths.sort(key=lambda path: path.name.casefold())
    output_path = Path(args.output)
    output_path = output_path if output_path.is_absolute() else ROOT / output_path
    output_path = output_path.resolve()
    if not inside_root(output_path):
        raise SystemExit(f"output outside workspace refused: {output_path}")

    archives = [load_archive(path, index) for index, path in enumerate(normalized_paths)]
    states, conflicts = merge_state(archives, args.embed_values)
    state_by_key = {
        (state["dtty"], state["duni"], state["prty"]): state
        for state in states
    }
    world_archives = [archive for archive in archives if archive["name"] in {Path(name).stem for name in WORLD_SERIES}]
    # The world history is always reported in version-chain order, independently
    # of the caller's candidate runtime order.
    world_rank = {Path(name).stem: index for index, name in enumerate(WORLD_SERIES)}
    world_archives.sort(key=lambda archive: world_rank[archive["name"]])
    duplicate_report = duplicate_history(world_archives)
    manual_samples = make_manual_samples(archives, state_by_key, duplicate_report)

    pairwise = pairwise_matrix(archives)
    order_sensitivity = compare_order_hypotheses(archives, states)
    keyed_rows = sum(archive["record_count"] - archive["missing_identity_fields"] for archive in archives)
    output = {
        "schema": "fm24.merge_state.v2",
        "algorithm": {
            "outer_key": ["dtty", "duni", "prty"],
            "archive_order": [archive["name"] for archive in archives],
            "order_policy": "caller order or filename candidate; neither is asserted to be the game's final request order",
            "absence_policy": "no-op; absence from a later archive does not delete a prior key/item",
            "singleton_policy": "last source occurrence in explicit order is a candidate winner",
            "repeated_policy": "merge by observed inner identity where the extractor is stable and unique; collapse only repeated scalar writes; otherwise preserve ordered operations",
            "field_policy": "child identity defines the supported grain; full new_value row is kept at that grain. Field-wise application to the base database is not inferred from DBC snapshots alone.",
            "reference_policy": "source archive + record_index + semantic hash reconstructs each operation from the input JSON; --embed-values embeds payloads",
        },
        "archive_summaries": [summarize_archive(archive) for archive in archives],
        "totals": {
            "archives_processed": len(archives),
            "dbc_rows": sum(archive["record_count"] for archive in archives),
            "keyed_rows": keyed_rows,
            "missing_outer_identity_rows": sum(archive["missing_identity_fields"] for archive in archives),
            "merged_outer_keys": len(states),
            "cross_archive_conflict_keys": len(conflicts),
            "duplicate_group_count_in_latest_world_archive": duplicate_report.get("group_count", 0),
            "manual_audit_sample_count": len(manual_samples),
            "manual_audit_indexed_groups": sum(sample["sample_type"] == "indexed_repeated_group_child_identity_candidate" for sample in manual_samples),
        },
        "order_sensitivity_check": order_sensitivity,
        "merge_state": states,
        "conflict_report": conflicts,
        "pairwise_conflict_matrix": pairwise,
        "duplicate_group_analysis": duplicate_report,
        "manual_audit_samples": manual_samples,
        "limitations": [
            "This is a deterministic candidate operation overlay, not an observed runtime database state.",
            "The IDA chain confirms editor-data DBC requests and a Win32 directory enumerator; the concrete OS enumeration order is not guaranteed by FindFirstFileExW's API contract.",
            "The 16-byte ordered-map key is static-code evidence but its mapping to user archive filenames is not fully recovered; see MULTI_FILE_SEMANTICS_V2.md.",
        ],
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "output": str(output_path),
        "archives": len(archives),
        "keys": len(states),
        "cross_archive_conflicts": len(conflicts),
        "world_duplicate_groups": duplicate_report.get("group_count", 0),
        "manual_samples": len(manual_samples),
        "manual_indexed_groups": output["totals"]["manual_audit_indexed_groups"],
        "duplicate_rule_counts": duplicate_report.get("rule_counts", {}),
    }, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
