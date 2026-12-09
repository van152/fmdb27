"""FM27 W5-19 machine-code translations for the verified local branches.

QME inputs are native fields unless a gameplay meaning has been established.
See REPORT.md for the RVAs and coverage of each function.
"""
from collections.abc import Iterable
from dataclasses import dataclass

ATTRIBUTES_OFFSET = 0x15F
ATTRIBUTES_COUNT = 54
CONSISTENCY_INDEX = 44
IMPORTANT_MATCHES_INDEX = 47
MASK32 = (1 << 32) - 1
MASK64 = (1 << 64) - 1


def i32(value: int) -> int:
    value &= MASK32
    return value - (1 << 32) if value >= (1 << 31) else value


def trunc_div(value: int, divisor: int) -> int:
    return value // divisor if value >= 0 else -((-value) // divisor)


def hidden_attributes(attrs54: bytes) -> tuple[int, int]:
    """Read Consistency and Important Matches from the 54-byte block."""
    if len(attrs54) != ATTRIBUTES_COUNT:
        raise ValueError('attrs54 must contain exactly 54 bytes')
    return attrs54[CONSISTENCY_INDEX], attrs54[IMPORTANT_MATCHES_INDEX]


def legacy_consistency_bonus(raw: int, scaled_encoding: bool) -> int:
    """Local ESI increment at RVA 0x2550E08, for raw values 0 through 100."""
    if not 0 <= raw <= 100:
        raise ValueError('raw must be in 0..100')
    if raw == 20 and not scaled_encoding or raw > 97 and scaled_encoding:
        return 75
    value = max(1, ((raw + 2) * 103) >> 9) if scaled_encoding else raw
    return 50 if value >= 16 else 0


def qme_short_appearance_base(appearance_id: int, elapsed: int) -> int | None:
    """Return the 0x455BAFC baseline if its branch is taken.

    elapsed is the resolved native byte after the optional subtraction.
    None signals that the caller must use the other baseline branches.
    """
    elapsed &= 0xFF
    signed_elapsed = elapsed - 256 if elapsed >= 128 else elapsed
    return 6400 if appearance_id == -1 or signed_elapsed <= 29 else None


@dataclass(frozen=True)
class RatingFields:
    aggregate: int
    bucket_b7: int
    score_86: int


def qme_normalize(aggregate: int) -> RatingFields:
    """The paired signed conversions and clamps at 0x455D819–0x455D8BC."""
    aggregate = i32(aggregate)
    bucket = min(10, max(1, trunc_div(i32(aggregate + 500), 1000)))
    score = min(1000, max(1, trunc_div(i32(aggregate + 5), 10)))
    return RatingFields(aggregate, bucket, score)


def qme_accumulate_fixed_fields(
    base: int, stat_91: int, stat_92: int, stat_93: int,
    stat_aa: int, stat_ab: int, stat_d4: int,
) -> RatingFields:
    """Translate the non-bit-0 fixed-coefficient path at 0x455D79A–0x455D8BC."""
    if any(not 0 <= count <= 255 for count in (stat_91, stat_92, stat_93, stat_aa, stat_ab, stat_d4)):
        raise ValueError('native counters must be unsigned bytes')
    aggregate = (
        base - 600 * stat_d4 + 350 * stat_92 - 200 * (stat_91 - stat_92)
        - 750 * stat_93 - 60 * (stat_aa == 1) - 900 * stat_ab
    )
    return qme_normalize(aggregate)


def qme_first_maximum(values: Iterable[int]) -> int | None:
    """Index of the first strictly positive maximum in one 0x45552A0 loop."""
    winner = None
    highest = 0
    for index, value in enumerate(values):
        if value > highest:
            highest = value
            winner = index
    return winner


def pcg_xsh_rr32(state: int, increment: int) -> tuple[int, int]:
    """Return (draw, next_state), as in QME 0x455EC65–0x455EC96."""
    state &= MASK64
    word = ((state >> 45) ^ (state >> 27)) & MASK32
    rotation = state >> 59
    draw = ((word >> rotation) | (word << ((-rotation) & 31))) & MASK32
    return draw, (state * 0x5851F42D4C957F2D + increment) & MASK64


def qme_rating_random_branch(
    aggregate: int, weight: int, state: int, increment: int,
) -> tuple[int, int]:
    """Return (new_aggregate, next_state) after the gated branch is entered.

    weight is the resolved EDI in 0x455EC62. This function starts after the
    outer guards and covers the bounded comparison (weight in 0..25).
    """
    if not 0 <= weight <= 25:
        raise ValueError('weight must be in 0..25')
    left, state = pcg_xsh_rr32(state, increment)
    right, state = pcg_xsh_rr32(state, increment)
    if (left * weight) >> 32 >= (right * (25 - weight)) >> 32:
        return i32(aggregate), state
    penalty, state = pcg_xsh_rr32(state, increment)
    return i32(aggregate - 350 - ((penalty * 750) >> 32)), state
