"""Assembly-derived, deliberately partial FM27 medical/injury primitives.

This is executable Python for the arithmetic that has been reconstructed from
Steam build 26797085. It is NOT a complete 1:1 replacement for the native
injury manager: RNG, injury-kind tables, packed dates, context filtering and
most daily state transitions remain unresolved. No game memory is read/written.
"""
from __future__ import annotations

from dataclasses import dataclass


def s8(x: int) -> int:
    x &= 0xFF
    return x - 0x100 if x & 0x80 else x


def s16(x: int) -> int:
    x &= 0xFFFF
    return x - 0x10000 if x & 0x8000 else x


def s32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def trunc_div(n: int, d: int) -> int:
    """C/C++ signed integer division: truncate toward zero."""
    if d == 0:
        raise ZeroDivisionError
    return abs(n) // abs(d) * (-1 if (n < 0) ^ (d < 0) else 1)


def star_rating(raw: int) -> int:
    """Disassembly idiom (imul 0x6667; add 0xccce; sar 17), clamped 2..20."""
    raw = s8(raw)
    return max(2, min(20, trunc_div(raw, 5)))


def ca_half(raw_ca: int) -> int:
    """Unsigned word loaded from CA then sign-corrected and arithmetic-shifted."""
    v = raw_ca & 0xFFFF
    return s16((v + (v >> 15)) >> 1)


def physio_weighted_skill(physio_raw: int, people_management_raw: int) -> int:
    """4:1 weighted staff skills after converting raw 0..100 to 1..20 stars."""
    p = star_rating(physio_raw)
    m = star_rating(people_management_raw)
    return 4 * p + m


def physio_efficiency(raw_ca: int, physio_raw: int,
                      people_management_raw: int) -> int:
    """Observed candidate-selector score; arithmetic confirmed at 0x11D7AC0.

    Exact native signed divide-by-100 idiom uses 0x51eb851f; this direct
    truncating form agrees for normal positive staff CA/attributes.
    """
    value = trunc_div(physio_weighted_skill(physio_raw, people_management_raw)
                      * ca_half(raw_ca), 100)
    return max(2, min(70, value))


def sports_science_efficiency(raw_ca: int, sports_science_raw: int) -> int:
    """Observed ranking score in selector 0x11D8150; not a probability."""
    stars = star_rating(sports_science_raw)
    return trunc_div((stars * 5) * ca_half(raw_ca), 100)


def injury_severity_staff_factor(raw_ca: int, physio_raw: int,
                                 people_management_raw: int) -> int:
    """The helper's pre-context integer factor: 100 - clamped physio efficiency."""
    return 100 - physio_efficiency(raw_ca, physio_raw, people_management_raw)


def additional_recovery_multiplier(ca_scaled_percent: int) -> float:
    """Exactly observed float expression in 0x2F36F40, 0x2F37911..25."""
    return ((100 - int(ca_scaled_percent)) / 100.0) * 0.15 + 0.9


def initial_shortest_days(team_context_signed_byte: int, longest_days: int) -> int:
    """Observed 0x2F1F1A0 path: signed context byte * duration / 100 -> u16."""
    return trunc_div(s8(team_context_signed_byte) * int(longest_days), 100) & 0xFFFF


def split_ratio_from_duration_sum(total_days: int) -> int:
    """Exact integer sequence at 0x2F1FE5F..0x2F1FE84.

    Native: u16(total), logical shift by 1, multiply 0x4925, shift 17.
    """
    half = ((int(total_days) & 0xFFFF) >> 1)
    return ((half * 0x4925) >> 17) & 0xFFFF


def duration_split(total_days: int) -> tuple[int, int, int] | None:
    """Return (longest, shortest, ratio-byte) for the witnessed >=14 path."""
    total = int(total_days) & 0xFFFF
    if total < 14:
        return None
    ratio = split_ratio_from_duration_sum(total)
    component = (7 * ratio) & 0xFFFF
    return component, component, ratio & 0xFF


def long_duration_shortest_candidate(duration: int, date_helper_result: int) -> int:
    """One witnessed branch, not a complete model of shortest-date processing."""
    duration = int(duration)
    if duration < 14:
        return duration & 0xFFFF
    reduction = int(duration / 4.5)  # native cvttss2si truncates toward zero
    if duration - reduction > int(date_helper_result):
        return (int(date_helper_result) - reduction) & 0xFFFF
    return duration & 0xFFFF


@dataclass(frozen=True)
class InjuryRecordView:
    started_packed: int
    longest_days: int
    shortest_days: int
    ratio_byte: int


def native_injury_daily_tick(*_args, **_kwargs):
    """Explicit guard against presenting incomplete logic as a full reimplementation."""
    raise NotImplementedError(
        "UNRESOLVED: full 0x2F1F1A0 daily state machine (context, RNG, injury kind, "
        "packed-date helpers and branches) is not fully closed."
    )


if __name__ == "__main__":
    # Deterministic smoke tests for recovered primitives only.
    assert [star_rating(v) for v in (0, 10, 25, 50, 100)] == [2, 2, 5, 10, 20]
    assert physio_efficiency(100, 50, 50) == 25
    assert sports_science_efficiency(100, 50) == 25
    assert duration_split(14) is not None
    assert duration_split(13) is None
    print("partial assembly-derived primitive tests passed; full tick remains UNRESOLVED")
