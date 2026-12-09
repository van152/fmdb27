#!/usr/bin/env python3
"""Evidence-bounded FM27 build 26797085 reference helpers.

This is deliberately NOT an invented attendance/reputation simulator. The
available evidence identifies fields and data paths but not their generating
formulae. Functions marked unknown raise NotImplementedError.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

BUILD = 26797085
CLUB_REPUTATION_MAX = 10_000
STADIUM_CAPACITY_OFF = 0x7C
STADIUM_SEATING_OFF = 0x80
STADIUM_USED_OFF = 0x84
STADIUM_EXPANSION_OFF = 0x8C
TEAM_REPUTATION_OFF = 0xA8
CLUB_INFO_SOCIAL_MEDIA_OFF = 0xF8
FINANCE_TICKET_PRICE_OFF = 0x864

@dataclass(frozen=True)
class Stadium:
    capacity: int
    seating: int
    used: int = 0
    expansion: int = 0

    def validate_observation(self) -> bool:
        """Structural sanity check only; not an attendance prediction."""
        return (0 <= self.capacity < 200_000 and
                0 <= self.seating <= self.capacity + 1_000 and
                0 <= self.used < 200_000 and 0 <= self.expansion < 200_000)

@dataclass(frozen=True)
class CommercialObservation:
    ticket_price: float
    season_tickets: Optional[int] = None
    social_media: Optional[int] = None

    def validate(self) -> bool:
        return (self.ticket_price == self.ticket_price and
                0.0 < self.ticket_price < 10_000.0 and
                (self.season_tickets is None or self.season_tickets >= 0) and
                (self.social_media is None or self.social_media >= 0))

def clamp_reputation(raw: int) -> int:
    """Field-domain clamp helper; the game's update/clamp path is unresolved."""
    return max(0, min(CLUB_REPUTATION_MAX, int(raw)))

def observed_capacity_factor_gate(capacity: int, callback_value: int) -> bool:
    """Exact local comparison observed in GAME_STADIUM_MANAGER @ RVA 0x3808230.

    Returns whether the branch condition `callback_value * 1.25 > capacity`
    is true. This is a branch predicate from a stadium-management routine,
    NOT a match attendance or reputation formula. Float32 rounding in the
    native code can differ at edge cases; this helper uses Python float.
    """
    return callback_value * 1.25 > capacity

def sponsorship_seasons(days_in_season: int) -> int:
    """T27 decompilation at 0x143CAA0: seasons=clamp(1+(days>=331),1,30)."""
    return max(1, min(30, 1 + (1 if days_in_season >= 331 else 0)))

def sponsorship_per_season(total: int, days_in_season: int) -> int:
    """Integer division as reported for CLUB_FINANCE::settlement @ 0x143CAA0."""
    return int(total) // sponsorship_seasons(days_in_season)

def _not_recovered(topic: str):
    raise NotImplementedError(
        f"FM27 build {BUILD}: exact {topic} formula is not present in verified evidence; "
        "refusing to substitute a guessed model."
    )

def update_club_reputation(*args, **kwargs):
    return _not_recovered("club/league reputation dynamics")

def update_league_reputation(*args, **kwargs):
    return _not_recovered("league reputation dynamics")

def predict_fanbase(*args, **kwargs):
    return _not_recovered("fanbase growth")

def predict_attendance(*args, **kwargs):
    return _not_recovered("per-match attendance")

def calculate_merchandise_income(*args, **kwargs):
    return _not_recovered("merchandise/shirt income")

def calculate_sponsorship_income(*args, **kwargs):
    return _not_recovered("sponsorship pricing/settlement generation")

if __name__ == "__main__":
    assert sponsorship_seasons(330) == 1
    assert sponsorship_seasons(331) == 2
    assert sponsorship_seasons(500) == 2
    assert sponsorship_per_season(101, 331) == 50
    assert Stadium(6000, 6000).validate_observation()
    print("reference helpers: PASS; unrecovered game formulae remain explicitly unavailable")
