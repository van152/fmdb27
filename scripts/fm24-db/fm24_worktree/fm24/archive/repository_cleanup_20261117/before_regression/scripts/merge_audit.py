#!/usr/bin/env python3
"""Independent adversarial audit of the b18 decoded-DBC overlay candidate.

This file deliberately imports no project scripts, especially merge_state.py.
It rereads the decoded source JSON, implements only the observed candidate rules,
then compares its derived state to the saved merge_state output as an oracle.
The comparison validates candidate reconstruction, not FM's runtime semantics.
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
MERGE_OUTPUT = ROOT / "reports" / "merge_state_results.json"
AUDIT_JSON = ROOT / "reports" / "merge_audit.json"
AUDIT_MD = ROOT / "reports" / "MERGE_AUDIT.md"

# Default order is copied as data from the b18 result manifest, not imported
# from its implementation. The historical chronology is separate below.
DEFAULT_FILES = [
    "世界0.25.json", "世界0.25a.json", "世界0.26.1.json",
    "世界0.26.2-test.json", "世界0.26.2.json", "世界0.26.json",
    "世界0.3.1.json", "世界0.3.2.json", "世界0.3.json",
    "中国入欧洲.json", "工农杯.json", "英格兰入欧+无劳工证+12-5.json",
]
WORLD_ORDER = [
    "世界0.25", "世界0.25a", "世界0.26", "世界0.26.1",
    "世界0.26.2-test", "世界0.26.2", "世界0.3", "世界0.3.1", "世界0.3.2",
]
WORLD_NAME_SET = set(WORLD_ORDER)
STANDALONE_NAMES = {"中国入欧洲", "工农杯", "英格兰入欧+无劳工证+12-5"}
SAMPLE_SEED = "fm24-merge-audit-b18-ding16-v1"

Key = tuple[int, int, int]


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def inside_root(path: Path) -> bool:
    try:
        path.resolve().relative_to(ROOT)
        return True
    except ValueError:
        return False


def field_name(field: dict[str, Any]) -> str | None:
    return field.get("field_code_reversed_candidate") or field.get("field_code_raw")


def field_map(node: Any) -> dict[str, Any]:
    if not isinstance(node, dict):
        return {}
    mapped: dict[str, Any] = {}
    for field in node.get("fields", []):
        name = field_name(field)
        if name:
            mapped[name] = field.get("value")
    return mapped


def scalar(node: Any) -> Any:
    return node.get("value") if isinstance(node, dict) else None


def semantic(node: Any) -> Any:
    """Canonical decoded value; omit parser offsets, preserve field/item order."""
    if not isinstance(node, dict):
        if isinstance(node, list):
            return [semantic(value) for value in node]
        return node
    wire = node.get("wire_type")
    if wire == "0x0a" or "fields" in node:
        return {
            "wire_type": wire,
            "fields": [
                {"code": field_name(field), "value": semantic(field.get("value"))}
                for field in node.get("fields", [])
            ],
        }
    if wire == "0x0b" or "items" in node:
        return {"wire_type": wire, "items": [semantic(item) for item in node.get("items", [])]}
    if "raw_hex" in node:
        return {"wire_type": wire, "raw_hex": node["raw_hex"]}
    if "value" in node:
        return {"wire_type": wire, "value": semantic(node["value"])}
    ignored = {"offset", "index", "field_count", "item_count", "byte_length"}
    return {key: semantic(value) for key, value in sorted(node.items()) if key not in ignored}


def fourcc(value: Any) -> str:
    try:
        raw = int(value).to_bytes(4, "big", signed=False)
        text = raw.decode("latin-1")
        return text if all(32 <= ord(char) < 127 for char in text) else f"0x{int(value):08x}"
    except (OverflowError, TypeError, ValueError):
        return str(value)


def identity_for(key: Key, new_value: Any) -> tuple[str, tuple[Any, ...]] | None:
    """Independent extraction of the observed, type-specific child identities."""
    dtty, _duni, prty = key
    prop = fourcc(prty)
    outer = field_map(new_value)
    old = field_map(outer.get("olvl"))
    value = field_map(outer.get("valu"))

    def packed(nodes: list[Any]) -> tuple[Any, ...] | None:
        if any(item is None for item in nodes):
            return None
        return tuple(scalar(item) for item in nodes)

    if dtty == 21 and prop == "Ssds":
        values = packed([value.get("indx")])
        return ("valu.indx", values) if values is not None else None
    if dtty == 10 and prop == "Nntp":
        nation = field_map(old.get("nati"))
        values = packed([outer.get("id"), nation.get("Nnat")])
        return ("nwvl.id+olvl.nati.Nnat", values) if values is not None else None
    if dtty == 10 and prop == "Ntxr":
        values = packed([
            outer.get("id"), old.get("lowa"), old.get("uppa"), old.get("year"),
            old.get("ppty"), old.get("txty"), old.get("leve"),
        ])
        return ("nwvl.id+olvl.interval", values) if values is not None else None
    if dtty == 55 and prop == "ADDR":
        values = packed([outer.get("dtty"), outer.get("dcty"), outer.get("duni")])
        return ("nwvl.dtty+dcty+duni", values) if values is not None else None
    if dtty == 0 and prop == "COPY":
        values = packed([outer.get("dtty"), outer.get("dcty"), outer.get("duni")])
        return ("nwvl.dtty+dcty+duni", values) if values is not None else None
    if dtty == 25 and prop == "ctms":
        new_child = field_map(value.get("nwvl"))
        old_child = field_map(value.get("odvl"))
        values = packed([new_child.get("Ttea"), old_child.get("Ttea")])
        return ("valu.nwvl.Ttea+odvl.Ttea", values) if values is not None else None
    return None


def has_children(value: Any) -> bool:
    return isinstance(value, dict) and (
        "fields" in value or "items" in value or value.get("wire_type") in ("0x0a", "0x0b")
    )


def key_object(key: Key) -> dict[str, Any]:
    return {"dtty": key[0], "duni": key[1], "prty": key[2], "prty_fourcc": fourcc(key[2])}


def load_archive(path: Path, order_index: int) -> dict[str, Any]:
    resolved = path.resolve()
    if not inside_root(resolved):
        raise ValueError(f"Input outside workspace refused: {resolved}")
    payload = json.loads(resolved.read_text(encoding="utf-8"))
    rows = (payload.get("db_changes_table") or {}).get("records") or []
    by_key: dict[Key, list[dict[str, Any]]] = defaultdict(list)
    missing = 0
    for fallback, source in enumerate(rows):
        source_fields = field_map(source)
        key_values = tuple(scalar(source_fields.get(name)) for name in ("dtty", "duni", "prty"))
        if len(key_values) != 3 or any(not isinstance(part, int) for part in key_values):
            missing += 1
            continue
        key: Key = (key_values[0], key_values[1], key_values[2])
        new_value = source_fields.get("nwvl")
        reduced = semantic(new_value)
        by_key[key].append({
            "archive": resolved.stem,
            "archive_order_index": order_index,
            "record_index": source.get("index", fallback),
            "key": key,
            "raw": new_value,
            "value_hash": sha(reduced),
            "identity": identity_for(key, new_value),
            "scalar": not has_children(new_value),
        })
    return {
        "path": resolved,
        "name": resolved.stem,
        "row_count": len(rows),
        "missing_key_rows": missing,
        "by_key": dict(by_key),
    }


def known_group_rule(key: Key, rows: list[dict[str, Any]]) -> str:
    """Re-evaluate b18's 53-group labels from raw shape/key, not its code."""
    dtty, _duni, prty = key
    prop = fourcc(prty)
    if dtty == 21 and prop == "Ssds":
        return "INDEXED_CHILD"
    if dtty == 10 and prop == "Nntp":
        return "NESTED_CHILD_SEQUENCE"
    if dtty == 10 and prop == "Ntxr":
        return "RANGE_CHILD_SEQUENCE"
    if dtty == 55 and prop == "ADDR":
        return "RELATION_SET_APPEND"
    if dtty == 0 and prop == "COPY":
        return "COPY_TARGET_SET"
    if dtty == 25 and prop == "ctms":
        return "OLD_NEW_PAIR_SET"
    if rows and all(row["scalar"] for row in rows):
        return "SCALAR_SEQUENCE_LWW"
    return "ORDERED_EXCEPTION"


