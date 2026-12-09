#!/usr/bin/env python3
"""T36 evidence-gated match-form scaling API.

No game formula is implemented: the available project evidence confirms field
layouts only, not the match-engine transformation. This module deliberately
fails closed rather than presenting a guessed formula as a reverse engineering.
"""
from dataclasses import dataclass


class EvidenceIncompleteError(NotImplementedError):
    """Raised until the matching binary logic and constants are established."""


@dataclass(frozen=True)
class PlayerFormInputs:
    consistency: int  # raw 0..100, player + 0x18B
    important_matches: int  # raw 0..100, player + 0x18E
    pressure: int  # personality byte, player + 0x2FB (reported layout)


def effective_attributes(*, attributes: dict[str, float], inputs: PlayerFormInputs,
                         match_context: dict) -> dict[str, float]:
    """Return per-match attributes.

    Intentionally unimplemented. Attribute subset, random draw distribution,
    context gates, pressure semantics, and exact multipliers are not evidenced
    in the checked-in reverse-engineering reports.
    """
    for name, value in (("consistency", inputs.consistency),
                        ("important_matches", inputs.important_matches)):
        if not 0 <= value <= 100:
            raise ValueError(f"{name} must be in [0, 100]")
    if not 1 <= inputs.pressure <= 20:
        raise ValueError("pressure must be in [1, 20]")
    raise EvidenceIncompleteError(
        "No defensible game-equivalent formula: consult the T36 report's evidence gaps")
