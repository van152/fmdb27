"""FM27 build 26797085. Pure arithmetic for identified native blocks only."""
import struct
from math import trunc


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


def i32(x):
    return (x + 2**31) % 2**32 - 2**31


def bounded(x, lo, hi):
    if not isinstance(x, int) or not lo <= x <= hi:
        raise ValueError(f'expected integer in [{lo}, {hi}]')
    return x


def budget_rate(mode, team_rep=None, *, qualifying_official=False, context_count=0):
    """0x14753BC..5615 after eligibility gates. context_count = i32[[club+B0]+68]."""
    bounded(mode, 0, 255)
    if team_rep is not None:
        bounded(team_rep, -32768, 32767)
    if mode == 254:
        if team_rep is None:
            return 0.075
        if team_rep > 7250:
            return 0.375
        if team_rep > 5750:
            return 0.275
        return 0.175 if team_rep >= 3751 and context_count > 15000 else 0.075
    if mode == 255:
        if team_rep is None:
            return 0.025
        if team_rep > 6250:
            return 0.225
        if team_rep > 5250:
            return 0.175
        return 0.075 if team_rep >= 3251 else 0.025
    if mode == 0:
        if team_rep is None or team_rep < 4251:
            return 0.0125 if qualifying_official else 0.0075
        return 0.05 if team_rep <= 6249 and qualifying_official else 0.025
    return 0.001


def budget_conversion_ratio(*args, **kwargs):
    return trunc(32.0 / budget_rate(*args, **kwargs))


def budget_post_gate(n, team_rep, balance, related_uid=None):
    """0x147582B..58EC. Caller has already passed early exits and RNG gates.
    Returns scaled EBX and amount added to finance+7C4. EAX at 58D7 is the
    masked negative balance from 583D, even on the coefficient branches.
    """
    bounded(n, -128, 127)
    bounded(balance, -2**31, 2**31 - 1)
    rep = 1500 if team_rep is None else bounded(team_rep, -32768, 32767)
    negative = min(balance, 0)
    base = i32((3*n*n + 750)*rep - negative + 1_000_000)
    if rep <= 1999:
        base = min(base, rep*rep + 1_500_000)
    if related_uid == 0x2fc:
        base = trunc(base * 0.275)
    elif related_uid in (0x31d, 0x312):
        base = trunc(base * 0.333)
    return base, trunc(i32(negative + base) * 0.75)


def wage_raise(current, next_season, calculated):
    return (calculated, calculated) if calculated > current else (current, next_season)


def sponsorship_share(total, period_word, residual_days, *, sentinel_end=False):
    """Kind 5, eligible. Period and residual are outputs of native 0x16C0960.
    Sentinel end = day 1 of 1900. Result is the signed quotient in EAX.
    """
    bounded(total, -2**31, 2**31-1)
    bounded(period_word, -32768, 65535)
    bounded(residual_days, -32768, 32767)
    length = (period_word + int(residual_days >= 331)) & 0xffff
    divisor = 1 if sentinel_end else min(30, max(1, length))
    return (1 if total >= 0 else -1) * (abs(total) // divisor)


def board_score(rating, score5, score4, *, mode):
    """0x21CC2DD paired-score branch only. mode = byte at RVA 0x5879198."""
    bounded(mode, 0, 255)
    bounded(rating, 1, 20)
    bounded(score5, 0, 1000)
    bounded(score4, 0, 1000)
    weight = 0.0
    if (mode - 1) % 256 >= 3:
        weight = f32(f32(f32((rating - 1)*f32(0.55)) / 19.0) + f32(0.05))
    score = trunc(f32(score5 * weight)) + trunc(f32(score4 * f32(1.0-weight)))
    return min(1000, max(1, score))


def board_combined(sum1, count1, sum2, count2):
    """Both counts >=2, conventional nonnegative confidence-score inputs."""
    for total, count in ((sum1, count1), (sum2, count2)):
        bounded(count, 2, 2**31-1)
        bounded(total, 0, min(count * 1000, 2**31-1))
    return trunc(f32((sum1//count1)*f32(0.6))) + trunc(f32((sum2//count2)*f32(0.4)))


def current_rep_proposal(ca, current):
    """0x168437A..443D. Signed proposed step BEFORE helper 0x16841B0 / clamp."""
    bounded(ca, 1, 200)
    bounded(current, 0, 10000)
    low = trunc(f32((50*ca)*f32(0.9)))
    high = trunc(f32((50*ca)*f32(1.1)))
    if current < low:
        return max(20, low-current)//4
    if current > high:
        return -(max(20, current-high)//4)
    return 0


def stadium_capacity_branch(callback_value, capacity):
    """0x3808455..8474, assuming incoming gates already passed."""
    return f32(f32(bounded(callback_value, -2**31, 2**31-1))*1.25) > f32(bounded(capacity, -2**31, 2**31-1))


def simulate_financial_cycle(*args, **kwargs):
    raise NotImplementedError('Missing event inputs, ledger contents, FFP rule execution, attendance and commercial pricing paths.')
