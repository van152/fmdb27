#!/usr/bin/env python3
"""Synthetic checks for bounded helpers; evidence-closure checks intentionally fail."""
import json
from pathlib import Path
from reimpl_momentum_rng_audit import (
    MASK64, PCG_MULTIPLIER, candidate_momentum, deterministic_replay,
    lcg_state_transition, table_delta,
)

OUT = Path(__file__).resolve().parent
checks = []
def check(name, passed, detail):
    checks.append({"name": name, "passed": bool(passed), "detail": detail})

check("multiplier_64bit", PCG_MULTIPLIER == 0x5851F42D4C957F2D,
      hex(PCG_MULTIPLIER))
check("state_wraparound", lcg_state_transition(MASK64, 1) ==
      ((MASK64 * PCG_MULTIPLIER + 1) & MASK64), "modulo 2^64")
a = deterministic_replay(42, 54, 10)
b = deterministic_replay(42, 54, 10)
check("state_transition_repeatable", a == b and len(set(a)) == len(a),
      "synthetic same-seed transition check only")
check("additive_weight", table_delta(10.0, 2.5) == 12.5,
      "arithmetic helper, not engine comparison")
check("candidate_clamp", candidate_momentum(10.0, 5.0, 2.0, 0.0, 20.0) == 20.0,
      "hypothesis-only helper")
check("momentum_consumer_callgraph_closed", False,
      "No end-to-end writer-to-consumer proof in available evidence")
check("scripted_match_modifiers_audited", False,
      "No exhaustive audit for score/time/derby/upset/streak/player-AI branches")
check("all_prng_instances_and_seeds_closed", False,
      "Multiplier occurrences known; state/init/seed/output census incomplete")
check("one_to_one_engine_validated", False,
      "No exact native model or large-scale engine differential corpus")
result = {
    "track": "t36_deep_scripting_momentum_and_rng_truth",
    "all_pass": all(c["passed"] for c in checks),
    "checks": checks,
    "summary": {"passed": sum(c["passed"] for c in checks), "total": len(checks),
                "status": "PARTIAL_EVIDENCE; requested full audit not proven"}
}
(OUT / "verify_result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2))
