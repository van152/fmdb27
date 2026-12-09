"""Recovered local calculations. Representation inputs are raw bytes from virtual getters."""
from math import sqrt
from struct import pack, unpack


def f32(value):
    return unpack('<f', pack('<f', value))[0]


def signed(value):
    return (value + 128) % 256 - 128


def similarity(left, right):
    distance = signed(abs(signed(left) - signed(right)))
    return max(0.0, 1.0 - 0.5 * distance)


def attack_corner(fields, getter98, getter90, group5_count):
    a, b, c = fields
    mapping = (5, 4, 2, 0, 3, 1)
    target = mapping[getter90] if 0 <= getter90 < 6 else 5
    fixed = f32(0.4) * ((a == int(getter98 == 1)) + (b == target))
    return f32(fixed + f32(f32(0.2) * similarity(c, group5_count)))


def defend_corner(fields, group0_codes, group1_count):
    a, b, c = fields
    mask = int(3 in group0_codes) + 2 * int(4 in group0_codes)
    count = sum(7 <= code <= 12 for code in group0_codes)
    partial = (mask == 3 and b != 0) or (b == 3 and mask != 0)
    agreement = f32(0.2 if mask == b else 0.1 if partial else 0.0)
    total = f32(agreement + f32(f32(0.4) * similarity(c, group1_count)))
    return f32(total + f32(f32(0.4) * similarity(a, count)))


def attacking_shooting_chance_fk(version, fields, group5_count, group6_codes):
    if version not in (24, 27):
        raise ValueError('Expected 24 or 27')
    a, b, flag = fields
    count = sum(code in (10, 14, 15) for code in group6_codes)
    expected = int(13 in group6_codes)
    observed = int(bool(flag)) if version == 24 else flag
    total = f32(0.5 * similarity(a, group5_count) + f32(f32(0.4) * similarity(b, count)))
    return f32(total + (f32(0.1) if expected == observed else 0.0))


def representation_collection_weight(raw_base, raw_modifier):
    """Scalar stored alongside the collection of routine representations."""
    scale = f32(1 + f32((signed(raw_modifier) - 10) / -30.0))
    return f32(f32(signed(raw_base) * min(1.0, max(0.0, scale))) * 0.25)


def trajectory_xy_distance(start, end):
    dx, dy = (f32(f32(start[n]) - f32(end[n])) for n in (0, 1))
    return f32(sqrt(f32(f32(dx * dx) + f32(dy * dy))))


def weighted_representation(score, raw_weight):
    weight = signed(raw_weight)
    return f32(f32(score) * f32(weight / 50)) if weight < 50 else f32(score)


def geometric_sum_in_consumer_order(scores):
    total, factor = 0.0, 1.0
    for score in scores:
        total = f32(total + f32(f32(score) * factor))
        factor = f32(factor * 0.5)
    return total


def effectiveness_tail(version, routine_component, collection_component, raw_base,
                       raw_modifier, raw_interval, raw_lookup, preparation_input):
    """Final arithmetic with live-in operands; routine_component already includes 100/4."""
    interval = signed(raw_interval)
    penalty = -0.5 * (min(14, max(6, interval)) - 6) - (min(30, max(14, interval)) - 14)
    if version == 24:
        preparation = f32(f32(f32(f32(preparation_input) / 10000) * 100) * 0.5)
    elif version == 27:
        preparation = f32(signed(preparation_input) * 0.5)
    else:
        raise ValueError('Expected 24 or 27')
    total = f32(f32(routine_component) + penalty)
    total = f32(total + signed(raw_lookup))
    total = f32(total + preparation)
    total = f32(total + representation_collection_weight(raw_base, raw_modifier))
    total = f32(total + f32(collection_component))
    return min(100, max(0, signed(int(f32(f32(total / 183) * 100)))))


def header_speed_setting(value, scaler):
    """FM24 accepted positive i32 config path, result written at +0x60."""
    if not (0 < value <= 2147483647 and 0 < scaler <= 2147483647):
        raise ValueError('Expected positive converted i32 settings')
    return f32(f32(value) / f32(scaler))


def shifted_rank(category, rank, old_category, old_rank, new_category, new_rank):
    """Peer record update after removal gate, before final insertion, byte operands."""
    if category != old_category:
        return rank
    if new_category != old_category:
        return rank - int(rank > old_rank)
    if old_rank < rank <= signed(new_rank):
        return rank - 1
    if signed(new_rank) <= rank < old_rank:
        return (rank + 1) & 255
    return rank


if __name__ == '__main__':
    print('FM24 / FM27 shooting-chance representation, raw flag 2:',
          [attacking_shooting_chance_fk(v, (0, 0, 2), 0, [13]) for v in (24, 27)])
