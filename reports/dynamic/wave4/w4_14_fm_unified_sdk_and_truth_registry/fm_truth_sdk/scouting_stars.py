"""[L3-静态反汇编确认] FM27 build 26797085. Inputs are intermediate registers.

The filter's two internal codes have no observed UI colour/half-star mapping.
The functions below describe individual straight-through branches only.
"""
from struct import pack, unpack


class Unresolved(RuntimeError):
    pass


def f32(x):
    return unpack('<f', pack('<f', x))[0]


def percent_word(score, baseline, *, potential=False):
    """CVTSI2SS / DIVSS / MULSS / CVTTSS2SI followed by sign extension of AX."""
    if not all(isinstance(v, int) and -(1 << 31) <= v < 1 << 31 for v in (score, baseline)):
        raise ValueError('expected signed dword operands')
    denominator = baseline if potential else max(1, baseline)
    if denominator == 0:
        return 0  # masked invalid conversion => 0x80000000 => AX zero
    q = int(f32(f32(f32(score) / f32(denominator)) * 100.0))
    if not -(1 << 31) <= q < 1 << 31:
        return 0
    return (q + 32768) % 65536 - 32768


def band(q, baseline, *, potential=False):
    """Class before optional alternate path / interval adjustment. q is signed AX."""
    if potential and baseline >= 34000:
        upper = (105, 110, 120)
    elif baseline >= 33000:
        upper = (106, 115, 125)
    elif potential and baseline >= 32000:
        upper = (108, 118, 130)
    else:
        upper = (110, 120, 135)
    return 11 + sum(q >= t for t in (40, 55, 70, 85, 95, 103, *upper))


def pa_score(age_value, potential_score, current_score):
    """Signed AL returned by vslot +0x130. None means copy the supplied CA pair."""
    gap = potential_score - current_score
    if age_value > 27 or gap < 0:
        return None
    factor = 0.5 if age_value >= 26 else 0.75 if age_value >= 24 else 1.0
    return current_score + int(f32(f32(gap) * factor)) if gap and age_value >= 24 else potential_score


def judging(raw):
    if not 1 <= raw <= 100:
        raise ValueError('expected Wave 1 raw range 1..100')
    return max(1, min(20, (raw + 2) // 5))


def jpa_stage(raw, ca, reputation, starting_byte):
    """Value at 0x1003e35, usual live CA/reputation range. Later code changes it."""
    deficit = 20 - judging(raw)
    divisor = 5 if ca <= 60 else 4 if ca <= 80 else 3 if ca <= 100 else 2 if ca <= 130 else 1
    magnitude = int(f32(f32(0.35) * (deficit // divisor)))
    delta = reputation // 50 - ca
    return (starting_byte & 255) + max(-magnitude, min(delta, magnitude))


def jpp_stage(raw, unsigned_difference, age_value, fallback_value, effective_pa):
    """Value in R14D at 0x1004053 (non-negative ability operands)."""
    if not 0 <= unsigned_difference < 1 << 32:
        raise ValueError('expected unsigned dword at 0x1003aba')
    residue = unsigned_difference % 100
    weight = max(0, min(20, judging(raw) + (unsigned_difference & 3) - 2))
    if residue == 49:
        weight = 20
    elif residue == 50:
        weight = 1
    limit = 7 if age_value <= 15 else {16:10, 17:12, 18:14, 19:17}.get(age_value, 20)
    weight = min(weight, limit)
    return (weight * effective_pa + (20 - weight) * fallback_value) // 20


def knowledge_status(mode, knowledge):
    """Normal lookup path at 0x31bd9e1, after cache/record selection."""
    upper = {0x62:71, 0x63:100}[mode]
    return 2 if knowledge >= upper else int(knowledge >= 21)


def _pair(base, down, up):
    lo, hi = base - down, base + up
    if hi > 20:
        lo -= hi - 20
        hi = 20
    elif lo < 11:
        hi += 11 - lo
    return max(11, lo), min(20, hi)


def rating_pair(base, knowledge, remainder, *, uncertain, potential=False, age_value=22, current_low=11):
    """Non-sentinel 11..20 branch. remainder is signed C remainder by 3.

    PA's equal-pair fast path precedes the CA-floor adjustment in native code.
    current_low is the low byte of the incoming current pair on the PA path.
    """
    if not 11 <= base <= 20 or not 11 <= current_low <= 20:
        raise ValueError('ordinary internal codes required')
    if not uncertain and (not potential or age_value >= 22):
        return base, base
    if potential:
        big, small = 2 - int(knowledge >= 60), 1
        if uncertain:
            if age_value < 21:
                big, small = 3, 2
            if knowledge <= 30:
                big += 2
                small += 1
            elif knowledge < 51:
                big += 1
    else:
        big, small = (3, 2) if knowledge < 16 else (1, 1)
    # rem 0 stretches upward, rem 1 downward, rem 2 in both directions.
    down, up = {0:(0, big), 1:(big, 0), 2:(small, small)}.get(remainder, (0, 0))
    lo, hi = _pair(base, down, up)
    if potential and lo < current_low:
        hi, lo = min(20, hi + current_low - lo), current_low
    return lo, hi


def displayed_stars(*args, **kwargs):
    raise Unresolved('缺逐报告 UI 标签、调用分支及两字节到颜色/半星映射')
