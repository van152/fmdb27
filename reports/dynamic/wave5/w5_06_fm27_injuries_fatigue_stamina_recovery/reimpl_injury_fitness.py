"""Instruction-level FM27 components, build 26797085, ImageBase 0x180000000."""
from dataclasses import dataclass
from math import trunc
from struct import Struct, unpack_from

_F32 = Struct('<f')
_U32 = (1 << 32) - 1
_U64 = (1 << 64) - 1
MULTIPLIER = 0x5851F42D4C957F2D
STATE_FORMATS = {'sharpness': (0x258, '<h'), 'jadedness': (0x25A, '<h'), 'condition': (0x25C, '<H')}
UNRESOLVED = (
    'training_injury_probability', 'match_injury_probability', 'injury_type_and_duration',
    'recurrence_injection_and_recovery', 'match_stamina_tick', 'daily_fitness_tick',
)


def f32(value):
    return _F32.unpack(_F32.pack(value))[0]


def signed(value, bits):
    sign = 1 << (bits - 1)
    return ((value & (2 * sign - 1)) ^ sign) - sign


def clamp(value, lower, upper):
    return min(max(value, lower), upper)


def trunc_div(value, divisor):
    return value // divisor if value >= 0 else -((-value) // divisor)


@dataclass(frozen=True)
class FitnessState:
    injury_proneness: int
    natural_fitness: int
    sharpness: int
    jadedness: int
    condition: int


def decode_player(raw, offset=0):
    if offset < 0 or offset + 0x3C8 > len(raw):
        raise ValueError('truncated ACTUAL_PLAYER')
    state = {name: unpack_from(fmt, raw, offset + delta)[0]
             for name, (delta, fmt) in STATE_FORMATS.items()}
    return FitnessState(raw[offset + 0x18F], raw[offset + 0x191], **state)


def staff_skill(raw_byte):
    scaled = signed(raw_byte, 8) * 0x6667 + 0xCCCE
    return clamp(trunc_div(scaled, 1 << 17), 1, 20)


def staff_half_ca(raw_word):
    raw_word &= 0xFFFF
    return signed(raw_word + (raw_word >> 15), 16) >> 1


def medical_score(physio_raw, people_raw, ca_raw):
    """RVA 0x2F37007..0x2F370CE, before the 100-score transform."""
    skill = 4 * staff_skill(physio_raw) + staff_skill(people_raw)
    return clamp(trunc_div(skill * staff_half_ca(ca_raw), 100), 1, 70)


def medical_flag20_adjustment(ca_raw, word_44, word_58, flags):
    """RVA 0x2F378E6..0x2F3793C, local EDX value."""
    ca_raw &= 0xFFFF
    half = (ca_raw + (ca_raw >> 15)) >> 1
    deficit = signed(100 - half, 8)
    factor = f32(f32(f32(deficit / 100.0) * f32(0.15)) + f32(0.9))
    word = word_58 if flags & 0x1000 else word_44
    return trunc(f32(signed(word, 16) * factor))


def pcg32(state, increment):
    """Return XSH-RR output from the old state and the new state."""
    state &= _U64
    word = ((state >> 45) ^ (state >> 27)) & _U32
    rotation = state >> 59
    draw = ((word >> rotation) | (word << ((-rotation) & 31))) & _U32
    return draw, (state * MULTIPLIER + increment) & _U64


def medical_random_percent(draw):
    """RVA 0x2F37148..0x2F3715F, local percentage."""
    if not 0 <= draw <= _U32:
        raise ValueError('draw must be u32')
    return 30 + ((draw * 70) >> 32)


def medical_random_word(draw, config_word):
    return trunc_div(medical_random_percent(draw) * signed(config_word, 16), 100)


def daily_selected_staff_roll(ca_raw, raw_3f, state, increment):
    """RVA 0x3868540..0x3868627, selected staff and RNG-ready paths."""
    score = trunc_div(staff_half_ca(ca_raw) * (5 * staff_skill(raw_3f)), 100)
    draw, next_state = pcg32(state, increment)
    return ((75 * draw) >> 32) < signed(score, 8), next_state


def jadedness_subtract(current, scaler, rate, global_mode):
    """RVA 0x386892D..0x3868973 with resolved register inputs."""
    if ((global_mode - 1) & 0xFF) < 2:
        return -250
    return clamp(signed(current - max(signed(scaler, 16), 3) * rate, 16), -500, 1000)


def jadedness_target(current, context_byte, virtual_result, targets, rate):
    """RVA 0x3868986..0x38689EF using the table at RVA 0x50AB964."""
    if len(targets) != 32:
        raise ValueError('expected 32 table entries')
    context = signed(context_byte, 8)
    index = (context_byte - 12) & 0xFF
    target = -500
    if (context < 31 or signed(virtual_result, 8) <= 14) and index <= 31:
        target = targets[index]
    current = signed(current, 16)
    delta = signed(target - current, 32)
    if delta <= 0:
        return current
    product = signed(delta * min(signed(rate, 32), 4), 32)
    if product < 0:
        product += 3
    return signed(current + ((product & _U32) >> 2), 16)


def daily_condition_write(raw_word):
    """RVA 0x3869FE8..0x386A005, ordinary write."""
    return clamp(signed(raw_word, 16), 1, 10000)


def daily_sharpness_candidate(raw_int):
    """RVA 0x3869F45..0x3869F5F, before the full-condition override."""
    return clamp(signed(raw_int, 32), 3500, 10000)


def daily_accumulator_factor(raw_int):
    """RVA 0x3869326..0x386933A, XMM7 factor."""
    return clamp(f32(f32(signed(raw_int, 32)) / 20000.0), 0.75, 1.0)


def training_jadedness_factor(raw_word):
    """Real-valued training-benefit multiplier, RVA 0x16DB78B onward."""
    value = signed(raw_word, 16)
    return 1.0 if value < 251 else 1.4 - 0.0016 * min(value, 500)


def evaluate_engine_endpoint(name):
    if name not in UNRESOLVED:
        raise ValueError(f'unknown endpoint: {name}')
    raise NotImplementedError(f'{name}: full dataflow and native validation are unresolved')
