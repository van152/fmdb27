#!/usr/bin/env python3
"""Evidence-bounded T36 interface. Exact FM27 behavior is intentionally unresolved.

This module does not pretend to emulate the proprietary match engine. Targeted
RTTI/vtable/disasm located the four OI advice classes and showed their specialized
methods are allocation/copy paths, not match-engine consumers. Once a verified
consumer and constant table are recovered, replace the explicit exception with
the instruction-level formula and provenance. See oi_ai_evidence.json.
"""
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TacticalInputs:
    opposition_instructions: dict[str, Any]
    player_instructions: dict[str, Any]
    team_instructions: dict[str, Any]


# Verified metadata only; these are advice-object vtables, not consumer routines.
OI_ADVICE_VTABLES = {
    "weak_foot": 0x50F4F28,
    "marking": 0x50F5028,
    "pressing_trigger": 0x50F5128,
    "tackling": 0x50F5228,
}


class FormulaNotRecovered(RuntimeError):
    """Raised rather than fabricate undocumented engine multipliers."""


def apply_oi_and_instruction_stacking(inputs: TacticalInputs) -> dict[str, Any]:
    """Placeholder for the unknown OI→PI/TI match-engine composition.

    The available static evidence locates related RTTI symbols and managers,
    but not the consuming arithmetic, branch conditions, or constants.
    """
    raise FormulaNotRecovered(
        "FM27 OI/PI/TI composition has not been recovered; see REPORT.md and "
        "oi_ai_evidence.json. No multiplier is guessed."
    )


def choose_ai_counter_tactic(*, opponent_shape: Any, reputation: Any,
                             recent_results: Any, odds: Any) -> dict[str, Any]:
    """Placeholder for unverified AI mentality/formation decision logic."""
    raise FormulaNotRecovered(
        "AI counter-tactic recognition vs reputation/form/odds effects is "
        "unresolved; controlled match evidence and decision call chain required."
    )
