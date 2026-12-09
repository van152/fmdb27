"""
reimpl_me_tactics_kinematics.py -- W4-08

Reference re-implementation of every numerically closed piece of the FM27
match-engine hot path that this track could prove from machine code, plus the
structural decoder for the 19 x 0x58 live table.

Nothing here is guessed: every function documents the RVA of the instruction
that defines it.  Values that could not be closed are *absent* on purpose and
listed in UNRESOLVED.

Usage:
    python reimpl_me_tactics_kinematics.py            # run self-test
    python reimpl_me_tactics_kinematics.py --json     # emit a sample dump
"""
from __future__ import annotations

import argparse
import json
import math
import struct

# ---------------------------------------------------------------------------
# 1. Air density (ball aerodynamics)
#    RVA 0x47D374F..0x47D3786 inside 0x47D3650 (weather/environment update)
#      ecx  = signed char [world+0x1529A]      temperature, clamped [-30,43] C
#      xmm0 = [world+0x129AC]                  pressure (Pa)
#      xmm1 = (float)T + 273.15                (0x4F937D0)
#      xmm1 *= 8.31446                         (0x4F937D4)
#      xmm0 *= 0.0289644                       (0x4F937D8)
#      xmm0 /= xmm1                            rho
#      if (rho <= 0.95) rho = 0.95             (0x4C5ED64)
#      [world+0x129A0] = rho
# ---------------------------------------------------------------------------
KELVIN_OFFSET = 273.15          # 0x4F937D0
GAS_CONSTANT_R = 8.31446        # 0x4F937D4
MOLAR_MASS_AIR = 0.0289644      # 0x4F937D8
RHO_FLOOR = 0.95                # 0x4C5ED64
TEMP_MIN_C = -30
TEMP_MAX_C = 43

AIR_BLOCK_RVA = 0x4F937D0
RHO_FLOOR_RVA = 0x4C5ED64
AIR_CODE_RVA = 0x47D374F


def air_density(temp_c: float, pressure_pa: float) -> float:
    """rho = max(p*M/(R*T_K), 0.95), T_K = clamp(T,-30,43)+273.15."""
    k = float(max(TEMP_MIN_C, min(TEMP_MAX_C, int(temp_c))))
    t_k = k + KELVIN_OFFSET
    rho = pressure_pa * MOLAR_MASS_AIR / (GAS_CONSTANT_R * t_k)
    return max(rho, RHO_FLOOR)


# ---------------------------------------------------------------------------
# 2. Pitch geometry block (metres)
#    .rdata 0x4DDA234 .. 0x4DDA288, consumed thousands of times by the match
#    engine (0x4DDA25C has 1186 strict xrefs, 0x4DDA260 has 669).
# ---------------------------------------------------------------------------
PITCH_BLOCK_RVA = 0x4DDA234
PITCH_CONSTANTS = {
    "twenty_five": 25.0,              # +0x00
    "yards_per_metre": 1.093,         # +0x04  (1/0.9144 = 1.0936)
    "penalty_area_depth_m": 16.459,   # +0x08  18 yd
    "ten_yards_m": 9.15,              # +0x0C
    "thirty_five": 35.0,              # +0x10
    "nineteen": 19.0,                 # +0x14
    "fifty": 50.0,                    # +0x18
    "four_six_six": 4.66,             # +0x1C
    "four_five": 4.5,                 # +0x20
    "minus_goal_height_m": -2.44,     # +0x24  goal height 2.44 m
    "minus_penalty_area_depth_m": -16.459,   # +0x28
    "twenty_two_yards_m": 20.13,      # +0x2C
    "minus_twenty_two_yards_m": -20.13,      # +0x30
    "twenty_seven_45": 27.45,         # +0x4C
    "twenty_two_875": 22.875,         # +0x50
    "zero_four": 0.4,                 # +0x54
    "one_third": 1.0 / 3.0,           # +0x6C
}

GOAL_WIDTH_M = 7.32          # 0x48BDCD7 area, 8 yd
GOAL_HEIGHT_M = 2.44         # 0x4DDA258
PENALTY_SPOT_M = 11.0
PENALTY_AREA_DEPTH_M = 16.459
SIX_YARD_BOX_M = 5.48633     # 0x507A3F8 / 0x48BDCD7 (6 yd)


def pitch_block() -> dict:
    return dict(PITCH_CONSTANTS, goal_width_m=GOAL_WIDTH_M,
                goal_height_m=GOAL_HEIGHT_M, penalty_spot_m=PENALTY_SPOT_M,
                six_yard_box_m=SIX_YARD_BOX_M)


# ---------------------------------------------------------------------------
# 3. Heading / closing-speed gate
#    RVA 0x47473B1..0x4747408 inside 0x4746E70
#      |v|   = sqrt(vx^2+vy^2+vz^2)              (xmm1)
#      v_n   = v / |v|                            (xmm0)
#      dot   = w . v_n
#      q     = 2.0 + |w|*(1/24) + |w|^2*(-1/48)   (0x4F9FC84 / 0x4F9FC88)
#      out   = max(out, q) * scale
# ---------------------------------------------------------------------------
TICK_24HZ = 1.0 / 24.0        # 0x4F9FC84
NEG_HALF_TICK_SQ = -1.0 / 48.0  # 0x4F9FC88
QUAD_BASE = 2.0               # 0x4C9CD50
DIAGONAL_INV_SQRT2 = 0.70710678  # 0x4CB38CC


def closing_gate(speed: float, current: float = 0.0, scale: float = 1.0) -> float:
    q = QUAD_BASE + speed * TICK_24HZ + speed * speed * NEG_HALF_TICK_SQ
    return max(current, q) * scale


