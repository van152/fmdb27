#!/usr/bin/env python3
"""Offline checks for the evidence-scoped T36 reference helpers."""
from __future__ import annotations
import json
from pathlib import Path
from reimpl_momentum_rng_audit import (
    MASK64, PCG32_MULTIPLIER, accumulate_momentum, audit_status,
    lcg64_advance, pcg32_xsh_rr_output,
)


def main() -> int:
    checks = []
    def check(name, condition, detail=""):
        checks.append({"name": name, "pass": bool(condition), "detail": detail})

    check("multiplier_matches_requested", PCG32_MULTIPLIER == 0x5851F42D4C957F2D)
    check("lcg_one_step", lcg64_advance(1, 3) == (PCG32_MULTIPLIER + 3) & MASK64)
    check("lcg_zero_steps", lcg64_advance(0x123456789ABCDEF0, 17, 0) == 0x123456789ABCDEF0)
    check("lcg_composition", lcg64_advance(lcg64_advance(5, 9, 7), 9, 11) == lcg64_advance(5, 9, 18))
    check("output_deterministic", pcg32_xsh_rr_output(0x123456789ABCDEF0) == pcg32_xsh_rr_output(0x123456789ABCDEF0))
    check("output_32bit", 0 <= pcg32_xsh_rr_output(0xFFFFFFFFFFFFFFFF) <= 0xFFFFFFFF)
    check("momentum_weight_add", accumulate_momentum(2.5, 4.0) == 6.5)
    check("unknowns_remain_labeled", audit_status()["native_exact_reimplementation"] is False)

    report = {
        "all_pass": all(c["pass"] for c in checks),
        "checks": checks,
        "summary": {
            "passed": sum(c["pass"] for c in checks),
            "total": len(checks),
            "scope": "offline helper tests only; no game binary or live match verification",
        },
    }
    out = Path(__file__).with_name("verify_result.json")
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
