"""FM27 build 26797085. Offline RCA for the 14 explicit position modes.

ca_for_position(pos15, attrs54, level, mode) replays 0x017590D0.
recommended_ca returns (position index, RCA) for the best eligible position.
Inputs are raw game scales. No data files, native code or external packages.
"""
from operator import index
from struct import Struct

POSITIONS = 'GK SW DL DC DR DM ML MC MR AML AMC AMR ST WBL WBR'.split()
ORDER = (0, 4, 2, 3, 14, 13, 5, 8, 6, 7, 11, 9, 10, 12)
BITS = (1, 0, 8, 16, 4, 128, 512, 1024, 256, 4096, 8192, 2048, 16384, 64, 32)
FALLBACK = (3, 5, 4, 4.5, 4, 5, 5, 6, 5, 5.5, 7, 5.5, 7.5, 4, 4)
# Raw signed-byte rows. Symmetric flank pairs share a record's values.
_GK = (0,0,0,1,0,0,0,3,0,0,1,8,6,6,5,5,3,3,10,4,5,8,1,1,0,0,0,0,2,1,0,0,0,0,6,0,4,1,3,1,2,0,2,6,0,0,8,0,0,0,0,0,2,6)
_FB = (2,1,1,2,1,3,1,2,1,4,2,0,0,0,0,0,0,3,7,0,4,0,3,2,0,0,0,1,2,2,1,0,0,0,7,1,4,6,5,2,1,0,2,2,0,0,6,0,0,0,0,0,2,4)
_DC = (1,1,1,5,1,8,1,2,1,5,1,0,0,0,0,0,0,5,10,0,8,0,2,1,0,0,0,1,1,2,1,0,0,0,6,1,6,3,5,6,2,0,2,2,0,0,6,0,0,0,0,0,2,4)
_DM = (1,2,2,1,3,3,1,4,1,7,4,0,0,0,0,0,0,5,8,0,5,0,4,3,0,0,0,1,2,4,1,0,0,0,6,1,5,4,4,1,1,0,2,1,0,0,6,0,0,0,0,0,2,3)
_WM = (5,3,2,1,2,1,2,3,1,2,3,0,0,0,0,0,0,3,5,0,1,0,4,4,0,0,0,1,2,3,1,0,0,0,8,1,3,5,6,1,1,0,2,1,0,0,6,0,0,0,0,0,3,2)
_MC = (1,2,2,1,3,3,3,6,1,3,6,0,0,0,0,0,0,3,7,0,3,0,6,4,0,0,0,1,2,3,1,0,0,0,6,1,4,6,5,1,1,0,2,1,0,0,6,0,0,0,0,0,3,2)
_WG = (5,5,2,1,2,1,2,2,1,2,3,0,0,0,0,0,0,3,5,0,1,0,5,4,0,0,0,1,2,3,1,0,0,0,10,1,3,7,10,1,1,0,2,1,0,0,6,0,0,0,0,0,3,2)
_AM = (1,3,3,1,3,1,3,4,1,2,6,0,0,0,0,0,0,3,6,0,2,0,5,5,0,0,0,1,2,3,1,0,0,0,9,1,3,6,7,1,1,0,2,1,0,0,6,0,0,0,0,0,3,2)
_ST = (2,5,8,6,2,1,6,2,1,1,2,0,0,0,0,0,0,5,5,0,2,0,6,4,0,0,0,1,1,2,1,0,0,0,10,1,6,6,7,5,1,0,2,1,0,0,6,0,0,0,0,0,6,2)
_WB = (3,2,1,1,1,2,2,3,1,3,2,0,0,0,0,0,0,3,5,0,3,0,3,3,0,0,0,1,2,2,1,0,0,0,8,1,4,7,6,1,1,0,2,1,0,0,5,0,0,0,0,0,2,3)
WEIGHTS = (_GK, None, _FB, _DC, _FB, _DM, _WM, _MC, _WM, _WG, _AM, _WG, _ST, _WB, _WB)
_FLOAT = Struct('<f')


def _f32(value):
    return _FLOAT.unpack(_FLOAT.pack(value))[0]


