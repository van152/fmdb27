#!/usr/bin/env python3
"""Offline regression checks for exact machine-code fragments; not live game tests."""
import json
import math
from pathlib import Path
import reimpl_contract_negotiation as logic


def main():
    checks = []
    def check(name, ok, details=None):
        checks.append({"name": name, "passed": bool(ok), "details": details or {}})

    values = [(w, logic.renewal_candidate(w)) for w in range(0, 5000)]
    # Match observed float32 conversion/mulss/cvttss2si operation sequence.
    check("renewal_float32_5000_offline", all(v == int(logic._f32(logic._f32(float(w)) * 1.1)) for w, v in values),
          {"samples": len(values), "test_kind": "synthetic arithmetic vectors, not live samples"})
    check("renewal_keep_existing_flag", logic.renewal_candidate(12345, True) == 12345)
    cases = [(0, 1, 0), (100, 1, 100), (2_000_000, 20, 30_000_000), (30_000_001, 2, 30_000_000)]
    good = all(logic.capped_component(b, f) == expected for b, f, expected in cases)
    check("component_cap_branch", good, {"vectors": len(cases), "cap": logic.WAGE_COMPONENT_CAP})
    fail_closed = True
    for fn in (logic.player_accepts, logic.signing_fee, logic.release_clause, logic.agent_commission, logic.wage_demand):
        try:
            fn()
            fail_closed = False
        except NotImplementedError:
            pass
    check("unknown_rules_fail_closed", fail_closed)
    passed = sum(c["passed"] for c in checks)
    out = {"all_pass": passed == len(checks), "checks": checks,
           "summary": {"passed": passed, "failed": len(checks)-passed,
                       "live_samples": 0, "task_complete_1_to_1": False,
                       "note": "offline fragment tests only; full task remains unclosed"},
           "metrics": {"live_sample_count": 0, "mae": None, "max_error": None, "exact_match_rate": None}}
    Path(__file__).with_name("verify_offline_result.json").write_text(json.dumps(out, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0 if out["all_pass"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