# ---------------------------------------------------------------------------
# 4. Spatial-cell quantiser
#    RVA 0x47FAAD6..0x47FAB2A inside 0x47FA990
#      u = (v - 0.01) / (origin * 1/3)
#      idx = floor(u)         (roundss imm=9, then +-0.5 truncation fixup)
# ---------------------------------------------------------------------------
CELL_EPS = 0.01               # 0x4C5ED0C
CELL_ONE_THIRD = 1.0 / 3.0    # 0x4DDA2A0
HALF_TABLE_RVA = 0x4C5D8A0


def cell_index(v: float, origin: float) -> int:
    u = (v - CELL_EPS) / (origin * CELL_ONE_THIRD)
    return int(math.floor(u))


# ---------------------------------------------------------------------------
# 5. 19 x 0x58 live table decoder
#    struct record { uint64 key; uint64 payload[10]; }   // 88 bytes
#    lookup 0xF38470: binary search, stride 0x58, element count = qwords/11
# ---------------------------------------------------------------------------
RECORD_SIZE = 88
QWORDS_PER_RECORD = 11
REGISTRY_STRIDE_IMM = 0x58
LOOKUP_RVA = 0xF38470
COUNT_MAGIC = 0x2E8BA2E8BA2E8BA3


def decode_records(raw: bytes) -> list[dict]:
    if len(raw) % RECORD_SIZE:
        raise ValueError("raw length is not a multiple of 0x58")
    out = []
    for i in range(len(raw) // RECORD_SIZE):
        q = struct.unpack("<11Q", raw[i * RECORD_SIZE:(i + 1) * RECORD_SIZE])
        out.append(dict(index=i, key=q[0], payload=list(q[1:])))
    return out


def record_count_from_globals(begin: int, end: int) -> int:
    """Exactly what 0xF384E0..0xF384EE computes."""
    return ((end - begin) >> 3) // QWORDS_PER_RECORD


# ---------------------------------------------------------------------------
# 6. Unresolved (fail-closed)
# ---------------------------------------------------------------------------
UNRESOLVED = {
    "tactical_multipliers": (
        "mentality / tempo / directness / defensive-line / engagement-line / "
        "width multipliers are NOT implemented: the match engine never "
        "dereferences the TACTICS_MANAGER singleton (0 of 50 accessor sites "
        "lie in 0x4700000-0x4980000); the values arrive in a snapshot whose "
        "layout is defined by external JSB data."
    ),
    "role_definition_fields": (
        "the 19x0x58 table has no scalar fields: all 11 qwords are pointers, "
        "so there is no role_id / position_mask / attribute-weight vector to "
        "re-implement."
    ),
    "gravity": (
        "no single gravity literal exists in the hot set; vertical motion is "
        "integrated by the shared vector kernels, so gravity could not be "
        "isolated to one constant."
    ),
}


def selftest() -> dict:
    checks = []

    def chk(name, cond, detail=""):
        checks.append(dict(name=name, pass_=bool(cond), detail=detail))

    # air density
    rho20 = air_density(20, 101325.0)
    chk("rho_20C_101325Pa", abs(rho20 - 1.2041) < 5e-4, f"{rho20:.6f}")
    chk("rho_floor", abs(air_density(-40, 5000.0) - 0.95) < 1e-12,
        f"{air_density(-40, 5000.0):.4f}")
    chk("temp_clamped", abs(air_density(80, 101325.0)
                            - air_density(43, 101325.0)) < 1e-12)

    # pitch
    p = pitch_block()
    chk("pitch_18yd", abs(p["penalty_area_depth_m"] - 18 * 0.9144) < 2e-3,
        f"{p['penalty_area_depth_m']}")
    chk("pitch_goal_height_8ft", abs(p["goal_height_m"] - 8 * 0.3048) < 0.01,
        "stored 2.44 vs exact 2.4384")
    chk("pitch_goal_width_8yd", abs(p["goal_width_m"] - 8 * 0.9144) < 0.01,
        "stored 7.32 vs exact 7.3152")

    # heading gate
    chk("gate_base", abs(closing_gate(0.0) - 2.0) < 1e-12)
    chk("gate_24hz_slope",
        abs((closing_gate(1.0) - closing_gate(0.0)) - (1 / 24 - 1 / 48)) < 1e-9)

    # quantiser
    chk("cell_floor_positive", cell_index(3.05, 30.0) == 0,
        str(cell_index(3.05, 30.0)))
    chk("cell_floor_negative", cell_index(-0.02, 30.0) == -1,
        str(cell_index(-0.02, 30.0)))

    # registry
    chk("record_size", RECORD_SIZE == 88 and QWORDS_PER_RECORD == 11)
    chk("count_math",
        record_count_from_globals(0x828AED6FD0, 0x828AED7658) == 19,
        str(record_count_from_globals(0x828AED6FD0, 0x828AED7658)))

    return dict(checks=checks, all_pass=all(c["pass_"] for c in checks),
                n=len(checks), passed=sum(c["pass_"] for c in checks))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.json:
        print(json.dumps(dict(pitch=pitch_block(),
                              sample_rho=air_density(20, 101325.0),
                              unresolved=UNRESOLVED), indent=2))
        return
    res = selftest()
    for c in res["checks"]:
        print(("PASS " if c["pass_"] else "FAIL ") + c["name"],
              "" if c["pass_"] else c["detail"])
    print(f"{res['passed']}/{res['n']} passed, all_pass={res['all_pass']}")


if __name__ == "__main__":
    main()
