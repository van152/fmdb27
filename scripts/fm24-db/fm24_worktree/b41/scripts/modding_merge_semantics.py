#!/usr/bin/env python3
"""Compare DBC db_changes across FMF archives without claiming an engine load order.

The order of --files is retained as a *candidate* order for last-source-wins
summaries. It is not proof of Football Manager's runtime ordering or merge rule.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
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


def semantic_value(node: Any) -> Any:
    """Keep DBC wire values and ordered record/list structure, discard byte offsets."""
    if not isinstance(node, dict):
        if isinstance(node, list):
            return [semantic_value(item) for item in node]
        return node

    wire = node.get("wire_type")
    if wire == "0x0a" or "fields" in node:
        fields = []
        for field in node.get("fields", []):
            fields.append({
                "code": field.get("field_code_reversed_candidate") or field.get("field_code_raw"),
                "value": semantic_value(field.get("value")),
            })
        return {"wire_type": wire, "fields": fields}
    if wire == "0x0b" or "items" in node:
        return {
            "wire_type": wire,
            "items": [semantic_value(item) for item in node.get("items", [])],
        }
    if "raw_hex" in node:
        return {"wire_type": wire, "raw_hex": node["raw_hex"]}
    if "value" in node:
        return {"wire_type": wire, "value": semantic_value(node["value"])}

    # Defensive fallback for future decoder fields; offsets and parser bookkeeping
    # are intentionally excluded from semantic comparisons.
    ignored = {"offset", "index", "field_count", "item_count", "byte_length"}
    return {k: semantic_value(v) for k, v in sorted(node.items()) if k not in ignored}


def field_map(record: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for item in record.get("fields", []):
        name = item.get("field_code_reversed_candidate") or item.get("field_code_raw")
        if name:
            result[name] = item.get("value")
    return result


def scalar_value(node: Any) -> Any:
    if isinstance(node, dict):
        return node.get("value")
    return None


def property_code(value: int) -> str:
    try:
        raw = int(value).to_bytes(4, "big", signed=False)
        text = raw.decode("latin-1")
        return text if all(32 <= ord(ch) < 127 for ch in text) else f"0x{value:08x}"
    except (OverflowError, ValueError, TypeError):
        return str(value)


def find_named_value(value: Any, wanted: str) -> list[Any]:
    """Find nested DBC field values by decoded field code, preserving order."""
    found: list[Any] = []
    if not isinstance(value, dict):
        return found
    if value.get("wire_type") == "0x0a" or "fields" in value:
        for field in value.get("fields", []):
            name = field.get("field_code_reversed_candidate") or field.get("field_code_raw")
            if name == wanted:
                found.append(scalar_value(field.get("value")))
            found.extend(find_named_value(field.get("value"), wanted))
    elif value.get("wire_type") == "0x0b" or "items" in value:
        for item in value.get("items", []):
            found.extend(find_named_value(item, wanted))
    return found


def load_archive(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    table = data.get("db_changes_table") or {}
    records = table.get("records") or []
    by_key: dict[tuple[int, int, int], list[dict[str, Any]]] = defaultdict(list)
    missing = 0
    per_table_records: Counter[str] = Counter()

    for row in records:
        fields = field_map(row)
        table_type = scalar_value(fields.get("dtty"))
        duni = scalar_value(fields.get("duni"))
        prty = scalar_value(fields.get("prty"))
        if not all(isinstance(v, int) for v in (table_type, duni, prty)):
            missing += 1
            continue
        key = (table_type, duni, prty)
        new_value = fields.get("nwvl")
        semantic = semantic_value(new_value)
        item = {
            "record_index": row.get("index"),
            "record_offset": row.get("offset"),
            "version": scalar_value(fields.get("vers")),
            "rdui": scalar_value(fields.get("rdui")),
            "new_value": semantic,
            "new_value_sha256": digest(semantic),
            "new_value_wire_type": new_value.get("wire_type") if isinstance(new_value, dict) else None,
            "nested_lsop_values": find_named_value(new_value, "lsop"),
        }
        by_key[key].append(item)
        per_table_records[str(table_type)] += 1

    duplicate_groups = {k: v for k, v in by_key.items() if len(v) > 1}
    return {
        "path": path,
        "name": path.stem,
        "records": len(records),
        "missing_key_fields": missing,
        "by_key": dict(by_key),
        "per_table_records": per_table_records,
        "duplicate_groups": duplicate_groups,
    }


def key_object(key: tuple[int, int, int]) -> dict[str, Any]:
    table_type, duni, prty = key
    return {
        "dtty": table_type,
        "duni": duni,
        "prty": prty,
        "prty_fourcc_candidate": property_code(prty),
    }


def sequence_of(archive: dict[str, Any], key: tuple[int, int, int]) -> list[Any]:
    return [item["new_value"] for item in archive["by_key"].get(key, [])]


def sequence_hash(archive: dict[str, Any], key: tuple[int, int, int]) -> str:
    return digest(sequence_of(archive, key))


def pairwise_matrix(archives: list[dict[str, Any]]) -> list[dict[str, Any]]:
    matrix = []
    for left_index, left in enumerate(archives):
        for right in archives[left_index + 1:]:
            left_keys = set(left["by_key"])
            right_keys = set(right["by_key"])
            shared = left_keys & right_keys
            changed = sum(sequence_of(left, k) != sequence_of(right, k) for k in shared)
            matrix.append({
                "left": left["name"],
                "right": right["name"],
                "shared_outer_keys": len(shared),
                "same_ordered_new_value_sequence": len(shared) - changed,
                "different_ordered_new_value_sequence": changed,
                "left_only_keys": len(left_keys - right_keys),
                "right_only_keys": len(right_keys - left_keys),
            })
    return matrix


def transitions(archives: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results = []
    for left, right in zip(archives, archives[1:]):
        left_keys = set(left["by_key"])
        right_keys = set(right["by_key"])
        shared = left_keys & right_keys
        changed = sum(sequence_of(left, k) != sequence_of(right, k) for k in shared)
        results.append({
            "from": left["name"],
            "to": right["name"],
            "shared_outer_keys": len(shared),
            "same_sequence": len(shared) - changed,
            "changed_sequence": changed,
            "added_outer_keys": len(right_keys - left_keys),
            "absent_in_next_file": len(left_keys - right_keys),
        })
    return results


def summarize(archives: list[dict[str, Any]], sample_limit: int) -> dict[str, Any]:
    names = [a["name"] for a in archives]
    by_key_across: dict[tuple[int, int, int], dict[str, list[dict[str, Any]]]] = defaultdict(dict)
    for archive in archives:
        for key, occurrences in archive["by_key"].items():
            by_key_across[key][archive["name"]] = occurrences

    shared_keys = {k: v for k, v in by_key_across.items() if len(v) > 1}
    all_candidate_sources = Counter(
        next(name for name in reversed(names) if name in appearances)
        for appearances in by_key_across.values()
    )
    final_name = names[-1]
    union_state = {
        "union_outer_keys": len(by_key_across),
        "keys_absent_from_last_archive": sum(final_name not in appearances for appearances in by_key_across.values()),
        "keys_only_in_last_archive": sum(len(appearances) == 1 and final_name in appearances for appearances in by_key_across.values()),
        "last_source_candidate_counts": dict(all_candidate_sources),
        "policy_hypothesis": "For a key present in multiple archives, choose the final archive in the supplied order that contains it; this is a comparison model, not proven game behavior. Repeated rows remain sequences and may require field/list-operation semantics.",
    }
    conflict_keys = {
        k: v for k, v in shared_keys.items()
        if len({digest([x["new_value"] for x in v[name]]) for name in v}) > 1
    }

    candidate_winners = Counter()
    ambiguous_repeated = 0
    collision_rows = []
    for key, appearances in shared_keys.items():
        winner_name = next(name for name in reversed(names) if name in appearances)
        max_occurrences = max(len(v) for v in appearances.values())
        is_ambiguous = max_occurrences > 1
        ambiguous_repeated += int(is_ambiguous)
        candidate_winners[winner_name] += 1
        if key not in conflict_keys:
            continue
        sequence_hashes = {}
        occurrence_counts = {}
        for name in names:
            if name not in appearances:
                continue
            seq = [item["new_value"] for item in appearances[name]]
            sequence_hashes[name] = digest(seq)
            occurrence_counts[name] = len(seq)
        collision_rows.append({
            **key_object(key),
            "conflict": key in conflict_keys,
            "archives": list(sequence_hashes),
            "sequence_sha256_by_archive": sequence_hashes,
            "occurrences_by_archive": occurrence_counts,
            "last_source_candidate": winner_name,
            "last_source_candidate_occurrences": len(appearances[winner_name]),
            "whole_key_winner_ambiguous_due_to_repeated_rows": is_ambiguous,
        })
    collision_rows.sort(key=lambda row: (row["dtty"], row["duni"], row["prty"]))
    repeated_samples = []
    for key, appearances in sorted(shared_keys.items(), key=lambda item: item[0]):
        if not any(len(items) > 1 for items in appearances.values()):
            continue
        per_archive = {}
        for name in names:
            if name not in appearances:
                continue
            items = appearances[name]
            per_archive[name] = {
                "occurrences": len(items),
                "record_indices": [item["record_index"] for item in items],
                "nested_lsop_values": [item["nested_lsop_values"] for item in items],
                "first_new_value_samples": [item["new_value"] for item in items[:2]],
            }
        repeated_samples.append({**key_object(key), "per_archive": per_archive})
        if len(repeated_samples) >= sample_limit:
            break

    # For the world chain, test at least 20 changed singleton keys from v0.25
    # through v0.3.2. The candidate order is version-history order, not inferred
    # from the executable or mtime.
    validation_samples = []
    validation = None
    if len(archives) >= 2 and archives[0]["name"] == Path(WORLD_SERIES[0]).stem and archives[-1]["name"] == Path(WORLD_SERIES[-1]).stem:
        first, last = archives[0], archives[-1]
        for key in sorted(set(first["by_key"]) & set(last["by_key"])):
            first_seq = sequence_of(first, key)
            last_seq = sequence_of(last, key)
            if first_seq == last_seq:
                continue
            if len(first_seq) != 1 or len(last_seq) != 1:
                continue
            if any(len(a["by_key"].get(key, [])) > 1 for a in archives):
                continue
            revisions = [a["name"] for a in archives[1:] if key in a["by_key"] and sequence_of(a, key) != first_seq]
            winner = next((a for a in reversed(archives) if key in a["by_key"]), None)
            candidate_seq = sequence_of(winner, key) if winner else []
            passes = bool(winner and winner["name"] == last["name"] and candidate_seq == last_seq)
            validation_samples.append({
                **key_object(key),
                "first_record_index": first["by_key"][key][0]["record_index"],
                "changed_in_later_archives": revisions,
                "first_new_value": first_seq[0],
                "v0_3_2_new_value": last_seq[0],
                "candidate_last_source": winner["name"] if winner else None,
                "candidate_equals_v0_3_2": passes,
            })
            if len(validation_samples) >= sample_limit:
                break
        validation = {
            "requested_minimum": 20,
            "tested_sample_count": len(validation_samples),
            "passed_sample_count": sum(bool(x["candidate_equals_v0_3_2"]) for x in validation_samples),
            "all_passed": bool(validation_samples) and all(x["candidate_equals_v0_3_2"] for x in validation_samples),
            "acceptance_met": len(validation_samples) >= 20 and all(x["candidate_equals_v0_3_2"] for x in validation_samples),
            "sample_selection": "changed singleton (dtty,duni,prty) keys present in both 世界0.25 and 世界0.3.2; repeated groups excluded",
            "samples": validation_samples,
        }

    file_summaries = []
    for archive in archives:
        repeated_rows = sum(len(v) - 1 for v in archive["duplicate_groups"].values())
        file_summaries.append({
            "archive": archive["name"],
            "dbc_record_count": archive["records"],
            "keyed_record_count": sum(len(v) for v in archive["by_key"].values()),
            "unique_outer_keys": len(archive["by_key"]),
            "repeated_outer_key_groups": len(archive["duplicate_groups"]),
            "extra_rows_in_repeated_groups": repeated_rows,
            "missing_identity_fields": archive["missing_key_fields"],
            "record_count_by_dtty": dict(sorted(archive["per_table_records"].items(), key=lambda x: int(x[0]))),
        })

    return {
        "candidate_order": names,
        "key_scope": "Outer identity is (dtty, duni, prty); dtty is included because the same duni/prty pair is table-scoped. Repeated rows under one outer key are retained as an ordered sequence.",
        "order_warning": "This order is only the caller/default version sequence. It is not evidence of FM runtime file enumeration or Editor load order.",
        "archive_summaries": file_summaries,
        "pairwise_conflict_matrix": pairwise_matrix(archives),
        "adjacent_transitions": transitions(archives),
        "cross_file_outer_key_count": len(shared_keys),
        "cross_file_different_sequence_count": len(conflict_keys),
        "cross_file_same_sequence_count": len(shared_keys) - len(conflict_keys),
        "cross_file_keys_with_repeated_rows_in_any_archive": ambiguous_repeated,
        "candidate_last_source_counts_for_shared_keys": dict(candidate_winners),
        "candidate_union_state": union_state,
        "per_key_conflict_candidates": collision_rows,
        "different_sequence_samples": [
            row for row in collision_rows if row["conflict"]
        ][:sample_limit],
        "repeated_key_samples": repeated_samples,
        "v0_25_to_v0_3_2_singleton_validation": validation,
    }


def resolve_input(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not inside_root(path):
        raise ValueError(f"Input must be within the workspace: {value}")
    if not path.is_file() or path.suffix.lower() != ".json":
        raise ValueError(f"Not a JSON file: {value}")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--files", nargs="+", metavar="DBC_JSON",
        help="DBC JSON inputs in the candidate order to compare (default: 9 world revisions + 3 independent user files)",
    )
    parser.add_argument("--limit", type=int, default=50, help="maximum detailed sample rows (default: 50)")
    parser.add_argument("--output", default="reports/merge_semantics_results.json", help="JSON output path inside the workspace")
    args = parser.parse_args()

    if args.limit < 0:
        parser.error("--limit must be non-negative")
    names = args.files if args.files else [str(DECODED / name) for name in DEFAULT_FILES]
    paths = [resolve_input(name) for name in names]
    if len(paths) < 2:
        parser.error("provide at least two archives")
    if len({p.resolve() for p in paths}) != len(paths):
        parser.error("duplicate input path")

    archives = [load_archive(path) for path in paths]
    result = summarize(archives, args.limit)
    world_names = {Path(name).stem for name in WORLD_SERIES}
    standalone_names = {Path(name).stem for name in STANDALONE}
    world_archives = [archive for archive in archives if archive["name"] in world_names]
    if len(world_archives) >= 2:
        result["world_series"] = summarize(world_archives, args.limit)
    standalone_archives = [archive for archive in archives if archive["name"] in standalone_names]
    if len(standalone_archives) >= 2:
        result["standalone_archives"] = summarize(standalone_archives, args.limit)

    output = Path(args.output)
    if not output.is_absolute():
        output = ROOT / output
    output = output.resolve()
    if not inside_root(output):
        parser.error("--output must be inside the workspace")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"archives={len(archives)} candidate_order={', '.join(result['candidate_order'])}")
    print(f"shared_outer_keys={result['cross_file_outer_key_count']} changed_sequences={result['cross_file_different_sequence_count']} repeated-key-ambiguous={result['cross_file_keys_with_repeated_rows_in_any_archive']}")
    if result.get("world_series", {}).get("v0_25_to_v0_3_2_singleton_validation"):
        check = result["world_series"]["v0_25_to_v0_3_2_singleton_validation"]
        print(f"world-series 0.25->0.3.2 validation: {check['passed_sample_count']}/{check['tested_sample_count']} passed; acceptance_met={check['acceptance_met']}")
    print(f"wrote {output.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
