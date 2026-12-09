#!/usr/bin/env python3
"""Deterministic arithmetic checks; no game process is modified or required."""
import json
from pathlib import Path
from reimpl_cohesion_partnerships import (
    clamp, decay_half, elapsed_days, familiarity_converge,
    familiarity_growth, trunc_div,
)

checks = []
def check(name, condition, detail):
    checks.append({"name": name, "pass": bool(condition), "detail": detail})

check("signed_division", [trunc_div(x, 3) for x in (-8,-4,-2,0,2,4,8)] == [-2,-1,0,0,0,1,2], "C/C++ truncation toward zero")
check("growth_bounds", [familiarity_growth(5, 0), familiarity_growth(79, 3), familiarity_growth(1, -9), familiarity_growth(40, 30)] == [5,80,1,50], "clamp [1,80], delta/3")
check("signed_half", [decay_half(x) for x in (-5,-3,-1,0,1,3,5)] == [-3,-2,-1,0,0,1,2], "(x+(x>>15))>>1")
check("convergence_bounds", familiarity_converge(10, 90) == 50 and familiarity_converge(99, 90) == 99 and familiarity_converge(0, 90) >= 1, "bounded converge and floor")
check("calendar_leap", elapsed_days(2024, 365, 2025, 1) == 2, "Gregorian cross-year leap-day arithmetic")
result = {"all_pass": all(c["pass"] for c in checks), "checks": checks,
          "summary": {"passed": sum(c["pass"] for c in checks), "total": len(checks),
                      "scope": "offline arithmetic checks only; not live-game validation"}}
out = Path(__file__).with_name("verify_result.json")
out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2))
raise SystemExit(0 if result["all_pass"] else 1)
