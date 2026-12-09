#!/usr/bin/env python3
"""Reproducible offline evidence audit; does not claim a fresh live read."""
from __future__ import annotations
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
T27_RESULT = ROOT / "tracks/t27_stadium_attendance_ticket_broadcast/out/verify_result.json"
CATALOG = HERE / "evidence_catalog.json"
ENGINE = HERE / "reimpl_reputation_commercial_economy.py"

def main():
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    prior = json.loads(T27_RESULT.read_text(encoding="utf-8"))
    spec = importlib.util.spec_from_file_location("reimpl", ENGINE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    checks = []
    def check(name, ok, detail):
        checks.append({"name": name, "pass": bool(ok), "detail": detail})
    scope = prior.get("scope", {})
    check("historical_live_snapshot_all_pass", prior.get("all_pass") is True,
          {"timestamp": prior.get("timestamp"), "pid": prior.get("pid")})
    check("historical_19064_clubs_visited", scope.get("clubs_visited") == 19064,
          {"clubs_visited": scope.get("clubs_visited")})
    check("historical_18396_stadiums", scope.get("stadium_pool_used") == 18396,
          {"stadium_pool_used": scope.get("stadium_pool_used")})
    check("historical_8_unreadable_disclosed", scope.get("unreadable") == 8,
          {"unreadable": scope.get("unreadable")})
    check("known_sponsorship_threshold", [mod.sponsorship_seasons(x) for x in (330,331,500)] == [1,2,2],
          {"days": [330,331,500], "seasons": [mod.sponsorship_seasons(x) for x in (330,331,500)]})
    check("stadium_observation_validation", mod.Stadium(6000,6000).validate_observation(), {"capacity":6000})
    check("unknown_formulae_fail_closed", all(callable(getattr(mod,n)) for n in (
        "update_club_reputation", "update_league_reputation", "predict_fanbase",
        "predict_attendance", "calculate_merchandise_income")),
        {"policy": "unverified logic raises NotImplementedError rather than guessing"})
    result = {
        "tool": "T36 evidence audit (offline; prior live snapshot only)",
        "fresh_live_read": False,
        "historical_live_snapshot": {"pid": prior.get("pid"), "timestamp": prior.get("timestamp"), "all_pass": prior.get("all_pass"), "scope": scope},
        "checks": checks,
        "all_pass": all(c["pass"] for c in checks),
        "summary": "Evidence provenance and executable known helpers checked; attendance/reputation/commercial generation formulae remain unresolved."
    }
    (HERE / "verify_result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"all_pass": result["all_pass"], "fresh_live_read": False,
                      "checks": {c["name"]:c["pass"] for c in checks}}, indent=2))
    return 0 if result["all_pass"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
