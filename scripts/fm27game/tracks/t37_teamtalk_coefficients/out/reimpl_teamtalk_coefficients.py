"""Evidence-bounded FM27 team-talk/press reference (build 26797085).

This intentionally does NOT synthesize unknown player or press deltas. It
reproduces only the confirmed numeric selector mask and the date gate documented
for TEAM_TALK_MANAGER::vfunc at RVA 0x2B58450.
"""
from dataclasses import dataclass

BUILD = 26797085
RVA_TEAMTALK_DISPATCH = 0x2B58450
RVA_PLAYER_RESPONSE = 0x01254810
RVA_INTERACTION_DISPATCHER = 0x011C7C40
RVA_PRESS_MANAGER = 0x02956500
RVA_MEDIA_MANAGER = 0x02131CC0
KIND_MASK = 0x1001F0

class UnresolvedModel(RuntimeError):
    """Requested game outcome is not closed by available binary evidence."""

@dataclass(frozen=True)
class PackedDate:
    year: int
    day_of_year: int

def decode_packed_date(raw: int) -> PackedDate:
    return PackedDate((int(raw) >> 16) & 0xFFFF, int(raw) & 0x1FF)

def selected_kind(kind: int) -> bool:
    """True for the numeric kinds passing the observed BT mask; labels unknown."""
    k = int(kind)
    return 0 <= k <= 20 and bool(KIND_MASK & (1 << k))

def selected_kinds() -> tuple[int, ...]:
    return tuple(k for k in range(21) if selected_kind(k))

def teamtalk_date_gate(year: int, day_of_year: int, base_year: int = 1900) -> bool:
    """Calendar/PRNG gate only; it is not option selection or effect logic.

    Translation follows T36's instruction-level reading of 0x2B58450:
    Gregorian elapsed days from year 1600, base_year*0x5C29 low-word branch,
    conditional -1/-2 adjustment, residue 5 modulo 10.
    """
    del year  # the observed gate's converted year comes from the base-year global
    y = int(base_year) - 1600
    elapsed = y * 365 + y // 4 - y // 100 + y // 400
    absolute_day = elapsed + int(day_of_year)
    product = (int(base_year) * 0x5C29) & 0xFFFF
    mask = 0xF if product < 0xA3E else 3
    adjust = -2 if (mask & int(base_year)) < 1 else -1
    return (absolute_day + adjust) % 10 == 5

def player_outcome(**context):
    raise UnresolvedModel(
        "Exact talk response requires unresolved virtual consumer reached at "
        "[vtable+0x698] from RVA 0x1254810 plus player/context dataflow."
    )

def press_outcome(**context):
    raise UnresolvedModel(
        "Tone IDs and relationship deltas are not closed by the manager/auxiliary "
        "paths analyzed; no coefficient table is emitted."
    )