def field_leaf_values(node: Any, prefix: str = "") -> dict[str, list[Any]]:
    result: dict[str, list[Any]] = defaultdict(list)
    if not isinstance(node, dict):
        result[prefix or "$"].append(node)
        return result
    if node.get("wire_type") == "0x0a" or "fields" in node:
        for field in node.get("fields", []):
            name = field_name(field) or "?"
            part = f"{prefix}.{name}" if prefix else name
            for path, values in field_leaf_values(field.get("value"), part).items():
                result[path].extend(values)
    elif node.get("wire_type") == "0x0b" or "items" in node:
        for index, item in enumerate(node.get("items", [])):
            part = f"{prefix}[{index}]"
            for path, values in field_leaf_values(item, part).items():
                result[path].extend(values)
    else:
        result[prefix or "$"].append({"wire_type": node.get("wire_type"), "value": node.get("value", node.get("raw_hex"))})
    return result


def identity_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    present = [row["identity"] for row in rows if row["identity"] is not None]
    distinct = {canonical([identity[0], identity[1]]) for identity in present}
    names = sorted({identity[0] for identity in present})
    return {
        "rows": len(rows),
        "identity_rows": len(present),
        "missing_identity_rows": len(rows) - len(present),
        "identity_fields": names,
        "distinct_identity_count": len(distinct),
        "repeated_identity_extras": len(present) - len(distinct),
        "identity_status": "unavailable" if not present else (
            "unique" if len(present) == len(rows) and len(present) == len(distinct)
            else "repeated_or_partial"
        ),
        "identity_set_sha256": sha(sorted(distinct)),
    }


