#!/usr/bin/env python3
"""Validate T33-03 evidence and report schema without inventing missing comparisons."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIRED = ["youth_intake", "age_decline", "reputation_uefa", "finance_ffp"]


def main():
    catalog = json.loads((ROOT / "season_rollover_diff_catalog.json").read_text(encoding="utf-8"))
    meta_path = ROOT / catalog["baseline"]["path"]
    checks = []

    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    checks.append({"name": "baseline_snapshot_present", "passed": bool(meta), "detail": str(meta_path)})
    date_ok = meta.get("current_date_str") == catalog["baseline"]["date_decoded"]
    checks.append({"name": "baseline_date_matches_catalog", "passed": date_ok,
                   "detail": meta.get("current_date_str", "missing")})
    counts_ok = (meta.get("arrays", {}).get("players", {}).get("count") == catalog["baseline"]["player_count"]
                 and meta.get("arrays", {}).get("clubs", {}).get("count") == catalog["baseline"]["club_count"])
    checks.append({"name": "baseline_array_counts_match", "passed": counts_ok})
    current_path = ROOT / catalog["current_attempt"]["path"]
    current = json.loads(current_path.read_text(encoding="utf-8")) if current_path.exists() else {}
    checks.append({"name": "current_snapshot_matches_catalog", "passed": bool(current) and
                   current.get("current_date_str") == catalog["current_attempt"]["date_decoded"] and
                   current.get("arrays", {}).get("players", {}).get("count") == catalog["current_attempt"]["player_count"],
                   "detail": str(current_path)})
    comparisons = {item.get("id"): item for item in catalog.get("comparisons", [])}
    for key in REQUIRED:
        measured = comparisons.get(key, {}).get("status") == "measured"
        checks.append({"name": f"{key}_season_diff_measured", "passed": measured,
                       "detail": comparisons.get(key, {}).get("status", "missing")})
    all_pass = all(c["passed"] for c in checks)
    result = {"all_pass": all_pass, "checks": checks,
              "summary": {"total": len(checks), "passed": sum(c["passed"] for c in checks),
                          "failed": sum(not c["passed"] for c in checks)}}
    (ROOT / "verify_result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
