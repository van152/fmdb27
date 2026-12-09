#!/usr/bin/env python3
"""Conservative FM27 TI/PI research reimplementation.

This is deliberately NOT presented as a match-engine modifier emulator. The build's
TI/PI scoring consumers and their float tables have not been recovered. It provides
(a) an independently testable decoder for the six tactical-familiarity option IDs
from the two tactic instruction bitfields, and (b) lookup of the game's JSB tactical
complexity points. `compute_ti_pi_modifiers` fails closed instead of inventing a
complete match-engine parameter vector.

Evidence: FMLibreEditor's FM27 `tactical_areas.rs` records the option decoding and
its witnesses; on-disk JSB complexity data are embedded by reference in the adjacent
`ti_pi_multipliers_catalog.json`. This decoder is not evidence of TI/PI effects on
match simulation attributes.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any

CATALOG = Path(__file__).with_name("ti_pi_multipliers_catalog.json")


def _complexity_leaves() -> dict[str, Any]:
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    items = data["jsb_tactical_complexity_reference"]["instruction_option_leaves"]
    return {item["path"]: item["value"] for item in items}


def complexity_cost(path: str) -> Any:
    """Return an exact JSB scalar for a fully-qualified option path, or None."""
    return _complexity_leaves().get(path)


def _bit(word: int, n: int) -> bool:
    return ((word >> n) & 1) != 0


def _shift(word: int, pairs: tuple[tuple[int, int], ...]) -> int:
    """Apply the first set bit in priority order, matching the observed decoder."""
    for n, delta in pairs:
        if _bit(word, n):
            return delta
    return 0


def _at_least_one(value: int) -> int:
    return max(1, value)


def decode_training_area_options(first: int, second: int) -> tuple[int, int, int, int, int, int]:
    """Decode two u64 team-instruction masks into six familiarity option IDs.

    Return order: line of engagement, pressing intensity, area 2, area 3,
    area 4, area 5. These are tactical-familiarity coordinates, not match
    engine parameter deltas. Rule witnesses in source include [5,17,10,4,20,10]
    for a saved tactic and [19,17,10,4,20,10] when its line is raised.
    """
    first &= (1 << 64) - 1
    second &= (1 << 64) - 1

    line_base = 17 if _bit(first, 61) else (3 if _bit(first, 63) else 10)
    line = line_base + _shift(first, ((56, 3), (57, 2), (58, -2), (59, -3)))

    intensity_base = (17 if _bit(second, 1) else 14 if _bit(second, 2) else
                      6 if _bit(second, 3) else 3 if _bit(second, 4) else 10)
    intensity = intensity_base + _shift(second, ((6, 3), (7, -3)))
    area2 = 20 if _bit(second, 16) else (1 if _bit(second, 17) else 10)

    area3_base = (17 if _bit(first, 1) else 14 if _bit(first, 2) else
                  6 if _bit(first, 3) else 3 if _bit(first, 4) else 10)
    area3 = area3_base + _shift(first, ((46, 3), (47, 2), (48, -2), (49, -3)))

    area4_base = 17 if _bit(first, 7) else (3 if _bit(first, 8) else 10)
    area4 = area4_base + _shift(first, ((44, 3), (45, -3)))

    area5_base = 13 if _bit(first, 9) else (7 if _bit(first, 17) else 10)
    area5 = (area5_base + _shift(first, ((15, 2), (16, -2)))
             + _shift(first, ((5, 2), (6, -2)))
             + _shift(first, ((54, 3), (55, -3))))
    return (_at_least_one(line), _at_least_one(intensity), area2,
            _at_least_one(area3), _at_least_one(area4), _at_least_one(area5))


def compute_ti_pi_modifiers(team_instructions: Any, player_instructions: Any) -> dict[str, Any]:
    """Fail closed: no verified engine modifier vector is currently available."""
    raise NotImplementedError(
        "FM27 build 26797085 TI/PI match-engine consumers and numerical modifier "
        "tables are not recovered; returning a fabricated parameter vector is unsafe. "
        "Use decode_training_area_options only for familiarity option IDs."
    )


def _reference_decoder(a: int, b: int) -> tuple[int, int, int, int, int, int]:
    """Straightforward reference transcription used for deterministic stress tests."""
    def bit(w: int, n: int) -> int: return (w >> n) & 1
    def first(w: int, pairs: tuple[tuple[int, int], ...]) -> int:
        return next((delta for n, delta in pairs if bit(w, n)), 0)
    line = (17 if bit(a, 61) else 3 if bit(a, 63) else 10) + first(a, ((56,3),(57,2),(58,-2),(59,-3)))
    press = (17 if bit(b,1) else 14 if bit(b,2) else 6 if bit(b,3) else 3 if bit(b,4) else 10) + first(b, ((6,3),(7,-3)))
    x2 = 20 if bit(b,16) else 1 if bit(b,17) else 10
    x3 = (17 if bit(a,1) else 14 if bit(a,2) else 6 if bit(a,3) else 3 if bit(a,4) else 10) + first(a, ((46,3),(47,2),(48,-2),(49,-3)))
    x4 = (17 if bit(a,7) else 3 if bit(a,8) else 10) + first(a, ((44,3),(45,-3)))
    x5 = (13 if bit(a,9) else 7 if bit(a,17) else 10) + first(a, ((15,2),(16,-2))) + first(a, ((5,2),(6,-2))) + first(a, ((54,3),(55,-3)))
    return max(1,line), max(1,press), x2, max(1,x3), max(1,x4), max(1,x5)


def self_test() -> dict[str, Any]:
    # Published independent witnesses and edge cases from tactical_areas.rs.
    cases = [
        (0, 0, (10, 10, 10, 10, 10, 10)),
        (0x8261100A108A1088, 0x8064, (5, 17, 10, 4, 20, 10)),
        (0x2261100A108A1088, 0x8064, (19, 17, 10, 4, 20, 10)),
        ((1 << 63) | (1 << 59), 0, (1, 10, 10, 10, 10, 10)),
        (0, (1 << 4) | (1 << 7), (10, 1, 10, 10, 10, 10)),
        (0, 1 << 16, (10, 10, 20, 10, 10, 10)),
        (0, 1 << 17, (10, 10, 1, 10, 10, 10)),
        (0, (1 << 16) | (1 << 17), (10, 10, 20, 10, 10, 10)),
    ]
    for first, second, expected in cases:
        actual = decode_training_area_options(first, second)
        assert actual == expected, (hex(first), hex(second), actual, expected)
    # 5,000 deterministic synthetic masks check implementation against a separately
    # structured reference transcription; this is not a native game-output backtest.
    import random
    rng = random.Random(0x32_26797085)
    for _ in range(5000):
        a, b = rng.getrandbits(64), rng.getrandbits(64)
        assert decode_training_area_options(a, b) == _reference_decoder(a, b)
    leaves = _complexity_leaves()
    assert leaves, "catalog has no imported JSB complexity leaves"
    # Independently cited canonical option: MOVE_INTO_CHANNELS has cost 2.
    assert any(k.endswith("MOVE_INTO_CHANNELS") and v == 2 for k, v in leaves.items())
    try:
        compute_ti_pi_modifiers({}, {})
    except NotImplementedError:
        pass
    else:
        raise AssertionError("unknown engine vector must fail closed")
    return {"passed": len(cases) + 5000 + 2, "area_option_cases": len(cases),
            "synthetic_decoder_differential_cases": 5000,
            "native_game_output_backtests": 0,
            "complexity_catalog_leaves": len(leaves), "engine_vector": "not_recovered_fail_closed"}


if __name__ == "__main__":
    print(json.dumps(self_test(), indent=2))
