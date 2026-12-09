#!/usr/bin/env python3
"""W4-10 | FM27 build 26797085 training / condition / medical reimplementation.

Only formulas whose machine-code bytes were actually inspected in
bin/game_plugin.dll are implemented here.  Anything not closed is exposed as
an explicit NotImplementedError (fail-closed), never guessed.

Evidence legend (see REPORT.md for the raw bytes / RVA of each anchor):
  [L3-静态反汇编确认]  - instruction bytes read from game_plugin.dll
  [L4-真机动态实锤]    - recomputed from 7 real-machine player snapshots
  [已证伪旧结论]       - old claim overturned with raw bytes/distribution
  [待进一步动态验证]   - not closed; function raises NotImplementedError
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Verified field layout (all offsets are relative to the player object start)
# [L4-真机动态实锤] wave2_d1 + this wave, 7 snapshots / 13,324 players each
# ---------------------------------------------------------------------------
PLAYER_LEN = 0x3C8                 # producer diff width; object captured 0x4C0
POS15_OFF = 0x150                  # u8[15] position proficiencies
ATTR_OFF = 0x15F                   # u8[54] attributes (see ATTR index map below)
CLUB_INTENSITY_OFF = 0x1F3         # i8 { -2,-1,0,1,2 }
ACCUM_OFF = 0x1F4                  # 9 x i8 training-category accumulator
SHARPNESS_OFF = 0x258              # i16, /100 display scale
JADEDNESS_OFF = 0x25A              # i16, /100 display scale
CONDITION_OFF = 0x25C              # u16, /100 display scale
CA_OFF = 0x264                     # u16
PA_OFF = 0x266                     # i16
MARKET_VALUE_OFF = 0x234           # i32 (NOT +0x1F4)

# Attribute indices inside u8[54]@+0x15F  [L4]
ATTR_INJURY_PRONENESS = 0x18F - ATTR_OFF   # 48
ATTR_VERSATILITY = 0x190 - ATTR_OFF        # 49
ATTR_NATURAL_FITNESS = 0x191 - ATTR_OFF    # 50
ATTR_DETERMINATION = 0x192 - ATTR_OFF      # 51
ATTR_COMPOSURE = 0x193 - ATTR_OFF          # 52
ATTR_CONCENTRATION = 0x194 - ATTR_OFF      # 53

CAT_NAMES = (
    "cat0_physical", "cat1_goalkeeping", "cat2_def_tactical",
    "cat3_def_technical", "cat4_poss_tactical", "cat5_poss_technical",
    "cat6_att_tactical", "cat7_att_technical", "cat8_set_pieces",
)
ACCUM_MIN, ACCUM_MAX = -100, 50        # [L4] hard bounds, both endpoints occupied

# RVA anchors [L3-静态反汇编确认]
RVA_DAILY_UPDATE = 0x2F1F1A0          # calls 0x16DB2A0 at 0x2F1F3A3
RVA_TRAINING_CORE = 0x16DB2A0         # 9-category training accumulator solver
RVA_CATEGORY_SOLVER = 0x170BA00       # per-category target solver (jump table)
RVA_MEDICAL_STAFF = 0x2F36F40         # physio score + recovery context
RVA_MEDICAL_SELECTOR = 0x11D7AC0      # medical staff selector (from W1-08)


# ---------------------------------------------------------------------------
# Primitive integer helpers reproducing the compiler's exact semantics
# ---------------------------------------------------------------------------
def s8(x: int) -> int:
    """movsx / signed byte."""
    x &= 0xFF
    return x - 256 if x & 0x80 else x


def s16(x: int) -> int:
    """movsx / signed word."""
    x &= 0xFFFF
    return x - 65536 if x & 0x8000 else x


def trunc_div(n: int, d: int) -> int:
    """C/C++ signed integer division (truncation toward zero)."""
    if d == 0:
        raise ZeroDivisionError
    return (abs(int(n)) // abs(int(d))) * (-1 if (n < 0) ^ (d < 0) else 1)


def raw_to_stars(raw: int) -> int:
    """Exact star normalization [L3].

    0x2F37019-0x2F37054 / 0x16DB91D-0x16DB941:
        imul ecx, ecx, 0x6667
        add  ecx, 0xCCCE
        sar  ecx, 0x11 (+ sign correction)
        clamp [2, 20]
    Algebra: 0x6667 / 2**17 = 0.1999969... ~ 1/5 and 0xCCCE / 2**17 ~ 0.4,
    so result = clamp(floor(raw/5 + 0.4), 2, 20), i.e. round(raw/5) clamped.
    """
    p = s8(raw) * 0x6667 + 0xCCCE
    return max(2, min(20, (p >> 17) + (1 if p < 0 else 0)))


def ca_half(raw: int) -> int:
    """staff i16 CA -> signed half [L3] 0x2F37007-0x2F37090.

      edx = u16 CA; r8d = (edx >> 15) + edx; movsx r8w,r8w; sar 1
    """
    v = int(raw) & 0xFFFF
    return s16((v + (v >> 15)) >> 1)


def physio_score(ca: int, physio: int, people_management: int) -> int:
    """Exact medical staff score [L3] 0x2F37019-0x2F370C8.

      raw = (4 * stars(physio@+0x30) + stars(people_mgmt@+0x2e)) * ca_half(CA@+0xDA)
      score = clamp(trunc_div(raw, 100), 2, 70)
    Returns the raw score; the local helper returns (100 - score) as a float input.
    """
    composite = 4 * raw_to_stars(physio) + raw_to_stars(people_management)
    return max(2, min(70, trunc_div(composite * ca_half(ca), 100)))


def medical_local_component(ca: int, physio: int, people_management: int) -> float:
    """0x2F370C8: mov r8b,100; sub r8b,dl; cvtsi2ss -> 100 - physio_score."""
    return float(100 - physio_score(ca, physio, people_management))


def local_recovery_multiplier(ca_scaled: int) -> float:
    """[L3] inherited W1-08: ((100 - CA_scaled)/100)*0.15 + 0.9.
    Context-local multiplier only; NOT a full recovery rate."""
    return ((100 - int(ca_scaled)) / 100.0) * 0.15 + 0.9


def jadedness_training_multiplier(jadedness: int) -> float | None:
    """Exact jadedness multiplier [L3] 0x16DB78B-0x16DB7C7.

        movsx eax, word ptr [r15+0x25a]
        cmp  eax, 0xfb                 ; 251 (UNSIGNED imm32, not -5)
        jl   skip                      ; j < 251 -> multiplier not applied
        movzx ecx, ax
        cmp  ecx, 0x1f4                ; 500
        mov  ecx, 0x1f4
        cmovb ecx, eax                 ; jc = min(j, 500)
        add  eax, -250
        cvtsi2ss xmm6, eax
        divss xmm6, [-250.0f]          ; 0x4E51D24
        mulss xmm6, [0.4f]             ; 0x4DDA288
        addss xmm6, [1.0f]             ; 0x4C58A74
    => factor = 1.0 + (jc - 250) / (-250) * 0.4 = 1.4 - 0.0016*jc
    Range on j in [251,500]: [0.6, 0.9984].  None means branch not taken.
    """
    j = int(jadedness)
    if j < 0xFB:
        return None
    jc = min(j, 0x1F4)
    return 1.0 + ((jc - 250) / (-250.0)) * 0.4


# ---------------------------------------------------------------------------
# Player record decoding [L4]
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class PlayerState:
    ptr: int
    cats: tuple[int, ...]
    club_intensity: int
    sharpness: int
    jadedness: int
    condition: int
    ca: int
    pa: int
    pos0: int
    attrs: tuple[int, ...]
    market_value: int

    @property
    def injury_proneness(self) -> int:
        return self.attrs[ATTR_INJURY_PRONENESS]

    @property
    def natural_fitness(self) -> int:
        return self.attrs[ATTR_NATURAL_FITNESS]

    @property
    def determination(self) -> int:
        return self.attrs[ATTR_DETERMINATION]

    @property
    def is_gk(self) -> bool:
        return self.pos0 >= 20

    @property
    def sharpness_pct(self) -> float:
        return self.sharpness / 100.0

    @property
    def jadedness_pct(self) -> float:
        return self.jadedness / 100.0

    @property
    def condition_pct(self) -> float:
        return self.condition / 100.0


def decode_player(raw: bytes, offset: int, ptr: int = 0) -> PlayerState:
    """Decode one captured player record (read-only bytes)."""
    b = raw
    return PlayerState(
        ptr=ptr,
        cats=tuple(s8(b[offset + ACCUM_OFF + i]) for i in range(9)),
        club_intensity=s8(b[offset + CLUB_INTENSITY_OFF]),
        sharpness=struct.unpack_from("<h", b, offset + SHARPNESS_OFF)[0],
        jadedness=struct.unpack_from("<h", b, offset + JADEDNESS_OFF)[0],
        condition=struct.unpack_from("<H", b, offset + CONDITION_OFF)[0],
        ca=struct.unpack_from("<H", b, offset + CA_OFF)[0],
        pa=struct.unpack_from("<h", b, offset + PA_OFF)[0],
        pos0=b[offset + POS15_OFF],
        attrs=tuple(b[offset + ATTR_OFF: offset + ATTR_OFF + 54]),
        market_value=struct.unpack_from("<i", b, offset + MARKET_VALUE_OFF)[0],
    )


def clamp_accumulator(v: int) -> int:
    """[L4] empirical hard clamp [-100, 50]; 0x9C sentinel / 0x32 cap."""
    return max(ACCUM_MIN, min(ACCUM_MAX, int(v)))


def weekly_step_model(cats_before: tuple[int, ...], cats_after: tuple[int, ...]) -> tuple[int, ...]:
    """Recover the observed 9-byte delta vector; cat1 is gated by GK training.

    [L4] The modal one-week vector in clean snapshots is (6,0,5,5,6,6,6,6,5);
    [待进一步动态验证] the per-category target computation inside
    0x170BA00 depends on coach/facility/attribute context not captured here,
    so this function only *measures* the delta, it does not predict it.
    """
    return tuple(
        s8(((cats_after[i] & 0xFF) - (cats_before[i] & 0xFF)) & 0xFF)
        for i in range(9)
    )


# ---------------------------------------------------------------------------
# Explicitly unclosed paths (fail-closed)
# ---------------------------------------------------------------------------
def full_coach_star(category: int, staff: object, facilities: object) -> float:
    """[待进一步动态验证] DDM + specialist weighting / load / facility multipliers."""
    raise NotImplementedError("coach DDM/load/facility star formula not closed")


def injury_probability(player: PlayerState, context: object) -> float:
    """[待进一步动态验证] RNG (PCG at 0x2F1F4EE) + load + medical context chain."""
    raise NotImplementedError("full injury probability chain not closed")


def daily_condition_tick(player: PlayerState) -> PlayerState:
    """[待进一步动态验证] per-day recovery/consumption curve not closed."""
    raise NotImplementedError("daily condition/sharpness tick not closed")
