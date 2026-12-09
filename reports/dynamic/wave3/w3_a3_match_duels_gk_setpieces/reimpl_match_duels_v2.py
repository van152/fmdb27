"""FM27 26797085 的静态算术片段。字段名以输入对象内偏移为准。"""
from math import sqrt, trunc, isfinite
from struct import pack, unpack

MASK32 = (1 << 32) - 1
MASK64 = (1 << 64) - 1
REJECT = -1000111
POSITION_BITS = (1, 2, 8, 16, 4, 128, 512, 1024, 256, 4096, 8192, 2048, 16384, 64, 32)


def f32(x):
    return unpack('<f', pack('<f', x))[0]


def s8(x):
    return (x & 127) - (x & 128)


def position_mask(obj, threshold):
    """0x4C1A150，调用方传 obj+0x148。第 1 项被跳过。"""
    return sum(bit for i, bit in enumerate(POSITION_BITS)
               if i != 1 and s8(obj[0x150 + i]) >= threshold)


def rating20(x, scaled):
    return max(1, min(20, trunc((s8(x) + 2) / 5))) if scaled else s8(x)


def candidate_score(kind, obj, side, bypass, flag4=False):
    """0x126D360，obj 为 RDX 字节视图。flag4 是间接对象标志，调用者另传。"""
    kind, side = kind & 255, side & 255
    scaled = bool(obj[0x278] & 128)
    if kind == 9:
        raw = s8(obj[0x17d])
        if not (bypass & 255) and rating20(raw, scaled) < 15:
            return REJECT
        score = 4 * raw + (200 if flag4 else 0)
        m15, m18, m12 = (position_mask(obj, t) for t in (15, 18, 12))
        if side in (0, 1):
            mask = (0x11248, 0x8924)[side]
            extra = bool(m15 & 0x7c)
            if m18 & mask:
                return score + (40 if extra else 20)
            if m15 & mask:
                return score + (30 if extra else 14)
            if m12 & mask:
                return score + (20 if extra else 10)
        return score + (4 if m18 & 16 else -40)
    if kind != 6 and side in (0, 1):
        if rating20(obj[0x177 + side], scaled) != 20:
            return REJECT
    primary, secondary = {5: (0x2a, 15), 6: (0x32, 19), 7: (0x32, 15),
                          8: (0x32, 22)}.get(kind, (-1, -1))
    return 2 * s8(obj[0x150 + primary]) + s8(obj[0x150 + secondary]) + trunc(s8(obj[0x176]) / 5)


def candidate_weight(score):
    """两个调用方的非正分支为零，正分走标量 SSE。"""
    if score <= 0:
        return 0.0
    return f32(f32(f32(f32(score) * 19) / 320) + 1)


def position_noise(y1, y2, state, increment):
    """0x477A818..0x477A8E8。返回局部扰动与新状态，范围限常规有限坐标。"""
    amplitude = f32(abs(f32(f32(y1) - f32(y2))) * 3)
    if not isfinite(amplitude) or amplitude >= 7_000_000:
        raise ValueError('coordinate outside modeled non-overflow range')
    state &= MASK64
    if amplitude == 0:
        return 0.0, state
    half = trunc(f32(amplitude * 100))
    bits = ((state >> 45) ^ (state >> 27)) & MASK32
    rotation = state >> 59
    draw = ((bits >> rotation) | (bits << ((-rotation) & 31))) & MASK32
    integer = ((2 * half * draw) >> 32) - half
    offset = f32(f32(f32(integer) / 100) / 10)
    return offset, (state * 0x5851f42d4c957f2d + increment) & MASK64


def add_xy_distance(previous, point, other):
    dx, dy = (f32(f32(point[k]) - f32(other[k])) for k in (0, 1))
    squared = f32(f32(dy * dy) + f32(dx * dx))
    return f32(f32(sqrt(squared)) + f32(previous))


def direction_prefix(target, origin):
    """0x492D141 起算，XY 门槛失败返回 None。"""
    dx, dy, dz = (f32(f32(a) - f32(b)) for a, b in zip(target, origin, strict=True))
    xy = f32(f32(dy * dy) + f32(dx * dx))
    if not xy > f32(0.1):
        return None
    norm = f32(sqrt(f32(f32(dz * dz) + xy)))
    return tuple(f32(v / norm) for v in (dx, dy, dz))


def action_result(action, *inputs):
    raise NotImplementedError(f'{action}: 缺少已标注输入、原生判定分支与结果的配对证据')
