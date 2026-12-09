#!/usr/bin/env python3
"""Local evidence-boundary regression checks; not a game formula verifier."""
import json
from pathlib import Path
from reimpl_star_rating_formula import (
    FormulaNotResolved, x86_signed_div2, current_ability_stars,
    potential_ability_stars, scout_estimate,
)

checks = []
def check(name, ok, evidence):
    checks.append({"name": name, "pass": bool(ok), "evidence": evidence})

check("signed_div2_examples", [x86_signed_div2(x) for x in (-3,-2,-1,0,1,2,3)] == [-2,-1,-1,0,0,1,1], "RVA 0x98B9F6 parity-correction/arithmetic shift primitive")
for name, fn in (("ca_stars_fail_closed", current_ability_stars), ("pa_stars_fail_closed", potential_ability_stars), ("scout_estimate_fail_closed", scout_estimate)):
    try:
        fn()
        failed = True
    except FormulaNotResolved:
        failed = False
    check(name, not failed, "No guessed numeric output is returned")

# These local tests can pass while the requested reverse engineering remains incomplete.
formula_resolved = False
live_samples = 0
checks.append({"name":"requested_formula_and_live_backtest", "pass":False,
               "evidence":"UNRESOLVED: no direct CA/PA star formula or labeled live scout-report observations; live sample count=0"})
result = {
    "track":"T37-05", "mode":"local evidence-boundary tests; no live process access",
    "all_pass": all(c["pass"] for c in checks), "checks":checks,
    "summary":{"checks":len(checks),"passed":sum(c["pass"] for c in checks),"failed":sum(not c["pass"] for c in checks),"formula_resolved":formula_resolved,"live_samples":live_samples},
    "metrics":{"backtest_samples":live_samples,"MAE":None,"max_error":None,"hit_rate":None},
    "interpretation":"all_pass is false because the requested formula and live backtest are not closed. Passing primitive/fail-closed checks do not count as formula recovery."
}
Path(__file__).with_name("verify_result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
