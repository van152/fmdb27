#!/usr/bin/env python3
"""Evidence-bounded Python reference model for FM27 T32 findings.

Implements only formulas recovered from the native code. This is not a full
match simulator: VAR adjudication, offside geometry and penalty probabilities
were not recovered. Integer casts below intentionally truncate toward zero,
matching cvttss2si/cvttsd2si rather than Python's round().
"""
from __future__ import annotations
import math
from dataclasses import dataclass


def trunc(value: float) -> int:
    """x86 CVTT* conversion for finite values: truncate toward zero."""
    return math.trunc(value)


def stoppage_time_minutes(accumulator: int, phase_flag: bool = False) -> float:
    """MATCH_STATS stoppage_time: accumulator*.25/60 - 90 [optionally -30]."""
    return trunc(accumulator) * 0.25 / 60.0 - 90.0 - (30.0 if phase_flag else 0.0)


def out_of_play_minutes(accumulator: int, baseline: int) -> float:
    """MATCH_STATS out_of_play_time: signed ((acc-baseline+3)>>2)/60."""
    q = trunc(accumulator) - trunc(baseline) + 3
    # Arithmetic right shift reproduces SAR; notably not Python floor division
    # is avoided in the source model's explicit truncation correction.
    quarters = q >> 2
    return quarters / 60.0


def possession_percent(home_seconds: int, away_seconds: int) -> float:
    """Recovered ratio; serializer rounds via engine helper then +/-0.5."""
    total = trunc(home_seconds) + trunc(away_seconds)
    if total <= 0:
        return 0.0
    raw = float(home_seconds) / float(total) * 100.0
    # The engine routes through its round helper. Keep Python's ties-to-even
    # semantics explicit as this detail is not independently verified.
    rounded = round(raw)
    return float(rounded)


def offside_law_id(rule_word: int) -> int:
    """1 unless bit 0x400 is set, then 2 (law selector, not line tolerance)."""
    return 2 if (int(rule_word) & 0x400) else 1


def penalties_awarded(counter_byte: int) -> int:
    """Serialized counter is a direct unsigned byte read."""
    return int(counter_byte) & 0xFF


def added_time_distance_component(dx: float, dy: float, scale: float = 0.2) -> int:
    """Recovered distance fragment: trunc(sqrt(dx²+dy²) * 0.2)."""
    return trunc(math.sqrt(dx * dx + dy * dy) * scale)


def capped_entry_component(entry_value: int, scale: float) -> int:
    """Recovered vector branch: trunc(min(entry_value,480)/scale)."""
    if scale == 0:
        raise ZeroDivisionError("native scale at [match+0x14A50] must be nonzero")
    return trunc(min(int(entry_value), 0x1E0) / scale)


@dataclass(frozen=True)
class EvidenceBoundary:
    implemented_native_formulae: tuple[str, ...] = (
        "MATCH_STATS stoppage_time at 0x381AF24",
        "MATCH_STATS out_of_play_time at 0x381B3FA",
        "MATCH_STATS possession_time at 0x381C6F0 (ratio model; exact helper tie behavior pending)",
        "MATCH_STATS offside_law_id at 0x381D9B1",
        "MATCH_STATS penalties_awarded direct byte at 0x381C408",
        "distance contribution fragment at 0x94F69..0x94FE5",
    )
    not_implemented: tuple[str, ...] = (
        "VAR triggers, confidence, interventions and overturning",
        "offside geometry/tolerance/assistant error probability",
        "penalty foul threshold, taker and keeper probability",
        "mapping of every increment at match+0x154EC to a semantic event",
        "complete added-time match algorithm"
    )


if __name__ == "__main__":
    print({
        "stoppage_example": stoppage_time_minutes(36000),
        "out_of_play_example": out_of_play_minutes(36000, 0),
        "possession_example": possession_percent(60, 40),
        "offside_law_examples": [offside_law_id(x) for x in (0, 0x400)],
        "penalties_awarded_example": penalties_awarded(3),
        "evidence_boundary": EvidenceBoundary().__dict__,
    })
