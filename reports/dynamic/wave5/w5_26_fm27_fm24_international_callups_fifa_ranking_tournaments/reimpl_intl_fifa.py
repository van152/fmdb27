"""Recovered arithmetic on decoded match, competition and player inputs."""
from ctypes import CDLL, c_float


def f32(value):
    return c_float(value).value


_powf = CDLL('ucrtbase.dll').powf
_powf.argtypes = [c_float, c_float]
_powf.restype = c_float


def signed(value, bits):
    sign = 1 << (bits - 1)
    return ((value + sign) % (2 * sign)) - sign


PROTECTED_TYPES = {6, 10, 12, 13, 15, 17, 19, 25, 101, 102, 104, 117, 118, 119, 120, 121, 122}
WOMEN_TABLE = (
    (.470,.150,.080,.040,.030,.020,.010), (.500,.160,.089,.048,.037,.026,.015),
    (.510,.170,.098,.056,.044,.032,.020), (.520,.180,.107,.064,.051,.038,.025),
    (.525,.190,.116,.072,.058,.044,.030), (.530,.200,.125,.080,.065,.050,.035),
)


def loss_protection(comp_type, flags):
    return comp_type in PROTECTED_TYPES and bool(flags & 0x4152)


def mens_importance(version, first_minimum, second_minimum, comp_id=None, kind=None,
                    stage=None, parent_id=None, league_stage_qualifies=False):
    """Signed minima already decoded at the two window/match-type checks."""
    threshold = {'24': 6, '27': 8}[version]
    if max(first_minimum, second_minimum) > threshold:
        return 5
    late = {17, 18, 20}
    if comp_id == 0x13db89:
        return 60 if stage in late else 50
    if kind == 10:
        return 40 if stage in late else 35
    if kind == 11 or parent_id == 0x13db89:
        return 25
    if comp_id in (0x36705, 0x5a):
        return 25 if league_stage_qualifies else 15
    return 40 if comp_id == 0x200ea else 10


def womens_importance(comp_id=None, parent_id=None, kind=None, rank_a=None, rank_b=None):
    if comp_id in (0x773839e3, 0x77385c5b):
        return 60
    if parent_id in (0x773839e3, 0x77385c5b) or kind == 10:
        return 45
    if kind == 11 or (rank_a is not None and rank_b is not None and rank_a <= 10 and rank_b <= 10):
        return 30
    return 15


def mens_result(opponent_code, own_code):
    if opponent_code in (3, 9):
        return .5
    if opponent_code == 10:
        return .75 if own_code == 3 else 1.
    return 0.


def womens_result(own_code, own_score_byte, other_score_byte):
    own, other = signed(own_score_byte, 8), signed(other_score_byte, 8)
    margin = min(6, max(0, signed(abs(other - own), 8)))
    row = min(5, max(0, own if own_code == 10 else other))
    entry = f32(WOMEN_TABLE[row][margin])
    return entry if own_code in (9, 10) else f32(1 - entry)


def ranking_pair(version, home, away, importance, results, *, protect=False, women=False, home_flag=False):
    """Post-eligibility update, before/after point values in native storage units."""
    if version not in ('24', '27') or (women and version == '24'):
        raise ValueError('unsupported ranking branch')
    if version == '24' and any(int(p) != p or not -32768 <= p <= 32767 for p in (home, away)):
        raise ValueError('FM24 points must fit signed 16-bit storage')
    if len(results) != 2:
        raise ValueError('two decoded result scores required')
    home, away = f32(home), f32(away)
    adjusted_home = f32(home + 100) if women and home_flag else home
    sides = ((home, adjusted_home, away), (away, away, adjusted_home))
    updated = []
    for (before, own, other), result in zip(sides, results):
        difference = f32(own - other)
        if version == '24':
            difference = signed(int(difference), 16)
        exponent = f32(-difference / (400 if women else 600))
        expected = f32(1 / f32(1 + _powf(10, exponent)))
        result = f32(result)
        candidate = f32(before + f32(f32(importance) * f32(result - expected)))
        integer = int(candidate) if -2147483648 <= candidate < 2147483648 else -2147483648
        stored = before if protect and result < expected else signed(integer, 16)
        updated.append(max(0, stored))
    return tuple(updated)


def willing_tail(target, other, hurdle, attribute):
    return signed(target - other, 32) >= signed(hurdle - 8 * (250 - signed(attribute, 16)), 32)


def same_nation_status_allowed(status):
    return status not in (0x52, 0x56, 0x58, 0x5a, 0x5b)


def other_nation_status_blocks(status):
    return status in (0x53, 0x59)


def selection_score(version, score, in_extra_set, category, mode, alternate=False):
    if version not in ('24', '27'):
        raise ValueError(version)
    if score <= 0 or not in_extra_set:
        return score
    factors = (.1, .2, .4) if version == '27' and alternate else (.2, .5, .8)
    if category == 3:
        factor = factors[0]
    elif mode in (1, 2):
        factor = factors[3 - mode]
    else:
        return score
    return int(f32(f32(score) * f32(factor)))


def physical_component27(condition, sharpness, jadedness):
    """The path entering 0x314297b, before the external weight at +0x44."""
    def scale(raw):
        product = signed(raw, 16) * 0x147b
        return (product >> 19) + int(product < 0)

    combined = signed(3 * scale(condition) + scale(sharpness), 16)
    average = int(combined / 4)
    value = int(255 * average / 100) - signed(5 * scale(jadedness), 16)
    return min(255, max(1, value))


def position_mask(positions):
    if len(positions) != 15:
        raise ValueError('15 position bytes required')
    bits = (1, 0, 8, 16, 4, 128, 512, 1024, 256, 4096, 8192, 2048, 16384, 64, 32)
    return sum(bit for bit, ability in zip(bits, positions) if signed(ability, 8) >= 15)


def max_squad27(configured=None):
    """Low byte for the missing-key and ordinary configured-size paths."""
    if configured is not None and not 0 <= configured < 56:
        raise ValueError('only ordinary configured sizes supported')
    return 23 if configured is None else configured


def stored_rank_key27(rank):
    rank = signed(rank, 16)
    return rank if rank > 0 else 32767
