"""FM27 build 26797085: only instruction-closed medical arithmetic primitives.

Not a 1:1 injury simulator. Missing RNG/context, injury-kind selection,
recurrence, injection/facility effects and complete date/state transitions fail closed.
"""
from __future__ import annotations


def s8(x: int) -> int:
    x &= 0xff
    return x - 256 if x & 0x80 else x


def s16(x: int) -> int:
    x &= 0xffff
    return x - 65536 if x & 0x8000 else x


def trunc_div(n: int, d: int) -> int:
    if d == 0:
        raise ZeroDivisionError
    return (abs(n) // abs(d)) * (-1 if (n < 0) ^ (d < 0) else 1)


def native_raw_to_stars(raw: int) -> int:
    """0x2F36F40: imul 0x6667; add 0xCCCE; sar 17; sign correction; clamp 2..20."""
    raw = s8(raw)
    product = raw * 0x6667 + 0xCCCE
    v = (product >> 17) + (1 if product < 0 else 0)
    return max(2, min(20, v))


def ca_half(raw_ca: int) -> int:
    """0x2F36F40 loads CA as u16, sign-corrects, then sar by one."""
    v = raw_ca & 0xffff
    return s16((v + (v >> 15)) >> 1)


def physio_selector_score(raw_ca: int, physio_raw: int, people_raw: int) -> int:
    """0x11D7AC0 ranking score: clamp((4*physioStars+PMStars)*CA/2/100,2,70)."""
    skill = 4 * native_raw_to_stars(physio_raw) + native_raw_to_stars(people_raw)
    return max(2, min(70, trunc_div(skill * ca_half(raw_ca), 100)))


def sports_science_selector_score(raw_ca: int, science_raw: int) -> int:
    """0x11D8150: sports-science stars * 5 * signed(CA/2) / 100."""
    return trunc_div(native_raw_to_stars(science_raw) * 5 * ca_half(raw_ca), 100)


def severity_staff_component(raw_ca: int, physio_raw: int, people_raw: int) -> int:
    """0x2F36F40 local component: 100 - clamped physio score; not total injury risk."""
    return 100 - physio_selector_score(raw_ca, physio_raw, people_raw)


def local_recovery_multiplier(ca_scaled_percent: int) -> float:
    """0x2F37911..25: ((100-CA_scaled)/100)*0.15 + 0.9. Context component only."""
    return ((100 - int(ca_scaled_percent)) / 100.0) * 0.15 + 0.9


def shortest_days_from_signed_context(context_byte: int, longest_days: int) -> int:
    """Witnessed 0x2F1FDA7 path: signed byte * longest /100, converted to u16."""
    return trunc_div(s8(context_byte) * int(longest_days), 100) & 0xffff


def duration_split(total_days: int) -> tuple[int, int, int] | None:
    """Witnessed 0x2F1FE41..84 path for totals >=14; (long,short,ratio byte)."""
    total = int(total_days) & 0xffff
    if total < 14:
        return None
    ratio = (((total >> 1) * 0x4925) >> 17) & 0xffff
    component = (7 * ratio) & 0xffff
    return component, component, ratio & 0xff


def long_duration_candidate(duration: int, date_helper_result: int) -> int:
    """One 4.5f branch at 0x2F1FDE2..E17; not the complete date/recovery routine."""
    duration = int(duration)
    if duration < 14:
        return duration & 0xffff
    reduction = int(duration / 4.5)  # cvttss2si truncates toward zero
    if duration - reduction > int(date_helper_result):
        return (int(date_helper_result) - reduction) & 0xffff
    return duration & 0xffff


def full_injury_probability(*args, **kwargs):
    raise NotImplementedError("UNRESOLVED: full injury trigger/RNG/context chain not recovered")


def full_daily_injury_tick(*args, **kwargs):
    raise NotImplementedError("UNRESOLVED: full daily injury/recovery state machine not recovered")


def recurrence_risk(*args, **kwargs):
    raise NotImplementedError("UNRESOLVED: recurrence increment and prior-injury inputs not isolated")
