#!/usr/bin/env python3
"""Evidence-bounded formulas extracted from FM27 build 26797085.

This module deliberately does not invent VAR/offside/penalty or event semantics.
All time outputs are serialization fragments, not a full match simulation.
"""
from __future__ import annotations
import math


def trunc_div(n: int, d: int) -> int:
    """Integer division truncating toward zero, as x86 signed conversion paths."""
    if d == 0:
        raise ZeroDivisionError
    return abs(n) // abs(d) * (-1 if (n < 0) != (d < 0) else 1)


def stoppage_time_minutes(accumulator: int, context_flag: bool = False) -> float:
    """Serializer at RVA 0x381AF24: float(acc)*.25/60-90; optional -30."""
    return float(accumulator) * 0.25 / 60.0 - 90.0 - (30.0 if context_flag else 0.0)


def out_of_play_minutes(accumulator: int, baseline: int) -> float:
    """Serializer at RVA 0x381B3FA; SAR by 2 then divide by 60.0."""
    q = int(accumulator) - int(baseline) + 3
    return float(q >> 2) / 60.0


def possession_percent_unrounded(home_seconds: float, away_seconds: float) -> float:
    """Ratio before native rounding helper; None/negative total yields zero."""
    total = home_seconds + away_seconds
    return 0.0 if total <= 0 else home_seconds / total * 100.0


def offside_law_id(rule_word: int) -> int:
    """Law selector at RVA 0x381D9B1; not an offside geometry calculation."""
    return 2 if (int(rule_word) & 0x400) else 1


def penalties_awarded(counter_byte: int) -> int:
    """Direct uint8 statistics read at RVA 0x381C408, not award logic."""
    return int(counter_byte) & 0xFF


def added_time_distance_fragment(dx: float, dy: float) -> int:
    """Known fragment: trunc(sqrt(dx²+dy²)*0.2); not complete added time."""
    return math.trunc(math.hypot(dx, dy) * 0.2)


def capped_entry_component(entry_value: int, scale: float) -> int:
    """Observed partial cap: trunc(min(value,480)/scale); requires nonzero scale."""
    if scale == 0:
        raise ZeroDivisionError("native scale must be nonzero")
    return math.trunc(min(int(entry_value), 0x1E0) / scale)


UNRESOLVED = {
    "var": "incident triggers, review eligibility, confidence, intervention/overturn",
    "offside": "line geometry, daylight numeric effect, assistant error model",
    "penalty": "foul threshold and taker/keeper/pressure probabilities",
    "stoppage": "four +0x154EC increments' per-event meanings and full time recurrence",
    "runtime": "active match/context and real input/output samples unavailable in captured snapshot",
}

if __name__ == "__main__":
    print({"stoppage_example": stoppage_time_minutes(36000),
           "out_of_play_example": out_of_play_minutes(36000, 0),
           "possession_raw": possession_percent_unrounded(60, 40),
           "offside_law": [offside_law_id(x) for x in (0, 0x400)],
           "unresolved": UNRESOLVED})
