from __future__ import annotations
import hashlib, json, math
from pathlib import Path
from reimpl_competition_rules import (rolling_weighted_coefficient, weighted_club_reputation,
    allocate_pool, check_registration, promote_reputation)

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent

def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))

def main():
    checks = {}
    clubs = load("captures/wave1/clubs_corpus_5000.json")
    comp = load("legacy_mirror/fm24db/reports/t01f_comp_row_offsets.json")
    fin = load("wave3/w3_a6_finance_ffp_dynamic_rep_46day/verification.json")
    dll = ROOT / "bin/game_plugin.dll"
    checks["club_corpus_count_5000"] = clubs.get("count") == 5000 and len(clubs.get("clubs", [])) == 5000
    checks["competition_schema_is_fm24_db_not_fm27_formula"] = comp.get("task") == "t01-f" and comp.get("acceptance", {}).get("L4") == 0
    checks["finance_verification_prior_task_pass"] = fin.get("all_pass") is True
    checks["fm27_dll_present_expected_size"] = dll.is_file() and dll.stat().st_size == 406938072
    checks["rolling_window"] = math.isclose(rolling_weighted_coefficient([{"points": i} for i in range(1, 7)], window=5), 4.0)
    checks["weighted_reputation"] = math.isclose(weighted_club_reputation([(10, 1), (20, 3)]), 17.5)
    allocation = allocate_pool(100, {"rank1": 3, "rank2": 1})
    checks["explicit_pool_allocation"] = math.isclose(allocation["rank1"], 75) and math.isclose(sum(allocation.values()), 100)
    checks["registration_fails_closed"] = check_registration({"homegrown": True}, {"required": ["homegrown", "registered"]})["eligible"] is False
    checks["clamped_adjustment"] = promote_reputation(9, 5, lower=0, upper=10) == 10
    sources = ["bin/game_plugin.dll", "captures/wave1/clubs_corpus_5000.json",
               "captures/wave2_dynamic/CLEAN_7DAY_DONE.json",
               "wave3/w3_a6_finance_ffp_dynamic_rep_46day/verification.json",
               "legacy_mirror/fm24db/reports/t01f_comp_row_offsets.json"]
    hashes = {s: hashlib.sha256((ROOT / s).read_bytes()).hexdigest() for s in sources}
    result = {"task": "w4_13_fm27_competition_rules_reputation_coefficients",
        "all_pass": all(checks.values()), "checks": checks,
        "sample_counts": {"wave1_clubs": len(clubs.get("clubs", [])),
                          "fm24_competition_schema_business_fields": comp.get("acceptance", {}).get("l3_new_client_packed_schema_business_fields", 0)},
        "errors": {"model_tests": 0, "engine_error_rate": None},
        "evidence_scope": "Offline artifact and configurable-model tests only; no FM27 competition-engine behavior was dynamically verified.",
        "source_sha256": hashes,
        "findings": ["No confirmed FM27 rule formulas, thresholds, constants, or competition-function RVA in inspected evidence.",
                     "The legacy t01f artifact describes FM24 database row/schema offsets; it is not evidence of FM27 runtime rules."]}
    (OUT / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_pass": result["all_pass"], "checks": checks}, indent=2))
    if not result["all_pass"]: raise SystemExit(1)

if __name__ == "__main__": main()
