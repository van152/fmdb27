"""FM27 26797085 的条件片段。调用者须已到达相应分支。"""
import struct


class UnresolvedModel(LookupError):
    pass


def signed(value, bits=8):
    modulus = 1 << bits
    return (value + modulus // 2) % modulus - modulus // 2


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


def kind_selected(kind):
    return 0 <= kind <= 20 and bool((0x1001f0 >> kind) & 1)


def slot_grade(r9b):
    x = r9b & 255
    candidate = x if x >= 2 else 1
    return candidate if signed(candidate) < 6 else 6


def promise_slot_init(reason):
    """已进入对应 case、成功初始化时的局部字段。后续池操作仍可失败。"""
    if reason not in (51, 63, 69):
        raise UnresolvedModel('此 reason 无已证实的直接创建片段')
    return {'reason_u16': reason, 'category_u16': 0x44c if reason == 69 else 0x450,
            'grade_u8': slot_grade(255), 'subtype_u8': 12 if reason == 69 else 30,
            'flags_or': 12}


def member_rule(scores, context_ready=True):
    if not context_ready:
        return 0
    if not scores:
        return 1
    total = signed(sum(scores), 32)
    average = (abs(total) // len(scores)) * (-1 if total < 0 else 1)
    return 1 + int(average >= 150)


def group_rule(matches, sizes, lookup_byte):
    """已找到组。4 个队内向量、对应交集计数、搜索结果低字节。"""
    if len(matches) != 4 or len(sizes) != 4:
        raise ValueError('需要四组计数')
    ratio = 0.0
    for n, d in zip(matches, sizes):
        if not 0 <= n <= d <= 0x7fffffff:
            raise ValueError('无效计数')
        if d:
            ratio = f32(ratio + f32(f32(n) / f32(d)))
    if signed(lookup_byte) > 0:
        ratio = f32(ratio / signed(lookup_byte + 4))
    return 1 + int(ratio >= f32(0.66))


def main_group_rule(group_byte):
    return 1 + int((group_byte & 255) < 1)


def entry_pressure(flags, morale, pressure, draw_u32):
    """0x2b5d194 已匹配的条目；随机数为该次引擎输出。"""
    if flags & 0x40 and (draw_u32 & 0xffffffff) * (100 + signed(morale)**2) >> 32 == 0:
        return max(1, min(20, signed(pressure - 1)))
    return pressure


def personality_gate(field52, professionalism, record_value, context5a, shift, modifier, other_roll, draw_u32):
    """0x2b5fa9a 到 0x2b5fb65，返回局部选择位；field52 对应旧布局 loyalty。"""
    total = signed(field52) + signed(professionalism)
    if total - signed(record_value) < 11:
        return False
    scale = signed((signed(context5a) << (shift & 31)) + signed(modifier) + 5 * total - 100, 32)
    high = signed((scale * (draw_u32 & 0xffffffff)) >> 32, 32)
    return signed(other_roll, 32) < high


def morale_cap_for_record(grade, subtype, personality_mode, lower):
    """仅在有效槽已被选中后调用。输入为 0x165899e/0x16589f2 的寄存器值。"""
    special = (subtype & 255) in (19, 20)
    grade &= 255
    if personality_mode:
        lower = (max(4, signed(lower)) - 3) & 255
        values = {1:14, 2:12, 3:10, 4:8, 5:8, 6:6, 99:6, 100:6, 255:14}
        upper = 20
        if grade in values:
            upper = values[grade] + 4 * special
            if lower > upper:
                lower, upper = 4, 6
        return max(1, signed(lower)), upper
    values = {1:12, 2:8, 3:6, 4:4, 5:2, 6:1, 99:1, 100:1, 255:12}
    extra = 1 if grade in (6, 99, 100) else 2
    return lower, values[grade] + extra * special if grade in values else 20


def effect(**event):
    raise UnresolvedModel('语调、比分、阶段和层级尚未与单事件结果写回配对')
