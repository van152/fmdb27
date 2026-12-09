"""Evidence-bounded FM27 interaction reference; does not invent unknown deltas.
Build 26797085. Source: T27 reverse-engineering reports and catalogs.
"""
from dataclasses import dataclass
from typing import Any

BUILD = 26797085
KNOWN_RVAS = {
    "team_talk_dispatch": 0x2B58450,
    "morale_manager": 0x2511CF0,
    "single_player_response": 0x01254810,
    "press_conference_manager": 0x2956500,
    "media_manager": 0x2131CC0,
    "shout_data_global": 0x58DBF50,
}
KNOWN_CONSTANTS = {"morale_cap": 100.0, "factor_03": 0.3, "factor_01": 0.1,
                   "factor_05": 0.5, "threshold_65": 6.5, "threshold_90": 90.0,
                   "factor_02": 0.2, "teamtalk_prng_multiplier": 0x5C29,
                   "morale_prng_multiplier": 0x5556}

class UnsupportedExactModel(RuntimeError):
    """The binary evidence does not yet establish an exact outcome formula."""

@dataclass(frozen=True)
class Date:
    year: int
    day_of_year: int

def decode_date(raw: int) -> Date:
    """Decode verified FM packed date fields used by the cited routines."""
    return Date((raw >> 16) & 0xFFFF, raw & 0x1FF)

def teamtalk_schedule_gate(current_year: int, day_of_year: int, base_year: int = 1900) -> bool:
    """Reproduce the date/PRNG branch in TEAM_TALK_MANAGER::vfunc @ 0x2B58450.

    This is only the date gate, not option availability/effect evaluation. The
    assembly uses elapsed Gregorian days since 1600, then conditionally adds -1
    or -2 before testing signed-modulo-equivalent residue 5 modulo 10.
    """
    y = int(base_year) - 1600
    elapsed = y * 365 + y // 4 - y // 100 + y // 400
    absolute_day = elapsed + int(day_of_year)
    product = (int(base_year) * 0x5C29) & 0xFFFF
    mask = 0xF if product < 0xA3E else 3
    adjust = -2 if (mask & int(base_year)) < 1 else -1
    return (absolute_day + adjust) % 10 == 5

# Selector bitmap observed in 0x1254810 and its caller 0x11C7C40:
# [interaction + 0x30] is range-checked <= 20, then tested with BT.
SUPPORTED_INTERACTION_KIND_MASK = 0x1001F0

def selector_kind_is_tested(kind: int) -> bool:
    """Whether the observed selector bitmap includes this kind (not its label)."""
    kind = int(kind)
    return 0 <= kind <= 20 and bool(SUPPORTED_INTERACTION_KIND_MASK & (1 << kind))

def resolve_player_reaction(**context: Any) -> dict[str, Any]:
    """Exact morale/confidence/stress response is unresolved; fail closed."""
    raise UnsupportedExactModel(
        "RVA 0x1254810 / 0x2511CF0 reaction coefficients, option mapping, "
        "personality thresholds, and outcome deltas are not fully decoded."
    )

def resolve_press_response(**context: Any) -> dict[str, Any]:
    """Exact press answer relationship change is unresolved; fail closed."""
    raise UnsupportedExactModel(
        "RVA 0x2131CC0 relationships and tone-ID mapping lack a complete exact table."
    )
