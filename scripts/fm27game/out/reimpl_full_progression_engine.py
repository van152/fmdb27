#!/usr/bin/env python3
"""FM27 build 26797085 progression reference model.

Evidence-backed helpers are exact where marked. The full progression integrator is
an explicit scenario model, NOT a claimed 1:1 reproduction: several engine branches
and XP/multiplier tables remain unaudited in the available source evidence.
No live process access is performed by this module.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from math import floor
import struct
from typing import Mapping

BUILD = "26797085"
RVA = {"training_growth": 0x01450290, "late_bloomer": 0x037757A0,
       "progression_core": 0x03775D70, "age_milestones": 0x0166BF10,
       "daily_recovery": 0x038667C0}


def raw_to_20(raw: int) -> int:
    """Confirmed integer conversion in the reports: (x*0x6667+0xCCCE)>>17."""
    if not 0 <= raw <= 255:
        raise ValueError("raw attribute must be an unsigned byte")
    return max(1, min(20, (raw * 0x6667 + 0xCCCE) >> 17))


def quantize_fractional_accumulator(amount: float, scale: float, *, force_hundredths: bool = False) -> tuple[int, float]:
    """Port of the arithmetic core at RVA 0x0148AD70.

    The helper receives the quantity in XMM6 and a virtual scale in XMM0, then
    stores an integer in accumulator+0x10 and a fractional remainder in +0x18.
    `force_hundredths` corresponds to the low byte of the native flag argument.
    This reproduces arithmetic only; virtual dispatch selecting `scale` is caller-owned.
    """
    if scale == 0 or not (scale > 0):
        raise ValueError("native scale must be positive")
    if amount == 0:
        return 0, 0.0
    ratio = amount / scale
    if not force_hundredths and ratio < 500.0:
        q = int(ratio)  # cvttsd2si: truncate toward zero
        reconstructed = int(q * scale)
        if amount <= reconstructed:
            return q, 0.0
        next_reconstructed = int((q + 1) * scale)
        if amount == next_reconstructed:
            return q + 1, 0.0
    q = int(ratio)
    # cvttsd2si ecx followed by movsx ecx,cl: signed low byte.
    percent = int((ratio - q) * 100.0) & 0xFF
    if percent >= 128:
        percent -= 256
    fraction_for_reconstruction = percent / 100.0
    reconstructed = int((q + fraction_for_reconstruction) * scale)
    if amount > reconstructed:
        percent += 1
        if percent == 100:
            q += 1
            percent = 0
    # Native +0x18 stores the integer percentage (e.g. 34.0), not 0.34.
    return q, float(percent)


def _f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def native_weighted_average_69(values: list[int] | tuple[int, ...],
                               weights: list[float] | tuple[float, ...], *,
                               filter_flags: int = 0) -> float:
    """Exact unfiltered (`r8d == 0`) path of RVA 0x0176DD40.

    Native iterates 69 signed-byte values with 69 float32 weights, includes every
    nonzero weight, accumulates both sums with scalar float32 operations, and
    returns zero when total weight is nonpositive. Filtered flag modes intentionally
    fail closed until their three predicates are fully mapped at all call sites.
    """
    if len(values) != 69 or len(weights) != 69:
        raise ValueError("native helper requires exactly 69 values and weights")
    if filter_flags != 0:
        raise NotImplementedError("filtered RVA 0x0176DD40 modes are not ported")
    weight_sum = 0.0
    value_sum = 0.0
    for value, weight in zip(values, weights):
        if not -128 <= int(value) <= 127:
            raise ValueError("value must fit native signed byte")
        w = _f32(weight)
        if w == 0.0:
            continue
        weight_sum = _f32(weight_sum + w)
        product = _f32(_f32(float(int(value))) * w)
        value_sum = _f32(value_sum + product)
    if weight_sum <= 0.0:
        return 0.0
    return _f32(value_sum / weight_sum)


def native_position_weight_transforms(value: float) -> tuple[float, float]:
    """Two float32 transforms emitted by RVA 0x017581E0 for each weight.

    For x>1 the outputs are ((x*x+x)/2, x*x); otherwise both outputs are x.
    This primitive does not recreate role selection, source tables, or array layout.
    """
    x = _f32(value)
    if x > 1.0:
        square = _f32(x * x)
        triangular = _f32(_f32(square + x) * _f32(0.5))
        return triangular, square
    return x, x


def native_position_weight_smooth(value: float) -> float:
    """First member of `native_position_weight_transforms` (compatibility helper)."""
    return native_position_weight_transforms(value)[0]


def native_training_candidate_blend(prior_component: float, candidate_integer: int, *,
                                    context_flags: int, record_id: int,
                                    double_candidate: bool) -> float:
    """Machine-arithmetic port of the documented branch at 0x0145981E..0x0145987E.

    Inputs are the live register/local values at the block boundary, not inferred
    semantic labels. Flags in 0x1c000 / 0x3800 / 0x7e0 select the native branches;
    IDs 0x316 and 0x31f bypass this modifier block. All `mulss`/`addss`/`divss`
    boundaries are rounded to float32 and `cvttss2si` truncates toward zero.
    """
    prior = _f32(prior_component)
    candidate = int(candidate_integer)
    if record_id not in (0x316, 0x31F):
        if context_flags & 0x1C000:
            candidate = int(_f32(_f32(float(candidate)) * _f32(1.1)))
        elif not (context_flags & 0x3800):
            if context_flags & 0x7E0:
                candidate = int(_f32(_f32(float(candidate)) * _f32(1.05)))
            else:
                mult = 0.85 if context_flags & 0x1C else 0.95
                candidate = int(_f32(_f32(float(candidate)) * _f32(mult)))
    if double_candidate:
        candidate = ((candidate * 2 + 0x80000000) & 0xFFFFFFFF) - 0x80000000
        prior = _f32(prior)
    else:
        prior = _f32(prior * _f32(2.0))
    return _f32(_f32(prior + _f32(float(candidate))) / _f32(3.0))


def native_workload_ratio(numerator: float, denominator_field: int,
                          coach_type: int = 0) -> float:
    """Port of the arithmetic at 0x014598F2..0x01459961 (branch-local).

    Native computes numerator / (30 * max(denominator_field,1000)), clamps to
    [0,.5], adds .125 for coach_type 1 / .25 for type 2, clamps to [0,.75].
    The caller must establish the surrounding native control-flow preconditions.
    """
    den = max(1000, int(denominator_field))
    value = _f32(_f32(float(numerator)) / _f32(float(30 * den)))
    value = max(0.0, min(0.5, value))
    bonus = 0.125 if coach_type == 1 else (0.25 if coach_type == 2 else 0.0)
    return _f32(max(0.0, min(0.75, _f32(value + bonus))))


def native_linear_growth_mix(current_value: float, candidate_value: float,
                             ratio: float) -> int:
    """Exact float32 interpolation block at 0x01459947..0x0145996A."""
    r = _f32(ratio)
    left = _f32(_f32(float(current_value)) * r)
    right = _f32(_f32(float(candidate_value)) * _f32(1.0-r))
    return int(_f32(left + right))


def late_bloomer_candidate(*, flag_byte: int, gate_value: int, threshold: int,
                           year_word: int, day_word: int, attrs: tuple[int,int,int],
                           ca: int, pa: int, already_flagged: bool = False) -> bool:
    """Known gating conditions from RVA 0x037757A0; omitted object-dependent gates
    are represented by caller-supplied gate_value/threshold and remain incomplete.
    Returns candidate eligibility, not an instruction to mutate game memory.
    """
    a,b,c = attrs
    return (bool(flag_byte & 0x40) and gate_value >= threshold and year_word == 0x76C
            and (day_word & 0x1FF) == 1 and min(a,b,c) >= 10 and c >= 15
            and a+b+c >= 36 and pa-5 > ca and not already_flagged)


@dataclass
class Player:
    age: int
    ca: float
    pa: float
    attributes: dict[str, float] = field(default_factory=dict)
    professionalism: int = 10
    ambition: int = 10
    determination: int = 10
    natural_fitness: int = 10
    injury_proneness: int = 10
    is_goalkeeper: bool = False
    late_bloomer: bool = False


@dataclass
class SeasonInput:
    training_xp: float = 0.0
    match_xp: float = 0.0
    attribute_xp: Mapping[str, float] = field(default_factory=dict)
    # Explicit user-provided calibration parameters; default values are neutral.
    training_weight: float = 1.0
    match_weight: float = 1.0
    staff_facility_multiplier: float = 1.0
    injury_multiplier: float = 1.0


def _personality_cap(pa: float, professionalism: int, ambition: int) -> float:
    """Partial cap tiers cited in the extracted catalog; exact surrounding switch
    remains unverified, so return None is preferable to silently generalize."""
    if professionalism == 1 and ambition == 1: return .60 * pa
    if professionalism == 1 or ambition == 1: return .70 * pa
    if professionalism == 2 or ambition == 2: return .80 * pa
    if professionalism == 3 or ambition == 3: return .90 * pa
    return pa


def simulate_season(player: Player, inputs: SeasonInput) -> dict:
    """Transparent, deterministic scenario step, not bit-exact engine emulation.

    Attribute deltas are passed as observed/calibrated XP per attribute. The known
    CA<=PA invariant is enforced. Because the underlying allocation/reweighting
    algorithm is not fully decoded, no fabricated native weighting is applied.
    """
    if inputs.training_xp < 0 or inputs.match_xp < 0:
        raise ValueError("XP must be non-negative")
    before = player.ca
    gains = {k: max(0.0, float(v)) * inputs.staff_facility_multiplier * inputs.injury_multiplier
             for k,v in inputs.attribute_xp.items()}
    raw_ca_gain = (inputs.training_xp * inputs.training_weight +
                   inputs.match_xp * inputs.match_weight) / 1000.0
    # Scenario cap; the existence of caps is supported, but the complete native
    # cap-switch and stochastic rounding are not reconstructed here.
    cap = _personality_cap(player.pa, player.professionalism, player.ambition)
    new_ca = min(player.pa, cap, before + raw_ca_gain)
    ca_gain = max(0.0, new_ca-before)
    player.ca = new_ca
    player.age += 1
    for key, gain in gains.items():
        player.attributes[key] = min(20.0, max(1.0, player.attributes.get(key, 1.0)+gain))
    return {"age": player.age, "ca_before": before, "ca_after": player.ca,
            "ca_gain": ca_gain, "attributes": dict(player.attributes),
            "status": "scenario_estimate_not_native_exact"}


def simulate_seasons(player: Player, seasons: list[SeasonInput]) -> list[dict]:
    return [simulate_season(player, s) for s in seasons]


if __name__ == "__main__":
    import json
    p = Player(age=17, ca=60, pa=130)
    print(json.dumps(simulate_seasons(p, [SeasonInput(training_xp=100, match_xp=40)]), indent=2))
