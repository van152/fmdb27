"""FM27 build 26797085. Pure, offline models of identified instruction paths."""
from math import sqrt, trunc
from struct import pack, unpack


def f32(x):
    return unpack('<f', pack('<f', x))[0]


def i32(x):
    return (x + 2**31) % 2**32 - 2**31


def builder_word(previous, matcher, fallback, extended):
    """0x452C523..0x452C5EF. Inputs are AL returns at the three calls."""
    mask = {1: 0x30, 2: 0x10, 3: 0x30}.get(matcher & 255, 0)
    return (previous | mask | (0x40 if fallback & 255 else 0) |
            (0x100 if extended & 255 else 0)) & 65535


def in_clock_window(rule_word, tick, start, end):
    """0x47DB225. Entry to 0x47DB28C only."""
    return bool(rule_word & 16) and i32(start) <= i32(tick) <= i32(end)


def offside_law_id(word):
    return 1 + bool(word & 0x400)


def offside_reference(equal_side, law_word, first_record_y=None):
    """0x47D8901..0x47D8A89. Finite inputs. Caller supplies first eligible record."""
    sign = 1 if equal_side else -1
    shift = sign if law_word & 0x400 else 0
    seed = f32(sign * f32(0.0005) + shift)
    if first_record_y is None:
        return seed
    candidate = f32(f32(first_record_y) + shift)
    return candidate if sign * candidate >= 0 else seed


def ordinary_reference(equal_side, law_word, defenders_y, ball_y):
    """Normal producer path. Eligible pitch positions, >=2 defenders, no capacity truncation.

    Coordinates are the second float component. Equal side is the branch at 0x47D88E7.
    """
    ys = sorted(map(f32, defenders_y), reverse=equal_side)
    if len(ys) < 2 or any(abs(y) >= 300 for y in ys):
        raise ValueError('requires at least two eligible defenders within the producer seeds')
    extreme = max if equal_side else min
    return offside_reference(equal_side, law_word, extreme(ys[1], f32(ball_y)))


def area_coordinate_test(lateral, longitudinal, half_length, negative_end):
    """0x483E5F3..0x483E640, ordinary coordinate branch, including strict edges."""
    limit = f32(f32(half_length) - f32(16.459))
    y = f32(longitudinal)
    return abs(f32(lateral)) < f32(20.13) and (y < -limit if negative_end else y > limit)


def penalty_stat_case(event_type, count):
    """Effect on the byte at +0x163 of case 29 in the table at 0x4F81604."""
    if event_type != 29:
        raise ValueError('only event type 29 is modeled')
    return (count + 1) & 255


def phase_clock(phase, previous_end):
    """0x1977CC et seq. Return (+0x15464,+0x154E0) for the four table cases."""
    if phase == 6:
        return 0, 10801
    start, length = {7: (10801, 10800), 8: (21600, 3600), 9: (25200, 3600)}[phase]
    return start, i32(previous_end + length)


def scheduled_tick(tick, lower_bound, origin_xy, target_xy, scale, extra_flag):
    """0x94F69..0x94FE5. Finite pitch coordinates and representable SSE conversions."""
    dx, dy = [f32(f32(x)-f32(y)) for x, y in zip(origin_xy, target_xy, strict=True)]
    distance = f32(sqrt(f32(f32(dx*dx) + f32(dy*dy))))
    tick = i32(tick)
    target = max(i32(lower_bound), i32(tick + trunc(f32(distance * f32(0.2)))))
    if extra_flag:
        residue = (tick * 0xAAAAAAAB + 0x2AAAAAAA) & 0xFFFFFFFF
        target = i32(target + 20 + 4 * (residue < 0x55555555))
    return i32(tick + trunc(f32(f32(i32(target-tick)) * f32(scale))))


def announced_minutes(raw_ticks, phase, extended_bit, successful_steps=0):
    """0x1A38EB onward, after optional random adjustment. Ordinary match-sized integers."""
    late = phase in (1, 7)
    low, high = ((8, 10) if late else (2, 6)) if extended_bit else ((4, 6) if late else (1, 3))
    if not 0 <= successful_steps <= low or (phase in (0, 2, 6, 8) and successful_steps):
        raise ValueError('unreachable loop count')
    offset = 240 * successful_steps
    first, second = low * 240 - offset, high * 240 - offset
    if raw_ticks > second:
        adjusted = high * 160 + low * 80 - offset + (raw_ticks - second) // 4
    elif raw_ticks > first:
        adjusted = first + 2 * (raw_ticks - first) // 3
    else:
        adjusted = raw_ticks
    rounded = trunc((adjusted + (120 if 6 <= phase <= 9 else 0)) / 240)
    return min(10, max(1, rounded))


def stoppage_minutes(tick, has_object, flags):
    minutes = f32(f32(f32(i32(tick)) * 0.25) / 60)
    return f32(f32(minutes - 90) - (30 if has_object and flags & 1 else 0))


def out_of_play_minutes(tick, in_play):
    return trunc(i32(tick-in_play) / 4) / 60


if __name__ == '__main__':
    print('phase 8:', phase_clock(8, 21601), 'reference:', ordinary_reference(True, 0, [40, 37, 31], 38),
          'event 29:', penalty_stat_case(29, 1), 'stoppage minutes:', stoppage_minutes(22080, True, 0))
