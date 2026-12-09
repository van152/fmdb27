#!/usr/bin/env python3
"""FM27 (Steam build 26797085) - exact re-implementation of the native CA / RCA engine.

Every line below is a transcription of `game_plugin.dll` machine code.  Nothing is
fitted, regressed or approximated.

RVA chain
---------
  0x01762EE0  caller:  edx = CA @ player+0x264,  rcx = player+0x148
  0x0175CC50  best-position / recommended-CA selector (max over positions)
  0x017590D0  attribute -> CA solver          (rcx=person69, edx=level, r8d=mode, r9d=flags)
  0x017581E0  per-position weight accumulator (rcx=person69, rdx=out[207 f32], r8=weights, r9d=mode)
  0x0175C030  positional-slot penalty          (edx=mask, rcx=sum(rating-10)) -> 0..100

`person69` is the 69-byte block at player+0x150 : 15 position ratings (1..20)
followed by 54 attribute bytes (1..100) at player+0x15F.
"""
from __future__ import annotations

import numpy as np

# --------------------------------------------------------------------------
# static constants read out of game_plugin.dll
# --------------------------------------------------------------------------

# positions[] array order at player+0x150
POS_ARRAY = ["GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR",
             "AML", "AMC", "AMR", "ST", "WBL", "WBR"]

# attribute order at player+0x15F .. 0x194
ATTRS = [
    "crossing", "dribbling", "finishing", "heading", "long_shots", "marking",
    "off_the_ball", "passing", "penalty_taking", "tackling", "vision", "handling",
    "aerial_reach", "command_of_area", "communication", "kicking", "throwing",
    "anticipation", "decisions", "one_on_ones", "positioning", "reflexes",
    "first_touch", "technique", "left_foot", "right_foot", "flair", "corners",
    "teamwork", "work_rate", "long_throws", "eccentricity", "rushing_out",
    "punching", "acceleration", "free_kicks", "strength", "stamina", "pace",
    "jumping_reach", "leadership", "dirtiness", "balance", "bravery",
    "consistency", "aggression", "agility", "important_matches",
    "injury_proneness", "versatility", "natural_fitness", "determination",
    "composure", "concentration",
]

# 0x04E98EAE  u8[14]  evaluation order used by 0x0175CC50 / 0x01762EE0
POS_ORDER = [0, 4, 2, 3, 14, 13, 5, 8, 6, 7, 11, 9, 10, 12]

# 0x04E98ED8  f32[15] per-position fallback weight (used for the two foot slots)
FALLBACK = [3.0, 5.0, 4.0, 4.5, 4.0, 5.0, 5.0, 6.0, 5.0, 5.5, 7.0, 5.5, 7.5, 4.0, 4.0]

# position -> proficiency bit, from the jump tables at 0x04E993E8 / 0x04E993AC
# (index 1 == SW has no entry, the table points at the loop-continue label)
#   0x1c   = DR|DL|DC          defenders
#   0xe0   = WBR|WBL|DM        wing-backs + DM
#   0x700  = MR|ML|MC          midfielders
#   0x3800 = AMR|AML|AMC       attacking midfielders
#   0x1c000= ST (+2 spare)     strikers
POS_BIT = {0: 0x1, 2: 0x8, 3: 0x10, 4: 0x4, 5: 0x80, 6: 0x200, 7: 0x400,
           8: 0x100, 9: 0x1000, 10: 0x2000, 11: 0x800, 12: 0x4000, 13: 0x40,
           14: 0x20}

# 0x04E98EA0  u16[7] threshold ladder (read for completeness; not used by the CA path)
THRESHOLDS = [70, 75, 80, 85, 90, 95, 100]

# 0x04E17740 f64
K_375 = 3.75
# 0x04C5ECF0 f32
F_6 = np.float32(6.0)
# 0x04CC3190 f64
D_5 = 5.0
# 0x04C8E4E0 f64 / 0x04C8E4E8 f32
D_20 = 20.0
F_20 = np.float32(20.0)
# 0x04C58BF8 f64 / 0x04C58C00 f64
D_100 = 100.0
D_HALF = 0.5
# 0x04E98D20 f64[2]  {+0.5, -0.5}
DELTA_BIAS = (0.5, -0.5)
# 0x04E98D30 f64
D_NEG6 = -6.0

# 0x04E98F14 f32[5] / 0x04E98F28 f32[5]  (only used when 0x017581E0's 5th arg != 0,
# which never happens on the 0x017590D0 path - arg5 is hard-wired to 0)
CLAMP_LO = [0.0, 6.0, 3.0, 0.0, 0.0]
CLAMP_HI = [5.0, 100.0, 100.0, 3.5, 5.0]

