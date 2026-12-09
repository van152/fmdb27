"""Executable FM27 training components confirmed in build 26797085.

The 9-to-54 transform produces signed byte deltas in a scratch buffer.
It does not predict player attribute writeback or UI coach stars.
"""

from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CATEGORY_TABLE_RVA = 0x50321B8
CATEGORY_NAMES = (
    "physical", "goalkeeping", "defending_tactical", "defending_technical",
    "possession_tactical", "possession_technical", "attacking_tactical",
    "attacking_technical", "set_pieces",
)
ATTRIBUTE_NAMES = (
    "crossing", "dribbling", "finishing", "heading", "long_shots", "marking",
    "off_the_ball", "passing", "penalty_taking", "tackling", "vision", "handling",
    "aerial_reach", "command_of_area", "communication", "kicking", "throwing",
    "anticipation", "decisions", "one_on_ones", "positioning", "reflexes", "first_touch",
    "technique", "left_foot", "right_foot", "flair", "corners", "teamwork", "work_rate",
    "long_throws", "eccentricity", "rushing_out", "punching", "acceleration", "free_kicks",
    "strength", "stamina", "pace", "jumping_reach", "leadership", "dirtiness", "balance",
    "bravery", "consistency", "aggression", "agility", "important_matches", "injury_proneness",
    "versatility", "natural_fitness", "determination", "composure", "concentration",
)
# Native indices address a 69-byte block whose first 15 entries are positions.
CATEGORY_ATTRIBUTE_INDICES = (
    (54, 65, 52, 51, 44, 49, 61, 57, 53),
    (36, 34, 67, 68, 35, 47, 32, 27, 26, 28, 29, 33, 30, 31, 25, 37, 38, 22),
    (60, 68, 35), (20, 24), (32, 33, 25, 43), (16, 37, 22, 18, 38),
    (67, 41, 21), (15, 17, 19), (23, 42, 45, 50),
)
GK_MASK = 0x60000001AC09
T25_TRAINING = ROOT / 'legacy_mirror/fm27game/tracks/t25_training_growth/out/training_formulas.json'


def signed_byte(value: int) -> int:
    return ((value + 128) & 255) - 128


def trunc_div(value: int, divisor: int) -> int:
    return -(-value // divisor) if value < 0 else value // divisor


def f32(value: float) -> float:
    return struct.unpack('<f', struct.pack('<f', value))[0]


def jadedness_multiplier(jadedness: int) -> float:
    """Replay the scalar float32 sequence at RVA 0x16DB793–0x16DB7C7."""
    if jadedness < 251:
        return 1.0
    return f32(f32(f32((min(jadedness, 500) - 250) / -250) * f32(0.4)) + 1.0)


def quantize_category(value: int, player_id: int) -> int:
    """Return the category contribution before category 1 and GK filtering."""
    if not -128 <= value <= 127 or not -(2**31) <= player_id < 2**31:
        raise ValueError('Expected a signed byte and signed 32-bit player ID')
    if value == 0:
        return 0
    if value == -100:
        return -20
    remainder = player_id - trunc_div(player_id, 11) * 11
    adjustment = remainder - 3 if value > 0 else 3 - remainder
    return trunc_div(signed_byte(value + adjustment), 5)


def category_matrix(gk_rating: int) -> tuple[tuple[int, ...], ...]:
    """Return 9 × 54 multipliers for the quantized category contributions."""
    if not -128 <= gk_rating <= 127:
        raise ValueError('Expected the signed-byte return of virtual slot +0x348')
    rows = []
    for category, indices in enumerate(CATEGORY_ATTRIBUTE_INDICES):
        row = [0] * 54
        enabled = category != 1 or gk_rating >= 15
        for index in indices:
            # On the GK branch, clearing CL persists for the rest of this row.
            if category != 1 and gk_rating >= 15 and 22 <= index <= 68:
                enabled = enabled and not (GK_MASK & (1 << (index - 22)))
            row[index - 15] = int(enabled)
        rows.append(tuple(row))
    return tuple(rows)


def category_attribute_deltas(accumulators, player_id: int, gk_rating: int, initial=None) -> tuple[int, ...]:
    """Replay RVA 0x2ECD D80's additive transform over 54 signed bytes."""
    values = tuple(accumulators)
    result = tuple(initial) if initial is not None else (0,) * 54
    if len(values) != 9 or len(result) != 54 or any(not -128 <= x <= 127 for x in result):
        raise ValueError('Expected 9 category values and 54 signed scratch bytes')
    matrix = category_matrix(gk_rating)
    weights = [quantize_category(value, player_id) for value in values]
    return tuple(signed_byte(base + sum(weight * row[index] for weight, row in zip(weights, matrix)))
                 for index, base in enumerate(result))


def session_inputs() -> dict:
    """Return historical T25 session inputs at their captured precision."""
    data = json.loads(T25_TRAINING.read_text(encoding='utf-8'))
    return {key: data[key] for key in ('training_session_name_to_id_62', 'live_training_sessions_59')}


def session_attribute_growth(*args, **kwargs):
    raise NotImplementedError('Session and unit inputs are available. Per-attribute growth is unresolved.')


def individual_focus_growth(*args, **kwargs):
    raise NotImplementedError('Additional Focus and Position Role Training growth are unresolved.')


def settle_attribute_growth(*args, **kwargs):
    raise NotImplementedError('Final attribute writeback and CA/PA settlement are unresolved.')


def full_coach_star(*args, **kwargs):
    raise NotImplementedError('Coach rating, workload and facility effects are unresolved.')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gk-rating', type=int, default=1)
    parser.add_argument('--player-id', type=int, default=0)
    parser.add_argument('--accumulators', nargs=9, type=int)
    args = parser.parse_args()
    if args.accumulators is None:
        data = dict(zip(CATEGORY_NAMES, category_matrix(args.gk_rating)))
    else:
        data = dict(zip(ATTRIBUTE_NAMES, category_attribute_deltas(
            args.accumulators, args.player_id, args.gk_rating)))
    print(json.dumps(data, ensure_ascii=False))


if __name__ == '__main__':
    main()
