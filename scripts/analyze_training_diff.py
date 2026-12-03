#!/usr/bin/env python3
"""Diff before/after player snapshots without assuming FM27 field semantics.

Input JSON shape: {"players":[{"uid":123,"fields":{"CA":...}}]}. This
analyzes decoded snapshots only; it does not validate Editor XML/FMF legality.
"""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
import fm27_config as cfg

OUT_DIR = cfg.SCRATCH_DIR / "w10_overnight_autonomy" / "a1_probe_factory_fmf" / "out"


def load_snapshot(path: Path) -> dict[str, dict]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("players"), list):
        raise ValueError(f"{path}: expected object containing a players array")
    result = {}
    for i, item in enumerate(raw["players"]):
        if not isinstance(item, dict) or "uid" not in item or not isinstance(item.get("fields"), dict):
            raise ValueError(f"{path}: players[{i}] must contain uid and fields object")
        uid = str(item["uid"])
        if uid in result:
            raise ValueError(f"{path}: duplicate uid {uid}")
        result[uid] = item["fields"]
    return result


def diff(before: dict[str, dict], after: dict[str, dict]) -> dict:
    before_ids, after_ids = set(before), set(after)
    changed = []
    field_counts: Counter[str] = Counter()
    for uid in sorted(before_ids & after_ids):
        a, b = before[uid], after[uid]
        changes = {}
        for key in sorted(set(a) | set(b)):
            av, bv = a.get(key), b.get(key)
            if key not in a or key not in b or av != bv:
                changes[key] = {"before": av if key in a else {"$missing": True},
                                "after": bv if key in b else {"$missing": True}}
                field_counts[key] += 1
        if changes:
            changed.append({"uid": uid, "changed_fields": changes})
    same = len(before_ids & after_ids) - len(changed)
    return {
        "status": "snapshot_diff_complete",
        "meaning": "structural JSON value differences only; no FM27 field semantics or XML/FMF validity inferred",
        "counts": {
            "before_players": len(before), "after_players": len(after),
            "added_uids": len(after_ids - before_ids), "removed_uids": len(before_ids - after_ids),
            "shared_uids": len(before_ids & after_ids), "unchanged_shared_players": same,
            "changed_shared_players": len(changed),
        },
        "added_uids": sorted(after_ids - before_ids),
        "removed_uids": sorted(before_ids - after_ids),
        "changed_field_player_counts": dict(sorted(field_counts.items())),
        "player_diffs": changed,
    }


def selftest() -> None:
    b = {"10": {"CA": 50, "age": 20}, "11": {"CA": 40}}
    a = {"10": {"CA": 51, "age": 20}, "12": {"CA": 30}}
    d = diff(b, a)
    assert d["counts"] == {"before_players": 2, "after_players": 2, "added_uids": 1,
                           "removed_uids": 1, "shared_uids": 1, "unchanged_shared_players": 0,
                           "changed_shared_players": 1}
    assert d["changed_field_player_counts"] == {"CA": 1}
    assert d["player_diffs"][0]["changed_fields"]["CA"] == {"before": 50, "after": 51}


def write_output(path: Path, report: dict) -> None:
    root = OUT_DIR.resolve()
    dest = path.resolve()
    if not dest.is_relative_to(root) or dest == root:
        raise ValueError(f"output must be inside {root}")
    if dest.exists() and (not dest.is_file() or dest.stat().st_nlink != 1):
        raise ValueError("unsafe existing output path")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selftest", action="store_true", help="run synthetic structural-diff test")
    p.add_argument("--before", type=Path, help="decoded before-snapshot JSON")
    p.add_argument("--after", type=Path, help="decoded after-snapshot JSON")
    p.add_argument("--out", type=Path, help="report path (must remain under task out directory)")
    a = p.parse_args()
    if a.selftest:
        if a.before or a.after or a.out:
            p.error("--selftest cannot be combined with snapshot arguments")
        try:
            selftest()
            print("analyze_training_diff selftest: PASS")
            return 0
        except AssertionError as exc:
            print(f"selftest failed: {exc}", file=sys.stderr)
            return 1
    if not (a.before and a.after and a.out):
        p.error("provide --before, --after and --out, or use --selftest")
    try:
        result = diff(load_snapshot(a.before), load_snapshot(a.after))
        result["created_utc"] = datetime.now(timezone.utc).isoformat()
        result["inputs"] = {"before": str(a.before.resolve()), "after": str(a.after.resolve())}
        write_output(a.out, result)
        print(json.dumps({"status": result["status"], "counts": result["counts"],
                          "output": str(a.out.resolve())}, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
