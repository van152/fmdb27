#!/usr/bin/env python3
"""Exhaustive checks of the isolated disassembly-derived branch only."""
import json
from pathlib import Path
from reimpl_consistency_branch import isolated_consistency_adjustment

checks = []
# Independently transcribed branch oracle over the reported player range and both paths.
for flag in (False, True):
    for raw in range(101):
        if flag:
            expected = 75 if raw > 97 else (50 if max(1, ((raw + 2) * 103) >> 9) < 16 else 0)
        else:
            expected = 75 if raw == 20 else 0
        assert isolated_consistency_adjustment(raw, negative_object_flag=flag) == expected
checks.append({"name": "player_range_branch_exhaustive", "passed": True, "count": 202,
               "note": "0..100 x two flag paths; local branch only, not match validation"})
invalid = 0
for value in (-1, 256, 1.5, "20"):
    try:
        isolated_consistency_adjustment(value, negative_object_flag=True)
    except ValueError:
        invalid += 1
assert invalid == 4
checks.append({"name": "invalid_u8_rejected", "passed": True, "count": 4})
result = {
    "all_pass": False,
    "checks": checks,
    "summary": {
        "status": "PARTIAL_STATIC_BRANCH_ONLY",
        "reason": "No verified match initialization chain, Important Matches/Pressure match consumer, RNG mapping, or live attribute observations.",
        "game_match_samples": 0,
        "monte_carlo_matches": False,
        "isolated_branch_exhaustive_cases": 202,
        "claim_scope": "The isolated branch at RVA 0x2550E27..0x2550E50 only."
    },
    "metrics": {"mae": None, "max_error": None, "hit_rate": None,
                "note": "No native match outputs were observed; prediction error metrics are not applicable."}
}
out = Path(__file__).resolve().with_name("verify_result.json")
out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2))
