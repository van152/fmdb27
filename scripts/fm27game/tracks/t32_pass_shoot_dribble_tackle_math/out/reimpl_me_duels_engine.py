"""Evidence-bounded FM27 native arithmetic reimplementation.

This is deliberately NOT a pass/shoot/dribble/tackle/aerial-duel simulator:
those decision formulas are not yet isolated from game_plugin.dll. It implements
only the confirmed SSE scalar accumulation block at RVA 0x1B6691..0x1B66BE.
All intermediate values are rounded to IEEE-754 binary32 after each scalar
operation, matching the native packed/scalar single-precision operations under
the usual MXCSR round-to-nearest mode.
"""
from __future__ import annotations
import math
import struct
from typing import Iterable, Sequence

RVA_DISTANCE_ENTRY = 0x1B6640
RVA_ARITHMETIC_BLOCK = (0x1B6691, 0x1B66BE)
PLAYER_POSITION_OFFSET = 0x140
DISTANCE_ACCUMULATOR_PTR_OFFSET = 0x1E20
DISTANCE_ACCUMULATOR_F32_OFFSET = 0x68


def f32(value: float) -> float:
    """Round a Python number to binary32, including overflow semantics."""
    try:
        return struct.unpack('<f', struct.pack('<f', float(value)))[0]
    except OverflowError:
        return math.copysign(math.inf, float(value))


def native_distance_accumulate(component_pair_this: Sequence[float],
                                component_pair_arg: Sequence[float],
                                prior_accumulator: float) -> tuple[float, float]:
    """Emulate the arithmetic block, returning (distance, updated accumulator).

    The disassembly's MOVSD/SUBPS/MULPS then MOVSHDUP/ADDSS reduction uses
    packed lanes 0 and 1 only. Any third coordinate is intentionally ignored.
    The machine instruction order and f32 rounding points are preserved.
    """
    if len(component_pair_this) < 2 or len(component_pair_arg) < 2:
        raise ValueError('two packed position components are required')
    dx = f32(f32(component_pair_this[0]) - f32(component_pair_arg[0]))
    dy = f32(f32(component_pair_this[1]) - f32(component_pair_arg[1]))
    xx = f32(dx * dx)
    yy = f32(dy * dy)
    sum_sq = f32(xx + yy)
    distance = f32(math.sqrt(sum_sq))
    updated = f32(distance + f32(prior_accumulator))
    return distance, updated


def accumulate_position_distance(position_this: Sequence[float],
                                 position_arg: Sequence[float],
                                 prior_accumulator: float) -> float:
    """Return updated accumulator; only packed components 0/1 are consumed."""
    return native_distance_accumulate(position_this, position_arg, prior_accumulator)[1]


def self_test(samples: int = 5000) -> dict:
    """Deterministic implementation sanity tests (not game-output backtesting)."""
    if samples < 1:
        raise ValueError('samples must be positive')
    # Fixed LCG provides reproducible bounded finite inputs without external deps.
    state = 0x32A17
    def nextf():
        nonlocal state
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        return f32(((state >> 8) / 0xFFFFFF) * 2000.0 - 1000.0)
    for _ in range(samples):
        a = (nextf(), nextf(), nextf())
        b = (nextf(), nextf(), nextf())
        prior = nextf()
        d1, total1 = native_distance_accumulate(a, b, prior)
        d2, total2 = native_distance_accumulate((a[0], a[1]), (b[0], b[1]), prior)
        if struct.pack('<f', d1) != struct.pack('<f', d2):
            raise AssertionError('third component unexpectedly affected result')
        if struct.pack('<f', total1) != struct.pack('<f', total2):
            raise AssertionError('third component unexpectedly affected accumulator')
        if d1 < 0 or not math.isfinite(d1) or not math.isfinite(total1):
            raise AssertionError('finite bounded input produced invalid result')
    return {'passed': samples, 'failed': 0, 'kind': 'software_self_test_not_native_backtest'}


if __name__ == '__main__':
    import json
    print(json.dumps(self_test(), indent=2))