# W[p][a] int8 weight table - see weights_extracted.json / weights_live_raw.json
_WEIGHTS: list[list[int]] | None = None


def set_weights(table: dict[int, list[int]]) -> None:
    """table: {position_index: [54 int8 weights]}"""
    global _WEIGHTS
    _WEIGHTS = [None] * 15
    for k, v in table.items():
        _WEIGHTS[k] = [int(x) for x in v]
    for i in range(15):
        if _WEIGHTS[i] is None:
            _WEIGHTS[i] = [0] * 54


def _w(p: int) -> list[int]:
    if _WEIGHTS is None:
        raise RuntimeError("weight table not loaded - call set_weights()")
    return _WEIGHTS[p]


def _s16(x: int) -> int:
    x &= 0xFFFF
    return x - 0x10000 if x & 0x8000 else x


def _s8(x: int) -> int:
    x &= 0xFF
    return x - 0x100 if x & 0x80 else x


def _trunc(x: float) -> int:
    return int(x)


# --------------------------------------------------------------------------
# 0x0175C030 - positional-slot penalty
# --------------------------------------------------------------------------
def pos_slot_penalty(mask: int, s: int) -> int:
    """0x0175C030(edx=mask, rcx=s) -> eax in 0..100.

    `mask` = bitmask of positions whose rating >= 15,
    `s`    = sum of (rating - 10) over positions whose rating >= 10.
    """
    b1 = 0
    b2 = 0
    if mask & 0x1:
        b1 += 1
    if mask & 0x1C:
        b1 += 1
    if mask & 0xE0:
        b1 += 1
        al = 1
        if mask & 0x700:
            b1 += 1
            al += 1
        if mask & 0x3800:
            b1 += 1
            al += 1
    else:
        # 0x0175C18A: xor eax,eax  -> al starts at 0 on this path
        al = 0
        if mask & 0x700:
            b1 += 1
            al += 1
        if mask & 0x3800:
            b1 += 1
            al += 1
    if mask & 0x1C000:
        b1 += 1

    esi = mask & 0x11248
    r11 = 1 if (mask & 0x8924) else 0
    edi = mask & 0x6490
    r11 = (r11 - 0xFF - (1 if esi < 1 else 0)) & 0xFF
    r11 = (r11 - 0xFF - (1 if edi < 1 else 0)) & 0xFF
    r11 = (r11 + b2) & 0xFF
    if mask & 0x1FFFC:
        b2 = r11

    r9 = 1 if (mask & 0x1C000) else 0
    sil = 1 if (mask & 0x1C) else 0
    esi2 = sil + (mask & 1)
    r9 += esi2
    r9 = r9 + 1 - (1 if al < 1 else 0)
    esi3 = r9 + 2
    if r9 < 2:
        esi3 = r9
    if (mask & 1) == 0:
        esi3 = r9
    r9 = 3 if esi3 >= 4 else esi3
    if (mask & 0x1C000) == 0:
        r9 = esi3
    if (mask & 0x1C) == 0:
        r9 = esi3

    r10 = r11 - 256 if r11 & 0x80 else r11          # movsx r10d, r11b
    r8 = b1 - 256 if b1 & 0x80 else b1              # movsx r8d, byte ptr [r8]
    r8 = (r8 + r10) * 3
    r10 = r8 + s
    eax = r10 if al < 2 else (s + r8 - 3)
    ecx = eax - 3
    if (mask & 0x19B6C) == 0:
        ecx = eax
    eax = 2 if r9 < 3 else r9
    if (mask & 0x3800) == 0:
        eax = r9
    if (mask & 0xE0) == 0:
        eax = r9
    edx = eax + 1
    r8 = eax * eax * edx
    edx = r8 if eax >= 2 else 0
    edx += ecx
    ecx = max(edx, 40)
    eax = min(ecx, 140)
    return eax - 40


# --------------------------------------------------------------------------
# 0x017581E0 - per-position weight accumulator
# --------------------------------------------------------------------------
def build_out(vec: list[int], mode: int) -> list[float]:
    """out[0..68] (the only part 0x017590D0 reads).

    out[15+a] = W[p][a] * (rating_p - 10) / 10   accumulated over every position p
    with rating_p >= 10 (SW is always skipped).  In single-position mode the target
    position is forced to rating 20, so the factor is exactly 1.0.
    """
    out = [0.0] * 69
    for p in range(15):
        if p == 1:
            continue
        if mode != 0xFF and p != mode:
            continue
        rating = 20 if mode != 0xFF else vec[p]
        if rating < 10:
            continue
        fb = FALLBACK[p]
        rec = _w(p)
        # 0x0175841E: cmp r13b,r12b ; cmovg r12d,r13d  -> signed max
        mx = max(_s8(rec[24]), _s8(rec[25]))
        foot_w = float(mx) if mx > 0 else fb
        fac = (rating - 10) / 10.0
        for a in range(54):
            if a == 24:
                if not (vec[15 + 24] != 100 or vec[15 + 25] >= 100):
                    continue
                wv = foot_w
            elif a == 25:
                if vec[15 + 25] == 100:
                    continue
                wv = foot_w
            else:
                wv = float(rec[a])
                if wv == 0.0:
                    continue
            out[15 + a] += wv * fac
    return out


