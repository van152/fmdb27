"""FM27 build 26797085. Functions model reached basic blocks only."""
from math import trunc


def signed_byte(x):
    return ((x + 128) & 255) - 128


def talk_modifier(flags, modifier, draw, cap):
    """RVA 0x2b5d0a1. cap is the signed AL returned by 0x1683640."""
    if not 0 <= draw < 2**32:
        raise ValueError('expected u32 draw')
    if flags & 1:
        span, counter = 5, 1
    elif flags & 2:
        span, counter = 10, 3
    elif flags & 0x5010:
        span, counter = -10, -1
    else:
        return signed_byte(modifier), 0
    delta = signed_byte((span * draw) >> 32)
    value = signed_byte(modifier + delta)
    cap = signed_byte(cap)
    return min(cap, max(-cap, value)) if cap >= 0 else (cap if value > cap else signed_byte(-cap)), counter


def morale_candidate(current, baseline, has_128, has_120, draw, mode):
    """Return (destination, pre-normalization byte) or None after weekly gate."""
    if not (1 <= current <= 20 and 1 <= baseline <= 20 and 0 <= draw < 2**32 and 0 <= mode < 256):
        raise ValueError('outside verified domain')
    if mode in (1, 2) or current == baseline:
        return None
    if current > baseline:
        if has_128 and draw <= 0x051eb851:
            return 'player+0x26C', current - 1
    elif has_128:
        if draw <= 0x0ccccccc:
            return 'player+0x26C', current + 1
    elif has_120 and draw <= 0x19999999:
        return '[player+0x120]+0xBA', baseline - 1
    return None


def blend_rise(current, target):
    """RVA 0x3772790, only strictly rising target and ordinary positive score."""
    if not 1 <= current < target <= 100:
        raise ValueError('requires positive rising branch')
    return min(100, max(1, min(2 * current, current + (target - current) // 2)))


def active_playing_time(entries, selector, context_ok=True):
    """Entries are (nullable child key, u16 record field +0x4E), in vector order."""
    if not context_ok:
        return 0
    for key, kind in entries:
        if (key or 0) == selector:
            return 2 if kind in (5, 242, 243) else 1
    return 1


def failed_playing_time_match(rule_float, record_code):
    """RVA 0x3e2b46e. Requires resolved record, ordinary finite f32 rule input."""
    n = trunc(rule_float)
    expected = n if n <= 14 else (22 if n == 15 else n - 1)
    return 1 + int(1 <= n <= 22 and expected == record_code)


if __name__ == '__main__':
    print(morale_candidate(11, 10, True, True, 0, 0), blend_rise(20, 80), failed_playing_time_match(15, 22))
