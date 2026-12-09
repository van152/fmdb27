#!/usr/bin/env python3
"""Offline checks for evidence-bounded T37 valuation primitives.

No process attachment or memory reads are performed. Full-model accuracy is
reported from the archived T34 run and remains a failed acceptance criterion.
"""
import json
from pathlib import Path
import reimpl_valuation_closure as impl

checks = []
def check(name, ok, detail):
    checks.append({"id": name, "passed": bool(ok), "observed": detail})

check("position_table_81_slots", len(impl.POSITION_TARGETS) == 81,
      {"slots": len(impl.POSITION_TARGETS)})
check("position_dispatch_edges", all((impl.position_target(x) == y) for x, y in [
    (0x68BA, 0x162F018), (0x68BA+10, 0x162C73A),
    (0x68BA+20, 0x162C73A), (0x68BA+30, 0x162DD83),
    (0x68BA+40, 0x162DD83), (0x68BA+50, 0x162F06E),
    (0x68BA+60, 0x162DE38), (0x68BA+70, 0x162DE38),
    (0x68BA+80, 0x162F0C5), (0x68BA+81, impl.DEFAULT_TARGET)]),
      {"tested_cases": 10})
vec = [(100000,110000,(110000,False)), (100000,125000,(125000,False)),
       (100000,125001,(100000,True)), (100000,250000,(100000,True)),
       (100000,250001,(100000,True)), (100000,-1,(-1,False)),
       (-100000,0,(-100000,True)), (0x7fffffff,0,(0x7fffffff,True))]
passed = [impl.update_transfer_value(a,b) == expected for a,b,expected in vec]
check("hysteresis_vectors", all(passed), {"cases":len(vec),"passed":sum(passed)})
try:
    impl.predict_transfer_value()
except NotImplementedError:
    fail_closed = True
else:
    fail_closed = False
check("main_formula_fail_closed", fail_closed, {"expected":"NotImplementedError"})
check("full_formula_closed", False, {"status":"not closed; no symbolic input-to-output proof"})
check("fresh_live_backtest_5000", False, {"status":"not run in this environment; archived T34 output is inherited, not a fresh T37 sample"})
check("accuracy_under_1_percent", False, {"inherited_T34":{"n":22306,"r2":0.206810,"mae_gbp":4746657.68,"pearson_r":0.717092},"hit_rate_lt_1pct":None,"reason":"per-sample complete T37 predictions are unavailable; inherited result is far from target"})
result={"all_pass":all(c["passed"] for c in checks),"checks":checks,
        "summary":{"total":len(checks),"passed":sum(c["passed"] for c in checks),"failed":sum(not c["passed"] for c in checks)},
        "metrics":{"sample_read_inherited":32881,"sample_pairs_inherited":22306,
                   "r2_inherited":0.206810,"mae_gbp_inherited":4746657.68,
                   "pearson_r_inherited":0.717092,"max_error_gbp":None,
                   "hit_rate_lt_1pct":None,"sentinel_300m_count_inherited":1306,
                   "fresh_backtest":False},
        "provenance":"T34 archived verify_result.json; T37 primitive tests are offline; no live process was accessed."}
out=Path(__file__).resolve().with_name("verify_result.json")
out.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
print(json.dumps(result,indent=2))
