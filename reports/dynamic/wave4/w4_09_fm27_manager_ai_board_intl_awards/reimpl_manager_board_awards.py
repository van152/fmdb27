"""FM27 build 26797085. Pure functions for identified instruction paths.

Inputs named after offsets are already-resolved native fields or helper results.
No default weights are supplied for unidentified business inputs.
"""
import argparse
import json
import struct
from dataclasses import dataclass


def signed(n, bits):
    return ((n + (1 << (bits - 1))) % (1 << bits)) - (1 << (bits - 1))


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


def product(x, y):
    return f32(f32(x) * f32(y))


def idiv(n, d):
    """Signed quotient, d positive in the recovered branches."""
    if d <= 0:
        raise ValueError('positive divisor required')
    return n // d if n >= 0 else -((-n) // d)


def clamp_score(x):
    return max(1, min(1000, signed(x, 16)))


def board_mix(case, rating, mode, a, b):
    """case 4 (alternate path), 7 or 11. a/b are signed word sub-scores."""
    if case not in (4, 7, 11) or not 0 <= mode <= 255 or not -128 <= rating <= 127:
        raise ValueError('invalid case, mode or signed rating')
    if mode in (1, 2, 3):
        w = float(case == 11)
    else:
        w = f32(f32(product(rating - 1, 0.55) / 19) + f32(0.05))
    return clamp_score(int(product(signed(a, 16), w)) + int(product(signed(b, 16), f32(1-w))))


def board_case3(slots):
    """Secondary result on the normal mode path. Each slot is None or (flags_b2, AX)."""
    if len(slots) < 5:
        return 500
    sums, counts = [0, 0], [0, 0]
    for slot in slots:
        if slot is None:
            continue
        flags, value = slot
        group = 0 if flags & 2 else 1
        score = signed(value, 16)
        sums[group] = signed(sums[group] + score, 32)
        counts[group] += 1 + (score < 101)
    if not sum(counts):
        return 500
    if min(counts) < 2:
        return clamp_score(idiv(signed(sum(sums), 32), sum(counts)))
    first, second = (signed(idiv(s, c), 16) for s, c in zip(sums, counts))
    return clamp_score(int(product(first, .6)) + int(product(second, .4)))


def interview_size_match(large, history_a8, target_a8):
    """Comparison for one eligible entry, after the history/object gates."""
    factor = 1.25 if large else .75
    history = 1500 if history_a8 is None else signed(history_a8, 16)
    target = 1500 if target_a8 is None else signed(target_a8, 16)
    scaled = product(history, factor)
    return scaled >= target if large else target >= scaled


def squad_adjust(score, list_present, member, dl, mode_byte, mode_int):
    """Generic squad selector 0x39A061C. score is the signed result of slot +0x480."""
    if score <= 0 or not list_present or not member:
        return score
    if mode_byte == 3:
        factor = .1 if dl else .2
    elif mode_int == 2:
        factor = .2 if dl else .5
    elif mode_int == 1:
        factor = .4 if dl else .8
    else:
        return score
    return int(product(score, factor))


def representation_filter_tail(target_value, other_value, helper_result, resolved_da):
    """Final signed comparison at 0x30F3A26, after willingness filter early exits."""
    delta = signed(target_value - other_value, 32)
    adjustment = int(product(250 - signed(resolved_da, 16), 8))
    return delta >= signed(helper_result - adjustment, 32)


def callup_enum_branch(raw):
    if not 0 <= raw <= 255:
        raise ValueError('expected an unsigned byte')
    if raw <= 25:
        if (1 << raw) & 0x01000404:
            return '0x3e323ce'
        if (1 << raw) & 0x02000808:
            return '0x3e323b4'
    return '0x3e3249d'


def award_type2_calendar(year, day_word):
    """True when the jump at 0x22A38B1 falls through; day_word includes date flags."""
    day = day_word & 0x1ff
    if not day:
        return False
    mask = 15 if ((year * 0x5c29) & 0xffff) < 0xa3e else 3
    leap = int((year & mask) == 0)
    index = day - 1
    adjusted = index + (306 if index < 59 + leap else -59 - leap)
    return ((2141 * adjusted + 1305) & 0xffff) <= 2140


def month_terms(type86, field18, field27, field2a, field14):
    """MONTH_AWARD_DATA slots +0x88 and +0x90, one input record."""
    if not all(0 <= v <= 255 for v in (type86, field27, field2a)):
        raise ValueError('expected unsigned byte fields')
    primary = signed(field18, 32) if type86 == 1 else 0
    if field27:
        if type86 != 1:
            primary = int(product(f32(field2a / field27), 100))
        return primary, idiv(signed(field14, 32), field27)
    return primary, 0


@dataclass(frozen=True)
class YearRecord:
    linked_a8: int
    prior_1c: int
    resolved_d6: int | None
    prior_1e: int
    byte25: int
    byte26: int
    resolved_20: int  # after the optional 0x21CB500 lookup, or 0 on missing path
    special_context: bool  # pointer/enum/ID tests at 0x1586ACB..0x1586B29
    field10: int
    mode8c: int
    reverse_rank: int  # 0 when ID list unavailable/absent, else N - last matching index
    byte22: int
    byte23: int


def year_primary(r):
    """YEAR_AWARD_DATA +0x88, all arithmetic after resolving object inputs."""
    delta = lambda a, b: max(-300, min(300, signed(a,16)-signed(b,16)))
    value = delta(r.linked_a8, r.prior_1c)
    if r.resolved_d6 is not None:
        value = int(f32(value + product(delta(r.resolved_d6, r.prior_1e), .1)))
    value += r.byte25 - (r.byte26 >> 1)
    q = signed(r.resolved_20, 16)
    if q >= 950 or (q >= 650 and r.special_context):
        value += 200
    value += signed(int(product(signed(q - 500, 16), 1.35)), 16)
    value += idiv(signed(r.field10, 32), 1000)
    scale = 1
    if r.resolved_d6 is not None and r.reverse_rank > 0:
        if r.mode8c == 1:
            scale = 0
        elif r.mode8c == 2 and r.reverse_rank <= 3:
            scale = (.8, .9, .95)[r.reverse_rank-1]
    value = int(product(value, scale))
    if r.byte22:
        ratio = f32(r.byte23 / r.byte22)
        adjustment = product(f32(f32(ratio - .5) * 2), 100)
        value = int(f32(f32(value) + adjustment))
    return value


def award_sort_key(total28, total2c, weights188):
    """0x3DBDDE0. Higher tuple precedes lower; equal keys compare false both ways."""
    denominator = signed(sum(signed(w,16) for w in weights188), 32)
    primary = idiv(signed(total28,32), denominator) if denominator > 0 else 0
    secondary = idiv(signed(total2c,32), len(weights188)) if weights188 else 0
    return primary, secondary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('board_mix','board_case3','interview_size_match','squad_adjust','representation_filter_tail','callup_enum_branch','award_type2_calendar','month_terms','year_primary','award_sort_key'))
    parser.add_argument('inputs', help='JSON object of named arguments (YearRecord fields for year_primary)')
    args = parser.parse_args()
    values = json.loads(args.inputs)
    result = year_primary(YearRecord(**values)) if args.operation == 'year_primary' else globals()[args.operation](**values)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
