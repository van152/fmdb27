#!/usr/bin/env python3
"""Executable, evidence-bounded reimplementation of decoded FM27 logic.

Exact components: FIFA rank-record selection, update arithmetic, and the
0x02BEAA50 table lookup (inputs are the decoded category/index arguments).
The call-site's opaque helper/category mapping and un-decoded squad/eligibility
rules are intentionally exposed as inputs rather than guessed.
"""
from __future__ import annotations
import math
from typing import Optional, Sequence

# 6 x 7 meaningful float entries at game_plugin.dll RVA 0x04FC9400.
FIFA_WEIGHT_TABLE = (
    (0.470, 0.150, 0.080, 0.040, 0.030, 0.020, 0.010),
    (0.500, 0.160, 0.089, 0.048, 0.037, 0.026, 0.015),
    (0.510, 0.170, 0.098, 0.056, 0.044, 0.032, 0.020),
    (0.520, 0.180, 0.107, 0.064, 0.051, 0.038, 0.025),
    (0.525, 0.190, 0.116, 0.072, 0.058, 0.044, 0.030),
    (0.530, 0.200, 0.125, 0.080, 0.065, 0.050, 0.035),
)


def select_ranking_record(container: bytes) -> Optional[int]:
    """Return record-array RVA-relative byte offset selector (gid), or None.

    Native code chooses +0x170 if container byte +0x2f != 0, otherwise +0xd8;
    array is then indexed by byte +0xb9 and record pointer is at array+0x108.
    This function returns gid only; pointer dereference belongs to caller.
    """
    if len(container) <= 0xB9:
        raise ValueError("container bytes must include +0xb9")
    return container[0xB9]


def ranking_record_array_offset(container: bytes) -> int:
    if len(container) <= 0x2F:
        raise ValueError("container bytes must include +0x2f")
    return 0x170 if container[0x2F] != 0 else 0xD8


def decay(home_points: float, away_points: float, divisor: float) -> float:
    """1 / (sqrt(abs(home-away)/divisor) + 1), divisor men=600, women=400."""
    if divisor <= 0:
        raise ValueError("divisor must be positive")
    return 1.0 / (math.sqrt(abs(home_points - away_points) / divisor) + 1.0)


def update_points(old: float, weight_result: float, decay_value: float,
                  weight_multiplier: float, protect_floor: bool = False) -> int:
    """Native CVTTSS2SI truncation, optional old-value floor, then max(0, ...)."""
    candidate = math.trunc(old + (weight_result - decay_value) * weight_multiplier)
    if protect_floor and weight_result < decay_value:
        candidate = int(old)
    return max(0, candidate)


def fifa_weight(category_a: int, category_b: int, index_a: int, index_b: int,
                gender_index: int, invert_flag: int,
                special_category: bool = False) -> float:
    """Decode table arithmetic at 0x02BEAA50.

    category_a/category_b are the two category bytes returned through helper
    virtual call +0x30; index_a/index_b are its fallback byte fields. The
    upstream mapping from national-team/game metadata to these four values is
    not fully recovered. Native clamps absolute category delta to 0..6, the
    row to 0..5; gender/branch inputs govern inversion and special 0.5 path.
    """
    if special_category:
        return 0.5
    col = min(6, max(0, abs(int(category_a) - int(category_b))))
    row = min(5, max(0, int(index_a)))
    # Native sets a constant 1.0/0.75 branch for category 10, otherwise table.
    if int(index_b) == 10:
        return 0.75 if int(gender_index) == 3 else 1.0
    value = FIFA_WEIGHT_TABLE[row][col]
    # Native branch condition reduces to inversion flag/category discriminator;
    # callers pass the decoded condition explicitly as invert_flag (0/1).
    if invert_flag:
        value = 1.0 - value
    return value


def rank_update(home_old: float, away_old: float, weight: float,
                home_points: float, away_points: float, gender_index: int,
                multiplier: float = 1.0, protect_home: bool = False,
                protect_away: bool = False) -> tuple[int, int]:
    """Apply the symmetric arithmetic; per-side weights are supplied by helper."""
    d = decay(home_points, away_points, 400.0 if gender_index else 600.0)
    return (update_points(home_old, weight, d, multiplier, protect_home),
            update_points(away_old, 1.0 - weight, d, multiplier, protect_away))


def dual_nationality_reject_bits(value: int) -> tuple[bool, bool]:
    """Observed bit tests in INT_PLAYER_REJECT_CALL_UP_NOT_PICKED evaluator.

    This is only the decoded low-level predicate, not FIFA eligibility or the
    complete accept/decline decision state machine.
    """
    value &= 0xFFFFFFFF
    return bool(value & 0x01000404), bool(value & 0x02000808)


def squad_rule_constants() -> dict:
    """Constants recovered in SQUAD_SELECTOR::select_squad_of_players."""
    return {"0x039A03CB": 0.2, "0x039A03DE": 0.1, "0x039A03E8": 0.5,
            "0x039A03FC": 0.8, "0x039A0407": 0.4, "0x039A2ABA": 0.15,
            "0x039A2AC2": 10000.0, "0x039A2ACA": 5000.0,
            "0x039A2AD3": 0.01}


if __name__ == "__main__":
    assert len(FIFA_WEIGHT_TABLE) == 6 and all(len(r) == 7 for r in FIFA_WEIGHT_TABLE)
    assert abs(decay(0, 0, 400) - 1.0) < 1e-12
    assert update_points(100, .5, .25, 10) == 102
    print("reimpl self-check: PASS")
