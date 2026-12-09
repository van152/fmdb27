#!/usr/bin/env python3
"""Offline checks only; deliberately does not claim live validation."""
from __future__ import annotations
import json
from pathlib import Path
from reimpl_daily_dynamics import (
    condition_cap, condition_training_increment, jadedness_clamp,
    natural_fitness_condition_term, offseason_jadedness_step,
    sharpness_clamp, sharpness_factor,
)

checks = {}
checks["jadedness_clamp_bounds"] = all(-500 <= jadedness_clamp(x) <= 1000 for x in range(-2000, 2001))
checks["jadedness_clamp_identity"] = all(jadedness_clamp(x) == x for x in range(-500, 1001))
checks["offseason_moves_toward_target"] = all(
    abs(offseason_jadedness_step(cur, target, rate) - target) <= abs(cur - target)
    for cur in range(-500, 1001, 37) for target in range(-500, 1001, 71) for rate in range(5)
)
checks["nf_integer_expression_range"] = all(0 <= natural_fitness_condition_term(x) <= 52 for x in range(256))
checks["sharpness_factor_limits"] = (
    sharpness_factor(-100) == .75 and sharpness_factor(15000) == .75
    and sharpness_factor(20000) == 1.0 and sharpness_factor(40000) == 1.0
)
checks["caps"] = condition_cap(12000) == 10000 and sharpness_clamp(0) == 1 and sharpness_clamp(12000) == 10000
checks["partial_condition_constants"] = [condition_training_increment(0, c) for c in (6250, 7500, 7550, 8750)] == [6250, 7500, 7550, 8750]

result = {
    "track": "T37-14",
    "mode": "offline_formula_unit_checks_only",
    "all_pass": False,
    "checks": checks,
    "summary": {
        "checks_passed": sum(checks.values()),
        "checks_total": len(checks),
        "live_samples": 0,
        "matched_players": 0,
        "backtest_samples": 0,
        "full_daily_transition_implemented": False,
        "watch_minutes_completed": 0,
    },
    "metrics": {
        "live_mae": None,
        "live_max_abs_error": None,
        "live_hit_rate": None,
        "reason": "No valid live target process was discoverable; no daily deltas or labels were captured."
    },
}
out = Path(__file__).with_name("verify_result.json")
out.write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
