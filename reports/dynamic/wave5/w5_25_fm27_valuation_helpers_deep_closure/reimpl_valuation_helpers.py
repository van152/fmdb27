"""W5-25: FM27 valuation helpers deep closure (8 subfunctions of 0x166E970).

Functions (bin/game_plugin.dll, ImageBase 0x180000000, RVA):
  0x16721F0 base value          0x1687620 category/factor stage
  0x1686290 age/dob discount    0x16881D0 clause-date blend (+1.15 floor)
  0x1686560 expiry reduction    0x1688520 category factor + dampener
  0x16A4460 category-3 rebuild  0x16AA690 Australian-league shortcut

Static facts are [L3-静态反汇编确认] (instruction-level). Anything depending on
unobserved context objects (league ladder @entry+0x1A8, team/league virtuals,
singleton globals, clause vectors) is parameterised explicitly and named in
each signature -- callers must supply it or accept the documented default
that mirrors the native fallthrough. Empirical proxy choices for the
snapshot fit live in verify_w5_25.py and are labelled [L4]/[待进一步动态验证] there.

Core primitives shared with W5-18 (reputation quote / position caps) are
restated here so this module is self-contained; W5-18 is cited where a
formula originates there.
"""
from __future__ import annotations
import numpy as np

CAP = 300_000_000
SENTINEL_DATE = 0x076C0001  # packed (year=1900 << 16) | doy=1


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
    """Native shr31/add/sar1 sequence [L3]: ((v>>31 logical) + v) sar 1.
    Python >> on negative ints is arithmetic shift (floor), matching sar."""
    v = i32(v)
    return (i32(u32(v) >> 31) + v) >> 1


def clamp01(x):
    return min(max(float(f32(x)), 0.01), 1.0)


def date_diff_365(doy_from, year_from, doy_to, year_to):
    """(to-from) with 365-day years; matches every +/-365 branch pattern [L3]."""
    return (int(doy_to) - int(doy_from)) + 365 * (int(year_to) - int(year_from))


def unpack_packed(packed):
    """Packed date dword -> (doy & 0x1FF, year >> 16) as read by helpers [L3]."""
    return int(packed) & 0x1FF, (int(packed) >> 16) & 0xFFFF


def packed_date(year, doy):
    return ((int(year) & 0xFFFF) << 16) | (int(doy) & 0x1FF)


# --------------------------------------------------------------------------
# Shared core (W5-18 [L3], restated): position mask + reputation quote.
POSITION_BITS = (8, 16, 4, 128, 512, 1024, 256, 4096, 8192, 2048, 16384, 64, 32)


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


REP_TABLE = (10, 100, 1000, 5000, 10000, 30000, 50000, 100000, 200000, 300000, 400000,
             500000, 1000000, 5000000, 15000000, 30000000, 50000000, 70000000, 85000000,
             95000000, 100000000)
_TIER_THRESHOLDS = (1001, 1501, 2001, 2501, 3001, 3501, 4001, 4501, 5001, 5501,
                    6001, 6501, 7001, 7501, 8001, 8501, 9001, 9501)


def _tier_1685fb0(ax_u16, r8_sx):
    if r8_sx < 501:
        return 0
    tier = 1
    for th in _TIER_THRESHOLDS:
        if ax_u16 >= th:
            tier += 1
        else:
            break
    return min(tier, 19)


def position_adjust(amount_b, mask):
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


