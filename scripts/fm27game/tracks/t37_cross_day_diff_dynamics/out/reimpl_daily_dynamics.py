"""Evidence-bounded FM27 daily dynamics primitives (build 26797085).

Not a full daily simulator: branch routing, training inputs, morale and injury
state transitions remain unresolved. Constants/RVAs are transcribed from the
predecessor static reports; no live-data fit is claimed.
"""
from __future__ import annotations

from dataclasses import dataclass

MAIN_DAILY_RVA = 0x38667C0
JADEDNESS_OFFSEASON_RVA = 0x38689BF
CONDITION_NF_RVA = 0x3866983
SHARPNESS_FACTOR_RVA = 0x3869323


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def jadedness_clamp(value: int) -> int:
    """Confirmed output bounds from cmp/cmov at RVA 0x3868955..0x3868973."""
    return clamp(value, -500, 1000)


def _trunc_div(n: int, d: int) -> int:
    """Integer division toward zero, avoiding Python's negative floor division."""
    if d <= 0:
        raise ValueError("divisor must be positive")
    return n // d if n >= 0 else -((-n) // d)


def offseason_jadedness_step(jadedness: int, monthly_target: int, rate: int) -> int:
    """Known offseason branch: (target-current)*min(rate,4)/4, then clamp.

    Static report records sign-aware rounding in the machine sequence; truncation
    toward zero is the executable interpretation. Branch/table selection itself
    is intentionally caller-supplied and not represented as recovered logic.
    """
    delta = (monthly_target - jadedness) * min(rate, 4)
    return jadedness_clamp(jadedness + _trunc_div(delta, 4))


def natural_fitness_condition_term(natural_fitness: int) -> int:
    """Exact integer expression at RVA 0x3866983..0x38669A6."""
    if not 0 <= natural_fitness <= 255:
        raise ValueError("natural_fitness must fit u8")
    return (natural_fitness * 26215 + 52430) >> 17


def sharpness_factor(accumulated: int) -> float:
    """Confirmed clamp(accumulated/20000, .75, 1.0), local float model."""
    return max(0.75, min(float(accumulated) / 20000.0, 1.0))


def condition_training_increment(value: int, branch_constant: int) -> int:
    """Partial arithmetic only; constants confirmed, branch assignment unresolved."""
    if branch_constant not in (6250, 7500, 7550, 8750):
        raise ValueError("branch_constant not present in predecessor evidence")
    return value * 50 + branch_constant


def condition_cap(value: int) -> int:
    return min(value, 10000)


def sharpness_clamp(value: int) -> int:
    return clamp(value, 1, 10000)


@dataclass(frozen=True)
class PlayerDailyState:
    ca: int | None = None
    pa: int | None = None
    morale: int | None = None
    condition: int | None = None
    sharpness: int | None = None
    jadedness: int | None = None
    injury_days: int | None = None
    contract_fields: tuple[int, ...] = ()


def daily_update(state: PlayerDailyState, **_inputs) -> PlayerDailyState:
    """Fail-closed placeholder: whole-player daily update is not closed."""
    raise NotImplementedError(
        "Daily update routing and CA/PA, morale, injury countdown, contract deltas "
        "are not recovered as a complete 1:1 transition."
    )
