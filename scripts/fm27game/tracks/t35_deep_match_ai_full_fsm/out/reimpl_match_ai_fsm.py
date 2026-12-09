"""Evidence-bounded FM27 match-AI reconstruction, build 26797085.

No full per-tick action FSM has been recovered.  This module implements only
machine-code-backed spatial helpers and deliberately fails closed for unknown
native action choices; it does not pretend to be a 1:1 match engine.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
import struct
from typing import Any

BUILD = "26797085"

class UnresolvedDecision(RuntimeError):
    """Raised rather than fabricating unrecovered native match decisions."""

class DecisionDomain(str, Enum):
    POSSESSION = "possession"
    OFF_BALL_ATTACK = "off_ball_attack"
    DEFENCE_PRESS = "defence_press"
    TRANSITION = "transition"

def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]

def confirmed_2d_distance_delta(position: tuple[float, float], target: tuple[float, float]) -> float:
    """f32 distance from the two-lane packed-SSE block at RVA 0x1B6691."""
    dx = f32(f32(position[0]) - f32(target[0]))
    dy = f32(f32(position[1]) - f32(target[1]))
    return f32(math.sqrt(f32(f32(dx * dx) + f32(dy * dy))))

def confirmed_distance_accumulate(previous: float, position: tuple[float, float], target: tuple[float, float]) -> float:
    """ADDSS/MOVSS equivalent for [stats+0x68] in MATCH_PLAYER vfunc RVA 0x1B6640."""
    return f32(f32(previous) + confirmed_2d_distance_delta(position, target))

def observed_normalize_displacement_3d(origin: tuple[float, float, float],
                                       destination: tuple[float, float, float],
                                       fallback: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> tuple[float, float, float]:
    """Reproduce isolated 3D SIMD primitive at RVA 0x492D131..0x492D194.

    Compute destination-origin and squared norm in f32. The native code compares
    that squared norm to f32(0.1) at RVA 0x4C5ED44. A <= / unordered comparison
    copies the supplied fallback; otherwise it returns normalized displacement.
    This primitive is found in a MATCH_MOVEMENT_DIRECTOR call path, but does not
    establish a pressing distance, player action, or tactical meaning for 0.1.
    """
    d = tuple(f32(f32(destination[i]) - f32(origin[i])) for i in range(3))
    sq = f32(f32(f32(d[0] * d[0]) + f32(d[1] * d[1])) + f32(d[2] * d[2]))
    if not sq > f32(0.1):
        return tuple(f32(x) for x in fallback)
    length = f32(math.sqrt(sq))
    return tuple(f32(x / length) for x in d)

@dataclass(frozen=True)
class DecisionResult:
    domain: DecisionDomain
    action: str
    score: float | None = None
    evidence: str = "unresolved"

def decide(domain: DecisionDomain | str, state: dict[str, Any]) -> DecisionResult:
    """Decision interface; refuses to invent native FSM branches or weights."""
    try:
        d = DecisionDomain(domain)
    except ValueError as exc:
        raise UnresolvedDecision(f"unknown decision domain {domain!r}") from exc
    raise UnresolvedDecision(f"{d.value} native decision is unresolved; see REPORT.md/catalog")

if __name__ == "__main__":
    print(f"FM27 build {BUILD}: helper formulas available; complete AI FSM unresolved")