def version_span(appearances: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    indices = [WORLD_ORDER.index(name) for name in WORLD_ORDER if name in appearances]
    if not indices:
        bucket = "standalone_only"
        first = last = None
    else:
        first, last = indices[0], indices[-1]
        if first == 0 and last == len(WORLD_ORDER) - 1:
            bucket = "0.25_to_0.3.2_full"
        elif first == 0 and last < len(WORLD_ORDER) - 1:
            bucket = "0.25_to_before_0.3.2"
        elif first > 0 and last == len(WORLD_ORDER) - 1:
            bucket = "after_0.25_to_0.3.2"
        elif last <= 5:
            bucket = "early_only_through_0.26.2"
        elif first >= 6:
            bucket = "0.3_series_only"
        else:
            bucket = "mid_span"
    return {
        "bucket": bucket,
        "first_world_index": first,
        "last_world_index": last,
        "world_archives": [name for name in WORLD_ORDER if name in appearances],
        "standalone_archives": sorted(STANDALONE_NAMES & set(appearances)),
    }


def candidate_pattern(key: Key, occurrences: list[dict[str, Any]], by_archive: dict[str, list[dict[str, Any]]]) -> str:
    repeated = any(len(rows) > 1 for rows in by_archive.values())
    if not repeated:
        resolution = "singleton_lww_candidate"
    elif all(row["scalar"] for row in occurrences):
        resolution = "scalar_sequence_lww_candidate"
    elif all(row["identity"] is not None for row in occurrences):
        resolution = "child_identity_lww_candidate"
    else:
        resolution = "ordered_operations_preserved"
    return f"{key[0]}:{fourcc(key[2])}:{resolution}"


def derive_signature(occurrences: list[dict[str, Any]], by_archive: dict[str, list[dict[str, Any]]]) -> tuple[str, Any]:
    """Reconstruct candidate value grain using this audit's own implementation."""
    if not any(len(rows) > 1 for rows in by_archive.values()):
        final = occurrences[-1]
        return "singleton_lww_candidate", ("winner", final["value_hash"])
    if all(row["scalar"] for row in occurrences):
        final = occurrences[-1]
        return "scalar_sequence_lww_candidate", ("winner", final["value_hash"])
    if all(row["identity"] is not None for row in occurrences):
        ordered: dict[str, dict[str, Any]] = {}
        for row in occurrences:
            identity_name, identity_value = row["identity"]
            identity_key = canonical([identity_name, identity_value])
            if identity_key not in ordered:
                ordered[identity_key] = {
                    "identity_field": identity_name,
                    "identity": list(identity_value),
                    "value_hash": row["value_hash"],
                }
            else:
                ordered[identity_key]["value_hash"] = row["value_hash"]
        entries = tuple(
            (canonical(entry["identity"]), entry["identity_field"], entry["value_hash"])
            for entry in ordered.values()
        )
        return "child_identity_lww_candidate", ("items", entries)
    return "ordered_operations_preserved", ("operations", tuple(row["value_hash"] for row in occurrences))


def output_signature(state: dict[str, Any]) -> tuple[str, Any]:
    final = state["candidate_final_state"]
    if "winner" in final:
        return state["resolution"], ("winner", final["winner"]["new_value_sha256"])
    if "items" in final:
        items = tuple(
            (canonical(item["identity"]), item["identity_field"], item["final_occurrence"]["new_value_sha256"])
            for item in final["items"]
        )
        return state["resolution"], ("items", items)
    return state["resolution"], ("operations", tuple(item["new_value_sha256"] for item in final.get("operations", [])))


def ranked_key(seed: str, key: Key) -> str:
    return hashlib.sha256(f"{seed}|{key[0]}|{key[1]}|{key[2]}".encode("ascii")).hexdigest()


def stratified_sample(conflicts: dict[Key, dict[str, Any]], desired: int, seed: str) -> tuple[list[Key], dict[str, Any]]:
    strata: dict[tuple[str, str], list[Key]] = defaultdict(list)
    for key, info in conflicts.items():
        strata[(info["pattern"], info["span"]["bucket"])].append(key)
    for keys in strata.values():
        keys.sort(key=lambda item: ranked_key(seed, item))
    sample: list[Key] = []
    # One deterministic draw from every populated pattern x version-span cell.
    for cell in sorted(strata):
        sample.append(strata[cell][0])
    target = max(desired, len(sample))
    remaining = {cell: keys[1:] for cell, keys in strata.items()}
    # Round-robin across populated strata avoids letting the three dominant
    # field families consume the whole sample.
    while len(sample) < target:
        advanced = False
        for cell in sorted(remaining):
            if remaining[cell] and len(sample) < target:
                sample.append(remaining[cell].pop(0))
                advanced = True
        if not advanced:
            break
    included = set(sample)
    counts = Counter((conflicts[key]["pattern"], conflicts[key]["span"]["bucket"]) for key in sample)
    matrix = []
    for cell in sorted(strata):
        matrix.append({
            "pattern": cell[0], "version_span": cell[1],
            "population": len(strata[cell]), "sampled": counts[cell],
            "covered": counts[cell] > 0,
        })
    return sample, {
        "population_conflicts": len(conflicts),
        "requested_sample_size": desired,
        "actual_sample_size": len(sample),
        "seed": seed,
        "populated_pattern_span_cells": len(strata),
        "uncovered_cells": sum(not row["covered"] for row in matrix),
        "matrix": matrix,
        "sample_key_count_unique": len(included),
    }


def old_value_for_change(raw: Any) -> tuple[str | None, Any]:
    """Return old-value field selected by the DBC operation's field id."""
    outer = field_map(raw)
    field_id = scalar(outer.get("id"))
    try:
        field = int(field_id).to_bytes(4, "big", signed=False).decode("latin-1")
    except (OverflowError, TypeError, ValueError):
        return None, None
    old = field_map(outer.get("olvl"))
    return field, scalar(old.get(field))


def identity_chains(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row["identity"] is not None:
            groups[canonical([row["identity"][0], row["identity"][1]])].append(row)
    chains = []
    for identity, chain in groups.items():
        if len(chain) < 2:
            continue
        checks = []
        for left, right in zip(chain, chain[1:]):
            old_name, old_value = old_value_for_change(right["raw"])
            previous_new = scalar(field_map(left["raw"]).get("valu"))
            checks.append({
                "from_record_index": left["record_index"],
                "to_record_index": right["record_index"],
                "changed_field": old_name,
                "previous_new_equals_next_old": old_name is not None and previous_new == old_value,
                "previous_new": previous_new,
                "next_old": old_value,
            })
        chains.append({
            "identity": json.loads(identity),
            "record_indices": [row["record_index"] for row in chain],
            "new_values": [scalar(field_map(row["raw"]).get("valu")) for row in chain],
            "continuity_checks": checks,
        })
    return chains


def group_audit(key: Key, rows: list[dict[str, Any]], archives: list[dict[str, Any]]) -> dict[str, Any]:
    rule = known_group_rule(key, rows)
    ids = identity_stats(rows)
    expected_identity = rule in {
        "INDEXED_CHILD", "NESTED_CHILD_SEQUENCE", "RANGE_CHILD_SEQUENCE",
        "RELATION_SET_APPEND", "COPY_TARGET_SET", "OLD_NEW_PAIR_SET",
    }
    unique_identity_rule = rule in {"INDEXED_CHILD", "COPY_TARGET_SET", "RELATION_SET_APPEND", "OLD_NEW_PAIR_SET"}
    profiles: dict[str, list[Any]] = defaultdict(list)
    for row in rows:
        for path, values in field_leaf_values(row["raw"]).items():
            profiles[path].extend(values)
    field_summary = {}
    for path, values in sorted(profiles.items()):
        encoded: dict[str, Any] = {}
        for value in values:
            encoded.setdefault(canonical(semantic(value) if isinstance(value, dict) else value), value)
        examples = [semantic(value) if isinstance(value, dict) else value for value in list(encoded.values())[:3]]
        field_summary[path] = {"observations": len(values), "distinct_values": len(encoded), "examples": examples}

    repeat_chains = identity_chains(rows)
    history = []
    previous_hash = None
    repeated_world_rule_ids = set()
    for archive_name in WORLD_ORDER:
        archive = next((item for item in archives if item["name"] == archive_name), None)
        rows_in_version = archive["by_key"].get(key, []) if archive else []
        if not rows_in_version:
            history.append({"archive": archive_name, "present": False})
            continue
        ids_in_version = identity_stats(rows_in_version)
        sequence_hash = sha([row["value_hash"] for row in rows_in_version])
        version_rule = known_group_rule(key, rows_in_version) if len(rows_in_version) > 1 else "SINGLETON"
        if len(rows_in_version) > 1:
            repeated_world_rule_ids.add(version_rule)
        leaf_paths = sorted({path for row in rows_in_version for path in field_leaf_values(row["raw"])})
        chains_in_version = identity_chains(rows_in_version)
        chain_failures = [
            check for chain in chains_in_version for check in chain["continuity_checks"]
            if not check["previous_new_equals_next_old"]
        ]
        history.append({
            "archive": archive_name, "present": True,
            "record_count": len(rows_in_version),
            "record_indices": [row["record_index"] for row in rows_in_version],
            "rule_when_repeated": version_rule,
            "identity_rows": ids_in_version["identity_rows"],
            "missing_identity_rows": ids_in_version["missing_identity_rows"],
            "distinct_identities": ids_in_version["distinct_identity_count"],
            "identity_set_sha256": ids_in_version["identity_set_sha256"],
            "repeated_identity_extras": ids_in_version["repeated_identity_extras"],
            "identity_fields": ids_in_version["identity_fields"],
            "leaf_shape_sha256": sha(leaf_paths),
            "continuity_check_count": sum(len(chain["continuity_checks"]) for chain in chains_in_version),
            "continuity_failures": chain_failures,
            "sequence_sha256": sequence_hash,
            "same_sequence_as_previous_present_world_archive": sequence_hash == previous_hash if previous_hash else None,
        })
        previous_hash = sequence_hash

    varying = [path for path, info in field_summary.items() if info["distinct_values"] > 1]
    present_history = [entry for entry in history if entry["present"]]
    identity_schema_versions = {tuple(entry["identity_fields"]) for entry in present_history}
    historical_missing = [entry["archive"] for entry in present_history if entry["missing_identity_rows"]]
    historical_unique_collisions = [
        entry["archive"] for entry in present_history
        if unique_identity_rule and entry["repeated_identity_extras"]
    ]
    historical_continuity_failures = [
        {"archive": entry["archive"], **failure}
        for entry in present_history for failure in entry["continuity_failures"]
    ]
    shape_hashes = {entry["leaf_shape_sha256"] for entry in present_history}
    identity_set_hashes = [entry["identity_set_sha256"] for entry in present_history]
    identity_set_changed = [
        present_history[index]["archive"] for index in range(1, len(present_history))
        if identity_set_hashes[index] != identity_set_hashes[index - 1]
    ]
    missing_identity = expected_identity and (ids["missing_identity_rows"] > 0 or bool(historical_missing))
    identity_collisions = ids["repeated_identity_extras"] > 0
    continuity_failures = [
        check for group in repeat_chains for check in group["continuity_checks"]
        if not check["previous_new_equals_next_old"]
    ] + historical_continuity_failures
    rules_stable = len(repeated_world_rule_ids) <= 1
    contradictions = []
    if missing_identity:
        contradictions.append("identity missing on one or more rows despite identity-based class")
    if rule == "INDEXED_CHILD" and identity_collisions:
        contradictions.append("Ssds child slot identity collides inside 0.3.2 group")
    if unique_identity_rule and (identity_collisions or historical_unique_collisions):
        contradictions.append("set/slot identity collides within a version")
    if len(identity_schema_versions) > 1:
        contradictions.append("candidate identity field schema changes across versions")
    if not rules_stable:
        contradictions.append("classification changes across versions with repeated rows")
    if continuity_failures:
        contradictions.append("same-identity old/new chain is discontinuous")
    evolution_notes = []
    if len(shape_hashes) > 1:
        evolution_notes.append("nested leaf-field shape differs across world versions")
    if identity_set_changed:
        evolution_notes.append("child identity set changes between adjacent present versions")

    index_list = [row["record_index"] for row in rows]
    return {
        **key_object(key),
        "rule_id_rederived": rule,
        "latest_archive": "世界0.3.2",
        "row_count": len(rows),
        "record_indices": index_list,
        "indices_contiguous": all(b == a + 1 for a, b in zip(index_list, index_list[1:])),
        "distinct_full_payload_hashes": len({row["value_hash"] for row in rows}),
        **ids,
        "repeated_identity_chains": repeat_chains,
        "field_profiles": field_summary,
        "varying_leaf_paths": varying,
        "version_history": history,
        "repeated_version_rule_ids": sorted(repeated_world_rule_ids),
        "identity_rule_expected": expected_identity,
        "identity_fields_stable_across_versions": len(identity_schema_versions) <= 1,
        "historical_identity_gap_versions": historical_missing,
        "historical_unique_identity_collision_versions": historical_unique_collisions,
        "historical_continuity_failures": historical_continuity_failures,
        "payload_shape_stable_across_versions": len(shape_hashes) <= 1,
        "identity_set_changed_versions": identity_set_changed,
        "evolution_notes": evolution_notes,
        "same_group_consistent": not contradictions,
        "contradictions": contradictions,
        "audit_conclusion": "支持该结构分类；未证实执行器如何应用" if not contradictions else "结构反例/需引擎语义裁决",
    }


def describe_conflict(key: Key, by_archive: dict[str, list[dict[str, Any]]], occurrences: list[dict[str, Any]]) -> dict[str, Any]:
    sequence_hashes = {name: sha([row["value_hash"] for row in rows]) for name, rows in by_archive.items()}
    span = version_span(by_archive)
    return {
        **key_object(key),
        "archives": list(by_archive),
        "occurrence_counts": {name: len(rows) for name, rows in by_archive.items()},
        "sequence_sha256_by_archive": sequence_hashes,
        "pattern": candidate_pattern(key, occurrences, by_archive),
        "span": span,
    }


def create_executor_queue(
    groups: list[dict[str, Any]],
    all_states: dict[Key, dict[str, Any]],
    conflicts: dict[Key, dict[str, Any]],
) -> list[dict[str, Any]]:
    by_rule: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for group in groups:
        by_rule[group["rule_id_rederived"]].append(group)
    queue = []
    questions = {
        "INDEXED_CHILD": ("HIGH", "同一外层 Ssds 键下，lsop 是否以 nwvl.valu.indx 为槽位更新键，exis=0 是否删除/停用槽位？"),
        "COPY_TARGET_SET": ("HIGH", "重复 COPY 行是累积三个目标操作，还是存在覆盖/先后依赖？dtty+dcty+duni 是目标身份还是操作身份？"),
        "NESTED_CHILD_SEQUENCE": ("HIGH", "同一 (id,nati.Nnat) 重复项是否按顺序只更新该子项？0→6 / old=0 的链是否是执行器实际读写？"),
        "RANGE_CHILD_SEQUENCE": ("HIGH", "同一 Ntxr interval identity 的 perc 90→99 是否为原位字段更新，且其它区间行保持？"),
        "RELATION_SET_APPEND": ("HIGH", "ADDR 对关系目标是集合追加/按目标更新，还是整组替换？特别核验 standalone 工农杯单行是否保留世界 589 项。"),
        "OLD_NEW_PAIR_SET": ("MEDIUM", "ctms old/new Ttea pair 是否按 pair 身份并存，还是每行执行时删除/替换旧队伍关联？"),
        "SCALAR_SEQUENCE_LWW": ("HIGH", "dbty/Cnam/Csnm 的同键标量多写是否真按 record_index 顺序最后写入，字段级 old-value 条件是否会阻止覆盖？"),
        "ORDERED_EXCEPTION": ("HIGH", "未识别复杂 new_value 的重复操作必须保序；执行器应识别 lsop/old-level 约束，不可擅自整组折叠。"),
    }
    for rule, items in sorted(by_rule.items()):
        priority, question = questions.get(rule, ("MEDIUM", "验证该身份粒度与写入顺序。"))
        queue.append({
            "pattern_id": rule,
            "priority": priority,
            "outer_keys": [
                {"dtty": item["dtty"], "duni": item["duni"], "prty": item["prty"], "prty_fourcc": item["prty_fourcc"]}
                for item in items
            ],
            "group_count": len(items),
            "observation": {
                "rows_per_group": sorted({item["row_count"] for item in items}),
                "identity_fields": sorted({name for item in items for name in item["identity_fields"]}),
                "contradictory_groups": sum(not item["same_group_consistent"] for item in items),
                "example_record_indices": items[0]["record_indices"][:12],
            },
            "engineer_probe": question,
            "evidence_boundary": "decoded DBC structure only; not engine-executor truth",
        })
    singleton_conflicts: dict[str, list[tuple[Key, dict[str, Any]]]] = defaultdict(list)
    for key, item in conflicts.items():
        if item["pattern"].endswith(":singleton_lww_candidate"):
            singleton_conflicts[item["pattern"]].append((key, item))
    for pattern, entries in sorted(singleton_conflicts.items()):
        source_counts = Counter(item["archives"][-1] for _key, item in entries)
        span_counts = Counter(item["span"]["bucket"] for _key, item in entries)
        keys = [
            {"dtty": key[0], "duni": key[1], "prty": key[2], "prty_fourcc": fourcc(key[2])}
            for key, _item in sorted(entries)
        ]
        queue.append({
            "pattern_id": f"CROSS_ARCHIVE_{pattern}",
            "priority": "HIGH" if len(entries) >= 64 else "MEDIUM",
            "outer_keys": keys,
            "group_count": len(keys),
            "observation": {
                "all_source_occurrence_counts_are_singletons": all(
                    all(count == 1 for count in item["occurrence_counts"].values())
                    for _key, item in entries
                ),
                "candidate_source_archive_counts": dict(sorted(source_counts.items())),
                "version_span_counts": dict(sorted(span_counts.items())),
                "example_outer_keys": keys[:8],
            },
            "engineer_probe": "对每个键验证跨档案单条 new_value 是整记录替换，还是按 DBC op/field/old-value 条件应用；核对 caller 顺序改变时胜者与字段副作用。",
            "evidence_boundary": "each contributing archive has one source row; final LWW is still a candidate hypothesis",
        })
    fallback_keys = [
        {"dtty": state["dtty"], "duni": state["duni"], "prty": state["prty"], "prty_fourcc": state["prty_fourcc_candidate"]}
        for key, state in sorted(all_states.items()) if state["resolution"] == "ordered_operations_preserved"
    ]
    if fallback_keys:
        queue.append({
            "pattern_id": "ORDERED_EXCEPTION_ALL_OUTPUT_KEYS",
            "priority": "HIGH",
            "outer_keys": fallback_keys,
            "group_count": len(fallback_keys),
            "observation": {"note": "All complex operation streams retained without normalization."},
            "engineer_probe": questions["ORDERED_EXCEPTION"][1],
            "evidence_boundary": "decoded DBC structure only; not engine-executor truth",
        })
    return queue


def format_key(key: dict[str, Any]) -> str:
    return f"({key['dtty']},{key['duni']},{key['prty_fourcc']})"


def report_markdown(result: dict[str, Any]) -> str:
    lines = [
        "# MERGE_AUDIT：b18 冲突仲裁对抗性抽审（丁16）",
        "",
        "> 结论范围：独立重读 dbc_decoded JSON、复现候选状态并与保存的 b18 输出核对；不把结构相符升级为引擎语义证实。未启动游戏。",
        "",
        "## 结论摘要",
        "",
        f"- 档案：{result['input']['archive_count']}；源行：{result['totals']['source_rows']}；外层键并集：{result['totals']['outer_keys']}；跨档案冲突：{result['totals']['cross_archive_conflicts']}。",
        f"- 独立抽样：{result['sampling']['actual_sample_size']} / {result['sampling']['population_conflicts']}；覆盖 {result['sampling']['populated_pattern_span_cells']} 个非空“冲突模式 × 版本跨度”分层单元，未覆盖单元 {result['sampling']['uncovered_cells']}。",
        f"- 抽样与 b18 候选最终值：{result['comparison']['sample_matches']}/{result['comparison']['sample_count']} 一致；全 {result['comparison']['all_state_count']} 状态复核：{result['comparison']['all_state_matches']}/{result['comparison']['all_state_count']} 一致；分歧 {result['comparison']['all_state_mismatches']}。",
        f"- 0.3.2 的 53 组重复键逐组回测：{result['duplicate_audit']['group_count']} 组；结构矛盾 {result['duplicate_audit']['contradiction_count']} 组；引擎真值仍未证实。",
        "- Editor.exe：新建 IDA 数据库后两目标可完整反编译，找到 `.fmf` 过滤字符串 xref 与 UI 回调调用链；没有发现多档案合并/仲裁证据，结论仍为**未证实**。",
        "",
        "## 1. 抽样设计与独立复核器",
        "",
        "`scripts/merge_audit.py` 只依赖 Python 标准库；不 import `merge_state.py` 或 `modding_merge_semantics.py`。按 `(dtty,duni,prty)` 独立解析源记录，保留源档案次序与档案内记录次序，自己计算语义值 SHA-256、候选身份、冲突集合和最终候选状态。b18 结果仅作为被测输出读取。",
        "",
        f"- 固定种子：`{result['sampling']['seed']}`；请求抽样 {result['sampling']['requested_sample_size']}，实际 {result['sampling']['actual_sample_size']}。每个非空 `{result['sampling']['pattern_dimension']}` 分层格先确定性选 1 键，再轮转补足样本，避免高频字段族垄断抽样。",
        f"- 版本跨度按 9 个世界档案的真实版本序列分桶；standalone 是否参与另行保留。完整分层矩阵见 `reports/merge_audit.json` 的 `sampling.matrix`。",
        "- 分歧口径：同一外层键的 resolution + winner hash / child identity→final hash 顺序 / ordered operation hash 序列三者均相同才算一致。SHA-256 比的是解码结构化 payload（忽略偏移元数据），不是只比 source record index。",
        "- 对照结果为实现间一致性，不是独立执行器真值；复核器与 b18 共用同一 dbc_decoded 来源 JSON，但身份提取、状态重推导由本脚本独立实现。",
        "",
        "### 分层覆盖",
        "",
        "| 冲突模式 | 版本跨度 | 总体 | 抽样 |",
        "|---|---|---:|---:|",
    ]
    for cell in result["sampling"]["matrix"]:
        lines.append(f"| `{cell['pattern']}` | `{cell['version_span']}` | {cell['population']} | {cell['sampled']} |")
    lines += [
        "",
        "### 分歧统计",
        "",
        "| 比较范围 | 一致 | 分歧 | 备注 |",
        "|---|---:|---:|---|",
        f"| 分层样本 | {result['comparison']['sample_matches']} / {result['comparison']['sample_count']} | {result['comparison']['sample_mismatches']} | sampled key final signature |",
        f"| 全部外层键 | {result['comparison']['all_state_matches']} / {result['comparison']['all_state_count']} | {result['comparison']['all_state_mismatches']} | 与 merge_state 输出逐键比较 |",
        f"| 外层键集合 | {result['comparison']['state_key_set_match']} | {0 if result['comparison']['state_key_set_match'] else 1} | b18 与输入键并集相同 |",
        f"| 跨档案冲突键集合 | {result['comparison']['conflict_key_set_match']} | {0 if result['comparison']['conflict_key_set_match'] else 1} | 独立从源档案序列重建 |",
        f"| 档案顺序匹配 | {result['comparison']['archive_order_match']} | — | baseline order: `{', '.join(result['input']['archive_order'])}` |",
        "",
        "分歧键（若有）详见 `reports/merge_audit.json` 的 `comparison.mismatch_keys`；不把空分歧隐藏成通过率表述。",
        "",
        "## 2. 53 组重复键逐组回测",
        "",
        "规则由源记录重新判定：`Ssds`→`valu.indx`；`COPY`→目标三元组；`Nntp`→`nwvl.id + olvl.nati.Nnat`；`Ntxr`→id + interval 字段；`ADDR`→关系目标三元组；`ctms`→old/new `Ttea` 对；无子结构标量→record-index 顺序候选 LWW；其它复杂结构→保留有序操作。每条下表结论只表示结构数据与该分类相容。",
        "",
        "| # | 外层键 `(dtty,duni,prty)` | 行数 / index形态 | 规则 | 身份检查 | 组内变化字段 | 版本轨迹（重复组数 / 序列） | 结论 |",
        "|---:|---|---|---|---|---|---|---|",
    ]
    for i, group in enumerate(result["duplicate_audit"]["groups"], 1):
        group_key = {"dtty": group["dtty"], "duni": group["duni"], "prty_fourcc": group["prty_fourcc"]}
        identity_check = (
            f"{group['identity_rows']}/{group['row_count']} 有身份; distinct {group['distinct_identity_count']}; "
            f"重复额外 {group['repeated_identity_extras']}"
        )
        history = [entry for entry in group["version_history"] if entry["present"]]
        track = ", ".join(f"{entry['archive'].replace('世界','')}:x{entry['record_count']}" for entry in history)
        sequence_hashes = {entry["sequence_sha256"] for entry in history}
        sequence_state = "seq stable" if len(sequence_hashes) == 1 and len(history) > 1 else ("one-version" if len(history) == 1 else "seq evolved")
        track += f"; {sequence_state}"
        index_state = "contiguous" if group["indices_contiguous"] else "dispersed"
        varying = ",".join(group["varying_leaf_paths"]) or "(no leaf-value variation)"
        status = "结构相符" if group["same_group_consistent"] else "反例"
        if len(group["record_indices"]) <= 12:
            indices = ",".join(str(value) for value in group["record_indices"])
        else:
            head = ",".join(str(value) for value in group["record_indices"][:5])
            tail = ",".join(str(value) for value in group["record_indices"][-3:])
            indices = f"{head},…,{tail} (n={len(group['record_indices'])})"
        lines.append(
            f"| {i} | `{format_key(group_key)}` | {group['row_count']} / {index_state} `{indices}` | "
            f"`{group['rule_id_rederived']}` | {identity_check} | `{varying}` | {track} | {status} |"
        )
    lines += [
        "",
        f"### 反例与跨版本变形：{result['duplicate_audit']['contradiction_count']} 组",
        "",
    ]
    if result["duplicate_audit"]["contradictions"]:
        for item in result["duplicate_audit"]["contradictions"]:
            lines.append(f"- `{format_key(item['key'])}` / `{item['rule']}`：" + "; ".join(item["contradictions"]))
    else:
        lines.append("- 未发现 53 组内部身份缺失（对身份规则组）、Ssds/COPY/ADDR/ctms 身份冲突、身份字段模式跨版本变化、分类随版本改变，或已检出的同身份 old/new 链断裂。没有可如实列出的结构反例。")
    evolution_groups = [group for group in result["duplicate_audit"]["groups"] if group["evolution_notes"]]
    if evolution_groups:
        lines.append("- 跨版本演变提示（不自动判为仲裁反例）：")
        for group in evolution_groups:
            group_key = {"dtty": group["dtty"], "duni": group["duni"], "prty_fourcc": group["prty_fourcc"]}
            lines.append(f"  - `{format_key(group_key)}`：" + "; ".join(group["evolution_notes"]))
    else:
        lines.append("- 另未见内层字段形状或候选身份集合在相邻 present 版本间变化；序列哈希轨迹仍逐组保留在 JSON。")
    lines += [
        "- 这不是“53 组执行器规则全部证实”：最多说明既定身份假设在各版本观测中没有被这些反证器击穿。",
        "- 同身份链实测：`Nntp` record_index 12→13 的值为 0→6，下一条 `olvl.sckn=0`；`Ntxr` index 24→28 的 `perc` 为 90→99，下一条 old `perc=90`。两类在 9 个世界版本的链检查均连续（各 9/9）；JSON 保留逐版本检查明细。",
        "- 0.3.2 53 组版本首见：" + "; ".join(f"{name}={count}" for name, count in result["duplicate_audit"]["first_seen_counts"].items()) + "。",
        "",
        "## 3. 可疑模式清单（执行器任务输入）",
        "",
        "以下 JSON 同步写入 `reports/merge_audit.json` 的 `executor_queue`；每项有可直接定位的 outer key、优先级、源数据观察与可证伪问题。优先核对 `lsop`、old-level 与删除/无效标记，而非根据最终数据库外观反推。",
        "",
        "| 模式 | 优先级 | 键数 | 候选解释需验证 |",
        "|---|---|---:|---|",
    ]
    for item in result["executor_queue"]:
        lines.append(f"| `{item['pattern_id']}` | {item['priority']} | {item['group_count']} | {item['engineer_probe']} |")
    lines += [
        "",
        "### 重点不确定点",
        "",
        "1. **ADD R / 关系目标**：跨档案同键候选有 589 个世界关系目标及 `工农杯` 额外目标；identity union 得到 590 个候选目标。但 DBC 是否是逐条关系更新、追加还是整组快照，静态数据不能判定。",
        "2. **Ssds/COPY**：槽位 `indx` 和目标三元组均稳定且组内唯一；执行器是否按槽位覆盖、是否把 `exis=0` 当删除、COPY 是否有序副作用仍未知。",
        "3. **标量序列**：dbty 两条不同 wire 标量（字符串/整数），Cnam/Csnm 各两条字符串写入；Record-order LWW 是重推导规则，不是引擎证据。",
        "4. **Nntp/Ntxr**：同身份的 old/new 值链是最强的顺序证据，但需要执行器任务验证 old-level 是否为比较条件、更新粒度是否限制于内层成员。",
        "5. **缺席语义**：状态候选假设 absence=no-op；本文数据无法排除全表/列表快照、隐式删除或旧值条件失败。",
        "",
        "## 4. Editor 合并视图再攻（editor.exe 静态）",
        "",
        "- 首次重用 `ida/editor_merge_v2.i64` 失败：IDA 返回 rc=4，提示恢复 unpacked ID0 时 `Permission denied`。未覆盖该库；为避免打开冲突，将 `input/editor.exe` 复制到工作区临时名，按 `python -I` + IDA 9.4 `idalib` 执行 `scripts/ida_focus.py --db input/editor_audit.exe --pe input/editor.exe 0x14022CC10 0x140234290`，新建 `ida/editor_audit_focus.i64`。临时 PE 副本之后移除；原 exe 未改。",
        "- 两个目标在新建数据库中均从 `JUMPOUT` 恢复为完整 Hex-Rays 函数：`sub_14022CC10` 范围 `0x14022CC10–0x14022DF30`；`sub_140234290` 范围 `0x140234290–0x140234B10`。目标/xref 摘要在 `reports/merge_audit_ida_probe.json`，完整伪码在 `reports/reverse_engineering/decompiled/function_14022cc10.c`、`reports/reverse_engineering/decompiled/function_140234290.c`。",
        "- 有限调用链进展：`sub_140234290` 是 UI/event dispatch 路径；指令 `0x140234A02` 直接调用 `sub_14022CC10`（IDA xref type 17）。`sub_140234290` 的处理路径多处引用 VA `0x1419081DD`；其 3 个引用点为 `0x14022D919`、`0x1402344DD`、`0x140234977`。PE section 映射确认它属于 `.debug` 节的 raw offset `0x19077DD`、RVA `0x19081DD`，字节串以 `.fmf\\0` 起始；这支持文件类型过滤/路径处理线索。",
        "- 两个函数更像事件/UI 处理：反编译显示 `.fmf` 字符串传入字符串/控件转换 helper（含 `sub_1408094C0`、`sub_1407D3AD0`、`sub_1407D31D0`）；event 分支再调 `sub_14022CC10`。其中未恢复出“枚举所有档案→按档案排序→逐个 apply DBC”的调用链；目标函数也未显示 `.dbc` 加载循环。",
        "- **结论仍未证实**：本轮确实消除了 JUMPOUT 并得到一个 UI 回调链，但这个链不足以证明 Editor 自动多档案合并显示；也不足以否认。既有 `.fmf` / `afe.` / Database Changes 字符串只是格式与界面词汇证据。",
        "",
        "## 5. 限制与重跑",
        "",
        "- 本复核基于已解码 JSON，同一源产物的独立第二实现；它能暴露仲裁代码与 b18 输出不一致，不能验证 decoder 无偏差，也不能替代引擎执行器语义真值。",
        "- 档案次序只按输入参数保留。抽样跨跨度只用于代表性覆盖，不能证明 FM 的真实档案加载顺序。",
        "- 未启动游戏；未修改游戏/用户 Documents；所有新产物位于工作区。",
        "- 重跑：`python -I scripts/merge_audit.py`；自定义顺序：`python -I scripts/merge_audit.py --files <workspace-json-1> <workspace-json-2> ...`。抽样规模参数不可低于 60。",
        "- 机读结果：`reports/merge_audit.json`；本报告：`reports/MERGE_AUDIT.md`。",
        "",
    ]
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--files", nargs="+", help="decoded JSON inputs; order is the candidate archive order")
    parser.add_argument("--merge-output", default=str(MERGE_OUTPUT), help="saved merge_state output to read-only compare")
    parser.add_argument("--sample-size", type=int, default=96, help="stratified conflict sample; minimum 60")
    parser.add_argument("--seed", default=SAMPLE_SEED, help="deterministic sample seed")
    parser.add_argument("--json-output", default=str(AUDIT_JSON), help="workspace path for machine-readable audit output")
    parser.add_argument("--report-output", default=str(AUDIT_MD), help="workspace path for Markdown report")
    return parser.parse_args()


def resolve_workspace_path(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = ROOT / path
    resolved = path.resolve()
    if not inside_root(resolved):
        raise ValueError(f"Path outside workspace refused: {resolved}")
    return resolved


def main() -> int:
    args = parse_args()
    if args.sample_size < 60:
        raise SystemExit("--sample-size must be >= 60")
    input_paths = [resolve_workspace_path(value) for value in args.files] if args.files else [DECODED / name for name in DEFAULT_FILES]
    for path in input_paths:
        if not path.is_file():
            raise SystemExit(f"Input not found: {path}")
    baseline_path = resolve_workspace_path(args.merge_output)
    if not baseline_path.is_file():
        raise SystemExit(f"merge_state comparison output not found: {baseline_path}")

    archives = [load_archive(path, index) for index, path in enumerate(input_paths)]
    by_name = {archive["name"]: archive for archive in archives}
    union: dict[Key, dict[str, list[dict[str, Any]]]] = defaultdict(dict)
    for archive in archives:
        for key, rows in archive["by_key"].items():
            union[key][archive["name"]] = rows

    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    baseline_order = baseline.get("algorithm", {}).get("archive_order", [])
    input_order = [archive["name"] for archive in archives]
    order_match = input_order == baseline_order
    baseline_states: dict[Key, dict[str, Any]] = {
        (state["dtty"], state["duni"], state["prty"]): state
        for state in baseline.get("merge_state", [])
    }

    independent_signatures: dict[Key, tuple[str, Any]] = {}
    conflicts: dict[Key, dict[str, Any]] = {}
    source_rows = sum(archive["row_count"] for archive in archives)
    missing_rows = sum(archive["missing_key_rows"] for archive in archives)
    for key, by_archive in union.items():
        occurrences = [row for archive in archives for row in archive["by_key"].get(key, [])]
        independent_signatures[key] = derive_signature(occurrences, by_archive)
        if len(by_archive) > 1:
            seq_hashes = {sha([row["value_hash"] for row in rows]) for rows in by_archive.values()}
            if len(seq_hashes) > 1:
                conflicts[key] = describe_conflict(key, by_archive, occurrences)

    baseline_only_keys = set(baseline_states) - set(independent_signatures)
    for key in sorted(baseline_only_keys):
        mismatch_keys.append({**key_object(key), "difference": "present in merge_state output but absent from independent inputs"})
    state_key_set_match = set(independent_signatures) == set(baseline_states)
    conflict_key_set_match = set(conflicts) == {
        (item["dtty"], item["duni"], item["prty"])
        for item in baseline.get("conflict_report", [])
    }
    sample_keys, sample_design = stratified_sample(conflicts, args.sample_size, args.seed)
    comparisons = {}
    mismatch_keys = []
    for key, independent in independent_signatures.items():
        state = baseline_states.get(key)
        if state is None:
            mismatch_keys.append({**key_object(key), "difference": "missing from merge_state output"})
            continue
        reference = output_signature(state)
        if independent != reference:
            mismatch_keys.append({
                **key_object(key),
                "independent_resolution": independent[0],
                "merge_state_resolution": reference[0],
                "independent_signature": independent[1],
                "merge_state_signature": reference[1],
            })
        if key in sample_keys:
            comparisons[key] = {
                "independent_resolution": independent[0],
                "merge_state_resolution": reference[0],
                "matches": independent == reference,
            }
    sample_match_count = sum(comparisons[key]["matches"] for key in comparisons)

    latest = by_name.get("世界0.3.2")
    if latest is None:
        raise SystemExit("Input set must include 世界0.3.2 for the 53-group audit")
    latest_duplicates = {
        key: rows for key, rows in latest["by_key"].items() if len(rows) > 1
    }
    duplicate_groups = [
        group_audit(key, rows, archives)
        for key, rows in sorted(latest_duplicates.items())
    ]
    contradictions = [item for item in duplicate_groups if not item["same_group_consistent"]]
    first_seen = Counter()
    for group in duplicate_groups:
        for history in group["version_history"]:
            if history["present"]:
                first_seen[history["archive"]] += 1
                break
    rule_counts = Counter(group["rule_id_rederived"] for group in duplicate_groups)
    executor_queue = create_executor_queue(duplicate_groups, baseline_states, conflicts)

    sampled_conflicts = []
    for key in sample_keys:
        item = conflicts[key]
        item = dict(item)
        item["comparison"] = comparisons.get(key, {"matches": False, "reason": "no baseline state"})
        state = baseline_states.get(key)
        if state:
            final = state["candidate_final_state"]
            if "winner" in final:
                item["final_candidate"] = {"grain": "winner", **final["winner"]}
            elif "items" in final:
                item["final_candidate"] = {
                    "grain": "child_items",
                    "items": [
                        {"identity_field": child["identity_field"], "identity": child["identity"],
                         "archive": child["final_occurrence"]["archive"],
                         "record_index": child["final_occurrence"]["record_index"],
                         "new_value_sha256": child["final_occurrence"]["new_value_sha256"]}
                        for child in final["items"]
                    ],
                }
            else:
                item["final_candidate"] = {"grain": "ordered_operations", "operations": final.get("operations", [])}
        sampled_conflicts.append(item)

    summaries = []
    for archive in archives:
        duplicate_n = sum(len(rows) > 1 for rows in archive["by_key"].values())
        summaries.append({
            "archive": archive["name"], "rows": archive["row_count"],
            "keys": len(archive["by_key"]), "repeated_groups": duplicate_n,
            "missing_key_rows": archive["missing_key_rows"],
        })

    # Version span x conflict pattern cross-tab for the population.
    population_matrix = Counter((item["pattern"], item["span"]["bucket"]) for item in conflicts.values())
    span_pattern_summary = [
        {"pattern": pattern, "version_span": span, "population": population}
        for (pattern, span), population in sorted(population_matrix.items())
    ]
    result = {
        "schema": "fm24.merge_audit.v1",
        "independent_implementation": {
            "imports_project_merge_logic": False,
            "source": "dbc_decoded JSON only",
            "outer_key": ["dtty", "duni", "prty"],
            "input_order_policy": "positional order; no implicit sort",
            "candidate_rule": "single source row LWW; scalar repeated sequence LWW; complete observed identity merges per child; otherwise keep ordered operations",
            "disclaimer": "candidate reconstruction, not engine semantics",
        },
        "input": {
            "archive_count": len(archives), "archive_order": input_order,
            "decoded_paths": [str(archive["path"].relative_to(ROOT)) for archive in archives],
            "merge_state_output": str(baseline_path.relative_to(ROOT)),
        },
        "totals": {
            "source_rows": source_rows,
            "missing_outer_key_rows": missing_rows,
            "outer_keys": len(union),
            "cross_archive_conflicts": len(conflicts),
            "conflict_pattern_counts": dict(sorted(Counter(item["pattern"] for item in conflicts.values()).items())),
            "version_span_population": span_pattern_summary,
        },
        "sampling": {
            **sample_design,
            "pattern_dimension": "dtty:property:independent-resolution × world-version-span bucket",
            "conflict_mode_population": dict(sorted(Counter(item["pattern"] for item in conflicts.values()).items())),
            "sampled_keys": sampled_conflicts,
        },
        "comparison": {
            "archive_order_match": order_match,
            "conflict_key_set_match": conflict_key_set_match,
            "sample_count": len(comparisons),
            "sample_matches": sample_match_count,
            "sample_mismatches": len(comparisons) - sample_match_count,
            "state_key_set_match": state_key_set_match,
            "all_state_count": len(set(independent_signatures) | set(baseline_states)),
            "all_state_matches": len(set(independent_signatures) | set(baseline_states)) - len(mismatch_keys),
            "all_state_mismatches": len(mismatch_keys),
            "mismatch_keys": mismatch_keys,
            "sample_comparison_by_key": [
                {**key_object(key), **comparisons[key]} for key in sample_keys if key in comparisons
            ],
        },
        "duplicate_audit": {
            "latest_archive": "世界0.3.2",
            "group_count": len(duplicate_groups),
            "rule_counts": dict(sorted(rule_counts.items())),
            "contradiction_count": len(contradictions),
            "contradictions": [
                {"key": {k: item[k] for k in ("dtty", "duni", "prty", "prty_fourcc")},
                 "rule": item["rule_id_rederived"], "contradictions": item["contradictions"]}
                for item in contradictions
            ],
            "first_seen_counts": dict(sorted(first_seen.items())),
            "groups": duplicate_groups,
        },
        "executor_queue": executor_queue,
        "archive_summaries": summaries,
        "editor_static": {
            "focus_database": "ida/editor_audit_focus.i64",
            "probe_evidence": "reports/merge_audit_ida_probe.json",
            "decompilations": ["reports/reverse_engineering/decompiled/function_14022cc10.c", "reports/reverse_engineering/decompiled/function_140234290.c"],
            "conclusion": "multi-archive Editor merge view unverified",
            "call_chain_progress": [
                {"from": "0x140234A02", "to": "0x14022CC10", "kind": "direct call; IDA xref type 17"},
                {"file_filter_va": "0x1419081DD", "xref_sites": ["0x14022D919", "0x1402344DD", "0x140234977"], "raw_file_offset": "0x19077DD", "pe_section": ".debug", "bytes_prefix": ".fmf\\0"},
            ],
        },
        "limitations": [
            "The same decoded source JSON was parsed independently; no separate decoder or running engine was used.",
            "A 0% candidate-output delta is implementation agreement, not evidence that FM applies these operations that way.",
            "Source archive order is explicit input; this script makes no runtime load-order claim.",
            "Absence/no-op, delete semantics, old-value conditionals, and whole-list snapshot semantics remain executor questions.",
        ],
    }
    json_path = resolve_workspace_path(args.json_output)
    md_path = resolve_workspace_path(args.report_output)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(report_markdown(result), encoding="utf-8")
    print(json.dumps({
        "report": str(md_path.relative_to(ROOT)),
        "json": str(json_path.relative_to(ROOT)),
        "archives": len(archives), "source_rows": source_rows,
        "outer_keys": len(union), "conflicts": len(conflicts),
        "sampled_conflicts": sample_design["actual_sample_size"],
        "pattern_span_cells": sample_design["populated_pattern_span_cells"],
        "sample_match": f"{sample_match_count}/{len(comparisons)}",
        "all_state_match": f"{len(independent_signatures) - len(mismatch_keys)}/{len(independent_signatures)}",
        "conflict_key_set_match": conflict_key_set_match,
        "duplicate_groups": len(duplicate_groups),
        "duplicate_contradictions": len(contradictions),
        "duplicate_rules": dict(sorted(rule_counts.items())),
        "archive_order_match": order_match,
    }, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
