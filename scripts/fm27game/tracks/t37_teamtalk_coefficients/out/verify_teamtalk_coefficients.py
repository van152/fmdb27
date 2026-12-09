#!/usr/bin/env python3
"""Local static consistency checks; not a game-engine outcome backtest."""
import json
from pathlib import Path
import reimpl_teamtalk_coefficients as model

HERE = Path(__file__).resolve().parent
checks = []
def check(name, passed, detail):
    checks.append({"name": name, "pass": bool(passed), "detail": detail})

check("build", model.BUILD == 26797085, str(model.BUILD))
check("packed_date", model.decode_packed_date(0x07EB0131) == model.PackedDate(2027, 305),
      str(model.decode_packed_date(0x07EB0131)))
check("kind_mask_exact_numeric_set", model.selected_kinds() == (4, 5, 6, 7, 8, 20),
      repr(model.selected_kinds()))
# Exhaustively checks the supported kind range. These are synthetic domain checks,
# not observations sampled from the live game.
mask_tests = 0
mask_mismatches = 0
for kind in range(-100, 101):
    expected = 0 <= kind <= 20 and bool(0x1001F0 & (1 << kind))
    mask_mismatches += model.selected_kind(kind) != expected
    mask_tests += 1
check("kind_mask_domain_201", mask_mismatches == 0, f"{mask_tests} synthetic cases; mismatches={mask_mismatches}")
# Valid calendar input sweep provides deterministic self-consistency only.
gate_cases = 0
for year in range(1900, 2101):
    for doy in range(1, 367):
        value = model.teamtalk_date_gate(year, doy)
        gate_cases += 1
        if not isinstance(value, bool):
            break
check("date_gate_type_73566", gate_cases == 201 * 366, f"{gate_cases} synthetic cases; bool output")
check("live_gameplay_backtest", False,
      "0 live outcome samples; no read-only player before/after samples were collected")
check("exact_response_matrix", False,
      "player response and press response deliberately fail closed; matrix coefficients unresolved")

result = {
    "all_pass": False,
    "checks": checks,
    "summary": {
        "static_checks_passed": sum(c["pass"] for c in checks),
        "static_checks_total": len(checks),
        "live_samples": 0,
        "backtest_metrics": {"MAE": None, "max_error": None, "hit_rate": None},
        "exact_matrix_closed": False,
        "reason": "No live outcome dataset and no closed exact response/effect formula; synthetic checks are not gameplay validation."
    },
    "metrics": {"synthetic_kind_cases": 201, "synthetic_date_gate_cases": gate_cases,
                 "live_samples": 0, "MAE": None, "max_error": None, "hit_rate": None}
}
(HERE / "verify_result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2, ensure_ascii=False))
