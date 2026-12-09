#!/usr/bin/env python3
"""Evidence-scoped reference helpers for T36.

This is not a full FM match-engine reimplementation: the native momentum
consumer and complete RNG state/seed pipeline are not yet resolved.
"""
from __future__ import annotations

MASK64 = (1 << 64) - 1
PCG32_MULTIPLIER = 0x5851F42D4C957F2D


def pcg32_xsh_rr_output(old_state: int) -> int:
    """PCG-XSH-RR output permutation for a 64-bit state (candidate only)."""
    xorshifted = (((old_state >> 18) ^ old_state) >> 27) & 0xFFFFFFFF
    rot = (old_state >> 59) & 31
    return ((xorshifted >> rot) | (xorshifted << ((-rot) & 31))) & 0xFFFFFFFF


def lcg64_advance(state: int, increment: int, steps: int = 1) -> int:
    """Advance the observed 64-bit LCG candidate; increment/seed are caller-supplied."""
    if steps < 0:
        raise ValueError("steps must be non-negative")
    state &= MASK64
    increment &= MASK64
    acc_mult, acc_plus = 1, 0
    cur_mult, cur_plus = PCG32_MULTIPLIER, increment
    delta = steps
    while delta:
        if delta & 1:
            acc_mult = (acc_mult * cur_mult) & MASK64
            acc_plus = (acc_plus * cur_mult + cur_plus) & MASK64
        cur_plus = ((cur_mult + 1) * cur_plus) & MASK64
        cur_mult = (cur_mult * cur_mult) & MASK64
        delta >>= 1
    return (acc_mult * state + acc_plus) & MASK64


def accumulate_momentum(current: float, event_weight: float) -> float:
    """Only the documented event-weight addition; decay/clamp are unknown."""
    return current + event_weight


def audit_status() -> dict:
    return {
        "native_exact_reimplementation": False,
        "pcg_multiplier": hex(PCG32_MULTIPLIER),
        "pcg_seed_and_increment": "unresolved",
        "momentum_feedback_multiplier": "unresolved",
        "score_time_derby_player_ai_adjustments": "not conclusively resolved",
    }


if __name__ == "__main__":
    import json
    print(json.dumps(audit_status(), indent=2))