# --------------------------------------------------------------------------
# 0x017590D0 tail - position-rating -> percentage factor
# --------------------------------------------------------------------------
def pos_factor(rating: int) -> int:
    """0x0175957B .. 0x01759A19.  rating is the *original* proficiency 1..20."""
    rating &= 0xFF
    if rating > 17:
        return 100
    r8 = (18 - rating) & 0xFF
    if rating == 17:
        r10, r9 = 100, 1
        if r8 & 1:
            r9 = (r9 << 0) & 0xFF
            r10 = (r10 - r9) & 0xFF
            r10d = r10 if r10 >= 2 else 1
        else:
            r10d = r10
        return r10d & 0xFF

    r11 = r8 & 0xFE
    r10, r9 = 100, 1
    edi = 0
    while True:
        ebx = (edi + 2) & 0xFF
        cl = 1 if (edi & 0xFF) == 2 else 0
        edi = ebx
        if cl:
            edi = 1
        r9 = (r9 << cl) & 0xFF
        r10 = (r10 - r9) & 0xFF
        r10d = r10 if r10 >= 2 else 1
        cl = 1 if (edi & 0xFF) == 3 else 0
        if cl:
            edi = 0
        r9 = (r9 << cl) & 0xFF
        r10 = (r10 - r9) & 0xFF
        r10d = r10 if r10 >= 2 else 1
        r11 = (r11 + 0xFE) & 0xFF
        if r11 == 0:
            break
    al = 1 if (edi & 0xFF) == 2 else 0
    if r8 & 1:
        r9 = (r9 << al) & 0xFF
        r10 = (r10 - r9) & 0xFF
        r10d = r10 if r10 >= 2 else 1
    return r10d & 0xFF


# --------------------------------------------------------------------------
# 0x017590D0 - attribute -> CA solver
# --------------------------------------------------------------------------
def ca_for_position(pos15, attrs, level: int, mode: int, flags: int = 0) -> int:
    """Exact port of 0x017590D0(person69, level, mode, flags) -> u16."""
    pos15 = [int(x) for x in pos15]
    attrs = [int(x) for x in attrs]
    vec = pos15 + attrs
    if mode != 0xFF:
        for i in range(15):
            if i == 1:
                continue
            vec[i] = 0
        vec[mode] = 20

    # position bitmask + sum(rating-10).  The loop at 0x017591DF / 0x017593AD reads
    # r15 = person69+8, i.e. the ORIGINAL ratings, not the locally forced copy.
    mask = 0
    s = 0
    for i in range(15):
        if i == 1:
            continue
        r = pos15[i]
        if r < 10:
            continue
        if r >= 15:
            mask |= POS_BIT[i]
        s += r - 10
    k_pen = pos_slot_penalty(mask, s)
    # 0x017595C2: mov eax,ebp ; imul rax,rax,0x55555556 ; shr rax,0x20
    # the shift rewrites eax, so the value actually compared is K // 3
    k_pen = (k_pen * 0x55555556) >> 32

    out = build_out(vec, mode)

    nz = [x for x in out if x != 0.0]
    if nz:
        t_pen = K_375 * sum(nz) / len(nz)
    else:
        t_pen = 0.0

    dx = 10
    if level >= 11:
        dx = _solve(vec, out, t_pen, k_pen)

    # ---- 0x0175956C : final value ----
    if mode == 0xFF or flags != 0:
        return min(max(_s16(dx) if _s16(dx) >= 2 else 1, 1), 200)
    factor = pos_factor(pos15[mode])
    val = _trunc((_s16(dx) * factor) / D_100 + D_HALF)
    val = _s16(val)
    val = val if val >= 2 else 1
    return min(val, 200)


