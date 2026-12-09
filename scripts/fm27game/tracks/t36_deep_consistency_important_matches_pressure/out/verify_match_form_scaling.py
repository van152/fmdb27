#!/usr/bin/env python3
"""Evidence/contract checks; explicitly not a simulation-equivalence test."""
import json
import random
from pathlib import Path

from reimpl_match_form_scaling import (
    EvidenceIncompleteError, PlayerFormInputs, effective_attributes,
)

rng = random.Random(0x3609)  # reproducible seed
checks = []

# Generate 10,000 plausible input tuples to exercise validation and ensure the
# engine never silently invents effective values.
refusals = 0
invalid = 0
for _ in range(10_000):
    inputs = PlayerFormInputs(rng.randint(0, 100), rng.randint(0, 100), rng.randint(1, 20))
    try:
        effective_attributes(attributes={"technical": 12.0}, inputs=inputs,
                             match_context={"final": bool(rng.getrandbits(1))})
    except EvidenceIncompleteError:
        refusals += 1
checks.append({"name": "10000_inputs_fail_closed", "passed": refusals == 10_000,
               "count": 10_000, "refusals": refusals,
               "note": "API-contract test only; no Monte Carlo distribution or match-form validation"})

for bad in (PlayerFormInputs(-1, 50, 10), PlayerFormInputs(50, 101, 10),
            PlayerFormInputs(50, 50, 0)):
    try:
        effective_attributes(attributes={}, inputs=bad, match_context={})
    except ValueError:
        invalid += 1
checks.append({"name": "invalid_attribute_ranges_rejected", "passed": invalid == 3,
               "count": 3, "rejected": invalid})

result = {
    "all_pass": False,
    "checks": checks,
    "summary": {
        "status": "BLOCKED_NOT_REVERSE_ENGINEERED",
        "reason": "Targeted mmap scanning and function disassembly found field-use candidates, but no verified match-initialization chain, context predicate, scaling consumer, or original random distribution.",
        "binary_scan_performed": True,
        "binary_evidence": "offset_access_hits.json and disasm_*.txt in this track output", 
        "monte_carlo_matches": False,
        "monte_carlo_note": "10,000 cases only test fail-closed behavior; they do not validate game distributions.",
    },
}
out = Path(__file__).resolve().parent / "verify_result.json"
out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2))