def pos_slot_penalty(mask, total):
    """0x0175C030. total is sum(max(proficiency - 10, 0)), excluding SW."""
    keeper = bool(mask & 1)
    back = bool(mask & 0x1c)
    front = bool(mask & 0x1c000)
    middle = sum(bool(mask & group) for group in (0xe0, 0x700, 0x3800))
    lanes = sum(bool(mask & group) for group in (0x11248, 0x8924, 0x6490))
    breadth = keeper + back + front + bool(middle)
    if keeper and breadth >= 2:
        breadth += 2
    if back and front:
        breadth = max(3, breadth)  # cmp esi,4 / mov r9d,3 / cmovae r9d,esi
    if mask & 0xe0 and mask & 0x3800:
        breadth = max(2, breadth)
    score = total + 3 * (keeper + back + front + middle + lanes)
    score -= 3 * ((middle >= 2) + bool(mask & 0x19b6c))
    if breadth >= 2:
        score += breadth**2 * (breadth + 1)
    return min(100, max(0, score - 40))


def pos_factor(rating):
    factor, step = 100, 1
    for i in range(18 - rating):
        if i % 3 == 2:
            step *= 2
        factor = max(1, factor - step)
    return factor


def effective_weights(mode, left, right):
    row = list(WEIGHTS[mode])
    foot = max(row[24:26]) or FALLBACK[mode]
    row[24] = foot if left != 100 or right == 100 else 0
    row[25] = foot if right != 100 else 0
    return row


def _solve(attrs, weights, penalty):
    nonzero = [w for w in weights if w]
    threshold = sum(nonzero) / len(nonzero) * 3.75
    pairs = [(v, w) for v, w in zip(attrs, weights) if w and v]
    numerator = sum(v*w for v, w in pairs)
    denominator = sum(w for _, w in pairs)
    seed = max(1, int((numerator / denominator / 5 - 6) * 20))
    dx = seed
    previous = None
    for iteration in range(1, 101):
        if dx == 0:
            dx = seed
            continue
        target = _f32(_f32((dx - min(dx >> 2, penalty)) / 20) + 6) * 5
        up = down = 0.0
        for value, weight in pairs:
            d = (value - target) * weight / 5
            if d > threshold:
                up += d - threshold
            elif d < -threshold:
                down += -d - threshold
        gap = target - (numerator + (up - down) * 3.75) / denominator
        correction = int(gap - 0.5) if gap < 0 else max(1, int(gap + 0.5))
        bound = max(1, 5 - iteration // 10)
        step = min(bound, max(-bound, correction))
        if previous is not None and step:
            if abs(step - previous) >= 6 and abs(step) >= 2:
                step = int(step / 2)
            step = min(abs(previous), abs(step)) * (1 if step > 0 else -1)
            if step == -previous and abs(step) != 1:
                step += -1 if step > 0 else 1
            if previous > 0:
                step = min(previous, step)
            else:
                step = max(previous, step)
        if not step:
            break
        previous = step
        dx += -1 if step > 0 else 1
    return dx


def _vector(values, size, maximum):
    values = tuple(map(index, values))
    if len(values) != size or any(v < 1 or v > maximum for v in values):
        raise ValueError(f'expected {size} raw values in 1..{maximum}')
    return values


def ca_for_position(pos15, attrs, level, mode, flags=0):
    """Single explicit mode (position name or index), original CA as level."""
    pos = _vector(pos15, 15, 20)
    attrs = _vector(attrs, 54, 100)
    mode = POSITIONS.index(mode) if isinstance(mode, str) else index(mode)
    if mode not in ORDER:
        raise ValueError('expected one of the 14 active position modes')
    dx = 10
    if index(level) >= 11:
        mask = sum(bit for rating, bit in zip(pos, BITS) if rating >= 15)
        total = sum(max(0, r - 10) for r, bit in zip(pos, BITS) if bit)
        weights = effective_weights(mode, attrs[24], attrs[25])
        dx = _solve(attrs, weights, pos_slot_penalty(mask, total) // 3)
    if not flags:
        dx = int(dx * pos_factor(pos[mode]) / 100 + 0.5)
    return min(200, max(1, dx))


def recommended_ca(pos15, attrs, level):
    """Return (best index, RCA); (255, 0) if all active ratings are below 12."""
    pos = _vector(pos15, 15, 20)
    attrs = _vector(attrs, 54, 100)
    best, score = 255, 0
    for mode in ORDER:
        if pos[mode] >= 12:
            value = ca_for_position(pos, attrs, level, mode)
            if value > score:
                best, score = mode, value
    return best, score
