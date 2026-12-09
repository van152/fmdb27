"""Evidence-bounded FM27 match-AI reconstruction (build 26797085).

This module intentionally does NOT invent the unrecovered decision FSM.  The only
implemented match-player calculation is the confirmed SSE2 position-distance
accumulator at game_plugin.dll RVA 0x1B6640 (arithmetic block 0x1B6691-0x1B66BE).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
import struct
from typing import Any

BUILD = "26797085"
DISTANCE_RVA = 0x1B6640
DISTANCE_BLOCK = (0x1B6691, 0x1B66BE)


class UnresolvedDecision(RuntimeError):
    """Raised rather than guessing at an undocumented game decision."""


class DecisionDomain(str, Enum):
    POSSESSION = "possession"
    OFF_BALL_ATTACK = "off_ball_attack"
    DEFENCE_PRESS = "defence_press"
    TRANSITION = "transition"


def f32(value: float) -> float:
    """Round once to IEEE-754 binary32, as the scalar SSE instructions do."""
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def confirmed_2d_distance_delta(position: tuple[float, float],
                                target: tuple[float, float]) -> float:
    """Return the f32 distance computed by the confirmed packed-f32 SSE block.

    Both position loads are 64-bit MOVSD values containing two float32 lanes;
    the third coordinate is not used by the scalar reduction.
    """
    dx = f32(f32(position[0]) - f32(target[0]))
    dy = f32(f32(position[1]) - f32(target[1]))
    xx = f32(dx * dx)
    yy = f32(dy * dy)
    return f32(math.sqrt(f32(xx + yy)))


def confirmed_distance_accumulate(previous: float,
                                  position: tuple[float, float],
                                  target: tuple[float, float]) -> float:
    """Model ADDSS then MOVSS at [stats+0x68], including f32 rounding."""
    return f32(f32(previous) + confirmed_2d_distance_delta(position, target))


def observed_normalize_displacement_3d(
    origin: tuple[float, float, float],
    destination: tuple[float, float, float],
    fallback: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> tuple[float, float, float]:
    """Reproduce the isolated SIMD block at 0x492D131-0x492D197.

    The block computes destination-origin, tests its squared 3D norm against
    the .rdata f32 constant 0.1 at 0x4C5ED44, copies a caller-provided fallback
    when the comparison is <=, otherwise returns a normalized displacement.
    This is only a geometric primitive in a movement-director call path; it is
    not asserted to be a pressing, offside, or action-selection rule.
    """
    delta = tuple(f32(f32(destination[i]) - f32(origin[i])) for i in range(3))
    squared = f32(f32(f32(delta[0] * delta[0]) + f32(delta[1] * delta[1]))
                   + f32(delta[2] * delta[2]))
    if not squared > f32(0.1):
        return tuple(f32(v) for v in fallback)
    length = f32(math.sqrt(squared))
    return tuple(f32(v / length) for v in delta)


@dataclass(frozen=True)
class DecisionResult:
    domain: DecisionDomain
    action: str
    score: float | None = None
    evidence: str = "unresolved"


def decide(domain: DecisionDomain | str, state: dict[str, Any]) -> DecisionResult:
    """FSM placeholder that fails closed until native branches are recovered.

    No threshold, utility weight, enum, or transition window for the requested
    domains is established by currently available reports. Returning a guessed
    action would falsely present a behavioral approximation as a 1:1 port.
    """
    try:
        domain = DecisionDomain(domain)
    except ValueError as exc:
        raise UnresolvedDecision(f"unknown decision domain: {domain!r}") from exc
    raise UnresolvedDecision(
        f"{domain.value} decision is not recovered from native code; "
        "see out/REPORT.md and the unresolved evidence catalog"
    )


if __name__ == "__main__":
    print(f"FM27 {BUILD}: confirmed helper available; decision FSM unresolved")
