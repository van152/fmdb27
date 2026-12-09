"""Reimplement bounded, statically verified FM24/FM27 simulation branches."""
from math import isfinite, trunc
import struct


PLAYING_TIME_CODES = (*range(1, 15), 22, *range(15, 22))
FUNDING_LEDGER_OFFSETS = {
    24: (0x54c, 0x550, 0x554, 0x578, 0x570, 0x558, 0x560, 0x568,
         0x56c, 0x57c, 0x58c, 0x580, 0x584, 0x588, 0x590),
    27: (0x544, 0x548, 0x54c, 0x570, 0x568, 0x550, 0x558, 0x560,
         0x564, 0x574, 0x584, 0x578, 0x57c, 0x580, 0x588),
}
FUNDING_MULTIPLIER = 0.05
I32_MAX = (1 << 31) - 1


def int32(value):
    return ((value + (1 << 31)) & 0xffffffff) - (1 << 31)


def original_loan_playing_time(version, requested, stored):
    """Tri-state original agreement rule. None represents an unavailable loan."""
    if version not in (24, 27):
        raise ValueError(f'Unsupported FM version {version}')
    if stored is None:
        return 0
    if not 0 <= stored <= 0xff:
        raise ValueError('Stored playing time must be a byte')
    try:
        single = struct.unpack('<f', struct.pack('<f', requested))[0]
    except OverflowError:
        single = float('inf')
    # CVTTSS2SI uses its indefinite value for NaN, infinity and i64 overflow.
    converted = trunc(single) if isfinite(single) and -(1 << 63) <= single < (1 << 63) else -(1 << 63)
    index = (converted - 1) & 0xffffffff
    if index < len(PLAYING_TIME_CODES):
        return 1 + int(stored == PLAYING_TIME_CODES[index])
    return 1 + int(version == 24 and stored == 0)


def three_month_loan_rule(helper_result):
    """Encode the result of the native date helper called with 90, 0, 0."""
    return 0 if helper_result is None else (helper_result + 1) & 0xff


def commercial_link_rule(flags_15, flags_1d):
    """Can-add-commercial rule after link lookup. Use None for a missing link."""
    if flags_15 is None:
        return 0
    return 1 if flags_15 & 0x02 or flags_1d & 0x10 else 2


def foreign_youth_academy_rule(flags_1c):
    """Can-add-foreign-academy rule after link lookup."""
    if flags_1c is None:
        return 0
    return 1 if flags_1c & 0x20 else 2


def owner_funding_threshold(ledger):
    """Replay signed loads, upper saturation, signed dword conversion and truncation."""
    ledger = tuple(ledger)
    if len(ledger) != 15 or any(not -(1 << 31) <= value <= I32_MAX for value in ledger):
        raise ValueError('Expected 15 signed 32-bit ledger amounts')
    return trunc(int32(min(sum(ledger), I32_MAX)) * FUNDING_MULTIPLIER)


def owner_funding_branch(candidate, ledger):
    """Replay the common signed-return/threshold branch before finance dispatch."""
    if candidate < 0:
        return 'negative_candidate'
    if candidate <= owner_funding_threshold(ledger):
        return 'below_or_equal_threshold'
    return 'above_threshold'


def takeover_date_branch(delta, eligible_long_branch):
    """Dispatch code 0/1/2 or entry to the long-delay path, at the branch inputs."""
    if delta <= 60:
        return 1 if delta == 60 else 2
    if delta >= 1461 and eligible_long_branch:
        return 'long_delay'
    return 0
