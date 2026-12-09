"""FM27 build 26797085. Recovered local operations on a selected OI record.

Callers supply a three-byte record and the native branch operands; these
functions do not select an AI action or resolve a UI label to an enum value.
"""
from struct import pack, unpack


FIELDS = {'marking': (0, 0), 'pressing': (0, 3), 'tackling': (1, 0), 'foot': (1, 3)}


def _record(record):
    if not isinstance(record, bytes) or len(record) != 3:
        raise ValueError('expected a three-byte OI record')
    return record


def set_instruction(record, field, value):
    result = bytearray(_record(record))
    index, shift = FIELDS[field]
    mask = 7 << shift
    result[index] = (result[index] & ~mask) | ((value & 7) << shift)
    return bytes(result)


def get_instruction(record, field):
    index, shift = FIELDS[field]
    return (_record(record)[index] >> shift) & 7


def select_record(position_record, keyed_records, player_key):
    """Position-valid lookup path, after the caller checks the position index."""
    if _record(position_record)[2] & 8:
        return position_record
    if player_key:
        for key, record in keyed_records:
            if key == player_key:
                return _record(record)
    return None


def pressing_value(record, initial, override_flag, override_input):
    """Intermediate at 0x48e9eda for native signed int32 operands."""
    code = get_instruction(record, 'pressing') if record is not None else 0
    value = {1: 1, 2: 20}.get(code, initial)
    if override_flag:
        half = abs(override_input) // 2
        return 10 + (-half if override_input < 0 else half)
    return value


def marking_cutoff(record, bl):
    """Explicit enum arms of 0x488bb49. Other codes use separate fallback state."""
    return {1: 5.0 if bl else 10.0, 2: 3.0}.get(get_instruction(record, 'marking'))


def _f32(x):
    return unpack('<f', pack('<f', x))[0]


def foot_coordinate_arm(current, distance, side_byte, arm):
    """Selected arm only, for finite match-coordinate inputs. Scalar SSE rounds twice."""
    if arm not in ('0x4972888', '0x4973058'):
        raise ValueError('expected an already-selected coordinate arm')
    delta = _f32(_f32(distance) * 0.25)
    positive = (side_byte == 1) == (arm == '0x4972888')
    return _f32(_f32(current) + (delta if positive else -delta))


class DecisionNotRecovered(LookupError):
    pass


def predict_ai_action(*args, **kwargs):
    raise DecisionNotRecovered('AI action selection and substitution thresholds are unresolved')
