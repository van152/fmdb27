#!/usr/bin/env python3
"""Evidence-bounded helpers for FM27 build 26797085 cohesion/familiarity.

Only the tactic-familiarity arithmetic recovered at RVA 0x3772130 is
implemented. It does NOT model an unknown daily scheduler, cohesion, language,
partnership colors, or match-engine effects.
"""
from __future__ import annotations


def trunc_div(n: int, d: int) -> int:
    """C/C++ signed integer division (truncate toward zero)."""
    if d == 0:
        raise ZeroDivisionError
    return abs(n) // abs(d) * (-1 if (n < 0) ^ (d < 0) else 1)


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def familiarity_growth(old: int, elapsed_days: int) -> int:
    """Candidate arithmetic: clamp(old + trunc(elapsed_days/3), 1, 80).

    RVA 0x377296B..0x37729A1 shows a target ceiling of 80, floor of 1,
    delta divided by 3, and a bounded convergence step toward the target.
    `elapsed_days` must already be the signed, calendar-correct day delta;
    calendar conversion is intentionally not approximated here.
    """
    return clamp(old + trunc_div(elapsed_days, 3), 1, 80)


def familiarity_converge(current: int, target: int) -> int:
    """Bounded convergence observed in the target/decay path, RVA 0x3772790..A1.

    The target is clamped [1, 90] in one path; positive difference is halved
    with C++ integer rounding and the result is never below the current value
    or 1. This describes this arithmetic path, not a complete daily update.
    """
    target = clamp(target, 1, 90)
    diff = target - current
    if diff <= 0:
        return clamp(current, 1, 100)
    half_rounded = trunc_div(diff + (1 if diff < 0 else 0), 2)
    # The disassembly's `(diff + (diff >> 15)) >> 1` is signed floor division.
    half_rounded = (diff + (diff >> 15)) >> 1
    return clamp(max(current * 2, current + half_rounded), 1, 100)


def decay_half(value: int) -> int:
    """Exact signed expression corresponding to (x + (x >> 15)) >> 1."""
    return (value + (value >> 15)) >> 1


def annual_date_to_ordinal(year: int, day_of_year: int) -> int:
    """Gregorian ordinal for independently supplied validated calendar date."""
    import datetime
    max_day = 366 if __import__('calendar'). isleap(year) else 365
    if not 1 <= day_of_year <= max_day:
        raise ValueError("day_of_year out of range")
    return datetime.date(year, 1, 1).toordinal() + day_of_year - 1


def elapsed_days(start_year: int, start_day: int, end_year: int, end_day: int) -> int:
    return annual_date_to_ordinal(end_year, end_day) - annual_date_to_ordinal(start_year, start_day)
