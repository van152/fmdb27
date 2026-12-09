"""W5-30: FM24 valuation engine (mirrored from FM27 0x166E970 closure) + 1:1 diff vs FM27.

FM24 binary: bin/fm24/fm.exe, ImageBase 0x140000000, code in .sdata VA 0x1000..0x557F000
(.arch is never touched). FM27 reference: bin/game_plugin.dll ImageBase 0x180000000.

Static facts are [L3-静态反汇编确认] (instruction-level, re-derived in verify_w5_30.py).
Anything depending on unobserved live context objects (per-league ladder @entry+0x438,
context resolvers, singleton globals, clause vectors) is parameterised explicitly and
fail-closed, exactly as in W5-18/W5-25. Empirical fits are [L4-真机动态实锤] in verify.

FM24 <-> FM27 function map (RVA, .pdata bounds; raw entries marked):
  main        FM27 0x166E970 (0x387D) -> FM24 0x21953E0 (0x223A)   [reg swap r8/r9!]
  base        FM27 0x16721F0 (0xD5E)  -> FM24 0x2197620 (0x911)
  rep-quote   FM27 0x1685FB0 (0x2DF)  -> FM24 0x21AA640 (0x299)
  pos-mask    FM27 0x110720  (0x3EB)  -> FM24 0x19C9D00 raw (..0x19C9F2A)
  1686290     FM27 0x1686290 (0x2CF)  -> FM24 0x21AA9D0 (0x2C1)
  1686560     FM27 0x1686560 (0x4ED)  -> FM24 0x21AACA0 (0x417)
  1687620     FM27 0x1687620 (0xA99)  -> FM24 0x21ABBE0 (0xA0C)
  16881D0     FM27 0x16881D0 (0x341)  -> FM24 0x21ACB10 (0x2E1)
  1688520     FM27 0x1688520 (0x4DA)  -> FM24 0x21ACE00 (0x4D0)
  16A4460     FM27 0x16A4460 (0xD46)  -> FM24 0x21C53E0 (0xCD0)
  16AA690     FM27 0x16AA690 (0x234)  -> FM24 0x21BC650 (0x1CD)
  16880C0raw  FM27 0x16880C0 (raw)    -> FM24 0x21ACA20 (0xE5)
Adjacent corroborations (not in the FM27 eight): resolver 0x212FD60, cache helper
0x21A5F80 (raw), pre-transform 0x16A8D80 -> 0x21C9D40, 1688A00 -> 0x21AD2D0,
extracted inline stage 0x21AC860, Australian sub-gate 0x21AB120.
"""
from __future__ import annotations
import numpy as np

CAP = 300_000_000
SENTINEL_DATE = 0x076C0001

# FM24 ACTUAL_PLAYER field offsets (vs FM27 in auth table / W5-18):
#   value [L4 pool] +0x1D0 (FM27 +0x234, -0x64)  team ptr +0x130 (same offset, 21A5F80)
#   reps  +0x1FA/+0x1FC/+0x1FE (FM27 +0x25E/260/262)  CA +0x200 PA +0x202 (FM27 +0x264/266)
#   pos15 +0x208.. (FM27 +0x150)  f244-equivalent +0x1E0 (FM27 +0x244)  d250 +0x1EC (FM27 +0x250)
#   byte275-equivalent +0x265 (FM27 +0x275)  contract ptr field [player+desc8+0xA8] (FM27 +0x88 rel)


def i32(v):
    return (int(v) + 2**31) % 2**32 - 2**31


def u32(v):
    return int(v) & 0xFFFFFFFF


def sx16(v):
    v = int(v) & 0xFFFF
    return v - 0x10000 if v >= 0x8000 else v


def sx8(v):
    v = int(v) & 0xFF
    return v - 0x100 if v >= 0x80 else v


def f32(v):
    return np.float32(v)


def trunc_f32_mul(a, b):
    return int(f32(f32(a) * f32(b)))


def trunc_div2(v):
    v = i32(v)
    return (i32(u32(v) >> 31) + v) >> 1


def clamp01(x):
    return min(max(float(f32(x)), 0.01), 1.0)


def date_diff_365(doy_from, year_from, doy_to, year_to):
    return (int(doy_to) - int(doy_from)) + 365 * (int(year_to) - int(year_from))


def unpack_packed(packed):
    return int(packed) & 0x1FF, (int(packed) >> 16) & 0xFFFF


# --------------------------------------------------------------------------
# Position mask: FM24 0x19C9D00 (raw, no .pdata entry) == FM27 0x110720 semantics.
# FM27 call passes rcx=player+0x148 (pos15-8); FM24 passes rcx=player+0x208 (pos15 base).
# Bits table FM24 @0x5A154A8 == FM27 order; mode1 unrolled >19 pass then >14 pass.
POSITION_BITS = (8, 16, 4, 128, 512, 1024, 256, 4096, 8192, 2048, 16384, 64, 32)
POS_BITS_TABLE_FM24 = 0x5A154A8


def position_mask(pos15, mode=0):
    pos = [sx8(x) for x in pos15]
    if pos[0] > 19:
        return 1
    if mode == 0:
        for thr in (20, 15):
            mask = sum(b for lv, b in zip(pos[2:15], POSITION_BITS) if lv >= thr)
            if mask:
                return mask
        return 0
    for thr in (20, 15):
        for lv, b in zip(pos[2:15], POSITION_BITS):
            if lv >= thr:
                return b
    return 0


# --------------------------------------------------------------------------
# Position caps: IDENTICAL caps 120M/90M/60M/65M/60M and half-diff rule, EXCEPT the
# mask&0x6C branch multiplier: FM27 0.90 -> FM24 0.85 [L3] (rep@0x21AA858, base@0x2197940).
# FM24 code tests al,0x1C for the 65M branch (FM27 0x10): after the 0x1F800/0x780/0x6C
# negatives only bit4 can remain set, so 0x1C is reachable-equivalent to 0x10 [L3].
def position_adjust_fm24(amount_b, mask):
    B = int(amount_b)
    if mask & 0x1F800:
        A = min(B, 120_000_000)
    elif mask & 0x780:
        A = min(trunc_f32_mul(B, 0.95), 90_000_000)
    elif mask & 0x6C:
        A = min(trunc_f32_mul(B, 0.85), 60_000_000)   # FM27: 0.90  <-- generational change
    elif mask & 0x10:
        A = min(trunc_f32_mul(B, 0.90), 65_000_000)
    else:
        A = min(trunc_f32_mul(B, 0.75), 60_000_000)
    diff = B - A
    if diff == 0:
        return B
    if float(diff) <= float(B) * 0.5:
        return B - diff
    return B - trunc_f32_mul(B, 0.5)


def position_adjust_fm27(amount_b, mask):
    B = int(amount_b)
    if mask & 0x1F800:
        A = min(B, 120_000_000)
    elif mask & 0x780:
        A = min(trunc_f32_mul(B, 0.95), 90_000_000)
    elif mask & 0x6C:
        A = min(trunc_f32_mul(B, 0.90), 60_000_000)
    elif mask & 0x10:
        A = min(trunc_f32_mul(B, 0.90), 65_000_000)
    else:
        A = min(trunc_f32_mul(B, 0.75), 60_000_000)
    diff = B - A
    if diff == 0:
        return B
    if float(diff) <= float(B) * 0.5:
        return B - diff
    return B - trunc_f32_mul(B, 0.5)


# --------------------------------------------------------------------------
# Reputation quote: FM24 0x21AA640 == FM27 0x1685FB0 except home word offset
# ([rcx+0x1FC] vs [rcx+0x260]) and the 0x6C multiplier above. Tier thresholds
# (501,1001,...,9501) and tier-19 sbb/setb-xor19 tail are identical [L3].
# REP table FM24 @0x5A4F614 (unique full-pattern hit) == FM27 @0x4E8A06C values [L3].
REP_TABLE = (10, 100, 1000, 5000, 10000, 30000, 50000, 100000, 200000, 300000, 400000,
             500000, 1000000, 5000000, 15000000, 30000000, 50000000, 70000000, 85000000,
             95000000, 100000000)
_TIER_THRESHOLDS = (1001, 1501, 2001, 2501, 3001, 3501, 4001, 4501, 5001, 5501,
                    6001, 6501, 7001, 7501, 8001, 8501, 9001, 9501)


