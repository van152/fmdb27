"""FM27 build 26797085. Each function models only its named branch."""
import math
import struct


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def signed(value, bits):
    sign = 1 << (bits - 1)
    return ((value + sign) % (2 * sign)) - sign


def gender_byte_after_init(old_byte, gid, virtual_result, global_mode):
    if gid != 1:
        return old_byte & 0xef
    if not virtual_result or global_mode == 1:
        return old_byte | 0x10
    return old_byte


def youth_flag_10b(gid, first_id, second_id):
    """None denotes a null object. IDs are the +0xc dwords."""
    return int(gid == 1 and 0x72 in (first_id, second_id))


def nwsl_weekly_reduction(rule_result, virtual_amount, percent):
    """Non-null eligible rule. Inputs are i32, i32 and signed rule byte."""
    if not 1 <= percent <= 127 or rule_result > 0:
        return 0.0
    total = signed(rule_result + virtual_amount, 32)
    # JLE immediately after ADD (including overflow flag), not TEST eax,eax.
    if rule_result + virtual_amount <= 0:
        return 0.0
    return f32(f32(f32(f32(total) * percent) / 100.0) / 52.0)


def ranking_expectation(home_effective, away_old, gid):
    """Finite ordinary ranking points. powf may differ by one ULP across CRTs."""
    delta = f32(f32(home_effective) - f32(away_old))
    exponent = f32(-delta / (400.0 if gid else 600.0))
    return f32(1.0 / f32(1.0 + f32(math.pow(10.0, exponent))))


def match_minute_code(clock):
    """Nonnegative match+0x15464 counts. The machine stores the low byte."""
    if not 0 <= clock <= 0x7fffffff:
        raise ValueError('expected nonnegative i32 clock')
    return (1 + clock // 240) & 0xff


def lineup_window(minute, parameter, capacity, mode, last_clock, now):
    """0x4981c4c subpath, ordinary nonnegative parameter and capacity, minute 1..120.

    Result is the local count passed to 0x4981ce7, before subsequent filters.
    """
    if not (1 <= minute <= 120 and 0 <= parameter <= 0x7fffffff and 0 <= capacity <= 127):
        raise ValueError('outside the decoded normal match domain')
    if minute < 55 + parameter % 7:
        return 0
    if minute < 60:
        return min(1, capacity) if signed(last_clock + 1200, 32) <= now else 0
    if minute >= 90:
        return capacity
    if mode == 1:
        return capacity if minute >= 85 and signed(last_clock + 1200, 32) < now else 0
    target = signed(last_clock + 1200 + 240 * (parameter % 6), 32)
    return min(2, capacity) if target <= now else 0


def fitness_penalty_core(condition, divisor):
    """0x495fcab..0x495fccd for 7000..10000, before other modifiers."""
    if not (7000 <= condition <= 10000 and divisor > 0):
        raise ValueError('outside the decoded scoring subpath')
    return -((10000 - condition * condition // 10000) // divisor)


def capped_score_term(adjusted_penalty, weight):
    """0x495fd60..0x495fd7b. Input is EDX after upstream adjustments."""
    return signed((255 + max(-255, min(0, adjusted_penalty))) * weight, 32)


def tactical_code_at_60(minute):
    """0x934dd branch, before subsequent adjustments of manager+0x1925."""
    return 3 if signed(minute, 8) < 60 else 2


def substitution_status_gate(outgoing_state, incoming_flag):
    """The two gates at 0x42f7495; success continues to later processing."""
    return outgoing_state in (1, 4, 7) and incoming_flag != 2


if __name__ == '__main__':
    print('NWSL', nwsl_weekly_reduction(-200, 5400, 25))
    print('Lineup local counts', [lineup_window(m, 12, 3, 0, 0, 2000) for m in (59, 60, 70, 80, 90)])
