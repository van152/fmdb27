#!/usr/bin/env python3
"""Extract user Ssds corner-stand intent from editor-data tree JSON exports.

Reads the two parsed tree JSONs (baseline 世界0.3.2 and user-fixed 世界0.3.2-球场修复),
finds every db_change record targeting property 1400071283 (Ssds), normalises the
shapes seen in both exports, groups by stadium db_unique_id and writes
reports/editor_gen/batch_corner_stands/意图清单.json.

Read-only on user files; all output stays inside reports/editor_gen/batch_corner_stands/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "reports" / "editor_data"
OUT_DIR = ROOT / "reports" / "editor_gen" / "batch_corner_stands"
SSDS_PROPERTY = 1400071283

ITEM_FIELDS = ("indx", "capc", "cond", "sage", "exis", "iuse", "tclo",
               "seat", "roof", "rofs", "tunn", "reno")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def flatten_record(node: dict) -> dict:
    out: dict = {}
    for child in node.get("children") or []:
        cid = child.get("id")
        if "value" in child and child.get("tag") != "record":
            if cid is None:
                out.setdefault("_anon", []).append(child["value"])
            else:
                out[cid] = child["value"]
        elif child.get("tag") == "record":
            sub = flatten_record(child)
            if cid is None:
                out.setdefault("_anon_records", []).append(sub)
            else:
                out[cid] = sub
        elif child.get("tag") == "list":
            items = []
            for grand in child.get("children") or []:
                if grand.get("tag") == "record":
                    items.append(flatten_record(grand))
                elif "value" in grand:
                    items.append(grand["value"])
            if cid is None:
                out.setdefault("_anon_lists", []).append(items)
            else:
                out[cid] = items
    return out


def find_db_change_records(root: dict) -> list[dict]:
    records: list[dict] = []
    stack = [root]
    while stack:
        node = stack.pop()
        if not isinstance(node, dict):
            continue
        if node.get("tag") == "list" and node.get("id") == "db_changes":
            for child in node.get("children") or []:
                if child.get("tag") == "record":
                    records.append(child)
            continue
        stack.extend(node.get("children") or [])
    return records


FIELD_ALIASES = {
    "indx": "indx", "index": "indx",
    "capc": "capc", "capacity": "capc",
    "cond": "cond", "condition": "cond",
    "sage": "sage", "age": "sage",
    "exis": "exis", "exists": "exis",
    "iuse": "iuse", "in_use": "iuse",
    "tclo": "tclo",
    "seat": "seat",
    "roof": "roof",
    "rofs": "rofs", "roof_seats": "rofs",
    "tunn": "tunn", "tunnel": "tunn",
    "reno": "reno",
}


def normalise_bool(value) -> bool | None:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "1"}:
        return True
    if text in {"false", "0"}:
        return False
    return None


def parse_change(raw: dict) -> dict | None:
    flat = flatten_record(raw)
    if str(flat.get("property")) != str(SSDS_PROPERTY):
        return None
    duni = int(str(flat.get("db_unique_id")))
    dbid = duni & 0xFFFFFFFF
    if (duni >> 32) != dbid:
        return {"__error__": f"db_unique_id {duni} is not a repeated-u32 stadium id"}
    table_type = int(str(flat.get("database_table_type")))
    lsop_raw = None
    item: dict = {}
    nv = flat.get("new_value") or {}
    if isinstance(nv, dict):
        lsop_raw = nv.get("lsop")
        inner = nv.get("value") if isinstance(nv.get("value"), dict) else nv.get("new_value")
        if isinstance(inner, dict):
            # editor-export shape nests the item under value/new_value with odvl alongside
            payload = inner.get("new_value") if isinstance(inner.get("new_value"), dict) else inner
            for key, value in payload.items():
                canonical = FIELD_ALIASES.get(key)
                if canonical is None:
                    item[f"__unknown_{key}"] = value
                else:
                    item[canonical] = value
    lsop = None if lsop_raw is None else int(str(lsop_raw))
    # normalise values
    item_norm: dict = {}
    for key, value in item.items():
        if key.startswith("__unknown_"):
            item_norm[key] = value
        elif key in {"indx", "capc", "cond", "sage"}:
            item_norm[key] = int(str(value))
        else:
            flag = normalise_bool(value)
            item_norm[key] = flag if flag is not None else value
    return {
        "db_unique_id": duni,
        "dbid": dbid,
        "database_table_type": table_type,
        "lsop": lsop,
        "item": item_norm,
        "version": flat.get("version"),
        "db_random_id": flat.get("db_random_id"),
        "olvl_in_export": (inner or {}).get("odvl") if isinstance(inner, dict) else None,
        "raw_field_ids": sorted(flat.keys()),
    }


def main() -> int:
    sources = {
        "世界0.3.2(对照)": DATA / "世界0.3.2.tree.json",
        "世界0.3.2-球场修复(用户)": DATA / "世界0.3.2-球场修复.tree.json",
    }
    extracted: dict[str, list[dict]] = {}
    for label, path in sources.items():
        tree = json.loads(path.read_text(encoding="utf-8"))
        raw_changes = find_db_change_records(tree)
        parsed = [c for c in (parse_change(raw) for raw in raw_changes) if c]
        extracted[label] = parsed
        print(f"{label}: db_change={len(raw_changes)} ssds={len(parsed)}")

    user_key = "世界0.3.2-球场修复(用户)"
    user_changes = extracted[user_key]
    errors = [c for c in user_changes if "__error__" in c]
    if errors:
        print(f"[fail] malformed db_unique_id entries: {errors[:5]}")
        return 1

    by_stadium: dict[int, dict] = {}
    for change in user_changes:
        dbid = change["dbid"]
        entry = by_stadium.setdefault(dbid, {
            "DBID": dbid,
            "db_unique_id": change["db_unique_id"],
            "attempts": [],
            "slots": {},
            "lsop_values": set(),
        })
        entry["attempts"].append({
            "lsop": change["lsop"],
            "item": change["item"],
            "version": change["version"],
            "db_random_id": change["db_random_id"],
        })
        entry["lsop_values"].add(change["lsop"])
        slot = change["item"].get("indx")
        slot_entry = entry["slots"].setdefault(str(slot), {"fields": {}, "attempt_count": 0})
        slot_entry["attempt_count"] += 1
        for key, value in change["item"].items():
            if key == "indx":
                continue
            previous = slot_entry["fields"].get(key)
            if previous is not None and previous != value:
                slot_entry.setdefault("conflicts", []).append({key: [previous, value]})
            slot_entry["fields"][key] = value

    identical = extracted["世界0.3.2(对照)"] == extracted[user_key]
    print(f"baseline and user trees Ssds changes identical: {identical}")

    intent_stadiums = []
    for dbid in sorted(by_stadium):
        entry = by_stadium[dbid]
        target_slots = sorted(int(s) for s in entry["slots"])
        per_slot = []
        for slot_str in sorted(entry["slots"], key=int):
            fields = entry["slots"][slot_str]["fields"]
            per_slot.append({
                "indx": int(slot_str),
                "target_fields": fields,
                "attempt_count": entry["slots"][slot_str]["attempt_count"],
                "conflicts": entry["slots"][slot_str].get("conflicts", []),
            })
        intent_stadiums.append({
            "DBID": dbid,
            "db_unique_id": entry["db_unique_id"],
            "attempt_lsop_values": sorted(str(v) for v in entry["lsop_values"] if v is not None),
            "attempted_slots": target_slots,
            "slot_targets": per_slot,
            "attempt_count": len(entry["attempts"]),
        })

    summary = {
        "sources": {label: str(path) for label, path in sources.items()},
        "ssds_db_change_counts": {label: len(records) for label, records in extracted.items()},
        "baseline_user_identical": identical,
        "stadium_count": len(intent_stadiums),
        "attempt_count": len(user_changes),
        "lsop_histogram": {},
        "slot_histogram": {},
        "stadiums": intent_stadiums,
    }
    lsop_hist: dict[str, int] = {}
    slot_hist: dict[str, int] = {}
    for change in user_changes:
        lsop_hist[str(change["lsop"])] = lsop_hist.get(str(change["lsop"]), 0) + 1
        slot = change["item"].get("indx")
        slot_hist[str(slot)] = slot_hist.get(str(slot), 0) + 1
    summary["lsop_histogram"] = lsop_hist
    summary["slot_histogram"] = slot_hist

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "意图清单.json"
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE {out_path}")
    print(f"stadiums={len(intent_stadiums)} attempts={len(user_changes)} lsop={lsop_hist} slots={slot_hist}")
    for st in intent_stadiums[:8]:
        print(" DBID", st["DBID"], "slots", st["attempted_slots"],
              "fields0", st["slot_targets"][0]["target_fields"] if st["slot_targets"] else {})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
