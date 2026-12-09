"""Instruction-level models for build 26797085. See REPORT.md for path preconditions."""
from math import isfinite, sqrt, trunc
from struct import pack, unpack


def f32(x):
    return unpack('<f', pack('<f', x))[0]


def signed(x, bits):
    sign = 1 << (bits - 1)
    return ((x + sign) % (sign * 2)) - sign


def gk_aggregate_gate(raw, reputation):
    """Direct signed-byte path only, with CL nonnegative and R12B zero."""
    offsets = (0x16B, 0x16C, 0x16A, 0x16E, 0x172, 0x174, 0x17F, 0x16F)
    return sum(signed(raw[i], 8) for i in offsets) >= 118 and signed(reputation, 16) > 7249


def goal_projection(x, divisor):
    """0x48c0fc6, finite inputs and nonzero divisor. Result goes to the output pointer."""
    half = f32(3.66)
    value = f32(f32(f32(x) / f32(divisor)) * half)
    return min(half, max(-half, value))


def component_draw(y, other_y, state, increment):
    """0x477a818 ordinary finite coordinate path. Returns perturbation and PRNG state."""
    if not 0 <= state < 2**64 or not 0 <= increment < 2**64:
        raise ValueError('expected unsigned 64-bit state and increment')
    scale = f32(abs(f32(f32(y) - f32(other_y))) * 3)
    if not isfinite(scale) or scale >= 2**24:
        raise ValueError('outside ordinary signed range-difference path')
    if scale == 0:
        return 0.0, state
    bound = trunc(f32(scale * 100))
    if 2 * bound > 0x7fffffff:
        raise ValueError('range difference exceeds signed 32 bits')
    bits = ((state >> 45) ^ (state >> 27)) & 0xffffffff
    rotation = state >> 59
    u = ((bits >> rotation) | (bits << ((-rotation) & 31))) & 0xffffffff
    draw = -bound + ((2 * bound * u) >> 32)
    next_state = (state * 0x5851f42d4c957f2d + increment) & 0xffffffffffffffff
    return f32(f32(f32(draw) / 100) / 10), next_state


def component_store(lhs, rhs, noise):
    """0x477a9b3, caller has selected the ordinary writeback edge."""
    return f32(f32(f32(lhs) - f32(rhs)) + min(2.0, max(-2.0, f32(noise))))


def candidate_distance(position, reference):
    """0x487467f, first two f32 lanes of the selected record."""
    dx = f32(f32(position[0]) - f32(reference[0]))
    dy = f32(f32(position[1]) - f32(reference[1]))
    return f32(sqrt(f32(f32(dy * dy) + f32(dx * dx))))


def candidate_score(position, reference, state, code, flags, selected, helper_value,
                    reference_x, width_threshold):
    """0x4874650, finite coordinates. flags is the chosen +1278/+1350 word.

    selected means [+298]->[+3430] equals the candidate. helper_value is the
    signed EAX returned at 0x4874927, when requested. Inputs stable on return.
    """
    value = candidate_distance(position, reference)
    bit34 = bool(state & (1 << 34))
    role_group = bool(flags & 0x7c) and not flags & 0x60
    special = state & 0x800000 or (bit34 and code & 0xfe == 6) or flags & 0x1f800
    if special:
        adjustment = f32(f32(signed(helper_value, 32)) * f32(-0.1)) if role_group else -20.0
        value = f32(value + adjustment)
    elif (state & 0x6200000 or (bit34 and code in (1, 2))) and not flags & 0x300:
        value = f32(value + 20.0)
    if flags & 0x90:
        value = f32(value + 20.0)
        if flags & 0x10:
            value = f32(value + 20.0)
    elif not flags & 0x61 and not flags & 0x6c and not selected:
        value = f32(value - 10.0)
    if (role_group and not flags & 0x6490) or flags & 0x60:
        gap = abs(f32(f32(reference_x) - f32(position[0])))
        if gap < 20:
            value = f32(value - 15.0)
        elif gap > f32(width_threshold):
            value = f32(value + 20.0)
    return value


def rank_gate(previous, team_byte, minimum, own_score, other_scores):
    """0x48667bc, 0x486813d, 0x486c9e5. Caller excludes self from other_scores."""
    limit = min(team_byte + 2, max(team_byte - 1, signed(previous, 32)))
    if limit < minimum:
        return limit, None, False
    own = f32(own_score)
    rank = 1 + sum(f32(value) > own for value in other_scores)
    return limit, rank, rank <= limit


def official_mask(a4a, a4c, a4d, a4e, a4f, virtual_first, virtual_second, mode, flag8):
    """0x3195a20. Virtual AL values are separate call results; fields stable during calls."""
    a4a, a4c, a4d, a4e, a4f, v1, v2 = (signed(x, 8) for x in
        (a4a, a4c, a4d, a4e, a4f, virtual_first, virtual_second))
    mask = 256 if a4e < 3 else 4 if a4e < 7 else 0
    if a4c >= 15 and a4e < 16 and v1 >= 15 and (a4d >= 13 or a4f < 15):
        mask |= 2
    elif a4f >= 15:
        mask |= 1
    elif a4a < 11 or (a4d < 12 and a4c < 13):
        mask |= 32
    if a4d < 8 and a4e < 8:
        mask |= 512
    elif a4e >= 15 and v2 >= 15:
        mask |= 16
    elif a4f <= 5 and mask & 0x104 == 0 and a4c >= 15:
        mask |= 128
    result = mask or 64
    if mode & 255 and not flag8 and result & 0x304:
        result = (result & ~0x305) + 1
    return result


if __name__ == '__main__':
    print('goal projection', goal_projection(1, 2))
    print('component, next state', component_draw(2, 0, 42, 55))
    print('limit, rank, accepted', rank_gate(3, 3, 2, 6, [6, 7]))
