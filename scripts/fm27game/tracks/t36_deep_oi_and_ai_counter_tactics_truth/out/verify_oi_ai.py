#!/usr/bin/env python3
"""Offline integrity check; explicitly not an engine-accuracy/live test."""
import json
from pathlib import Path
from reimpl_oi_and_ai_tactical_counter import (
    FormulaNotRecovered, OI_ADVICE_VTABLES, TacticalInputs,
    apply_oi_and_instruction_stacking, choose_ai_counter_tactic,
)

ROOT = Path(__file__).resolve().parent

def run():
    evidence = json.loads((ROOT / "oi_ai_evidence.json").read_text(encoding="utf-8"))
    checks = []
    checks.append({"name": "evidence_has_unresolved_scope", "pass": bool(evidence["unresolved"]),
                   "detail": f'{len(evidence["unresolved"])} unresolved formulas/claims'})
    oi_classes = evidence["oi_rtti_vtables"]
    expected_vtables = {"weak_foot": "0x50F4F28", "marking": "0x50F5028",
                        "pressing_trigger": "0x50F5128", "tackling": "0x50F5228"}
    observed = {
        "weak_foot": next(row["vtable_rva"] for row in oi_classes if "WEAK_FOOT" in row["class"]),
        "marking": next(row["vtable_rva"] for row in oi_classes if "ADD_MARKING_" in row["class"]),
        "pressing_trigger": next(row["vtable_rva"] for row in oi_classes if "PRESSING_TRIGGER" in row["class"]),
        "tackling": next(row["vtable_rva"] for row in oi_classes if "ADD_TACKLING_" in row["class"]),
    }
    checks.append({"name": "four_oi_advice_vtables_match", "pass": observed == expected_vtables
                   and {k: hex(v).upper().replace("0X", "0x") for k, v in OI_ADVICE_VTABLES.items()} == expected_vtables,
                   "detail": str(observed)})
    checks.append({"name": "known_static_evidence_present", "pass": len(oi_classes) == 4
                   and len(evidence["related_disassembly"]) >= 8,
                   "detail": f'{len(oi_classes)} OI RTTI/vtables; {len(evidence["related_disassembly"])} disassembly records'})
    for name, fn, args in [
        ("oi_model_refuses_unverified_formula", apply_oi_and_instruction_stacking,
         (TacticalInputs({}, {}, {}),)),
        ("ai_model_refuses_unverified_claim", choose_ai_counter_tactic,
         ({"opponent_shape": "4-3-3", "reputation": 1, "recent_results": [], "odds": 1.0},)), # passed as kwargs below
    ]:
        try:
            if name == "ai_model_refuses_unverified_claim":
                fn(**args[0])
            else:
                fn(*args)
            passed, detail = False, "unexpectedly returned a result"
        except FormulaNotRecovered as exc:
            passed, detail = True, str(exc)
        checks.append({"name": name, "pass": passed, "detail": detail})
    # Integrity passes; requested reverse-engineering/model acceptance does not.
    integrity_pass = all(c["pass"] for c in checks)
    result = {
        "all_pass": False,
        "checks": checks,
        "summary": {
            "integrity_checks_pass": integrity_pass,
            "engine_formula_recovered": False,
            "live_validation_performed": False,
            "reason": "Exact formulas and live controlled validation remain unresolved; this is not an engine-accuracy pass."
        }
    }
    (ROOT / "verify_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result

if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
