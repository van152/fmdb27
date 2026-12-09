#!/usr/bin/env python3
"""Evidence-bounded scenario calculator; NOT a recovered FM27 formula.

The available static evidence does not expose match allocation or match-XP->CA
conversion. Inputs are deliberately explicit and the output is a sensitivity
model only, not a prediction of game behavior.
"""
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class Scenario:
    label: str
    minutes_per_appearance: float
    appearances: float
    match_level_factor: float = 1.0
    facility_factor: float = 1.0
    competition_factor: float = 1.0
    xp_per_90: float = 1.0
    training_units: float = 0.0
    training_per_unit: float = 0.0

    def modeled_xp(self) -> float:
        return max(0.0, self.minutes_per_appearance) / 90 * max(0.0, self.appearances) * max(0.0, self.match_level_factor) * max(0.0, self.competition_factor) * max(0.0, self.xp_per_90)

    def modeled_total(self) -> float:
        return self.modeled_xp() + max(0.0, self.training_units) * max(0.0, self.training_per_unit) * max(0.0, self.facility_factor)

    def result(self) -> dict:
        return {**asdict(self), "modeled_match_xp": self.modeled_xp(), "modeled_total_index": self.modeled_total(), "status": "illustrative_not_game_formula"}

def compare(a: Scenario, b: Scenario) -> dict:
    av, bv = a.modeled_total(), b.modeled_total()
    return {"a": a.result(), "b": b.result(), "winner_in_model": a.label if av > bv else b.label if bv > av else "tie", "difference": av-bv, "exact_game_prediction": False}

if __name__ == '__main__':
    scenarios = [
        Scenario('U21 elite facilities, low minutes', 20, 12, 1.0, 1.25, 1.0, training_units=40, training_per_unit=0.5),
        Scenario('lower league starter', 75, 30, 0.65, 0.8, 0.7, training_units=40, training_per_unit=0.5),
        Scenario('view-only/inactive hypothetical', 0, 0, 0.0, 1.0, 0.5, training_units=40, training_per_unit=0.5),
    ]
    import json
    print(json.dumps([s.result() for s in scenarios], indent=2))
