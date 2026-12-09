"""Instruction-level operations recovered from the FM27 and FM24 squad selectors."""

from operator import index

SELECTOR_RVA = {'FM27': 0x399F490, 'FM24': 0x4C3E950}
SLOT_SENTINEL = -1_003_333


def _u8(value: int) -> int:
    value = index(value)
    if not 0 <= value <= 255:
        raise ValueError('expected an unsigned byte')
    return value


def signed_byte(raw: int) -> int:
    """FM27 Nrot read at RVA 0x1866D5B."""
    raw = _u8(raw)
    return raw - 256 if raw >= 128 else raw


def fm27_nrot_writeback(raw_al: int) -> int:
    """Value stored by the FM27 Nrot writer at RVA 0x186494B."""
    return min(20, max(1, signed_byte(raw_al)))


def fm27_selected_slot_score(bound: int, slot: int, marker: int, score: int) -> int:
    """FM27's score export gate at RVA 0x39A0A96 after slot selection."""
    bound, slot, marker = _u8(bound), _u8(slot), _u8(marker)
    score = index(score)
    if not -(1 << 31) <= score < (1 << 31):
        raise ValueError('expected a signed 32-bit score')
    if slot >= bound or marker == 0:
        return SLOT_SENTINEL
    return score
