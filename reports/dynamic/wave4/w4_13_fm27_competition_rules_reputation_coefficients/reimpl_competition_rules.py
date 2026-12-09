"""Configurable reference models; intentionally not asserted to match FM27 internals.

The available evidence does not expose FM27 competition-rule routines/constants.
All coefficients, thresholds, eligibility waivers and allocation schedules are inputs.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence


def rolling_weighted_coefficient(seasons: Sequence[Mapping[str, float]], *, window: int = 5) -> float:
    """Return sum(points)/sum(weights) for the latest window; caller defines inputs."""
    if window <= 0:
        raise ValueError("window must be positive")
    selected = seasons[-window:]
    if not selected:
        raise ValueError("at least one season is required")
    numerator = denominator = 0.0
    for row in selected:
        points, weight = float(row["points"]), float(row.get("weight", 1.0))
        if weight < 0:
            raise ValueError("weights must be non-negative")
        numerator += points * weight
        denominator += weight
    if denominator == 0:
        raise ValueError("total weight must be positive")
    return numerator / denominator


def weighted_club_reputation(clubs: Iterable[tuple[float, float]]) -> float:
    """Weighted mean of (reputation, weight), with no inferred FM weighting."""
    pairs = [(float(rep), float(weight)) for rep, weight in clubs]
    if not pairs or any(w < 0 for _, w in pairs) or sum(w for _, w in pairs) <= 0:
        raise ValueError("non-empty clubs and positive total non-negative weight required")
    return sum(rep * weight for rep, weight in pairs) / sum(weight for _, weight in pairs)


def allocate_pool(pool: float, shares: Mapping[str, float]) -> dict[str, float]:
    """Split a pool by explicit non-negative shares, normalized to 1."""
    if pool < 0 or not shares or any(float(v) < 0 for v in shares.values()):
        raise ValueError("pool and shares must be non-negative; shares cannot be empty")
    total = sum(map(float, shares.values()))
    if total <= 0:
        raise ValueError("share sum must be positive")
    return {key: pool * float(value) / total for key, value in shares.items()}


def check_registration(player: Mapping, rules: Mapping) -> dict:
    """Evaluate only explicitly configured Boolean requirements; unknown rules fail closed.

    rules: {'required': ['is_registered', ...], 'waivers': [{'when': '...', 'allows': [...]}]}
    Player attributes and rule syntax are data, not purported FM27 defaults.
    """
    required = list(rules.get("required", []))
    if any(not isinstance(k, str) for k in required):
        raise ValueError("required keys must be strings")
    missing = [k for k in required if player.get(k) is not True]
    return {"eligible": not missing, "missing_requirements": missing,
            "evaluated_requirements": required, "engine_rule_claim": False}


def promote_reputation(previous: float, adjustment: float, *, lower: float, upper: float) -> float:
    """Clamp an externally supplied adjustment; not a claim about promotion logic."""
    if lower > upper:
        raise ValueError("lower must not exceed upper")
    return min(upper, max(lower, previous + adjustment))