def _solve(vec, out, t_pen: float, k_pen: int) -> int:
    """The 101-iteration damped fixed-point loop at 0x017595B8 .. 0x01759963."""
    dx = 0
    ecx = -1
    prev = -1000            # r11w

    while True:
        # ---- accumulate ----
        if _s16(dx) <= 0:
            s11 = 0.0
            s12 = 0.0
            for i in range(69):
                wi = out[i]
                if wi == 0.0:
                    continue
                vi = vec[i]
                if vi == 0:
                    continue
                s11 += vi * wi
                s12 += wi
            target = 0.0
            pen = 0.0
        else:
            edi = (dx & 0xFFFF) >> 2
            if _s16(edi) >= _s16(k_pen):
                edi = k_pen
            e = _s16(dx - edi)
            target = float(np.float32(np.float32(e) / F_20 + F_6)) * D_5
            s11 = 0.0
            s12 = 0.0
            up = 0.0
            dn = 0.0
            for i in range(69):
                wi = out[i]
                if wi == 0.0:
                    continue
                vi = vec[i]
                if vi == 0:
                    continue
                s11 += vi * wi
                s12 += wi
                d = (vi - target) * wi / D_5
                if d > t_pen:
                    up += d - t_pen
                elif -t_pen > d:
                    dn += -d - t_pen
            pen = (up - dn) * K_375

        avg = (s11 + pen) / s12 if s12 else 0.0
        ecx += 1

        # ---- 0x01759620 : closed-form seed ----
        if dx == 0:
            dx = _trunc((avg / D_5 + D_NEG6) * D_20)
            if _s16(dx) < 2:
                dx = 1
            if ecx == 100:
                return dx
            continue

        # ---- 0x017597FF : delta ----
        # 0x01759806: ucomisd xmm10(0.0), xmm13(raw) ; seta dil  -> dil = 1 iff raw < 0
        # 0x0175980F: addsd xmm13, [r9 + rdi*8]                 -> DELTA_BIAS[dil]
        raw = target - avg
        raw += DELTA_BIAS[1] if raw < 0.0 else DELTA_BIAS[0]
        t = _trunc(raw)
        # 0x0175981A: test di,di ; mov ebp,1 ; cmovne ebp,edi
        # 0x01759825: ucomisd xmm13,xmm10 ; cmovbe ebp,edi
        ebp = 1 if t == 0 else t
        if raw <= 0.0:
            ebp = t

        # 0x0175982D: imul rdi,rdi,-0x66666667 ; shr r14,0x3f ; sar rdi,0x22 ; add r14d
        v = (-(ecx * 1717986919) >> 34) + (1 if ecx > 0 else 0)
        if v < -3:
            v = -4
        r14 = v if v < 0 else 0
        lo, hi = -5 - r14, r14 + 5
        cur = ebp if ebp > lo else lo
        if cur >= hi:
            cur = hi

        # ---- 0x01759870 : early exits ----
        if cur == 0:
            return dx
        if prev < -999:
            r11 = cur
            dx += 1 if r11 <= 0 else -1
            if ecx == 100:
                return dx
            continue

        # ---- 0x01759889 : damping ----
        if abs(cur - prev) >= 6:
            if cur >= 2:
                cur = cur >> 1
            elif cur > -2:
                pass
            else:
                cur = -((-cur) >> 1)
        a_cur = abs(cur)
        a_prev = abs(prev)
        r13 = a_prev if cur > 0 else -a_prev
        if a_prev < a_cur:
            cur = r13
        r12 = cur
        r14 = abs(r12)
        r12 = r12 + prev
        if r12 == 0 and r14 != 1:
            if cur <= 0:
                cur += 1
            else:
                cur -= 1

        # ---- 0x0175991E ----
        if prev > 0 and cur > prev:
            # direct jump to 0x0175994C, r11w still holds the *previous* delta
            dx += 1 if prev <= 0 else -1
            if ecx == 100:
                return dx
            continue
        if prev < 0:
            r11 = cur if cur > prev else prev
            cur = r11
        r11 = cur
        prev = _s16(r11)
        if cur == 0:
            return dx
        dx += 1 if r11 <= 0 else -1
        if ecx == 100:
            return dx


# --------------------------------------------------------------------------
# 0x0175CC50 / 0x01762EE0 - best position + recommended CA
# --------------------------------------------------------------------------
def recommended_ca(pos15, attrs, ca: int):
    """Returns (best_position_index, recommended_ca).

    0x01762EE0 / 0x0175CC50: iterate POS_ORDER, skip SW, require rating >= 12,
    keep the maximum of 0x017590D0(person69, CA@0x264, p, 0).
    """
    pos15 = [int(x) for x in pos15]
    best_p = 0xFF
    best = 0
    for p in POS_ORDER:
        if pos15[p] < 12:
            continue
        v = ca_for_position(pos15, attrs, ca, p, 0)
        if v > best:
            best = v
            best_p = p
    return best_p, best


def ca_at_primary(pos15, attrs, ca: int):
    """0x017590D0 evaluated at the player's best-rated position only."""
    best_p, best = 0xFF, 0
    for p in POS_ORDER:
        if pos15[p] < 12:
            continue
        v = ca_for_position(pos15, attrs, ca, p, 0)
        if v > best:
            best = v
            best_p = p
    return best_p, best
