#!/usr/bin/env python3
"""Honest verification status for the unresolved FM27 OI/AI counter track."""
import json
from pathlib import Path
from reimpl_oi_ai_counter import (
    FormulaNotRecovered, consume_opposition_instruction, choose_ai_counter_tactic,
)


def run():
    checks = {
        "fail_closed_oi_api": False,
        "fail_closed_ai_api": False,
        "native_rva_formula_chain_closed": False,
        "live_readonly_corpus_available": False,
        "required_native_backtest_5000_available": False,
    }
    for name, fn in (("fail_closed_oi_api", consume_opposition_instruction),
                     ("fail_closed_ai_api", choose_ai_counter_tactic)):
        try:
            fn()
        except FormulaNotRecovered:
            checks[name] = True
    result = {
        "all_pass": False,
        "checks": checks,
        "summary": "Fail-closed guard checks passed; reverse engineering and native validation are incomplete.",
        "metrics": {
            "native_samples": 0,
            "MAE": None,
            "max_error": None,
            "hit_rate": None,
            "reason": "No native expected-output/sample corpus was established; do not report synthetic results as engine backtests.",
        },
    }
    return result


if __name__ == "__main__":
    result = run()
    out = Path(__file__).with_name("verify_result.json")
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
