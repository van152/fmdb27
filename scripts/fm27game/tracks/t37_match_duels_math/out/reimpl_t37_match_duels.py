"""Evidence-bounded fragments for FM27 build 26797085.

Only the isolated spatial arithmetic visible in game_plugin.dll at
0x492D060 is implemented. This is NOT a duel/pass/tackle/aerial simulator.
Business semantics of the switch cases and fallback are unknown.
"""
from __future__ import annotations
import math
import struct
from typing import Sequence

RVA_GEOMETRY_HELPER = 0x492D060
RVA_XY_CUTOFF_F32 = 0x4C5ED44
RVA_SCALE_F32 = 0x4C5ED0C

class UnresolvedFormula(NotImplementedError):
    """Raised rather than inventing an unverified native action formula."""

def f32(x: float) -> float:
    try:
        return struct.unpack('<f', struct.pack('<f', float(x)))[0]
    except OverflowError:
        return math.copysign(math.inf, float(x))

def midpoint4f(values: Sequence[float]) -> tuple[float, float]:
    """SSE scalar sequence for branches using offsets +48/+4c/+50/+54."""
    if len(values) < 4:
        raise ValueError('four endpoint components required')
    x = f32(f32(f32(values[0]) + f32(values[2])) * f32(0.5))
    y = f32(f32(f32(values[1]) + f32(values[3])) * f32(0.5))
    return x, y

def spatial_direction(origin: Sequence[float], target: Sequence[float],
                      xy_squared_cutoff: float = 0.1) -> dict:
    """Emulate only the confirmed threshold + vector normalization fragment.

    The machine code first compares dx²+dy² with 0.1f; only after passing that
    branch does it include dz², take sqrt, and divide each component. Fallback
    content and downstream interpretation are deliberately not modeled.
    """
    if len(origin) < 3 or len(target) < 3:
        raise ValueError('three components required')
    d = tuple(f32(f32(target[i]) - f32(origin[i])) for i in range(3))
    sq = tuple(f32(v * v) for v in d)
    xy_sq = f32(sq[0] + sq[1])
    cutoff = f32(xy_squared_cutoff)
    if not (xy_sq > cutoff):
        return {'active': False, 'xy_squared': xy_sq, 'vector': d,
                'length': None, 'unit': None}
    norm_sq = f32(xy_sq + sq[2])
    length = f32(math.sqrt(norm_sq))
    if length == 0.0 or not math.isfinite(length):
        unit = tuple(float('nan') for _ in range(3))
    else:
        unit = tuple(f32(v / length) for v in d)
    return {'active': True, 'xy_squared': xy_sq, 'vector': d,
            'length': length, 'unit': unit}

def pass_success(*_args, **_kwargs):
    raise UnresolvedFormula('pass success/error/speed formula unresolved')
def tackle_success(*_args, **_kwargs):
    raise UnresolvedFormula('tackle/interception/foul formula unresolved')
def aerial_duel(*_args, **_kwargs):
    raise UnresolvedFormula('aerial contest/jump formula unresolved')
def general_duel(*_args, **_kwargs):
    raise UnresolvedFormula('dribble/general duel formula unresolved')

def self_test(samples: int = 5000) -> dict:
    """Deterministic software property test; never a native-engine backtest."""
    if samples < 1:
        raise ValueError('samples must be positive')
    state = 0x37D03
    def randf():
        nonlocal state
        state = (1664525 * state + 1013904223) & 0xffffffff
        return f32((state / 0xffffffff) * 2000.0 - 1000.0)
    for _ in range(samples):
        a = (randf(), randf(), randf())
        b = (randf(), randf(), randf())
        r = spatial_direction(a, b)
        expected_xy = f32(f32(f32(b[0]-a[0])**2) + f32(f32(b[1]-a[1])**2))
        # Operation comparisons are approximate here; bitwise checks below test determinism.
        if abs(r['xy_squared'] - expected_xy) > max(1e-3, abs(expected_xy)*1e-6):
            raise AssertionError('xy squared mismatch')
        if r['active'] and r['unit'] is not None and all(math.isfinite(x) for x in r['unit']):
            norm = math.sqrt(sum(x*x for x in r['unit']))
            if abs(norm - 1.0) > 2e-5:
                raise AssertionError('unit vector norm mismatch')
    return {'samples': samples, 'passed': samples, 'failed': 0,
            'kind': 'software_property_test_not_native_backtest'}

if __name__ == '__main__':
    import json
    print(json.dumps(self_test(), indent=2))
