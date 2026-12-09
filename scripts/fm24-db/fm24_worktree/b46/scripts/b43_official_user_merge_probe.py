#!/usr/bin/env python3
"""Compare official Stadium improvements DBC keys with user archive keys.

Reads only the existing decoded DBC JSONs under the read-only
reports/editor_fmf/dbc_decoded junction. Writes only a small summary to the
worktree. It measures collisions and payload sequence differences; it does not
infer Editor load order, merge policy, or whether the official archive is in an
Editor view.

Examples:
  py -V:3.12 -I scripts/b43_official_user_merge_probe.py
  py -V:3.12 -I scripts/b43_official_user_merge_probe.py --help

Exit codes: 0 = comparison completed, 1 = malformed source data, 2 = usage / fatal.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DECODED = ROOT / "reports" / "editor_fmf" / "dbc_decoded"
OFFICIAL = DECODED / "Stadium improvements.json"
USERS = [
    "世界0.25.json", "世界0.25a.json", "世界0.26.json", "世界0.26.1.json",
    "世界0.26.2-test.json", "世界0.26.2.json", "世界0.3.json",
    "世界0.3.1.json", "世界0.3.2.json", "中国入欧洲.json",
    "英格兰入欧+无劳工证+12-5.json", "工农杯.json",
]
OUT_DEFAULT = ROOT / "reports" / "editor_gen" / "b43_official_user_merge_probe.json"


def field_name(field: dict[str, Any]) -> str | None:
    return field.get("field_code_reversed_candidate") or field.get("field_code_raw")


def field_map(node: Any) -> dict[str, Any]:
    if not isinstance(node, dict):
        return {}
    result = {}
    for field in node.get("fields", []):
        name = field_name(field)
        if name:
            result[name] = field.get("value")
    return result


def scalar(node: Any) -> Any:
    return node.get("value") if isinstance(node, dict) else None


def semantic_value(node: Any) -> Any:
    if not isinstance(node, dict):
        if isinstance(node, list):
            return [semantic_value(item) for item in node]
        return node
    wire = node.get("wire_type")
    if wire == "0x0a" or "fields" in node:
        return {"wire_type": wire, "fields": [
            {"code": field_name(field), "value": semantic_value(field.get("value"))}
            for field in node.get("fields", [])
        ]}
    if wire == "0x0b" or "items" in node:
        return {"wire_type": wire, "items": [semantic_value(item) for item in node.get("items", [])]}
    if "raw_hex" in node:
        return {"wire_type": wire, "raw_hex": node["raw_hex"]}
    if "value" in node:
        return {"wire_type": wire, "value": semantic_value(node["value"])}
    ignored = {"offset", "index", "field_count", "item_count", "byte_length"}
    return {key: semantic_value(value) for key, value in sorted(node.items()) if key not in ignored}


def fourcc(value: int) -> str:
    try:
        raw = int(value).to_bytes(4, "big", signed=False)
        text = raw.decode("latin-1")
        return text if all(32 <= ord(char) < 127 for char in text) else f"0x{int(value):08x}"
    except (OverflowError, TypeError, ValueError):
        return str(value)


def lexical_workspace_path(text: str) -> Path:
    path = Path(text)
    if not path.is_absolute():
        path = ROOT / path
    path = Path(__import__("os").path.abspath(path))
    if not path.is_relative_to(ROOT):
        raise ValueError(f"path must be lexically inside worktree: {path}")
    return path


def load_summary(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(path)
    document = json.loads(path.read_text(encoding="utf-8"))
    rows = (document.get("db_changes_table") or {}).get("records") or []
    by_key: dict[tuple[int, int, int], list[dict[str, Any]]] = defaultdict(list)
    missing = 0
    prop_counts: Counter[str] = Counter()
    for fallback_index, row in enumerate(rows):
        fields = field_map(row)
        values = tuple(scalar(fields.get(name)) for name in ("dtty", "duni", "prty"))
        if len(values) != 3 or any(not isinstance(value, int) for value in values):
            missing += 1
            continue
        key = (values[0], values[1], values[2])
        value = fields.get("nwvl")
        canonical = json.dumps(semantic_value(value), ensure_ascii=False,
                              sort_keys=True, separators=(",", ":"))
        inner = field_map(value)
        valu = field_map(inner.get("valu"))
        indx = scalar(valu.get("indx"))
        by_key[key].append({
            "sha256": __import__("hashlib").sha256(canonical.encode("utf-8")).hexdigest(),
            "record_index": row.get("index", fallback_index),
            "indx": indx,
        })
        prop_counts[fourcc(key[2])] += 1
    return {
        "name": path.stem,
        "record_count": len(rows),
        "missing_identity_fields": missing,
        "by_key": dict(by_key),
        "property_record_counts": prop_counts,
    }


def key_json(key: tuple[int, int, int]) -> dict[str, Any]:
    return {"dtty": key[0], "duni": key[1], "prty": key[2], "prty_fourcc": fourcc(key[2])}


def compare(official: dict[str, Any], user: dict[str, Any]) -> dict[str, Any]:
    off, usr = official["by_key"], user["by_key"]
    common = sorted(off.keys() & usr.keys())
    same = [key for key in common if [x["sha256"] for x in off[key]] == [x["sha256"] for x in usr[key]]]
    same_set = set(same)
    different = [key for key in common if key not in same_set]
    singleton_conflicts = [key for key in different if len(off[key]) == len(usr[key]) == 1]
    off_repeat_user_single = [key for key in different if len(off[key]) > 1 and len(usr[key]) == 1]
    off_single_user_repeat = [key for key in different if len(off[key]) == 1 and len(usr[key]) > 1]
    both_repeat = [key for key in different if len(off[key]) > 1 and len(usr[key]) > 1]
    ssds = [key for key in common if key[0] == 21 and fourcc(key[2]) == "Ssds"]
    ssds_detail = []
    for key in ssds[:32]:
        ssds_detail.append({
            **key_json(key),
            "official_rows": len(off[key]),
            "user_rows": len(usr[key]),
            "official_indx_values": sorted({str(r["indx"]) for r in off[key] if r["indx"] is not None}),
            "user_indx_values": sorted({str(r["indx"]) for r in usr[key] if r["indx"] is not None}),
            "ordered_sequence_equal": key in same,
        })
    examples = []
    for key in different[:20]:
        examples.append({
            **key_json(key),
            "official_rows": len(off[key]),
            "user_rows": len(usr[key]),
            "official_sequence_sha256": __import__("hashlib").sha256(
                "|".join(r["sha256"] for r in off[key]).encode()).hexdigest(),
            "user_sequence_sha256": __import__("hashlib").sha256(
                "|".join(r["sha256"] for r in usr[key]).encode()).hexdigest(),
            "official_record_indexes": [r["record_index"] for r in off[key][:8]],
            "user_record_indexes": [r["record_index"] for r in usr[key][:8]],
        })
    return {
        "archive": user["name"],
        "dbc_records": user["record_count"],
        "unique_outer_keys": len(usr),
        "repeated_outer_key_groups": sum(len(rows) > 1 for rows in usr.values()),
        "official_user_common_outer_keys": len(common),
        "same_ordered_new_value_sequences": len(same),
        "different_ordered_new_value_sequences": len(different),
        "different_singleton_singleton_keys": len(singleton_conflicts),
        "different_official_repeat_user_singleton": len(off_repeat_user_single),
        "different_official_singleton_user_repeat": len(off_single_user_repeat),
        "different_both_repeated": len(both_repeat),
        "official_only_outer_keys": len(off.keys() - usr.keys()),
        "user_only_outer_keys": len(usr.keys() - off.keys()),
        "ssds_common_outer_keys": len(ssds),
        "ssds_common_detail": ssds_detail,
        "different_key_examples": examples,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--official", default=str(OFFICIAL), help="official decoded DBC JSON (read-only)")
    ap.add_argument("--users", nargs="*", default=[str(DECODED / name) for name in USERS],
                    help="user decoded DBC JSONs (read-only); default: the 12 documented archives")
    ap.add_argument("--json", default=str(OUT_DEFAULT), help="small summary JSON output inside the worktree")
    args = ap.parse_args(argv)
    try:
        official_path = lexical_workspace_path(args.official)
        user_paths = [lexical_workspace_path(p) for p in args.users]
        official = load_summary(official_path)
        comparisons = []
        for path in user_paths:
            user = load_summary(path)
            comparisons.append(compare(official, user))
            del user
        out = lexical_workspace_path(args.json)
        result = {
            "script": "scripts/b43_official_user_merge_probe.py",
            "official_archive": official["name"],
            "official_dbc_records": official["record_count"],
            "official_missing_identity_fields": official["missing_identity_fields"],
            "official_unique_outer_keys": len(official["by_key"]),
            "official_repeated_outer_key_groups": sum(len(rows) > 1 for rows in official["by_key"].values()),
            "official_property_record_counts": dict(sorted(official["property_record_counts"].items())),
            "comparisons": comparisons,
            "scope_note": "Source JSON is independent official/user data, but this is offline key/payload comparison only. It does not establish that Pre-Game Editor loads both sets, any archive order, or merge/override behavior.",
            "evidence_level": "L2 for source corpus provenance; offline comparison itself is not L3 policy evidence and is not L4",
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"official {official['name']}: records={official['record_count']} keys={len(official['by_key'])}; "
              f"compared {len(comparisons)} user archives")
        for item in comparisons:
            print(f"{item['archive']}: common={item['official_user_common_outer_keys']} "
                  f"different={item['different_ordered_new_value_sequences']} "
                  f"singleton-conflicts={item['different_singleton_singleton_keys']} "
                  f"Ssds-common={item['ssds_common_outer_keys']}")
        print(f"wrote {out}")
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1 if isinstance(exc, json.JSONDecodeError) else 2


if __name__ == "__main__":
    raise SystemExit(main())