def reputation_quote_1685fb0(home_rep_word, dl_byte, mask_mode0):
    mult = 1 if dl_byte == 0 else 50
    ax = (mult * (int(home_rep_word) & 0xFFFF)) & 0xFFFF
    r8 = sx16(ax)
    tier = _tier_1685fb0(ax, r8)
    rem = ax - 500 * (ax // 500) if r8 >= 0 else 0
    if sx16(rem) <= 0:
        rem = 0
    frac = f32(rem) / f32(500.0)
    B = REP_TABLE[tier] + int(f32(REP_TABLE[tier + 1] - REP_TABLE[tier]) * frac)
    B = max(500, B)
    return position_adjust(B, mask_mode0)


def ladder_interp(eff_rep_word, ladder):
    """League-ladder interpolation shared by 0x16721F0 @0x1672449 and the
    duplicate in 0x16A4460 @0x16A4F77 [L3].

    ladder=None selects the native synthetic {500,2000} path (guard passed,
    ladder pointer null). Corrects two W5-18 edges: tier==19 and nxt<=cur
    both go through diff = trunc(cur*1.1f)-cur *interpolated*, not returned raw.
    """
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


def star_mult_294(t294):
    """Literal multiplier sequence @0x1672588..599 from dword[player+0x294] [L3].
    t>=0 -> 3 + (t&1); closed form used by verify anchors."""
    t = i32(t294)
    r9 = i32(u32(t) >> 31)
    r9 = i32(r9 + t)
    r9 = i32(r9 & 0xFFFFFFFE)
    r9 = i32(-r9)
    return i32(t + r9 + 3)


def hurt_discount(amount, b50_1aa, b60_1aa):
    """+0x1AA byte discount shared by 0x16721F0 @0x1672773 and 0x16A4460
    @0x16A5079 [L3]. Bytes are u8 at [obj50+0x1AA]/[obj60+0x1AA]; caller
    supplies None when either object is null (native skip)."""
    if b50_1aa is None or b60_1aa is None:
        return int(amount)
    b1, b2 = int(b50_1aa) & 0xFF, int(b60_1aa) & 0xFF
    m = b1 if sx8(b1) < sx8(b2) else b2
    if m == 0:
        return int(amount)
    pct = sx8(m) * -25
    pct = pct if pct >= -49 else -50
    return int(amount) - int(f32(-pct) / f32(100.0) * f32(amount))


# --------------------------------------------------------------------------
# 0x1686290 -- dob/age discount of *rdx [L3]
JUMP_TABLE_1686290 = (27, 0, 0, 27, 27, 28)  # @0x4E8B6AC, dwords


def _normalize_date_add(year, counter):
    """Literal transliteration of the normalize loops @0x16863E5 / @0x1686465.
    (year is bp, counter is r14d; mask 15/3 by the 0x47AF/25 test.)"""
    year = i32(year)
    counter = i32(counter)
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
            counter = i32(counter - 366)
            year = i32(year + 1)
        else:
            if edx_s >= 365:
                counter = i32(counter - 365)
                year = i32(year + 1)
            else:
                break
    return year, (counter + 1) & 0x1FF


def f_1686290(V, *, lookup_r15, pos0_al, world262_word, vt3d8_al, r8d,
              r9d, arg5_byte, arg6_byte, dob_packed, cur_doy, cur_year):
    """void 1686290(player, &V, r8d, r9d, arg5, arg6, dob, cur) [L3].

    lookup_r15 = vt130(subA, descriptor) result (age proxy in snapshot);
    pos0_al/vt3d8_al are low bytes of player vt+0x348 / vt+0x3D8
    (= pos15[0] / pos15[12] for ACTUAL_PLAYER, verified 0x16B2330/0x1660B40).
    Writes *rdx only on the paths below; otherwise returns V unchanged.
    """
    L = int(lookup_r15) & 0xFF
    ebp_cat = L if sx8(pos0_al) < 15 else (L - 2) & 0xFF
    a = (int(r9d) - 2) & 0xFF
    # Block B: second category C2
    if a < 6 and (0x39 >> a) & 1:
        C2 = JUMP_TABLE_1686290[a]
    elif sx16(world262_word) >= 0x1F40:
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
    # Block C: constant-fraction fast path
    if sx8(ebp_cat) >= 0x23:
        frac = 0.45 if (int(r8d) & 0xFF) != 0 else 0.9
        return int(V) - int(f32(V) * f32(frac))
    # Block D
    if C2 > sx8(ebp_cat):
        return int(V)
    dob_doy, dob_year = unpack_packed(dob_packed)
    year = dob_year
    counter = i32(C2 * 366 + dob_doy - 1)
    year, comp_doy = _normalize_date_add(year, counter)
    if sx8(pos0_al) >= 15:
        counter = (comp_doy & 0xFFFF) + 0x2D9
        # second loop starts from counter = movzx(r14w)+729 (doy already masked)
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


# --------------------------------------------------------------------------
# 0x1686560 -- expiry-based reduction of *rdx [L3]
def f_1686560(V, *, packed_arg8, cur_packed, contract_present=True,
              contract_vt88_al=0, contract_vtD0_al=0, contract_byte28=0,
              contract_date_e8=None, contract_direct48_4a=None,
              world262_word=0, lookup_al=0, scan_suppress=False,
              g_to_H=False):
    """void 1686560(player, &V, packed_date) [L3].

    contract_* describe Tobj=[player+desc8+0x88] (contract object):
    vt88/vtD0 are its vtable slots (for ACTUAL contract vt 0x4C5DFB8:
    +0x88 returns 0 @0x31E850, +0xD0 returns byte[+0xC3] @0x31E8B0);
    contract_date_e8=(doy,year) from vt+0xE8 (expiry @+0x48);
    contract_direct48_4a=(doy&1FF,year) direct words @+0x48/+0x4A.
    scan_suppress=True models the Block-C vector scan hit (no-write exit).
    g_to_H=True models passing Block-G guards into the double H adjustment.
    """
    V = int(V)
    if not contract_present:
        return V
    if int(contract_vt88_al) & 0xFF != 0:
        return V
    if int(contract_vtD0_al) & 0xFF == 3:
        return V
    if scan_suppress:
        return V
    eff = int(packed_arg8)
    if eff & 0xFFFF01FF == 0x076C0001:
        eff = int(cur_packed)
    eff_doy, eff_year = unpack_packed(eff)
    if contract_date_e8 is None:
        contract_date_e8 = (2, 1900)  # sentinel default (no expiry)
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
    rep = sx16(world262_word)
    if cdoy == 2 and cyear == 0x76C:
        ecx_days = 0
    r8b = (1 if V >= 0x42C1D80 else 0) & (int(contract_byte28) & 0xFF)
    r9b = (1 if rep < 0x1B59 else 0) & r8b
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
# 0x16881D0 -- clause-date blend toward 2*clause or clause, +1.15 suffix [L3]
def f_16881d0(V, *, f244, d250_packed, cur_doy, cur_year,
              contract_present_rdi=False, vt120_bit0=0, byte57_and8=0,
              vtF8_al=1, suffix_q28_mask=True, vtD0_al=0,
              contract_date_e8=None, contract_direct48_4a=None):
    """void 16881D0(player, &V) [L3]. Drift: days=cur-d250 (365-day).
    vtF8_al: contract vt+0xF8 = byte[+0x54]; bits {1,2,3,15} (0x800E) stay
    on the /500 main path, others take /300. vt120=byte[+0x57]&1."""
    V = int(V)
    ebx = i32(f244)
    r14d = int(d250_packed) & 0xFFFFFFFF
    if ebx > 0:
        valid = True
        if r14d <= 0x76CFFFF:
            year_bad = ((r14d & 0x7FF0000) != 0x76C0000)
            doy_zero = ((r14d & 0x1FE) == 0)
            valid = not (year_bad or doy_zero)
        if valid and float(ebx) > float(V):
            d250_doy, d250_year = unpack_packed(r14d)
            days = date_diff_365(d250_doy, d250_year, int(cur_doy), int(cur_year))
            if days >= 0:
                alt = bool(contract_present_rdi and ((int(vt120_bit0) & 1) or (int(byte57_and8) & 8)))
                if contract_present_rdi and not alt:
                    al = int(vtF8_al) & 0xFF
                    if al > 15 or not ((0x800E >> al) & 1):
                        alt = True
                if not alt:
                    if days <= 0x1F3:
                        frac = clamp01(f32(days) / f32(500.0))
                        base2 = float(ebx) * 2.0
                        delta = int(f32(int(f32(base2 - float(V)))) * f32(frac))
                        V = int(f32(base2) - f32(delta)) if False else int(base2 - delta)
                else:
                    if days <= 0x12B:
                        frac = clamp01(f32(days) / f32(300.0))
                        delta = int(f32(int(f32(float(ebx) - float(V)))) * f32(frac))
                        V = int(float(ebx) - delta)
        # suffix (reached on every path falling through 0x1688364)
        if contract_present_rdi and ebx > 0 and suffix_q28_mask:
            al = int(vtD0_al) & 0xFF
            if al > 16 or not ((0x10014 >> al) & 1):
                apply115 = False
                if contract_date_e8 is not None:
                    edoy, eyear = int(contract_date_e8[0]) & 0x1FF, int(contract_date_e8[1]) & 0xFFFF
                    if edoy == 2 and eyear == 0x76C:
                        apply115 = False
                if contract_direct48_4a is not None:
                    ddoy, dyear = int(contract_direct48_4a[0]) & 0x1FF, int(contract_direct48_4a[1]) & 0xFFFF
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
# 0x1688520 -- category factor stage [L3]
TBL_1688520_A = (1.0, 1.2000000476837158)          # @0x4DFF158
TBL_1688520_B = (0.8999999761581421, 1.100000023841858)  # @0x4E52268
TBL_1688520_C = (1.100000023841858, 1.3000000715255737)  # @0x4E89288
TBL_1688520_D = (1.0499999523162842, 1.25)         # @0x4E89278
SINGLE_1688520 = {'A': 1.2999999523162842, 'B': 1.2000000476837158,
                  'C': 1.4000000953674316, 'D': 1.3499999046325684}


def _tbl_factor(table, single, dl):
    dl = int(dl) & 0xFF
    if dl == 1:
        return single
    return table[1 if dl == 2 else 0]


def f_1688520(V, *, subobj_present=True, arg5_byte=0, vt88_al=0,
              dampener_1af72c0=False, dampener_val_1af7440=0,
              list_flag_r12b=False, container_scan_match=False,
              ctx_byte16B=0, category_bpl=4, inner_byte34=0,
              vt78_first=0, vt78_second=0, bonus_r15b=0,
              bonus_ebp=0, bonus_eax1137630=0):
    """void 1688520(player, ctx, r8d=category, &V, arg5) [L3].
    dampener_* model 0x1AF72C0/0x1AF7440 on the desc8+0x88 subobject;
    bonus_* model the 0x1C50090/0x1137630 tier when inner_byte34==1."""
    if not subobj_present:
        return int(V)
    if int(arg5_byte) & 0xFF != 0:
        return int(V)
    if int(vt88_al) & 0xFF != 0:
        return int(V)
    if container_scan_match:
        return int(V)
    if dampener_1af72c0 and int(dampener_val_1af7440) >= 0x65:
        damp = min(int(dampener_val_1af7440) - 100, 0xC8)
    else:
        damp = 0
    r13 = int(ctx_byte16B) & 0xFF
    bpl = int(category_bpl) & 0xFF
    dl = int(inner_byte34) & 0xFF
    bitset = bpl <= 10 and ((0x6F >> bpl) & 1) == 1
    r12b = 1 if list_flag_r12b else 0
    factor = 1.0
    if r13 > 1:
        if r13 == 0xFF:
            if bpl <= 10:
                if bitset:
                    factor = 0.800000011920929
                elif r12b:
                    factor = 0.8999999761581421
                else:
                    factor = _tbl_factor(TBL_1688520_B, SINGLE_1688520['B'], dl)
        elif r13 == 0xFE:
            factor = 0.5
        elif r13 == 2:
            if bpl <= 10:
                if bitset:
                    factor = 0.800000011920929
                elif r12b:
                    factor = 1.100000023841858
                else:
                    factor = _tbl_factor(TBL_1688520_C, SINGLE_1688520['C'], dl)
    elif r13 == 1:
        if bpl <= 10:
            if bitset:
                factor = 0.8999999761581421
            elif r12b:
                factor = 1.0499999523162842
            else:
                factor = _tbl_factor(TBL_1688520_D, SINGLE_1688520['D'], dl)
    elif r13 == 0:
        if (bpl - 7) & 0xFF < 4 or bpl == 4:
            if not r12b:
                factor = _tbl_factor(TBL_1688520_A, SINGLE_1688520['A'], dl)
    # vt+0x78 forced path on [ctx+0x150] object
    forced = (int(vt78_first) & 0xFF) == 1 or (int(vt78_second) & 0xFF) == 2
    if forced:
        factor_apply = 0.5
    else:
        # bonus adds
        if sx8(r13) > 0 and (int(bonus_r15b) & 0xFF) == 1:
            factor = float(f32(factor) + f32(0.25))
            if dl == 1:
                ebp_d, eax_d = float(bonus_ebp), float(bonus_eax1137630)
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
# 0x1687620 -- category derivation + factor switch [L3]
CAT_TABLE_1687620 = (10, 9, 8, 7, 7, 7, 6, 6, 5, 4, 4, 4, 3, 2, 8, 7, 7, 7, 7, 7, 5, 1)
ADD_TABLE2_1687620 = (-0.1, -0.1, -0.1, -0.1, -0.2, -0.3, -0.3, -0.35)
ADD_TABLE3_1687620 = (0.1, 0.1, 0.1, 0.1, None, -0.1, -0.1, -0.2)


def _switch_factor_1687620(cat, special_word188):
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
        if special_word188 is None or sx16(special_word188) >= 0x6E:
            return 0.550000011920929
        return 0.8999999761581421
    return 0.5


def f_1687620(V, *, initial_category=4, arg5_word=0, lookup_al=0,
              vtF8_raw=None, patternA1_pass=True, vt30_1=0, patternA2_pass=True,
              vt30_2=0, r15_present=True, vt120_bit0=0, patternA3_pass=True,
              vt30_3=0, byte58_r15=0, contract_1af72c0=False,
              contract_1af7440=0, byte5B_signed=0, q28_flags=0,
              vector_found=False, special_word188=None, fa940_nonzero=False,
              rdi_present_final=False, final_gate_enabled=False,
              additive_al=0, xmm170_float=0.0, xmm178_float=0.0):
    """(Vnew, return_ebx, sil) = 1687620(player, ctxB, ctxA, &V, flags_word) [L3].
    Pattern-A resolutions are collapsed to pass/vt30 parameters (see REPORT).
    vtF8_raw: contract vt+0xF8 byte (contract byte+0x54 when present)."""
    ebx = int(initial_category)
    cat = ebx
    factor = None
    sil = None
    # instance1/instance2
    if patternA1_pass and int(vt30_1) == 0:
        if int(arg5_word) & 4:
            pass  # -> switch with cat=ebx
        elif r15_present and patternA2_pass and int(vt30_2) == 0:
            if vtF8_raw is not None:
                idx = (int(vtF8_raw) - 1) & 0xFF
                cat = CAT_TABLE_1687620[idx] if idx <= 0x15 else 0
    # vt120 stage selection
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
            # D: vector scan
            if vector_found:
                if lk >= 0x1C:
                    cat = (cat + 2) & 0xFF
                    sil = 6
                    if cat > 6:
                        factor = None  # SPECIAL via switch (cat 8 -> 1.0 handled below)
                        stage = 'SWITCH_SPECIAL'
                    else:
                        stage = 'SWITCH'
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
        factor = _switch_factor_1687620(cat, special_word188)
        sil = cat & 0xFF
    if factor is None:
        factor = _switch_factor_1687620(cat, special_word188)
        sil = cat & 0xFF
    if final_gate_enabled:
        al = int(additive_al)
        if not (0 <= al <= 7):
            raise ValueError('1687620 additive index out of range')
        if float(f32(xmm170_float) * f32(0.85)) > float(f32(xmm178_float)):
            add = ADD_TABLE2_1687620[al]
        else:
            add = ADD_TABLE3_1687620[al]
        if add is not None:
            factor = float(f32(factor) + f32(add))
    Vnew = min(trunc_f32_mul(int(V), factor), CAP)
    return Vnew, int(ebx), int(sil if sil is not None else (cat & 0xFF))


# --------------------------------------------------------------------------
# 0x16A4460 -- category-stage rebuild (max with current V) [L3]
def _jump_adj_16a4460(dispatch_id, ctx_id):
    """Jump-table adjustment ecx for ids 759..802 @0x4E8BE44 [L3]."""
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


def _scan_cat5_16a4460(entries):
    """First-scan predicate @0x16A4DC6..4E9E for cat>=5 [L3].
    entries: dicts with word6,word4,byte18,word16,byte19,word14,call10f05c0."""
    for e in entries:
        if int(e.get('word6', 0)) & 0xFFFF != 0x76C:
            continue
        if (int(e.get('word4', 0)) & 0x1FF) != 1:
            continue
        b18 = int(e.get('byte18', 0)) & 0xFF
        if sx8(b18) < -2 and b18 not in (0xFE, 0xFF):
            # signed jl 0xFE: passes only for sx8 >= -2 (0xFE,0xFF) -- literal:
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


def f_16a4460(V, *, ca_word, pa_word, world262_word, f244,
              lookup1_al, lookup_desc_al=None, league_rep_A8=1500,
              ctx_byte16B=1, r13_present=False, special_word188=200,
              arg7_sil=1, pa_eff=None, singleton_float=2.0,
              subobjB_doy=1, subobjB_year=1900, cur_doy=243, cur_year=2026,
              cur_is_sentinel=False, mutable_year_word=2026,
              category_arg5=3, ctx_id_C=0, ctxD8_id=0, ctx_byteB9=0,
              jump_adj_enabled=False, player110_wordC=100,
              player110_wordA=50, ctx_28076c0=False,
              entry_A8_word=None, bl_flag=False,
              stack28_arg6=1, contract_S_present=False, contract_vt88_al=0,
              contract_1af72c0=False, contract_1af7440=0, contract_vt120_al=0,
              contract_date_e8=None, contract_direct48_4a=None,
              contract_q28_and1=0, scan_entries=None,
              cat3_199d730_success=False, cat3_rbx_nonzero=False,
              ladder=None, ladder_guard_pass=True,
              b50_1aa=None, b60_1aa=None):
    """void 16A4460(player, ctxB, ctxC, &V, cat, stack28, stack30) [L3].
    Returns V unchanged iff sx8(lookup1_al) > 24 (sole early exit).
    Otherwise V = min(max(V, ladder_candidate_after_hurt), 300M)."""
    if sx8(lookup1_al) > 0x18:
        return int(V)
    edx_rep = sx16(league_rep_A8)
    factor = float(f32(10001 - edx_rep) / f32(10000.0) + f32(1.0))
    ebp = int(f32(edx_rep) * f32(factor))  # rep product [rsp+0x4C]
    # (c) *0.8/*0.9 scaling
    if sx8(ctx_byte16B) < 0:
        ebp = int(float(sx16(ebp)) * 0.9)
    elif r13_present and sx16(special_word188) <= 0x96:
        if lookup_desc_al is None:
            lookup_desc_al = lookup1_al
        if sx8(lookup_desc_al) <= 0x14:
            ebp = int(float(sx16(ebp)) * 0.8)
    # (d) effective rep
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
    # (f) date diff: esi = year term, ebp_days = doy term; save products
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
    # r12 target
    if cat >= 8:
        r12d = 45 + 5 * (1 if sx16(world262_word) >= 0x1388 else 0)
    else:
        r12d = 0x2D
        if cat != 7:
            if float(sx16(ca_word)) * 0.1 <= float(bx):
                al = int(lookup1_al) & 0xFF
                if al <= 15:
                    r12d = 0x28 if i32(f244) == -1 else 0x2D ^ (1 if al < 0x13 else 0)
                elif al == 0x10:
                    r12d = 0x29 if i32(f244) == -1 else 0x2D ^ (1 if al < 0x13 else 0)
                elif al == 17:
                    r12d = 0x2A
                    if i32(f244) == -1:
                        pass
                    else:
                        r12d = 0x2D ^ (1 if al < 0x13 else 0)
                else:
                    r12d = 0x2D ^ (1 if al < 0x13 else 0)
            else:
                r12d = 0x27
    ea = i32(f244)
    if ea >= 0xB71B01:
        r12d += (((ea - 0xB71B00) & 0xFFFFFFFF) * 0x431BDE83) >> 52
    # jump-table adjustment
    if jump_adj_enabled and int(ctx_byteB9) == 0:
        ecx_adj = _jump_adj_16a4460(ctxD8_id, ctx_id_C)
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
    # (g) bonuses
    r13d = r12d + 4 if (ctx_28076c0 and int(player110_wordC) >= 100 and not bl_flag) else r12d
    if entry_A8_word is not None and sx16(entry_A8_word) >= 0x1F40:
        eax2 = r13d + 4
        if sx16(world262_word) < 0x1388:
            eax2 = r13d
        if int(player110_wordC) < 0x32:
            eax2 = r13d
        r13d = eax2
    eax_pen = 0 if bl_flag else sx16(player110_wordA)
    if eax_pen <= 0x31 and sx16(world262_word) <= 0x1387:
        r13d -= (((50 - eax_pen) & 0xFFFFFFFF) * 0xCCCCD) >> 20
    # (h) category dispatch; r12d restored to effective rep @0x16A4AD3
    r12d = int(eff_rep)
    multiply = True
    if cat == 4:
        if int(stack28_arg6) & 0xFF and contract_S_present and (int(contract_vt88_al) & 0xFF) == 0 and contract_1af72c0:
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
        if int(stack28_arg6) & 0xFF and contract_S_present and (int(contract_vt88_al) & 0xFF) == 0:
            if cat3_199d730_success and cat3_rbx_nonzero:
                r12d = int(r13d) * int(eff_rep)
            else:
                r12d = 0x23 * int(eff_rep)
        else:
            r12d = 0x23 * int(eff_rep)
        multiply = False
    elif cat < 5:
        multiply = False
    else:  # cat >= 5
        if int(stack28_arg6) & 0xFF and contract_S_present and (int(contract_vt88_al) & 0xFF) == 0:
            ecx_days = _cat5_days(contract_date_e8, contract_direct48_4a, cur_doy, cur_year)
            scan = _scan_cat5_16a4460(scan_entries or [])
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
    # (i) clamp + ladder + hurt + output
    if sx16(rep_product) < sx16(r12d):
        r12d = int(rep_product)
    r8_in = int(r12d) if sx16(r12d) < 0x2710 else 0x2710
    if not ladder_guard_pass:
        cand = 0
    else:
        cand = ladder_interp(r8_in, ladder)
    cand = hurt_discount(cand, b50_1aa, b60_1aa)
    out = max(int(V), int(cand))
    return min(out, CAP)


def _cat5_days(contract_date_e8, contract_direct48_4a, cur_doy, cur_year):
    if contract_date_e8 is not None:
        edoy, eyear = int(contract_date_e8[0]) & 0x1FF, int(contract_date_e8[1]) & 0xFFFF
        if edoy == 2 and eyear == 0x76C:
            return 0
    if contract_direct48_4a is not None:
        ddoy, dyear = int(contract_direct48_4a[0]) & 0x1FF, int(contract_direct48_4a[1]) & 0xFFFF
        if dyear == 0x76C and ddoy == 1:
            return 1825
    if contract_date_e8 is None:
        return 0
    edoy, eyear = int(contract_date_e8[0]) & 0x1FF, int(contract_date_e8[1]) & 0xFFFF
    days = date_diff_365(int(cur_doy), int(cur_year), edoy, eyear)
    return days if days < 30000 else 30000


# --------------------------------------------------------------------------
# 0x16AA690 -- Australian-league shortcut [L3]
LEAGUE_A_MEN = 0x1FBC1       # 129985 Isuzu UTE A-League (FM27 DB cross-ref)
LEAGUE_A_WOMEN = 0x77378F8F  # 2000129935 Ninja A-League (FM27 DB cross-ref)
NATION_AUSTRALIA = 0x59B     # 1435 Australia (FM27 DB cross-ref)


def f_16aa690(*, ctx_present=True, gate_11e28d0=True, entry_present=True,
              ptr30_present=True, ptr50_present=True, ptr58_present=False,
              id50=0, id58=0, global_byte_919B=0, global_byte_9199=0,
              flag80_checkA=True, flag80_checkB=True,
              final_obj_id=None, obj3b8_present=False, obj_vt88_al=0,
              func_1afcae0_first=0, func_1afcae0_second=0):
    """int 16AA690(player, ctx) [L3]. Defaults model every gate failing (-1).
    id50/id58 are dword[entry50/58+0xC]; final_obj_id is
    dword[[entry30 + (0x170 if byte[entry+0x2F] else 0xD8)]+0xC]."""
    if not ctx_present or not gate_11e28d0 or not entry_present:
        return -1
    if int(global_byte_919B) == 1 and ((int(global_byte_9199) - 3) & 0xFF) <= 0xFD:
        r8b = (not ptr30_present) or (not ptr50_present)
        # Check A: 0x1FBC1 veto unless table flag 0x80 set
        matched_a = False
        if not r8b and ptr50_present and int(id50) == LEAGUE_A_MEN:
            matched_a = True
        else:
            eff_present = ptr58_present or ptr50_present
            eff_id = int(id58) if ptr58_present else int(id50)
            if eff_present and eff_id == LEAGUE_A_MEN:
                matched_a = True
        if matched_a and not flag80_checkA:
            return -1
        # Check B: 0x77378F8F veto unless table flag 0x80 set
        matched_b = False
        if not r8b and ptr50_present and int(id50) == LEAGUE_A_WOMEN:
            matched_b = True
        else:
            eff_present = ptr58_present or ptr50_present
            eff_id = int(id58) if ptr58_present else int(id50)
            if eff_present and eff_id == LEAGUE_A_WOMEN:
                matched_b = True
        if matched_b and not flag80_checkB:
            return -1
    if not ptr30_present:
        return -1
    if final_obj_id is None or int(final_obj_id) != NATION_AUSTRALIA:
        return -1
    if not obj3b8_present:
        return -1
    if int(obj_vt88_al) & 0xFF == 5:
        return -1
    if i32(func_1afcae0_first) < 0:
        return -1
    return trunc_div2(func_1afcae0_second)


# --------------------------------------------------------------------------
# 0x16721F0 -- base value, full structural wrapper [L3]
def f_16721f0(player, flags, *, global_byte_9199=0, cache_chain_a_hit=False,
              ctx_resolved_present=True, caller_ctx_supplied=False,
              ctx_same_as_resolved=True, gate0a_obj88_present=True,
              gate0a_vt88=0, gate0a_vtD0_first=0, gate0a_vtD0_second=0,
              singleton_vt28=False, ladder=REP_TABLE, ladder_guard_pass=True,
              lookup130=None, star_t294=None, pre_transform=None,
              b50_1aa=None, b60_1aa=None, clause_ctx_match=True,
              clause_resolved_present=True, clause_days=None,
              minus1_gate=False, minus1_addend=0,
              flags4_direct=False, flags4_indirect_pass=False,
              flags4_kwargs=None, flags10_apply=False,
              dob_packed=0, cur_doy=243, cur_year=2026, vt3d8_al=0):
    """int 16721F0(player, flags, ctx, packed_date) [L3] (see REPORT §2).
    player keys: value234, home260, b1ee, b275, w1d4, w1d6, ca264, pa266,
    f244, d250, pos15, world262. lookup130=None means the vt130 age lookup
    is unavailable (star branch then fail-closed follows Normal275 only
    when caller guarantees it cannot trigger; see effective_rep use)."""
    pos15 = player['pos15']
    if int(global_byte_9199) == 1:
        return reputation_quote_1685fb0(player['home260'], 0, position_mask(pos15, 0))
    if cache_chain_a_hit:
        return i32(player['value234'])  # bypasses >=100 gate [L3]
    if not ctx_resolved_present and not caller_ctx_supplied:
        return 0
    if (int(flags) & 0x0A) == 0 and caller_ctx_supplied and ctx_same_as_resolved:
        if not gate0a_obj88_present:
            return 0
        if int(gate0a_vt88) & 0xFF != 0:
            return 0
        if int(gate0a_vtD0_first) & 0xFF == 2:
            return 0
        if int(gate0a_vtD0_second) & 0xFF == 4:
            return 0
    home = sx16(player['home260'])
    flags_i = int(flags)
    if flags_i & 2 == 0:
        eff = ((home * 50) if singleton_vt28 else home) & 0xFFFFFFFF
    else:
        eff = None
        star = False
        if (int(player['b1ee']) & 0x40) and int(player['w1d6']) == 0x76C and (int(player['w1d4']) & 0x1FF) == 1:
            if lookup130 is None:
                raise ValueError('16721F0 star branch needs vt130 lookup (unobserved)')
            thr = 31 + (2 if sx8(pos15[0]) >= 15 else 0)
            if sx8(lookup130) < thr:
                star = True
        if star:
            edx = trunc_f32_mul(sx16(player['ca264']), 1.05)
            if sx16(player['pa266']) < sx16(edx):
                edx = int(player['pa266']) & 0xFFFF
            b275 = int(player['b275']) & 0xFF
            mult = star_mult_294(star_t294 if star_t294 is not None else 0)
            edx = i32(sx16(edx) - b275) * mult
            r8d = edx if edx >= 0 else i32(edx + 3)
            r8d = i32(r8d >> 2) + b275
            edx2 = r8d if sx16(r8d) > 0 else 0
            ecx_star = edx2 if sx16(edx2) < 200 else 200
            cand = (ecx_star * 50) & 0xFFFFFFFF
            eff = cand if home <= sx16(cand) else (int(player['home260']) & 0xFFFF)
        else:
            cand = (int(player['b275']) & 0xFF) * 50
            eff = cand if home <= sx16(cand) else (int(player['home260']) & 0xFFFF)
    B = ladder_interp(eff, ladder) if ladder_guard_pass else 0
    if pre_transform is not None:
        B = int(pre_transform(B))
    B = position_adjust(B, position_mask(pos15, 1))
    kw = dict(lookup_r15=(lookup130 if lookup130 is not None else 0),
              pos0_al=pos15[0], world262_word=player.get('world262', 0),
              vt3d8_al=vt3d8_al, r8d=(flags_i >> 5) & 1, r9d=0,
              arg5_byte=10, arg6_byte=10, dob_packed=dob_packed,
              cur_doy=cur_doy, cur_year=cur_year)
    B = f_1686290(B, **kw)
    B = hurt_discount(B, b50_1aa, b60_1aa)
    # clause blend
    clause = i32(player['f244'])
    if clause_ctx_match and clause_resolved_present and int(flags_i) is not None:
        if clause > i32(2 * B) or (clause > 0 and float(B) * 0.75 > float(clause)):
            if clause_days is not None and 0 <= int(clause_days) <= 999:
                frac = clamp01(f32(1000 - int(clause_days)) / f32(1000.0))
                if clause > i32(2 * B):
                    delta = int(f32(trunc_f32_mul(i32(clause - B), 0.5)) * f32(frac))
                    B = B + delta
                else:
                    delta = int(f32(trunc_f32_mul(i32(B - clause), 0.5)) * f32(frac))
                    B = B - delta
        elif clause == -1 and minus1_gate:
            B = B + int(minus1_addend)
    # flags & 4 block
    if not (flags_i & 4):
        kw4 = flags4_kwargs or {}
        if flags4_direct:
            B = f_1686560(B, **kw4)
        elif flags4_indirect_pass:
            tmp = f_1686560(B, **kw4)
            B = max(tmp, trunc_div2(B))
    if (flags_i & 0x10) and flags10_apply:
        B = trunc_f32_mul(B, 0.10)
    return int(B) if int(B) >= 100 else 0


def final_cap_floor(value):
    v = i32(value)
    if v < 1000:
        return 0
    return min(v, CAP)
