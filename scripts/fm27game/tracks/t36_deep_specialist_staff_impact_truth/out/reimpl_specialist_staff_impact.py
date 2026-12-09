#!/usr/bin/env python3
"""Evidence-bounded FM27 specialist-staff reference model (build 26797085).

This is NOT a full game simulation. It reproduces the statically documented
coach-star base/sentinel stage only; runtime threshold data and non-coach
specialist effects are intentionally caller-supplied/unresolved.
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from typing import Iterable

BUILD = 26797085
COACH_FORMATTER_RVA = 0x03E6C070
STAR_THRESHOLD_LOOKUP_RVA = 0x00B37740
CATEGORY_JUMP_TABLE_RVA = 0x0512BD9C

# Category selector at staff+0x10; values documented from the 9-way switch.
CATEGORY_BASES = {
    0: 3003,  # goalkeeper - shot stopping
    1: 3011,  # goalkeeper - distribution
    2: 3019,  # defending technical/tactical
    3: 3023,  # attacking technical/tactical
    4: 3027,  # possession technical/tactical
    5: 3031,  # attacking tactical
    6: 3035,  # defending tactical
    7: 3039,  # fitness
    8: 3303,  # comprehensive/tactical
}

@dataclass(frozen=True)
class StarThreshold:
    threshold: int
    stars: int


def coach_base_score(category: int, missing_attribute_penalty: int = 0) -> int:
    """Return base less documented missing-attribute penalty (0..3).

    RVA 0x3E6C070 selects category from staff+0x10, then category base and
    sentinel (-1) corrections. This function does not infer which attribute
    reads are missing; provide the penalty from an externally validated input.
    """
    if category not in CATEGORY_BASES:
        raise ValueError("category must be 0..8")
    if missing_attribute_penalty not in (0, 1, 2, 3):
        raise ValueError("missing_attribute_penalty must be 0..3")
    return CATEGORY_BASES[category] - missing_attribute_penalty


def lookup_stars(score: int, thresholds: Iterable[StarThreshold]) -> int | None:
    """Binary-search the runtime threshold table shape documented at 0xB37740.

    Rows are sorted ascending by threshold; resulting star values come from
    runtime data (+0x20), not constants recoverable from this static DLL alone.
    """
    rows = list(thresholds)
    if not rows:
        return None
    if any(rows[i].threshold > rows[i + 1].threshold for i in range(len(rows) - 1)):
        raise ValueError("threshold rows must be sorted")
    i = bisect_right([r.threshold for r in rows], score) - 1
    return rows[i].stars if i >= 0 else None


def coach_stars(category: int, missing_attribute_penalty: int,
                thresholds: Iterable[StarThreshold]) -> int | None:
    """Partial formatter model: base/sentinel stage followed by runtime lookup."""
    return lookup_stars(coach_base_score(category, missing_attribute_penalty), thresholds)


def specialist_effect(*_args, **_kwargs):
    """Deliberately unavailable: no precise effect formula established here."""
    raise NotImplementedError(
        "No verified native formula available for set-piece coach, analyst, "
        "loan manager, technical director, or DoF effects."
    )
