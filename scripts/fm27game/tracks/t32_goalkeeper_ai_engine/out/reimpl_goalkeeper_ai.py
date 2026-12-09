"""Evidence-bounded reimplementation of extracted GK decision gates.

This is deliberately NOT advertised as a 1:1 goalkeeper simulator: the binary
work has not recovered shot flight/save physics, reactions, rebound, or keeper
restart-target scoring. Unknown logic is surfaced as None rather than invented.
Offsets/RVAs and evidence: sibling goalkeeper_ai_catalog.json and REPORT.md.
"""
from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class PlayerSnapshot:
    # Bytes/values from a player-like object; attribute offsets are direct.
    values: dict[int, int]

    def u8(self, off: int) -> int:
        return int(self.values.get(off, 0)) & 0xff

@dataclass(frozen=True)
class GateResult:
    eligible: bool
    explanation: str
    known_action: Optional[str] = None


def entry_preconditions(p: PlayerSnapshot) -> GateResult:
    """Known early gate from 0x02858270; values +0x12e/+0x14d are state fields."""
    if p.u8(0x175) != 1:
        return GateResult(False, "first_touch (+0x175) != 1")
    if p.u8(0x12e) != p.u8(0x14d):
        return GateResult(False, "+0x12e differs from +0x14d")
    # Assembly: decrement byte at +0x145, then require result <= 2.
    if ((p.u8(0x145) - 1) & 0xff) > 2:
        return GateResult(False, "(+0x145 - 1) unsigned byte > 2")
    return GateResult(True, "observed entry gates pass")


def observed_rush_kick_branch(p: PlayerSnapshot, distance_delta: int) -> GateResult:
    """Reproduces only the explicitly observed branch predicates in entry.

    The function/action reached after predicates is not given a human semantic
    label; None is returned for action because the complete call context is not
    proven to correspond to a shot/save outcome.
    """
    ok = (p.u8(0x16e) == 1 and p.u8(0x170) == 1 and distance_delta >= 8
          and (p.u8(0x183) & 5) != 0 and p.u8(0x17f) == 3)
    return GateResult(ok, "observed kicking/anticipation/delta/strength/rushing-out predicates")


def observed_throw_punch_branch(p: PlayerSnapshot, distance_delta: int) -> GateResult:
    ok = (p.u8(0x16f) == 1 and p.u8(0x171) == 1 and distance_delta >= 8
          and (p.u8(0x180) & 5) != 0 and p.u8(0x17f) == 3)
    return GateResult(ok, "observed throwing/decisions/delta/punching/rushing-out predicates")


def save_physics(*_args, **_kwargs):
    """Not recoverable from established evidence; never fabricate a result."""
    return None


def distribution_choice(*_args, **_kwargs):
    """Keeper throw/short-pass/long-kick selection remains unresolved."""
    return None
