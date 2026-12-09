"""Evidence-bounded FM27 contract logic fragments (build 26797085).

Exact helpers cover only machine operations directly seen in game_plugin.dll.
Negotiation, fee, release-clause, commission and player-response decisions fail
closed because their full native rules and input structures are not resolved.
"""
from __future__ import annotations
import struct

WAGE_COMPONENT_CAP = 30_000_000  # immediate 0x1DCD6500, RVA 0x24136A0
RENEWAL_MULTIPLIER_BITS = 0x3F8CCCCD  # float32 1.1, RVA 0x4C5D400


def _f32(v: float) -> float:
    return struct.unpack("<f", struct.pack("<f", v))[0]


def renewal_candidate(old_wage: int, keep_existing: bool = False) -> int:
    """Replay only 0x2413CC2..0x2413CE2.

    `cvtsi2ss; mulss [0x4C5D400]; cvttss2si`; if the byte flag is zero,
    `cmove` retains old_wage. This is not the complete renewal rule.
    """
    if not isinstance(old_wage, int) or not 0 <= old_wage <= 0x7FFFFFFF:
        raise ValueError("expected nonnegative signed 32-bit wage")
    mult = struct.unpack("<f", struct.pack("<I", RENEWAL_MULTIPLIER_BITS))[0]
    product = _f32(_f32(float(old_wage)) * mult)
    truncated = int(product)
    return old_wage if keep_existing else truncated


def capped_component(base_wage: int, factor: int) -> int:
    """Replay arithmetic/select at 0x24137BE..0x24137D5 only.

    Native: sign-extend dword wage, signed IMUL by validated nonnegative
    factor, compare against 0x1DCD6500, choose lesser value. Caller eligibility,
    source attribute, and surrounding clause updates are deliberately omitted.
    """
    if not isinstance(base_wage, int) or not isinstance(factor, int):
        raise TypeError("base_wage and factor must be integers")
    product = base_wage * factor
    if not -(1 << 63) <= product < (1 << 63):
        raise OverflowError("native signed 64-bit IMUL overflow is not modeled")
    return min(product, WAGE_COMPONENT_CAP)


def player_accepts(*_args, **_kwargs):
    raise NotImplementedError("accept/reject scoring not closed; do not infer a formula")


def signing_fee(*_args, **_kwargs):
    raise NotImplementedError("signing-fee formula not closed")


def release_clause(*_args, **_kwargs):
    raise NotImplementedError("release-clause pricing/eligibility not closed")


def agent_commission(*_args, **_kwargs):
    raise NotImplementedError("agent-commission formula not closed")


def wage_demand(*_args, **_kwargs):
    raise NotImplementedError("native wage demand input selection not closed")