def _tier(ax_u16, r8_sx):
    if r8_sx < 501:
        return 0
    tier = 1
    for th in _TIER_THRESHOLDS:
        if ax_u16 >= th:
            tier += 1
        else:
            break
    return min(tier, 19)


def reputation_quote_fm24(home_rep_word, dl_byte, mask_mode0):
    mult = 1 if dl_byte == 0 else 50
    ax = (mult * (int(home_rep_word) & 0xFFFF)) & 0xFFFF
    r8 = sx16(ax)
    tier = _tier(ax, r8)
    rem = ax - 500 * (ax // 500) if r8 >= 0 else 0
    if sx16(rem) <= 0:
        rem = 0
    frac = f32(rem) / f32(500.0)
    B = REP_TABLE[tier] + int(f32(REP_TABLE[tier + 1] - REP_TABLE[tier]) * frac)
    B = max(500, B)
    return position_adjust_fm24(B, mask_mode0)


def reputation_quote_fm27(home_rep_word, dl_byte, mask_mode0):
    mult = 1 if dl_byte == 0 else 50
    ax = (mult * (int(home_rep_word) & 0xFFFF)) & 0xFFFF
    r8 = sx16(ax)
    tier = _tier(ax, r8)
    rem = ax - 500 * (ax // 500) if r8 >= 0 else 0
    if sx16(rem) <= 0:
        rem = 0
    frac = f32(rem) / f32(500.0)
    B = REP_TABLE[tier] + int(f32(REP_TABLE[tier + 1] - REP_TABLE[tier]) * frac)
    B = max(500, B)
    return position_adjust_fm27(B, mask_mode0)


# --------------------------------------------------------------------------
# League ladder interpolation: identical kernel in FM24 base @0x219775A.. and
# 16A4460-equiv. Ladder pointer is [league_obj+0x438] in FM24 (FM27 [entry+0x1A8]).
# tier19 and nxt<=cur both interpolate diff=trunc(cur*1.1)-cur (W5-25 correction).
def ladder_interp(eff_rep_word, ladder):
    ecx = sx16(eff_rep_word)
    if ladder is None:
        cur, nxt = 500, 2000
    else:
        edx = ecx if ecx >= 501 else 500
        tier_f = float(f32(sx16(edx)) / f32(500.0))
        tier = int(tier_f) if tier_f >= 0 else int(tier_f) - 1
        tier = min(max(tier, 0), 19)
        cur = int(ladder[tier])
        if tier < 19 and int(ladder[tier + 1]) > cur:
            nxt = int(ladder[tier + 1])
        else:
            nxt = trunc_f32_mul(cur, 1.10)
    rem = ecx - 500 * int(ecx / 500) if ecx != 0 else 0
    if rem <= 0:
        rem = 0
    frac = f32(rem) / f32(500.0)
    val = cur + int(f32(nxt - cur) * frac)
    return val if val >= 501 else 500


def hurt_discount(amount, b50_1a2, b60_1a2):
    """+0x1AA (FM27) / +0x1A2 (FM24) byte discount. FM24 loads obj50 only when
    [ctx+0x30] is non-null (@0x2197E8F... same quirk as FM27)."""
    if b50_1a2 is None or b60_1a2 is None:
        return int(amount)
    b1, b2 = int(b50_1a2) & 0xFF, int(b60_1a2) & 0xFF
    m = b1 if sx8(b1) < sx8(b2) else b2
    if m == 0:
        return int(amount)
    pct = sx8(m) * -25
    pct = pct if pct >= -49 else -50
    return int(amount) - int(f32(-pct) / f32(100.0) * f32(amount))


# --------------------------------------------------------------------------
# FM24 base effective reputation @0x219773D: SIMPLIFIED vs FM27.
#   ecx = byte[player+0x265]*50; if sx16(home) > sx16(ecx) ecx=eax(home dword, sx later)
#   if (flags&2)==0 ecx=eax   =>  eff = home                      (flags&2==0)
#                                eff = max(home, byte265*50)      (flags&2!=0, word cmp)
# FM27 additionally: (flags&2==0) singleton vt+0x28 ? home*50 : home; and a star
# formula branch (byte+0x1EE&0x40, min(PA,trunc(CA*1.05)), clamp200*50). BOTH absent
# in FM24: no 1.05 float op and no CA/PA reads in 0x2197620 [L3].
def effective_rep_fm24(home_rep_word, byte_265, flags_edx):
    home = sx16(home_rep_word)
    if int(flags_edx) & 2 == 0:
        return home & 0xFFFF
    cand = (int(byte_265) & 0xFF) * 50
    return home if home > sx16(cand) else (cand & 0xFFFF)


# --------------------------------------------------------------------------
# 1686290-equiv FM24 0x21AA9D0: DOB/age discount. Lookup vt+0x198 (FM27 +0x130),
# pos0 vt+0x328 (FM27 +0x348), world word[player+0x1FE] (FM27 +0x262), mask 0x39.
# Jump table FM24 @0x5A50858 = (27,28,28,27,27,28); reachable entries (mask bits
# {0,3,4,5}) are 27,27,27,28 == FM27 reachable. Dead entries [1],[2]: FM24 28,28
# vs FM27 0,0 (unreachable under mask 0x39 in both) [L3].
JUMP_TABLE_6290_FM24 = (27, 28, 28, 27, 27, 28)
JUMP_TABLE_6290_FM27 = (27, 0, 0, 27, 27, 28)


def _normalize_date_add(year, counter):
    year = i32(year); counter = i32(counter)
    for _ in range(100000):
        eax = year & 0xFFFF
        ecx = u32(eax * 0x47AF) >> 16
        edx = i32(year - ecx) & 0xFFFF
        edx = (edx >> 1) + ecx
        edx >>= 4
        ecx25 = (edx * 5) & 0xFFFF
        edx25 = (ecx25 * 5) & 0xFFFF
        mask = 15 if edx25 == eax else 3
        edx_s = sx16(counter)
        if (mask & eax) == 0:
            if edx_s < 366:
                break
            counter = i32(counter - 366); year = i32(year + 1)
        else:
            if edx_s >= 365:
                counter = i32(counter - 365); year = i32(year + 1)
            else:
                break
    return year, (counter + 1) & 0x1FF


def _c2_ladder(arg5, arg6):
    a5, a6 = int(arg5) & 0xFF, int(arg6) & 0xFF
    if a5 == 0x14:
        return 0x19
    if a6 == 0x14:
        return 0x1B
    if sx8(a5) > 0x11:
        return 0x1A
    if sx8(a6) > 0x11:
        return 0x1C
    if sx8(a5) > 0x0E:
        return 0x1B
    return 0x1D + (1 if sx8(a6) < 0x0F else 0)


def f_1686290_fm24(V, *, lookup_r15, pos0_al, world_word, vt3d8_al, r8d,
                   r9d, arg5_byte, arg6_byte, dob_packed, cur_doy, cur_year):
    L = int(lookup_r15) & 0xFF
    ebp_cat = L if sx8(pos0_al) < 15 else (L - 2) & 0xFF
    a = (int(r9d) - 2) & 0xFF
    if a < 6 and (0x39 >> a) & 1:
        C2 = JUMP_TABLE_6290_FM24[a]
    elif sx16(world_word) >= 0x1F40:
        if sx8(vt3d8_al) > 0x0E:
            C2 = 0x1F
        else:
            C2 = 0x1E
            if (int(r9d) & 0xFF) >= 8:
                C2 = _c2_ladder(arg5_byte, arg6_byte)
    else:
        C2 = 0x1E
        if (int(r9d) & 0xFF) >= 8:
            C2 = _c2_ladder(arg5_byte, arg6_byte)
    if sx8(ebp_cat) >= 0x23:
        frac = 0.45 if (int(r8d) & 0xFF) != 0 else 0.9
        return int(V) - int(f32(V) * f32(frac))
    if C2 > sx8(ebp_cat):
        return int(V)
    dob_doy, dob_year = unpack_packed(dob_packed)
    year, comp_doy = _normalize_date_add(dob_year, i32(C2 * 366 + dob_doy - 1))
    if sx8(pos0_al) >= 15:
        counter = (comp_doy & 0xFFFF) + 0x2D9
        year, comp_doy = _normalize_date_add(year, counter)
    days = date_diff_365(comp_doy, year & 0xFFFF, int(cur_doy), int(cur_year) & 0xFFFF)
    if days <= 0:
        return int(V)
    ecx = days if days < 1825 else 1825
    frac = float(f32(ecx) / f32(1825.0))
    frac = min(max(frac, 0.10000000149011612), 0.8999999761581421)
    if int(r8d) & 0xFF:
        frac = float(f32(frac) * f32(0.5))
    return int(V) - int(f32(V) * f32(frac))


# --------------------------------------------------------------------------
# 1686560-equiv FM24 0x21AACA0: expiry reduction. Floats/thresholds identical
# EXCEPT fast-path value gate: FM27 V>=70,000,000 (cmp 0x42C1D80) -> FM24
# V>=40,000,000 (cmp eax,0x2625A00 @0x21AAEA1) [L3]. Rep gates keep the same
# effective boundaries: fast path world<=7000 (FM27 rep<7001), +0.2 at rep>=7000,
# Block-G league>6999 (0x1B57). Contract byte odd test at [contract+0x20]&1
# (FM27 [contract+0x28]&1).
def f_1686560_fm24(V, *, packed_arg8, cur_packed, contract_present=True,
                   contract_vt88_code=5, contract_vtD0_al=0, contract_byte20=0,
                   contract_date_e8=None, contract_direct48_4a=None,
                   world_word=0, scan_suppress=False, g_to_H=False,
                   fast_value_threshold=40_000_000):
    V = int(V)
    if not contract_present:
        return V
    if int(contract_vt88_code) & 0xFF != 5 and int(contract_vt88_code) & 0xFF == 0:
        pass  # FM24 gate is cmp al,5 (see verify); vt88==5 is the empty-code exit in callers
    if int(contract_vtD0_al) & 0xFF == 3:
        return V
    if scan_suppress:
        return V
    eff = int(packed_arg8)
    if eff & 0xFFFF01FF == 0x076C0001:
        eff = int(cur_packed)
    eff_doy, eff_year = unpack_packed(eff)
    if contract_date_e8 is None:
        contract_date_e8 = (2, 1900)
    cdoy, cyear = int(contract_date_e8[0]) & 0x1FF, int(contract_date_e8[1]) & 0xFFFF
    if cdoy == 2 and cyear == 0x76C:
        ecx_days = 0
    else:
        if contract_direct48_4a is not None:
            ddoy, dyear = int(contract_direct48_4a[0]) & 0x1FF, int(contract_direct48_4a[1]) & 0xFFFF
            if dyear == 0x76C and ddoy == 1:
                return V
        days = date_diff_365(eff_doy, eff_year, cdoy, cyear)
        days_capped = days if days < 30000 else 30000
        if sx16(days_capped) > 0x257:
            return V
        ecx_days = sx16(days_capped)
    rep = sx16(world_word)
    if cdoy == 2 and cyear == 0x76C:
        ecx_days = 0
    r8b = (1 if V >= fast_value_threshold else 0) & (int(contract_byte20) & 0xFF)
    r9b = (1 if rep <= 7000 else 0) & r8b
    if r9b == 1:
        frac = clamp01(f32(ecx_days) / f32(600.0))
        return V - int(f32(V) * f32(1.0 - frac))
    if ecx_days > 0x1C1:
        return V
    frac = float(f32(ecx_days) / f32(450.0))
    if rep >= 0x1B58:
        frac = float(f32(frac) + f32(0.20000000298023224))
    frac = min(max(frac, 0.009999999776482582), 1.0)
    amt = int(f32(V) * f32(1.0 - frac))
    if g_to_H:
        amt15 = trunc_f32_mul(amt, 1.5)
        d9 = float(V) * 0.9
        amt = trunc_f32_mul(V, 0.8999999761581421) if (float(amt) < d9 and d9 < float(amt15)) else amt15
    return max(V - amt, 0)


# --------------------------------------------------------------------------
# 1687620-equiv FM24 0x21ABBE0: category derivation + factor switch.
# CAT table @0x5A508C8 identical bytes [L3]. Jump switch @(cat-2), 9 entries,
# identical mapping special/0.7/1.0/special/special/0.9/1.0/1.1/1.2, default 0.5.
# Special: obj=[ctxB+0x58]?:[ctxB+0x50]; null or sx16(word[obj+0x180])>=110 -> 0.55
# else 0.9 (FM27 word+0x188). Additive tables identical values (see REPORT §8):
#   gate: f32(qword[obj+0x160])*0.85 > f32(qword[obj+0x168]) (FM27 +0x170/+0x178)
#   table2 (gate true):  al0..3 -0.1, al4 -0.2, al5 -0.3, al6 -0.3, al7 -0.35
#   table3 (gate false): al0..3 +0.1, al4 none, al5 -0.1, al6 -0.1, al7 -0.2
CAT_TABLE_1687620 = (10, 9, 8, 7, 7, 7, 6, 6, 5, 4, 4, 4, 3, 2, 8, 7, 7, 7, 7, 7, 5, 1)
ADD_TABLE2 = (-0.1, -0.1, -0.1, -0.1, -0.2, -0.3, -0.3, -0.35)
ADD_TABLE3 = (0.1, 0.1, 0.1, 0.1, None, -0.1, -0.1, -0.2)
JT7620_FM24_TARGETS = (0x21AC099, 0x21AC0CB, 0x21AC0E0, 0x21AC099, 0x21AC099,
                       0x21AC347, 0x21AC0E0, 0x21AC0F4, 0x21AC0FE)
JT7620_FM27_TARGETS = (0x1687ABA, 0x1687B11, 0x1687AE9, 0x1687ABA, 0x1687ABA,
                       0x1687AFD, 0x1687AE9, 0x1687AF3, 0x1687B07)


def _switch_factor_7620(cat, special_word):
    c = int(cat) & 0xFF
    if c == 3:
        return 0.699999988079071
    if c == 4 or c == 8:
        return 1.0
    if c == 7:
        return 0.8999999761581421
    if c == 9:
        return 1.100000023841858
    if c == 10:
        return 1.2000000476837158
    if c in (2, 5, 6):
        if special_word is None or sx16(special_word) >= 0x6E:
            return 0.550000011920929
        return 0.8999999761581421
    return 0.5


def f_1687620_fm24(V, *, initial_category=4, arg5_word=0, lookup_al=0,
                   vtF8_raw=None, patternA1_pass=True, vt30_1=0, patternA2_pass=True,
                   vt30_2=0, r15_present=True, vt120_bit0=0, patternA3_pass=True,
                   vt30_3=0, byte58_r15=0, contract_1af72c0=False,
                   contract_1af7440=0, byte5B_signed=0, q28_flags=0,
                   vector_found=False, special_word180=None, fa940_nonzero=False,
                   rdi_present_final=False, final_gate_enabled=False,
                   additive_al=0, xmm160_float=0.0, xmm168_float=0.0):
    """(Vnew, return_esi, sil) = FM24 1687620-equiv [L3 constants/switch; Pattern-A
    chain collapsed to pass params as in W5-25]. Return register is esi in FM24
    (ebx in FM27). Pattern-A resolver FM24 = 0x286BCA0 (x4, FM27 0x1254810 x4)."""
    ebx = int(initial_category)
    cat = ebx
    factor = None
    sil = None
    if patternA1_pass and int(vt30_1) == 0:
        if int(arg5_word) & 4:
            pass
        elif r15_present and patternA2_pass and int(vt30_2) == 0:
            if vtF8_raw is not None:
                idx = (int(vtF8_raw) - 1) & 0xFF
                cat = CAT_TABLE_1687620[idx] if idx <= 0x15 else 0
    lk = sx8(lookup_al)

    def b1(c):
        nonlocal factor, sil
        if not contract_1af72c0:
            return ('B2', c)
        c = c - (1 if (int(contract_1af7440) >= 30 and (c & 0xFF) >= 8) else 0)
        c &= 0xFF
        if lk < 0x16:
            if c == 4:
                return ('DIRECT', (c, 0.699999988079071, 3))
            return ('SWITCH', c)
        if (c - 3) & 0xFF < 2:
            return ('DIRECT', (c, 0.5, 1))
        return ('SWITCH', c)

    if (int(vt120_bit0) & 1) == 0:
        stage, payload = b1(cat)
    elif patternA3_pass and int(vt30_3) == 0:
        stage, payload = b1(cat)
    elif (int(byte58_r15) & 0xFF) == 0x0C:
        stage, payload = b1(cat)
    else:
        stage, payload = ('C', cat)
    if stage == 'DIRECT':
        cat, factor, sil = payload
    elif stage == 'B2':
        cat = payload
        if (ebx & 0xFF) == 7 and sx8(byte5B_signed) >= 0x50:
            cat = (cat + 1) & 0xFF
            stage = 'SWITCH'
        else:
            stage = 'D'
            if vector_found:
                if lk >= 0x1C:
                    cat = (cat + 2) & 0xFF
                    sil = 6
                    stage = 'SWITCH_SPECIAL' if cat > 6 else 'SWITCH'
                else:
                    cat = (cat + 1) & 0xFF
                    if cat <= 7:
                        stage = 'SWITCH'
                    else:
                        factor, sil, stage = 0.8999999761581421, 7, 'DONE'
            else:
                if (cat & 0xFF) <= 8 and (int(q28_flags) & 1) and fa940_nonzero:
                    cat = (cat - 2) & 0xFF
                    cat = cat if (cat & 0xFF) >= 7 else 6
                    ebx = cat
                if rdi_present_final:
                    if (cat & 0xFF) == 4:
                        pass
                    elif int(q28_flags) & 0x8000:
                        cat = cat if (cat & 0xFF) >= 8 else 7
                        ebx = cat
                stage = 'SWITCH'
    elif stage == 'C':
        cat = payload
        cat = (cat - (1 if (cat & 0xFF) >= 8 else 0)) & 0xFF
        cat = min(cat & 0xFF, 7)
        if contract_1af72c0 and int(contract_1af7440) >= 0x96 and lk >= 0x16 and (cat - 3) & 0xFF >= 2:
            cat = cat if (cat & 0xFF) >= 5 else 1
        if lk < 0x16:
            if cat == 4:
                factor, sil, stage = 0.699999988079071, 3, 'DONE'
            else:
                stage = 'SWITCH'
        elif (cat - 3) & 0xFF >= 2:
            stage = 'SWITCH'
        else:
            factor, sil, stage = 0.5, 1, 'DONE'
    if stage in ('SWITCH', 'SWITCH_SPECIAL'):
        factor = _switch_factor_7620(cat, special_word180)
        sil = cat & 0xFF
    if factor is None:
        factor = _switch_factor_7620(cat, special_word180)
        sil = cat & 0xFF
    if final_gate_enabled:
        al = int(additive_al)
        if not (0 <= al <= 7):
            raise ValueError('7620 additive index out of range')
        if float(f32(xmm160_float) * f32(0.85)) > float(f32(xmm168_float)):
            add = ADD_TABLE2[al]
        else:
            add = ADD_TABLE3[al]
        if add is not None:
            factor = float(f32(factor) + f32(add))
    Vnew = min(trunc_f32_mul(int(V), factor), CAP)
    return Vnew, int(ebx), int(sil if sil is not None else (cat & 0xFF))


# --------------------------------------------------------------------------
# 16881D0-equiv FM24 0x21ACB10: clause-date blend. Identical formula/masks to FM27
# (0x800E vtF8 set, 0x10014 suffix set, div500/div300, *1.15) with FM24 offsets:
# f244 [player+0x1E0], d250 [player+0x1EC], contract [player+desc8+0xA8] vt88==5 is
# the empty path (FM27 vt88==0), byte57-equiv [contract+0x4F]&8, suffix qword
# [contract+0x20]&0x40000000000, direct date words [contract+0x40/+0x42].
def f_16881d0_fm24(V, *, f1e0, d1ec_packed, cur_doy, cur_year,
                   contract_present=False, vt120_bit0=0, byte4f_and8=0,
                   vtF8_al=1, suffix_q28_mask=True, vtD0_al=0,
                   contract_date_e8=None, contract_direct40_42=None):
    V = int(V)
    ebx = i32(f1e0)
    r14d = int(d1ec_packed) & 0xFFFFFFFF
    if ebx > 0:
        valid = True
        if r14d <= 0x76CFFFF:
            year_bad = ((r14d & 0x7FF0000) != 0x76C0000)
            doy_zero = ((r14d & 0x1FE) == 0)
            valid = not (year_bad or doy_zero)
        if valid and float(ebx) > float(V):
            d_doy, d_year = unpack_packed(r14d)
            days = date_diff_365(d_doy, d_year, int(cur_doy), int(cur_year))
            if days >= 0:
                alt = bool(contract_present and ((int(vt120_bit0) & 1) or (int(byte4f_and8) & 8)))
                if contract_present and not alt:
                    al = int(vtF8_al) & 0xFF
                    if al > 15 or not ((0x800E >> al) & 1):
                        alt = True
                if not alt:
                    if days <= 0x1F3:
                        frac = clamp01(f32(days) / f32(500.0))
                        base2 = float(ebx) * 2.0
                        delta = int(f32(int(f32(base2 - float(V)))) * f32(frac))
                        V = int(base2 - delta)
                else:
                    if days <= 0x12B:
                        frac = clamp01(f32(days) / f32(300.0))
                        delta = int(f32(int(f32(float(ebx) - float(V)))) * f32(frac))
                        V = int(float(ebx) - delta)
        if contract_present and ebx > 0 and suffix_q28_mask:
            al = int(vtD0_al) & 0xFF
            if al > 16 or not ((0x10014 >> al) & 1):
                apply115 = False
                if contract_date_e8 is not None:
                    edoy, eyear = int(contract_date_e8[0]) & 0x1FF, int(contract_date_e8[1]) & 0xFFFF
                    if edoy == 2 and eyear == 0x76C:
                        apply115 = False
                if contract_direct40_42 is not None:
                    ddoy, dyear = int(contract_direct40_42[0]) & 0x1FF, int(contract_direct40_42[1]) & 0xFFFF
                    if dyear == 0x76C and ddoy == 1:
                        apply115 = True
                if not apply115 and contract_date_e8 is not None:
                    edoy, eyear = int(contract_date_e8[0]) & 0x1FF, int(contract_date_e8[1]) & 0xFFFF
                    d2 = date_diff_365(int(cur_doy), int(cur_year), edoy, eyear)
                    d2c = d2 if d2 < 30000 else 30000
                    if sx16(d2c) >= 0x16D:
                        apply115 = True
                if apply115:
                    V = max(V, trunc_f32_mul(ebx, 1.149999976158142))
    return V


# --------------------------------------------------------------------------
# 1688520-equiv FM24 0x21ACE00: category factor + dampener.
# Same factor values as FM27 tables A-D + singles, but FM24 loads them as direct
# rip movss constants in branches (no indexed table loads) [L3 constants].
# Gates: contract [player+desc8+0xA8] null or vt88==5 -> no write; stack arg5 byte
# nonzero -> no write; container scan (contract+0x28 vector, records word+6==0x76C,
# word+4&0x1FF==1, word+0x16==0x2A3) -> no write. Dampener calls 0x2343F30/0x2344200
# (FM27 0x1AF72C0/0x1AF7440): val>=101 -> damp=min(val-100,200).
# r13 = sx8 byte[ctx+0x16B] (same offset), dl = byte[[ctx+0x150]+0x3C] (FM27 +0x34).
TBL_A = (1.0, 1.2000000476837158)
TBL_B = (0.8999999761581421, 1.100000023841858)
TBL_C = (1.100000023841858, 1.3000000715255737)
TBL_D = (1.0499999523162842, 1.25)
SINGLE = {'A': 1.2999999523162842, 'B': 1.2000000476837158,
          'C': 1.4000000953674316, 'D': 1.3499999046325684}


def _tbl_factor(table, single, dl):
    dl = int(dl) & 0xFF
    if dl == 1:
        return single
    return table[1 if dl == 2 else 0]


def f_1688520_fm24(V, *, subobj_present=True, arg5_byte=0, vt88_is5=False,
                   dampener_on=False, dampener_val=0,
                   list_flag=False, container_scan_match=False,
                   ctx_byte16B=0, category_bpl=4, inner_byte3c=0,
                   vt78_first=0, vt78_second=0, bonus_r15b=0,
                   bonus_ebp=0, bonus_eax=0):
    if not subobj_present or vt88_is5:
        return int(V)
    if int(arg5_byte) & 0xFF != 0:
        return int(V)
    if container_scan_match:
        return int(V)
    damp = min(int(dampener_val) - 100, 0xC8) if (dampener_on and int(dampener_val) >= 0x65) else 0
    r13 = int(ctx_byte16B) & 0xFF
    bpl = int(category_bpl) & 0xFF
    dl = int(inner_byte3c) & 0xFF
    bitset = bpl <= 10 and ((0x6F >> bpl) & 1) == 1
    r12b = 1 if list_flag else 0
    factor = 1.0
    if r13 > 1:
        if r13 == 0xFF:
            if bpl <= 10:
                if bitset:
                    factor = 0.800000011920929
                elif r12b:
                    factor = 0.8999999761581421
                else:
                    factor = _tbl_factor(TBL_B, SINGLE['B'], dl)
        elif r13 == 0xFE:
            factor = 0.5
        elif r13 == 2:
            if bpl <= 10:
                if bitset:
                    factor = 0.800000011920929
                elif r12b:
                    factor = 1.100000023841858
                else:
                    factor = _tbl_factor(TBL_C, SINGLE['C'], dl)
    elif r13 == 1:
        if bpl <= 10:
            if bitset:
                factor = 0.8999999761581421
            elif r12b:
                factor = 1.0499999523162842
            else:
                factor = _tbl_factor(TBL_D, SINGLE['D'], dl)
    elif r13 == 0:
        if (bpl - 7) & 0xFF < 4 or bpl == 4:
            if not r12b:
                factor = _tbl_factor(TBL_A, SINGLE['A'], dl)
    forced = (int(vt78_first) & 0xFF) == 1 or (int(vt78_second) & 0xFF) == 2
    if forced:
        factor_apply = 0.5
    else:
        if sx8(r13) > 0 and (int(bonus_r15b) & 0xFF) == 1:
            factor = float(f32(factor) + f32(0.25))
            if dl == 1:
                ebp_d, eax_d = float(bonus_ebp), float(bonus_eax)
                if ebp_d >= eax_d * 1.05:
                    factor = float(f32(factor) + f32(0.5))
                elif not (ebp_d < eax_d * 1.03):
                    factor = float(f32(factor) + f32(0.25))
        factor_apply = max(float(f32(factor)), 0.5)
    new = trunc_f32_mul(int(V), factor_apply)
    if damp != 0:
        delta = new - int(V)
        if delta > 0:
            scale = float(f32(damp) / f32(-200.0) + f32(1.0))
            new = int(V) + int(f32(delta) * f32(scale))
        else:
            new = int(V)
    return min(int(new), CAP)


# --------------------------------------------------------------------------
# 16A4460-equiv FM24 0x21C53E0: category rebuild (max semantics). Float ops are
# 14/14 identical values to FM27; jump table 44 entries @0x21C6000 with distinct
# indices {0,6,12,28,29,34,36,37,43} == FM27 @0x4E8BE44 [L3]. Formula copied from
# W5-25 with FM24 field offsets (CA+0x200, PA+0x202, f244+0x1E0 [L3]).
def _jump_adj_4460(dispatch_id, ctx_id):
    dispatch_id = int(dispatch_id) & 0xFFFFFFFF
    ctx_id = int(ctx_id)
    idx = (dispatch_id - 759) & 0xFFFFFFFF
    if idx > 43:
        return -5 if dispatch_id == 0x03B213CF else 0
    if dispatch_id in (759, 795, 802):
        return -5
    if dispatch_id == 765:
        return 5
    if dispatch_id == 771:
        t = (ctx_id - 907) & 0xFFFFFFFF
        return 7 if (t & 0xFFFFFFF7) == 0 else 2
    if dispatch_id == 787:
        return 2
    if dispatch_id == 788:
        t = (ctx_id - 1478) & 0xFFFFFFFF
        if t > 11:
            return -7
        return 5 if (0xA01 >> t) & 1 else -7
    if dispatch_id == 793:
        t = (ctx_id - 1569) & 0xFFFFFFFF
        return 1 if t < 2 else -7
    if dispatch_id == 796:
        if ctx_id == 0x6AC:
            return 5
        return 5 if ctx_id == 0x6C8 else 0
    return 0


def _scan_cat5(entries):
    for e in entries:
        if int(e.get('word6', 0)) & 0xFFFF != 0x76C:
            continue
        if (int(e.get('word4', 0)) & 0x1FF) != 1:
            continue
        b18 = int(e.get('byte18', 0)) & 0xFF
        if sx8(b18) < -2:
            continue
        if e.get('call10f05c0', False):
            continue
        b19 = int(e.get('byte19', 0)) & 0xFF
        cl = 1 if ((b19 - 0x15) & 0xFF) >= 0xFE else 0
        dl = 1 if sx8(b18) < 3 else 0
        if dl or cl:
            continue
        if b19 in (8, 0x25):
            continue
        idx = int(e.get('word14', 0)) & 0xFFFF
        if idx <= 60 and ((0x1000048000040004 >> idx) & 1):
            return 'found'
        if ((idx - 238) & 0xFFFFFFFF) < 3:
            return 'found'
        return 'found_exhausted'
    return 'not_found'


def _cat5_days(contract_date_e8, contract_direct40_42, cur_doy, cur_year):
    if contract_date_e8 is not None:
        edoy, eyear = int(contract_date_e8[0]) & 0x1FF, int(contract_date_e8[1]) & 0xFFFF
        if edoy == 2 and eyear == 0x76C:
            return 0
    if contract_direct40_42 is not None:
        ddoy, dyear = int(contract_direct40_42[0]) & 0x1FF, int(contract_direct40_42[1]) & 0xFFFF
        if dyear == 0x76C and ddoy == 1:
            return 1825
    if contract_date_e8 is None:
        return 0
    edoy, eyear = int(contract_date_e8[0]) & 0x1FF, int(contract_date_e8[1]) & 0xFFFF
    days = date_diff_365(int(cur_doy), int(cur_year), edoy, eyear)
    return days if days < 30000 else 30000


def f_16a4460_fm24(V, *, ca_word, pa_word, world_word, f1e0,
                   lookup1_al, lookup_desc_al=None, league_rep_A8=1500,
                   ctx_byte16B=1, r13_present=False, special_word180=200,
                   arg7_sil=1, pa_eff=None, singleton_float=2.0,
                   subobjB_doy=1, subobjB_year=1900, cur_doy=243, cur_year=2026,
                   cur_is_sentinel=False, mutable_year_word=2026,
                   category_arg5=3, ctx_id_C=0, ctxD8_id=0, ctx_byteB9=0,
                   jump_adj_enabled=False, player110_wordC=100,
                   player110_wordA=50, ctx_28076c0=False,
                   entry_A8_word=None, bl_flag=False,
                   stack28_arg6=1, contract_S_present=False, contract_vt88_is5=False,
                   contract_1af72c0=False, contract_1af7440=0, contract_vt120_al=0,
                   contract_date_e8=None, contract_direct40_42=None,
                   contract_q28_and1=0, scan_entries=None,
                   cat3_199d730_success=False, cat3_rbx_nonzero=False,
                   ladder=None, ladder_guard_pass=True,
                   b50_1a2=None, b60_1a2=None):
    """void 16A4460-equiv(player, ctxB, ctxC, &V, cat, stack28, stack30) [L3]."""
    if sx8(lookup1_al) > 0x18:
        return int(V)
    edx_rep = sx16(league_rep_A8)
    factor = float(f32(10001 - edx_rep) / f32(10000.0) + f32(1.0))
    ebp = int(f32(edx_rep) * f32(factor))
    if sx8(ctx_byte16B) < 0:
        ebp = int(float(sx16(ebp)) * 0.9)
    elif r13_present and sx16(special_word180) <= 0x96:
        if lookup_desc_al is None:
            lookup_desc_al = lookup1_al
        if sx8(lookup_desc_al) <= 0x14:
            ebp = int(float(sx16(ebp)) * 0.8)
    if int(arg7_sil) & 0xFF:
        r15d = int(pa_eff if pa_eff is not None else pa_word) & 0xFFFF
    else:
        r15d = int(pa_word) & 0xFFFF
    bx = sx16((int(r15d) - int(ca_word)) & 0xFFFF)
    esi = sx16(r15d)
    if esi >= 0x96 and float(singleton_float) <= 0.9:
        xmm0 = float(f32(singleton_float) + f32(0.1))
        xmm2 = float(f32(xmm0) + f32((f32(1.0) - f32(xmm0)) / f32(1.5)))
        if xmm2 <= 1.0:
            eax = trunc_f32_mul(esi, float(f32(2.0) - f32(xmm2)))
            r15d = eax if sx16(eax) < 0xB4 else 0xB4
    rep_product = ebp
    if cur_is_sentinel:
        y = int(mutable_year_word) & 0xFFFF
        if y >= 0x7EB:
            y = 0x7EA
        t = 15 if ((y * 0x5C29) & 0xFFFF) < 0xA3E else 3
        t &= y
        bp_doy = 0xB6 + (1 if t == 0 else 0)
        esi_days = 365 * (y - int(subobjB_year))
        doy_term = bp_doy - (int(subobjB_doy) & 0x1FF)
    else:
        esi_days = 365 * (int(cur_year) - int(subobjB_year))
        doy_term = int(cur_doy) - (int(subobjB_doy) & 0x1FF)
    eff_rep = int(r15d)
    cat = int(category_arg5) & 0xFF
    if cat >= 8:
        r12d = 45 + 5 * (1 if sx16(world_word) >= 0x1388 else 0)
    else:
        r12d = 0x2D
        if cat != 7:
            if float(sx16(ca_word)) * 0.1 <= float(bx):
                al = int(lookup1_al) & 0xFF
                if al <= 15:
                    r12d = 0x28 if i32(f1e0) == -1 else 0x2D ^ (1 if al < 0x13 else 0)
                elif al == 0x10:
                    r12d = 0x29 if i32(f1e0) == -1 else 0x2D ^ (1 if al < 0x13 else 0)
                elif al == 17:
                    r12d = 0x2A
                    if i32(f1e0) != -1:
                        r12d = 0x2D ^ (1 if al < 0x13 else 0)
                else:
                    r12d = 0x2D ^ (1 if al < 0x13 else 0)
            else:
                r12d = 0x27
    ea = i32(f1e0)
    if ea >= 0xB71B01:
        r12d += (((ea - 0xB71B00) & 0xFFFFFFFF) * 0x431BDE83) >> 52
    if jump_adj_enabled and int(ctx_byteB9) == 0:
        ecx_adj = _jump_adj_4460(ctxD8_id, ctx_id_C)
        esi_total = esi_days + sx16(doy_term)
        edx_half = (ecx_adj & 0xFFFFFFFF) >> 1
        eax_adj = 0
        if esi_total >= 0x12C:
            eax_adj = edx_half if edx_half < 0x80000000 else edx_half - 0x100000000
        if ecx_adj <= 0:
            eax_adj = ecx_adj
        if esi_total >= 0x1F5:
            eax_adj = ecx_adj
        r12d += eax_adj
    r13d = r12d + 4 if (ctx_28076c0 and int(player110_wordC) >= 100 and not bl_flag) else r12d
    if entry_A8_word is not None and sx16(entry_A8_word) >= 0x1F40:
        eax2 = r13d + 4
        if sx16(world_word) < 0x1388:
            eax2 = r13d
        if int(player110_wordC) < 0x32:
            eax2 = r13d
        r13d = eax2
    eax_pen = 0 if bl_flag else sx16(player110_wordA)
    if eax_pen <= 0x31 and sx16(world_word) <= 0x1387:
        r13d -= (((50 - eax_pen) & 0xFFFFFFFF) * 0xCCCCD) >> 20
    r12d = int(eff_rep)
    multiply = True
    if cat == 4:
        if int(stack28_arg6) & 0xFF and contract_S_present and not contract_vt88_is5 and contract_1af72c0:
            v44 = int(contract_1af7440)
            if v44 >= 100:
                r13d -= 8
            elif v44 > 49:
                r13d -= 6
            elif int(contract_vt120_al) & 8:
                r13d -= 6
            else:
                r13d -= 4
    elif cat == 3:
        if int(stack28_arg6) & 0xFF and contract_S_present and not contract_vt88_is5:
            if cat3_199d730_success and cat3_rbx_nonzero:
                r12d = int(r13d) * int(eff_rep)
            else:
                r12d = 0x23 * int(eff_rep)
        else:
            r12d = 0x23 * int(eff_rep)
        multiply = False
    elif cat < 5:
        multiply = False
    else:
        if int(stack28_arg6) & 0xFF and contract_S_present and not contract_vt88_is5:
            ecx_days = _cat5_days(contract_date_e8, contract_direct40_42, cur_doy, cur_year)
            scan = _scan_cat5(scan_entries or [])
            if scan == 'found':
                pass
            elif scan == 'found_exhausted':
                r13d -= (1 if contract_1af72c0 else 0)
            else:
                eaxd = sx16(ecx_days)
                if eaxd > 400:
                    r13d -= (1 if (eaxd < 401 and cat < 8) else 0)
                elif int(contract_q28_and1) & 1:
                    r13d -= 2
                elif eaxd <= 200:
                    r13d -= 2
                else:
                    r13d -= (1 if (eaxd < 401 and cat < 8) else 0)
        if (int(lookup1_al) & 0xFF) == 0x18:
            r13d -= 5
    if multiply:
        r12d = int(eff_rep) * int(r13d)
    if sx16(rep_product) < sx16(r12d):
        r12d = int(rep_product)
    r8_in = int(r12d) if sx16(r12d) < 0x2710 else 0x2710
    cand = ladder_interp(r8_in, ladder) if ladder_guard_pass else 0
    cand = hurt_discount(cand, b50_1a2, b60_1a2)
    return min(max(int(V), int(cand)), CAP)


# --------------------------------------------------------------------------
# 16AA690-equiv FM24 0x21BC650: Australian shortcut, MEN-ONLY.
# Differences vs FM27 [L3]: (1) no women's league immediate anywhere in FM24
# (0x77378F8F raw count 0 in .sdata); only 0x1FBC1 (x4 cmp sites) + 0x59B (x1).
# (2) Block1 (ctx vector first element) is MANDATORY men match when globals
# (byte[0x6435261]!=0 and byte[0x6435283]==0) hold, else -1 immediately; FM27
# globals failure skips veto and falls to the 0x59B gate.
# (3) Block1 flag test: byte[obj+0x47E]&0x80 SET -> -1 (jne); Block2 (resolved
# entry, optional, same globals): flag CLEAR -> -1 (je). Polarity differs per block.
# (4) 0x59B nation gate identical (sel +0x170/+0xD8 by byte[entry+0x2F]).
# (5) desc4 subobj vt+0x400 (FM27 +0x3B8), vt+0x88==5 -> -1, then 0x234A420 x2
# (FM27 0x1AFCAE0) with trunc_div2. Resolved entry via resolver 0x212FD60.
LEAGUE_A_MEN = 0x1FBC1
NATION_AUSTRALIA = 0x59B


def f_16aa690_fm24(*, ctx_present=True, ctx_vector_nonempty=True, first_elem_present=True,
                   global_5261=0, global_5283=0,
                   blk1_ptr30_present=False, blk1_ptr50_present=False, blk1_ptr58_present=False,
                   blk1_id50=0, blk1_id58=0, blk1_flag80_set=False,
                   resolved_present=True,
                   blk2_ptr30_present=False, blk2_ptr50_present=False, blk2_ptr58_present=False,
                   blk2_id50=0, blk2_id58=0, blk2_flag80_set=False,
                   final_obj_id=None, obj400_present=False, obj_vt88_al=0,
                   func234_first=0, func234_second=0):
    if not ctx_present or not ctx_vector_nonempty or not first_elem_present:
        return -1
    if int(global_5261) == 0 or int(global_5283) != 0:
        return -1
    # Block1 mandatory men match on ctx first-element entry (50, fallback 58)
    matched = False
    if blk1_ptr30_present and blk1_ptr50_present and int(blk1_id50) == LEAGUE_A_MEN:
        matched = True
    else:
        eff_id = int(blk1_id58) if blk1_ptr58_present else int(blk1_id50)
        eff_present = blk1_ptr58_present or blk1_ptr50_present
        if eff_present and eff_id == LEAGUE_A_MEN:
            matched = True
    if not matched:
        return -1
    if blk1_flag80_set:
        return -1
    if not resolved_present:
        return -1
    # Block2 optional (same globals): men match + flag80 CLEAR -> -1; else pass
    if int(global_5261) != 0 and int(global_5283) == 0:
        matched2 = False
        if blk2_ptr30_present and blk2_ptr50_present and int(blk2_id50) == LEAGUE_A_MEN:
            matched2 = True
        else:
            eff_id = int(blk2_id58) if blk2_ptr58_present else int(blk2_id50)
            eff_present = blk2_ptr58_present or blk2_ptr50_present
            if eff_present and eff_id == LEAGUE_A_MEN:
                matched2 = True
        if matched2 and not blk2_flag80_set:
            return -1
    if not blk2_ptr30_present:
        return -1
    if final_obj_id is None or int(final_obj_id) != NATION_AUSTRALIA:
        return -1
    if not obj400_present:
        return -1
    if int(obj_vt88_al) & 0xFF == 5:
        return -1
    if i32(func234_first) < 0:
        return -1
    return trunc_div2(func234_second)


# --------------------------------------------------------------------------
# 16880C0-equiv FM24 0x21ACA20: league-mask stage. Gate: id=[ctx+0xD8]+0xC in
# [0x2FC, +38] and mask 0x40000010A1 bit SET -> no write (FM27 same polarity).
# Then entry-match/byte+0x28 gates, al = call 0x28D2AC0(entry30,0,0) low byte;
# al<=0 (signed) -> no write (FM27: sx8 record byte+C <50 -> no write; FM24 callee
# semantics [待进一步动态验证]). esi = trunc(V*al/85) (magic 0x51EB851F sar37).
# al>=85 (unsigned byte cmp): V+=esi; else V+=trunc(esi*0.10f)  [FM27: *0.25].
def _div85_trunc(n):
    n = int(n)
    q = abs(n) // 85
    return q if n >= 0 else -q


def f_16880c0_fm24(V, *, league_masked_out=False, entry_match=True, al=0,
                   byte28_gates_pass=True):
    if league_masked_out or not entry_match or not byte28_gates_pass:
        return int(V)
    al_b = int(al) & 0xFF
    if sx8(al_b) <= 0:
        return int(V)
    esi = _div85_trunc(int(V) * al_b)
    if al_b >= 0x55:
        add = esi
    else:
        add = trunc_f32_mul(esi, 0.10)
    return min(int(V) + add, CAP)


def f_16880c0_fm27(V, *, league_masked_out=False, entry_match=True, al_sx8=0,
                   byte28_gates_pass=True):
    if league_masked_out or not entry_match or not byte28_gates_pass:
        return int(V)
    if sx8(al_sx8) < 0x32:
        return int(V)
    esi = _div85_trunc(int(V) * sx8(al_sx8))
    add = esi if (int(al_sx8) & 0xFF) >= 0x55 else trunc_f32_mul(esi, 0.25)
    return min(int(V) + add, CAP)


# --------------------------------------------------------------------------
# Sentinel 300M direct gate: mechanism A identical in FM24 main @0x21959B6..
# Gate: (flags&0x24)==0 (bpl=r9d low byte in FM24; ebx=r9d in FM27) AND
# sx8(lookup)>=21 (vt+0x198 FM24 / +0x130 FM27, descriptor @0x5A4C04C) AND
# sx8(pos0)>=15 (vt+0x328 FM24 / +0x348 FM27) AND sx16(func)<=2
# (0x28D2610 FM24 / 0x11D1340 FM27). Diag packed code 40 present in both.
def sentinel_300m_direct_fm24(flags_r9d, lookup_byte, pos0_byte, func_ax):
    return ((int(flags_r9d) & 0x24) == 0 and sx8(lookup_byte) >= 21
            and sx8(pos0_byte) >= 15 and sx16(func_ax) <= 2)


def final_cap_floor(value):
    v = i32(value)
    return 0 if v < 1000 else min(v, CAP)


# Cache helper FM24 0x21A5F80 (raw): if byte[0x6435290]!=0 and byte[0x6435283]!=0
# tail-jmp base(player,1,0,0x076C0001); else team[+0x130] ? [player+0x1D0] : 0.
# FM27 main inlines the equivalent (global==1 -> base, else team?[+0x234]:0) at
# both diag44 sites; FM24 factors it into this helper (called x2 in main).
def cache_helper_fm24(has_team130, value_1d0, global_5290=0, global_5283=0,
                      base_result=None):
    if int(global_5290) != 0 and int(global_5283) != 0:
        if base_result is None:
            raise ValueError('cache helper global path needs base() result')
        return i32(base_result)
    return i32(value_1d0) if has_team130 else 0


# --------------------------------------------------------------------------
# FM24 float-stage inventories: (func, insn_rva, mnemonic, target_rva, value).
# Re-derived independently in verify_w5_30.py from bin/fm24/fm.exe bytes.
FLOAT_STAGES_FM24 = [
    # main 0x21953E0 (18)
    (0x2195edd, 'movss', 0x583f3d0, 1.0499999523162842),
    (0x219613a, 'mulss', 0x55829fc, 0.5),
    (0x219620f, 'mulss', 0x56844a0, 0.800000011920929),
    (0x219626b, 'mulss', 0x56844a0, 0.800000011920929),
    (0x2196397, 'mulss', 0x56844a0, 0.800000011920929),
    (0x2196552, 'mulss', 0x5643728, 0.8999999761581421),
    (0x21965ef, 'movss', 0x565294c, 0.949999988079071),
    (0x2196809, 'mulsd', 0x5a1e178, 1.25),
    (0x21968bf, 'mulsd', 0x5a1e178, 1.25),
    (0x2196954, 'mulss', 0x55a9f00, 0.75),
    (0x2196a20, 'mulss', 0x55a9f00, 0.75),
    (0x2196a36, 'mulss', 0x558dd60, 0.25),
    (0x2196a4c, 'mulss', 0x55829fc, 0.5),
    (0x2196f1f, 'mulsd', 0x5882668, 0.2),
    (0x2196f5f, 'mulsd', 0x5882668, 0.2),
    (0x21972b2, 'divss', 0x5582a00, 100.0),
    (0x21973b6, 'mulss', 0x56e0d50, 1.2000000476837158),
    (0x2197574, 'mulss', 0x5816c04, 1.25),
    # base 0x2197620 (21)
    (0x21977d4, 'divss', 0x567a3b8, 500.0),
    (0x21977eb, 'subss', 0x55a9824, 9.223372036854776e+18),
    (0x2197827, 'mulss', 0x564372c, 1.100000023841858),
    (0x2197881, 'divss', 0x567a3b8, 500.0),
    (0x2197917, 'mulss', 0x565294c, 0.949999988079071),
    (0x2197940, 'mulss', 0x56129bc, 0.8500000238418579),
    (0x219796d, 'mulss', 0x5643728, 0.8999999761581421),
    (0x219799b, 'mulsd', 0x558f2e8, 0.5),
    (0x21979ae, 'mulss', 0x55829fc, 0.5),
    (0x2197a3f, 'divss', 0x5582a00, 100.0),
    (0x2197b1e, 'mulsd', 0x558f2e0, 0.75),
    (0x2197c38, 'mulss', 0x55a9f00, 0.75),
    (0x2197c77, 'divss', 0x5663b90, 1000.0),
    (0x2197c7f, 'maxss', 0x565d80c, 0.009999999776482582),
    (0x2197c97, 'minss', 0x5582410, 1.0),
    (0x2197c9f, 'mulss', 0x55829fc, 0.5),
    (0x2197cec, 'divss', 0x5663b90, 1000.0),
    (0x2197cf4, 'maxss', 0x565d80c, 0.009999999776482582),
    (0x2197cfc, 'minss', 0x5582410, 1.0),
    (0x2197d14, 'mulss', 0x55829fc, 0.5),
    (0x2197e8c, 'mulss', 0x55a9880, 0.10000000149011612),
    # rep-quote 0x21AA640 (7)
    (0x21aa7d9, 'divss', 0x567a3b8, 500.0),
    (0x21aa83b, 'mulss', 0x565294c, 0.949999988079071),
    (0x21aa858, 'mulss', 0x56129bc, 0.8500000238418579),
    (0x21aa875, 'mulss', 0x5643728, 0.8999999761581421),
    (0x21aa8a3, 'mulsd', 0x558f2e8, 0.5),
    (0x21aa8b6, 'mulss', 0x55829fc, 0.5),
    (0x21aa8cf, 'mulss', 0x55a9f00, 0.75),
    # 1686290-equiv 0x21AA9D0 (6)
    (0x21aaaca, 'movss', 0x5643728, 0.8999999761581421),
    (0x21aac17, 'movss', 0x5761288, 0.44999998807907104),
    (0x21aac4f, 'divss', 0x5a4e8e4, 1825.0),
    (0x21aac57, 'maxss', 0x55a9880, 0.10000000149011612),
    (0x21aac5f, 'minss', 0x5643728, 0.8999999761581421),
    (0x21aac6c, 'mulss', 0x55829fc, 0.5),
    # 1686560-equiv 0x21AACA0 (10)
    (0x21aaec2, 'divss', 0x56b9180, 600.0),
    (0x21aaeca, 'maxss', 0x565d80c, 0.009999999776482582),
    (0x21aaed2, 'movss', 0x5582410, 1.0),
    (0x21aaf77, 'divss', 0x56d56d8, 450.0),
    (0x21aaf8a, 'addss', 0x567af2c, 0.20000000298023224),
    (0x21aaf92, 'maxss', 0x565d80c, 0.009999999776482582),
    (0x21aaf9a, 'movss', 0x5582410, 1.0),
    (0x21ab018, 'mulss', 0x55907b8, 1.5),
    (0x21ab02e, 'mulsd', 0x573f3a0, 0.9),
    (0x21ab048, 'mulss', 0x5643728, 0.8999999761581421),
    # 1687620-equiv 0x21ABBE0 (15)
    (0x21abea2, 'movss', 0x55829fc, 0.5),
    (0x21ac0b9, 'movss', 0x5810fa8, 0.550000011920929),
    (0x21ac0cb, 'movss', 0x5643730, 0.699999988079071),
    (0x21ac0e0, 'movss', 0x5582410, 1.0),
    (0x21ac0ea, 'movss', 0x55829fc, 0.5),
    (0x21ac0f4, 'movss', 0x564372c, 1.100000023841858),
    (0x21ac0fe, 'movss', 0x56e0d50, 1.2000000476837158),
    (0x21ac16a, 'movss', 0x5643728, 0.8999999761581421),
    (0x21ac347, 'movss', 0x5643728, 0.8999999761581421),
    (0x21ac502, 'mulss', 0x56129bc, 0.8500000238418579),
    (0x21ac526, 'addss', 0x5a139f0, -0.30000001192092896),
    (0x21ac534, 'addss', 0x55a9880, 0.10000000149011612),
    (0x21ac549, 'addss', 0x5879778, -0.10000000149011612),
    (0x21ac558, 'addss', 0x5593c2c, -0.20000000298023224),
    (0x21ac59e, 'addss', 0x57612a8, -0.3499999940395355),
    # 16881D0-equiv 0x21ACB10 (7)
    (0x21acc11, 'divss', 0x56868b8, 300.0),
    (0x21acc19, 'maxss', 0x565d80c, 0.009999999776482582),
    (0x21acc21, 'minss', 0x5582410, 1.0),
    (0x21acc5c, 'divss', 0x567a3b8, 500.0),
    (0x21acc64, 'maxss', 0x565d80c, 0.009999999776482582),
    (0x21acc6c, 'minss', 0x5582410, 1.0),
    (0x21acdd5, 'mulss', 0x5817238, 1.149999976158142),
    # 1688520-equiv 0x21ACE00 (23)
    (0x21acfec, 'movss', 0x5582410, 1.0),
    (0x21ad011, 'movss', 0x55829fc, 0.5),
    (0x21ad03a, 'movss', 0x5643728, 0.8999999761581421),
    (0x21ad05a, 'movss', 0x564372c, 1.100000023841858),
    (0x21ad08d, 'movss', 0x56e0d50, 1.2000000476837158),
    (0x21ad0af, 'movss', 0x5643728, 0.8999999761581421),
    (0x21ad0d1, 'movss', 0x56844a0, 0.800000011920929),
    (0x21ad0e7, 'movss', 0x55829fc, 0.5),
    (0x21ad11b, 'addss', 0x558dd60, 0.25),
    (0x21ad175, 'movsd', 0x5a25ef0, 1.05),
    (0x21ad18b, 'mulsd', 0x5a4e8f8, 1.03),
    (0x21ad199, 'addss', 0x558dd60, 0.25),
    (0x21ad1a3, 'movss', 0x564372c, 1.100000023841858),
    (0x21ad1cb, 'movss', 0x5a4e8e0, 1.3000000715255737),
    (0x21ad1d8, 'movss', 0x583f3d0, 1.0499999523162842),
    (0x21ad200, 'movss', 0x5816c04, 1.25),
    (0x21ad20d, 'addss', 0x55829fc, 0.5),
    (0x21ad218, 'maxss', 0x55829fc, 0.5),
    (0x21ad244, 'divss', 0x5824144, -200.0),
    (0x21ad24c, 'addss', 0x5582410, 1.0),
    (0x21ad295, 'movss', 0x5643734, 1.2999999523162842),
    (0x21ad2a2, 'movss', 0x5a4e8f0, 1.4000000953674316),
    (0x21ad2af, 'movss', 0x5a4e8ec, 1.3499999046325684),
    # 16A4460-equiv 0x21C53E0 (14)
    (0x21c5482, 'divss', 0x567f778, 10000.0),
    (0x21c548a, 'addss', 0x5582410, 1.0),
    (0x21c5513, 'mulsd', 0x5756390, 0.8),
    (0x21c5527, 'mulsd', 0x573f3a0, 0.9),
    (0x21c55c4, 'movss', 0x5643728, 0.8999999761581421),
    (0x21c55d1, 'addss', 0x55a9880, 0.10000000149011612),
    (0x21c55d9, 'movss', 0x5582410, 1.0),
    (0x21c55e8, 'divss', 0x55907b8, 1.5),
    (0x21c5773, 'mulsd', 0x5882650, 0.1),
    (0x21c5ea9, 'divss', 0x567a3b8, 500.0),
    (0x21c5ec0, 'subss', 0x55a9824, 9.223372036854776e+18),
    (0x21c5efc, 'mulss', 0x564372c, 1.100000023841858),
    (0x21c5f4b, 'divss', 0x567a3b8, 500.0),
    (0x21c5fba, 'divss', 0x5582a00, 100.0),
    # 16880C0-equiv 0x21ACA20 (1)
    (0x21acade, 'mulss', 0x55a9880, 0.10000000149011612),
]

FM24_FUNC_MAP = {
    'main': (0x21953E0, 0x219761A),
    'base': (0x2197620, 0x2197F31),
    'repquote': (0x21AA640, 0x21AA8D9),
    'f6290': (0x21AA9D0, 0x21AAC91),
    'f6560': (0x21AACA0, 0x21AB0B7),
    'f7620': (0x21ABBE0, 0x21AC5EC),
    'f81d0': (0x21ACB10, 0x21ACDF1),
    'f8520': (0x21ACE00, 0x21AD2D0),
    'f4460': (0x21C53E0, 0x21C60B0),
    'fa690': (0x21BC650, 0x21BC81D),
    'f80c0': (0x21ACA20, 0x21ACB05),
    'posmask_raw': (0x19C9D00, 0x19C9F2A),
    'cache_raw': (0x21A5F80, 0x21A5FB9),
    'resolver': (0x212FD60, 0x212FE3E),
    'pretransform': (0x21C9D40, 0x21CA067),
    'f88a00': (0x21AD2D0, 0x21AD890),
    'ac860': (0x21AC860, 0x21ACA1A),
    'ausgate': (0x21AB120, 0x21AB417),
}
FM27_FUNC_MAP = {
    'main': (0x166E970, 0x16721ED),
    'base': (0x16721F0, 0x1672F4E),
    'repquote': (0x1685FB0, 0x168628F),
    'f6290': (0x1686290, 0x168655F),
    'f6560': (0x1686560, 0x1686A4D),
    'f7620': (0x1687620, 0x16880B9),
    'f81d0': (0x16881D0, 0x1688511),
    'f8520': (0x1688520, 0x16889FA),
    'f4460': (0x16A4460, 0x16A51A6),
    'fa690': (0x16AA690, 0x16AA8C4),
    'posmask': (0x110720, 0x110B0B),
    'f88a00': (0x1688A00, 0x1688F9B),
}
