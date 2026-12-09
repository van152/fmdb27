#!/usr/bin/env python3
"""Executable model of confirmed FM27 scouting-knowledge machine behavior.

This is a pure Python reimplementation of the supported, directly disassembled
parts of game_plugin.dll RVAs 0x3BA1880 and 0x3BA1BD0. It is intentionally not a
claim to emulate undiscovered recruitment-focus ranking or the unresolved
periodic-decay predicate. Run this module directly for local self-tests.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

LEVEL_MIN, LEVEL_MAX = 1, 100
DAYS_PER_YEAR = 0x16D  # 365, as used by stale-age calculation
STALE_AGE_DAYS = 0xB4  # 180


def clamp_level(value: int) -> int:
    """Equivalent level clamp in these routines (signed input, result 1..100)."""
    return min(LEVEL_MAX, max(LEVEL_MIN, int(value)))


def fm_date_parts(raw: int) -> tuple[int, int]:
    """Extract year and day-of-year from observed FM date encoding."""
    return (raw >> 16) & 0xFFFF, raw & 0x1FF


def elapsed_days_365(current_date: int, record_date: int) -> int:
    """The 0x2760BC0 stale gate: calendar-year difference *365 plus day delta."""
    cy, cd = fm_date_parts(current_date)
    ry, rd = fm_date_parts(record_date)
    # The disassembly chooses year ordering before applying +/-365 and day delta.
    return (cy - ry) * DAYS_PER_YEAR + cd - rd


def is_stale(current_date: int, record_date: int) -> bool:
    """True iff the observed stale-knowledge gate is at least 180 days."""
    return elapsed_days_365(current_date, record_date) >= STALE_AGE_DAYS


@dataclass
class Knowledge:
    """Observed 40-byte Knowledge record fields relevant to confirmed routines."""
    key: int
    date: int
    level: int
    secondary: int = 0
    source: object = None
    aux08: object = None
    aux10: object = None
    aux18: object = None


def update_by_delta(record: Optional[Knowledge], *, key: int, current_date: int,
                    delta: int, update_secondary: bool = False,
                    source: object = None) -> Knowledge:
    """Model 0x3BA1880's per-key create/update core.

    Existing record: date is refreshed, level=clamp(level + signed int8 delta).
    If its r9b flag is set, secondary is increased by the *new* level and
    clamped 1..100 (the instruction sequence's byte arithmetic is represented
    for normal valid 1..100 secondary values). New record starts with clamped
    delta; secondary starts at that initial level only when requested.
    """
    delta = _int8(delta)
    if record is None:
        level = clamp_level(delta)
        return Knowledge(key=key, date=current_date, level=level,
                         secondary=level if update_secondary else 0,
                         source=source)
    if record.key != key:
        raise ValueError("record key mismatch: native caller selects by key")
    record.date = current_date
    record.level = clamp_level(record.level + delta)
    if update_secondary:
        record.secondary = clamp_level(record.secondary + record.level)
    return record


def set_if_higher(record: Optional[Knowledge], *, key: int, current_date: int,
                  requested_level: int, source: object = None,
                  aux08: object = None, aux10: object = None,
                  aux18: object = None) -> Optional[Knowledge]:
    """Model 0x3BA1BD0's higher-level-only update/create behavior.

    Existing key: no-op unless requested unsigned byte level is greater than
    stored +0x24. On update, refresh date, clamp to 1..100, and replace the
    three auxiliary fields. Missing key: insert a record with those fields,
    date and clamped level; +0x25 is initialized to zero.
    """
    requested_level = int(requested_level) & 0xFF
    if record is None:
        return Knowledge(key=key, date=current_date,
                         level=clamp_level(requested_level), secondary=0,
                         source=source, aux08=aux08, aux10=aux10, aux18=aux18)
    if record.key != key:
        raise ValueError("record key mismatch: native caller selects by key")
    if requested_level <= record.level:
        return record
    record.date = current_date
    record.level = clamp_level(requested_level)
    record.aux08, record.aux10, record.aux18 = aux08, aux10, aux18
    return record


def _int8(v: int) -> int:
    v = int(v) & 0xFF
    return v - 0x100 if v & 0x80 else v


def decay_gate(*, current_date: int, record_date: int,
               native_virtual_numerator: Optional[int] = None) -> Optional[bool]:
    """Represent the *known boundary* of the 0x2760BC0 decay branch.

    False means the entry is younger than 180 days and cannot be decremented
    by this branch. For stale entries, return None unless the caller supplies
    the value returned by the relevant virtual getter. The native code builds
    a date/year-derived divisor and tests signed idiv remainder == 0; the
    virtual getter's semantic value and its calling context have not been
    established, so this helper refuses to invent a schedule.
    """
    if not is_stale(current_date, record_date):
        return False
    if native_virtual_numerator is None:
        return None
    raise NotImplementedError(
        "Stale entries pass the 180-day gate; exact native periodic divisor / "
        "virtual getter mapping remains unresolved. No decrement prediction made."
    )


def _self_test() -> None:
    assert clamp_level(-7) == 1 and clamp_level(101) == 100
    assert elapsed_days_365((2027 << 16) | 200, (2027 << 16) | 20) == 180
    assert is_stale((2027 << 16) | 200, (2027 << 16) | 20)
    assert not is_stale((2027 << 16) | 199, (2027 << 16) | 20)
    k = update_by_delta(None, key=7, current_date=0x07EB0001,
                        delta=10, update_secondary=True)
    assert (k.level, k.secondary) == (10, 10)
    update_by_delta(k, key=7, current_date=0x07EB0002, delta=-20,
                    update_secondary=True)
    assert (k.date, k.level, k.secondary) == (0x07EB0002, 1, 11)
    same = set_if_higher(k, key=7, current_date=0x07EB0003,
                         requested_level=1, aux08="new")
    assert same is k and k.date == 0x07EB0002 and k.aux08 is None
    set_if_higher(k, key=7, current_date=0x07EB0003,
                  requested_level=40, aux08="a", aux10="b", aux18="c")
    assert (k.level, k.date, k.aux08, k.aux10, k.aux18) == (
        40, 0x07EB0003, "a", "b", "c")
    assert decay_gate(current_date=(2027 << 16) | 200,
                      record_date=(2027 << 16) | 20) is None
    print("self-test: PASS (confirmed operations only)")


if __name__ == "__main__":
    _self_test()
