"""FM27 W5-20. Instruction-level transcriptions for the branches documented in REPORT.md."""

import math
import struct
from dataclasses import dataclass


def f32(value: int | float) -> float:
    return struct.unpack('<f', struct.pack('<f', value))[0]


def signed16(value: int) -> int:
    return ((value + 0x8000) & 0xffff) - 0x8000


def signed32(value: int) -> int:
    return ((value + 0x80000000) & 0xffffffff) - 0x80000000


def trunc_f32_product(value: int, multiplier: float) -> int:
    return math.trunc(f32(f32(value) * f32(multiplier)))


def valuation_floor(comparison: int, reference: int) -> int:
    """Threshold at 0x16271DA and 0x1628ED2, from two resolved int32 inputs."""
    return max(signed32(comparison), trunc_f32_product(signed32(reference), 0.6))


def valuation_case4_target(quote: int, comparison: int, reference: int, flag_504: int) -> int:
    """Next destination after the 0x1627219 return for DIL == 4."""
    quote, comparison = signed32(quote), signed32(comparison)
    flag = bool(flag_504 & 0xff)
    if not (quote > comparison or flag):
        return 0x16283cc
    if quote <= valuation_floor(comparison, reference) or flag:
        return 0x16273be
    return 0x16287bd


def valuation_second_case(quote: int, comparison: int, reference: int,
                          flag_504: int, local_40: int) -> tuple[bool, int]:
    """Whether 0x1628EC5 jumps away, and the resulting local dword bit pattern."""
    quote, comparison = signed32(quote), signed32(comparison)
    local_40 &= 0xffffffff
    if not (quote > comparison or flag_504 & 0xff):
        return True, local_40
    if quote > valuation_floor(comparison, reference):
        local_40 = (local_40 << 1) & 0xffffffff
    return False, local_40


def valuation_third_case(helper: int, accumulator: int, quote: int, flag_504: int) -> bool:
    """Whether the local gate through 0x16298B3 reaches 0x16298B9."""
    helper = signed32(helper)
    return helper >= 0 and (signed32(quote) <= signed32(accumulator + 2 * helper) or bool(flag_504 & 0xff))


def adjusted_reputation_delta(old: int, delta: int) -> int:
    """Delta in the +D6 and +D4 arithmetic blocks of 0x185F310."""
    old, delta = signed16(old), signed16(delta)
    if delta < 0:
        return delta
    if old <= 3249:
        return delta * 2
    if old <= 4499:
        return math.trunc(delta * 1.5)
    if old < 6251:
        return delta
    return math.trunc(delta * (0.5 if old < 8501 else 0.25))


def current_reputation_after_callback(old: int, input_delta: int, observed_after_callback: int) -> int:
    """Final i16 write at 0x185F934. The callback's result is supplied by the caller."""
    old, input_delta = signed16(old), signed16(input_delta)
    observed = signed16(observed_after_callback)
    if input_delta > 0 and observed < old:
        return old
    return max(observed, trunc_f32_product(old, 0.8))


@dataclass(frozen=True)
class PresetReputation:
    home: int
    current: int
    world: int
    ability_before_callback: int


def preset_manager_reputation(preset: int, zero_word_at_linked_404: bool,
                              *, ability_after_callback: int) -> PresetReputation:
    """0x43FBA60, with the linked-object condition and post-callback +DA resolved.

    The linked-object flag is true only when a linked object exists and its i16 +404 is zero.
    Returned values use signed word interpretation. The null-subobject branch makes no writes.
    """
    preset = signed16(preset)
    product = preset * 0x147b
    ability = min(200, max(0, (product >> 18) + int(product < 0)))
    ability_after_callback = signed16(ability_after_callback)
    base = 50 * ability_after_callback
    world_limit = trunc_f32_product(base, 1.1)
    world = preset
    if preset > signed16(world_limit):
        world = world_limit
        if zero_word_at_linked_404:
            world = max(signed16(world_limit), trunc_f32_product(preset, 0.9))
    unsigned_base = 50 * (ability_after_callback & 0xffff)
    home_base = signed16(unsigned_base)
    home_lower = signed16((home_base & 0xffffffff) >> 1)
    home_upper = signed16(unsigned_base + (home_base >> 2))
    home = min(max(preset, home_lower), home_upper)
    return PresetReputation(max(1, min(10000, home)), preset, max(1, min(10000, signed16(world))), ability)


def interview_size_match(large: bool, history: int | None, target: int | None) -> bool:
    """W4-09 historical-scale predicates after their outer gates."""
    prior = 1500 if history is None else signed16(history)
    team = 1500 if target is None else signed16(target)
    if large:
        return f32(prior * 1.25) >= team
    return team >= f32(prior * 0.75)
