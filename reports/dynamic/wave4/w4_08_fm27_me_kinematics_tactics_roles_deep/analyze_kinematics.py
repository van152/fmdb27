"""
analyze_kinematics.py -- W4-08 step 2.

Extracts and *proves* the reusable kinematic / physical constants used by the
FM27 match engine hot path, straight out of game_plugin.dll.

Every finding carries:
  rva / value / consuming instruction / evidence grade

Outputs out/kinematics_findings.json
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import me_lib as M

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
DLL = os.path.join(HERE, "..", "..", "bin", "game_plugin.dll")

# ---------------------------------------------------------------- constants
# Constant blocks are identified by exact f32 bit pattern + adjacency, not by
# "looks about right".
PITCH_BLOCK = 0x4DDA234
AIR_BLOCK = 0x4F937D0
GRID_BLOCK = 0x4C5D8A0
DT_BLOCK = 0x4F9FC84

PITCH_FIELDS = [
    (0x00, "constant_25"),
    (0x04, "yards_per_metre_1p093"),
    (0x08, "penalty_area_depth_18yd_16p459m"),
    (0x0C, "ten_yards_9p15m"),
    (0x10, "thirty_five"),
    (0x14, "nineteen"),
    (0x18, "fifty"),
    (0x1C, "four_point_six_six"),
    (0x20, "four_point_five"),
    (0x24, "minus_two_point_four_four"),
    (0x28, "minus_18yd"),
    (0x2C, "twenty_two_yd_20p13m"),
    (0x30, "minus_twenty_two_yd"),
    (0x4C, "twenty_seven_point_four_five"),
    (0x50, "twenty_two_point_eight_seven_five"),
    (0x54, "zero_point_four"),
    (0x6C, "one_third"),
]

AIR_FIELDS = [
    (0x00, "kelvin_offset_273p15"),
    (0x04, "universal_gas_constant_8p31446"),
    (0x08, "molar_mass_air_0p0289644"),
]


def read_f32(pe, rva):
    return pe.f32(rva)


def insn_at(pe, rva):
    """Return the single instruction that starts at rva, plus neighbours."""
    for ins in M.disasm_range(pe, rva, rva + 16):
        if ins.address - M.IMAGEBASE == rva:
            return ins
    return None


def seq(pe, begin, end):
    return [M.fmt_insn(i) for i in M.disasm_range(pe, begin, end)]


def main():
    pe = M.PEImage(DLL)
    prof = json.load(open(os.path.join(OUT, "hot_functions_profile.json"),
                          encoding="utf-8"))
    findings = dict(dll=os.path.relpath(DLL, HERE), image_base=hex(pe.base))

    # ---------------------------------------------------- pitch geometry
    pitch = []
    for off, name in PITCH_FIELDS:
        rva = PITCH_BLOCK + off
        pitch.append(dict(rva=hex(rva), name=name, value=read_f32(pe, rva)))
    findings["pitch_geometry_block"] = dict(
        block_rva=hex(PITCH_BLOCK), fields=pitch,
        evidence="[L3] adjacency of 18yd(16.459m), 22yd(20.13m), 10yd(9.15m), "
                 "yd/m(1.093), 2.44m and 7.32m (goal height/width) in one "
                 ".rdata run consumed by match code",
    )

    # ---------------------------------------------------- air density
    air = []
    for off, name in AIR_FIELDS:
        air.append(dict(rva=hex(AIR_BLOCK + off), name=name,
                        value=read_f32(pe, AIR_BLOCK + off)))
    findings["air_density_block"] = dict(
        block_rva=hex(AIR_BLOCK), fields=air,
        uniques=M.xrefs_strict(pe, [AIR_BLOCK, AIR_BLOCK + 4, AIR_BLOCK + 8]),
        formula="rho = p * M / (R * (T_celsius + 273.15)),  M=0.0289644,"
                " R=8.31446, T clamped to [-30, +43] C",
        evidence="[L3] single consumer 0x47D376A inside 0x47D3650",
    )
    findings["air_density_asm"] = seq(pe, 0x47D374F, 0x47D37A0)

    # temperature clamp
    clamp = seq(pe, 0x47D371C, 0x47D373C)
    findings["temperature_clamp_asm"] = clamp
    findings["temperature_clamp"] = dict(
        low=-30, high=43,
        evidence="cmp al,0xE3 / cmovge 0xE2 ; cmp cl,0x2B / cmovl 0x2B "
                 "(signed byte clamp then cvtsi2ss)",
        asm=clamp,
    )

    # ---------------------------------------------------- grid quantiser
    grid = dict(
        half_table=dict(rva=hex(GRID_BLOCK),
                        values=[read_f32(pe, GRID_BLOCK + 4 * i) for i in range(2)]),
        epsilon=dict(rva=hex(0x4C5ED0C), value=read_f32(pe, 0x4C5ED0C)),
        one_third=dict(rva=hex(0x4DDA2A0), value=read_f32(pe, 0x4DDA2A0)),
        evidence="[L3] 0x47FA990: (v - 0.01) / (origin * 1/3) then "
                 "floor(x + (x>=0 ? +0.5 : -0.5)) via table [0x4C5D8A0]",
        asm=seq(pe, 0x47FAA95, 0x47FAB00),
    )
    findings["grid_quantiser"] = grid

    # ---------------------------------------------------- tick / dt
    dt = dict(
        block=hex(DT_BLOCK),
        values=[dict(rva=hex(DT_BLOCK + 4 * i), value=read_f32(pe, DT_BLOCK + 4 * i))
                for i in range(2)],
        evidence="[L3] 0x47473C1..0x47473DF: t*(1/24) + t*t*(-1/48) + 2.0",
        asm=seq(pe, 0x47473B1, 0x4747410),
        note="1/24 s is the only sub-0.05 tick-length constant in the hot set; "
             "-1/48 = -0.5*(1/24) is the quadratic coefficient",
    )
    findings["tick_quadratic"] = dt

    # ---------------------------------------------------- idiom census
    rows = []
    for f in prof["functions"]:
        rows.append(dict(
            begin=hex(f["begin"]), size=f["size"], insns=f["insn_count"],
            f32_ops=f["f32_ops"], consts=len(f["consts"]),
            normalise=f["idioms"].get("normalise", 0),
            clamp=f["idioms"].get("clamp", 0),
            lerp=f["idioms"].get("lerp", 0),
            dot3=f["idioms"].get("dot3", 0),
            round_half=f["idioms"].get("round_half", 0),
            rsqrt=f["idioms"].get("rsqrtss", 0),
            dt=[k for k in f["idioms"] if k.startswith("dt_")],
            known=f["known_consts"],
        ))
    findings["idiom_census"] = rows

    # ---------------------------------------------------- unit system proof
    findings["unit_system"] = dict(
        verdict="metres",
        evidence=[
            "0x4DDA23C = 16.459 = 18 yd (penalty area depth), 1186 strict xrefs",
            "0x4DDA260 = 20.13  = 22 yd",
            "0x4DDA240 = 9.15   = 10 yd",
            "0x4DDA238 = 1.093  = yd per m",
            "yard->metre conversion constant 0.9144 @0x4CA2F84 is referenced "
            "only outside the match region (UI/units), never by the hot set",
        ],
        not_found=["9.81", "9.80665", "0.3048 in match code"],
        note="gravity is not a single literal; ball vertical motion is "
             "integrated through the generic vector kernels instead",
    )

    M.dump_json(os.path.join(OUT, "kinematics_findings.json"), findings)
    print("pitch block :", [f"{f['name']}={f['value']:.6g}" for f in pitch][:6])
    print("air block   :", [f"{f['name']}={f['value']:.6g}" for f in air])
    print("dt block    :", [d["value"] for d in dt["values"]])
    print("wrote out/kinematics_findings.json")


if __name__ == "__main__":
    main()
