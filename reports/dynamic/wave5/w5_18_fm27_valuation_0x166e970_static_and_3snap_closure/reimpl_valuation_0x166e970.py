"""W5-18: FM27 valuation engine 0x166E970 / 0x1685FB0 / 0x16721F0 recovered branches.

Static facts are [L3] (instruction-level, binary bin/game_plugin.dll ImageBase 0x180000000);
empirical fits are [L4] (snapshot recomputation in verify_w5_18.py).
Anything depending on unobserved context objects (league ladder @league+0x1A8, team/league
virtuals, contract clause vectors, globals) is parameterised and fail-closed: callers must
supply it or the function documents the exact fallback the native code takes.
"""
from __future__ import annotations
import numpy as np

CAP = 300_000_000
SENTINEL_DATE = 0x076C0001  # packed (year=1900 << 16) | doy=1


def i32(v):
    return (int(v) + 2**31) % 2**32 - 2**31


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


# --------------------------------------------------------------------------
# 0x110720 position mask. rcx = player+0x148, reads pos15[0] and pos15[2..14]
# (pos15[1] @ +0x151 is never read). mode byte r8b chooses semantics:
#   mode 0 (used by 0x1685FB0): OR-mask of all positions >=20, else >=15.
#   mode 1 (used by 0x16721F0): FIRST position (fixed order) >=20, else >=15.
# GK gate first in both: signed pos15[0] > 19  ->  mask 1.
POSITION_BITS = (8, 16, 4, 128, 512, 1024, 256, 4096, 8192, 2048, 16384, 64, 32)  # pos15[2..14]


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
# 0x1685FB0 reputation quote. rcx=player, dl=mode byte.
#   ax = imul16(word[player+0x260], dl==0 ? 1 : 50); r8d = sx16(ax)
#   tier bins every 500 on unsigned ax (thresholds 501..9501), tier 0..19
#   B = max(500, T[tier] + trunc(f32(T[tier+1]-T[tier]) * (rem/500.0f)))
#   rem = ax mod 500 (inline magic); rem<=0 (signed word) -> fraction 0
#   position adjustment A (below), then half-difference rule.
REP_TABLE = (10, 100, 1000, 5000, 10000, 30000, 50000, 100000, 200000, 300000, 400000,
             500000, 1000000, 5000000, 15000000, 30000000, 50000000, 70000000, 85000000,
             95000000, 100000000)

# tier thresholds compared (unsigned) in the 19-step ladder at 0x1685FF4..0x1686128
_TIER_THRESHOLDS = (1001, 1501, 2001, 2501, 3001, 3501, 4001, 4501, 5001, 5501,
                   6001, 6501, 7001, 7501, 8001, 8501, 9001, 9501)


def _tier_1685fb0(ax_u16, r8_sx):
    # Native preset sequence (0x1685FE1..0x1686128): r8<501 -> tier 0; else tier starts
    # at 1 and increments at each unsigned threshold 1001,1501,...,9001 (9501 -> 19 via sbb).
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
    """Shared 0x1685FB0 / 0x16721F0 position caps + half-difference rule [L3]."""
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
    # 0x1685FB0: ucomisd diff vs double(B)*0.5 ; cmovbe -> subtract diff itself
    if float(diff) <= float(B) * 0.5:
        return B - diff
    return B - trunc_f32_mul(B, 0.5)


def reputation_quote_1685fb0(home_rep_word, dl_byte, mask_mode0):
    """Exact 0x1685FB0 body [L3]. home_rep_word = u16 @player+0x260 (signed word)."""
    mult = 1 if dl_byte == 0 else 50
    ax = (mult * (int(home_rep_word) & 0xFFFF)) & 0xFFFF
    r8 = sx16(ax)
    tier = _tier_1685fb0(ax, r8)
    rem = ax - 500 * (ax // 500) if r8 >= 0 else 0  # magic unsigned mod; DL=0 path identical
    if sx16(rem) <= 0:
        rem = 0
    frac = f32(rem) / f32(500.0)
    B = REP_TABLE[tier] + int(f32(REP_TABLE[tier + 1] - REP_TABLE[tier]) * frac)
    B = max(500, B)
    return position_adjust(B, mask_mode0)


# --------------------------------------------------------------------------
# 0x16721F0 base value, recovered player-side core [L3].
# Ladder interpolation @0x1672449..0x1672643 over league table ptr [league+0x1A8]
# (21 int32). Null ladder falls back to synthetic {500, 2000} at tier0 (0x16725D8).
def ladder_interp_16721f0(effective_rep_r15d, ladder):
    ecx = sx16(effective_rep_r15d)          # movsx ecx, r15w
    edx = ecx if ecx >= 501 else 500        # cmovge edx, ecx with edx=500 preset
    edx = sx16(edx)
    tier_f = float(f32(edx) / f32(500.0))
    tier = int(tier_f) if tier_f >= 0 else int(tier_f) - 1  # floor via magic subss
    tier = min(max(tier, 0), 19)
    if ladder is None:
        cur, nxt = 500, 2000
    else:
        cur = int(ladder[tier])
        if tier < 19 and int(ladder[tier + 1]) > cur:
            nxt = int(ladder[tier + 1])
        elif tier < 19:
            return max(500, trunc_f32_mul(cur, 1.10))  # 0x16724C6 fallthrough
        else:
            nxt = int(ladder[tier + 1])
    rem = ecx - 500 * int(ecx / 500) if ecx >= 0 else ecx - 500 * int(ecx / 500)
    if rem <= 0:
        rem = 0
    frac = f32(rem) / f32(500.0)
    # 0x16725E3: diff = nxt-cur for ladder path; for the 1.1 fallthrough above r8d-cur is
    # recomputed on the fallthrough path as ladder[tier+1]-cur (<=0), handled by caller branch.
    val = cur + int(f32(nxt - cur) * frac)
    return val if val >= 501 else 500


def effective_rep_16721f0(home_rep_word, scaled_by_global, flags_edx,
                          byte_275=None, byte_1ee=0, word_1d4=None, word_1d6=None,
                          ca=None, pa=None, subobj_r8d_for_star=None):
    """Effective reputation r15d entering the ladder [L3] (0x16723B2..0x1672400).

    flags&2==0: r15d = home_rep * 50 if global vcall+0x28(%1) else home_rep.
                (%1 = singleton method result; unobservable in snapshots -> parameter.)
    flags&2!=0 and !(byte[player+0x1EE]&0x40): r15d = max(sx16(home), byte275*50) when
                byte275*50 >= sx16(home) (cmp r15w,ax / cmovle).
    flags&2!=0 and byte&0x40 and date@+0x1D4 == 0x076C0001 and lookup_byte <
                (31 + (pos0>=15 ? 2 : 0)): star formula clamped [0,200]*50 path
                (0x1672550) -- requires unobserved lookup; raises if needed but absent.
    """
    home = sx16(home_rep_word)
    if flags_edx & 2 == 0:
        return ((home * 50) if scaled_by_global else home) & 0xFFFFFFFF
    if byte_1ee & 0x40:
        if word_1d6 == 0x76C and word_1d4 is not None and (word_1d4 & 0x1FF) == 1:
            raise ValueError('16721F0 star-formula branch needs subobjA vt+0x130 lookup (unobserved)')
    # 0x16723EB path
    cand = (int(byte_275) & 0xFF) * 50
    return cand if home <= sx16(cand) else home


def base_floor_16721f0(amount):
    """Final gate of 0x16721F0 @0x1672E3C: return amount if >=100 else 0 [L3]."""
    return int(amount) if int(amount) >= 100 else 0


# --------------------------------------------------------------------------
# 0x166E970 final gates
def final_cap_floor(value):
    """0x1671E56/0x1671FEF tails: <1000 -> 0 else min(value, 300M) (signed) [L3]."""
    v = i32(value)
    if v < 1000:
        return 0
    return min(v, CAP)


def cap_branch(amount):
    """Mid-pipeline cap @0x167068A (signed min with 300M) [L3]."""
    return min(i32(amount), CAP)


def cached_max_branch(previous_234, has_team_ptr130, candidate_ebp):
    """0x166EE69: eax = team? [player+0x234] : 0 ; V = max(candidate, eax) signed [L3]."""
    return max(i32(previous_234) if has_team_ptr130 else 0, i32(candidate_ebp))


def sentinel_300m_direct(flags_r9d, lookup_byte_rsp98, pos0_vcall348, func_11d1340_ax):
    """Direct 300M assignment @0x166F015..0x166F03B [L3].

    Precondition (already entered): league-context chain resolved non-null
    (0x166EF96..0x166F00F: [r13+0x18] entry -> +0x80 -> vcall+0x6A0 != NULL).
    Gate: (flags & 0x24)==0 AND sx8(lookup)>=21 AND sx8(pos0)>=15 AND sx16(func)<=2.
    lookup = subobjA(player+0x288 normal) vtbl+0x130(descriptor @0x4C58BBC) low byte;
    pos0 = ACTUAL_PLAYER vtbl+0x348 = byte @player+0x150 (pos15[0], proven 0x16B2330).
    diag event 40 {40, 300000000} emitted when diag sink (arg5) present.
    """
    return ((int(flags_r9d) & 0x24) == 0 and sx8(lookup_byte_rsp98) >= 21
            and sx8(pos0_vcall348) >= 15 and sx16(func_11d1340_ax) <= 2)


def sentinel_minus1_empirical(has_team, has_contract, date250_raw, f244, age_years):
    """Empirical -1 classifier [L4] (static writers in REPORT; rule fitted on snapshots).

    -1 writers are caller/constructor-side (0x316B7DA ctor unconditional; 0xEE72E6 and
    0x18D9733 gated) -- 0x166E970 itself never returns -1 (verified: no mov reg,-1 on any
    return path; -1 immediates inside are diag out-params). Rule below is the snapshot
    projection of the constructed-unassigned state.
    """
    return (not has_team and not has_contract and int(date250_raw) == SENTINEL_DATE
            and int(f244) == -1 and int(age_years) <= 17)


def expiry_days_static(contract_doy, contract_year, cur_doy, cur_year):
    """Days-to-expiry r14 @0x166F0EB..0x166F1C0 [L3] (365-day years, signed).

    Sentinel dates: (doy==2,year==1900) -> 0 @0x166F110; (doy==1,year==1900) via the
    [obj+0x4A]==0x76C/[obj+0x48]&0x1FF==1 variant -> 1825 @0x166F128.
    Otherwise diff = (contract_doy-cur_doy) + 365*(contract_year-cur_year), clamped
    above at 30000 (cmovl keeps smaller signed value; no lower clamp in native code).
    """
    if contract_year == 1900 and contract_doy == 2:
        return 0
    if contract_year == 1900 and contract_doy == 1:
        return 1825
    diff = (int(contract_doy) - int(cur_doy)) + 365 * (int(contract_year) - int(cur_year))
    return min(diff, 30000)


def release_clause_blend(base_value, clause_f244, days_since_date250):
    """0x16721F0 clause interpolation @0x16727F1..0x1672C48 [L3] (player-side core).

    Only entered when ctx==resolved ctx (cmp rdi,r14) and 0<=days<=1000.
    frac = clamp((1000-days)/1000, 0.01, 1.0)  [maxss 0.01 / minss 1.0]
    clause > 2*B:      B + trunc(truncf32((clause-B)*0.5) * frac)
    0 < clause, B*0.75(double) > clause: B - trunc(truncf32((B-clause)*0.5) * frac)
    else unchanged. (clause==-1 has its own sub-path via player+0xE8 object; omitted here.)
    """
    B = i32(base_value)
    clause = i32(clause_f244)
    days = int(days_since_date250)
    if not (0 <= days <= 1000):
        return B
    frac = f32(1000 - days) / f32(1000.0)
    frac = min(max(float(frac), 0.01), 1.0)
    if clause > 2 * B:
        return B + int(f32(trunc_f32_mul(clause - B, 0.5)) * f32(frac))
    if clause > 0 and float(B) * 0.75 > float(clause):
        return B - int(f32(trunc_f32_mul(B - clause, 0.5)) * f32(frac))
    return B


def days_between_365(from_doy, from_year, to_doy, to_year):
    return (int(to_doy) - int(from_doy)) + 365 * (int(to_year) - int(from_year))


# --------------------------------------------------------------------------
# Static inventories (verify_w5_18.py re-derives each entry from the PE bytes).
PLAYER_READS = [
    # (rva, function, register_expr, width, offset_expr)
    (0x166EA42, '166E970', 'rdi', 'qword', '[rdi + 8]'),
    (0x166EE69, '166E970', 'rdi', 'qword', '[rdi + 0x130]'),
    (0x166EE73, '166E970', 'rdi', 'dword', '[rdi + 0x234]'),
    (0x166F350, '166E970', 'rdi', 'qword', '[rdi + 0x130]'),
    (0x166F35E, '166E970', 'rdi', 'dword', '[rdi + 0x234]'),
    (0x16716A8, '166E970', 'rdi', 'qword', '[rdi + 0xf8]'),
    (0x1670A8B, '166E970', 'rdi', 'word', '[rdi + r8 + 0xfc]'),
    (0x1671EE9, '166E970', 'rdi', 'byte', '[rdi + rax + 0x54]'),
    (0x1672307, '16721F0', 'rsi', 'dword', '[rsi + 0x234]'),
    (0x16723B2, '16721F0', 'rsi', 'word', '[rsi + 0x260]'),
    (0x16723DE, '16721F0', 'rsi', 'byte', '[rsi + 0x1ee]'),
    (0x16723EB, '16721F0', 'rsi', 'byte', '[rsi + 0x275]'),
    (0x16724DF, '16721F0', 'rsi', 'word', '[rsi + 0x1d6]'),
    (0x16724EE, '16721F0', 'rsi', 'word', '[rsi + 0x1d4]'),
    (0x1672550, '16721F0', 'rsi', 'word', '[rsi + 0x266]'),
    (0x1672557, '16721F0', 'rsi', 'word', '[rsi + 0x264]'),
    (0x16727F1, '16721F0', 'rsi', 'dword', '[rsi + 0x244]'),
    (0x1672A1C, '16721F0', 'rsi', 'dword', '[rsi + 0x250]'),
    (0x167297A, '16721F0', 'rsi', 'qword', '[rsi + 0xe8]'),
    (0x1685FD3, '1685FB0', 'rcx', 'word', '[rcx + 0x260]'),
]

DESCRIPTOR_RVA = 0x4E893BC        # ACTUAL_PLAYER vtable-0x1C descriptor (dword+4=640, +8=680)
DESCRIPTOR_RVA_HYBRID = 0x50EAAD4  # hybrid: 888 / 928 (+0xF8 shift)
SUBOBJ_A_VT_RVA = 0x4E89908       # player+0x288 (normal), vtbl+0x130 -> 0xFDEC60
LOOKUP_DESCRIPTOR_RVA = 0x4C58BBC  # {doy=1, year=0x76C} + token bytes; vtbl+0x130 argument

# RIP-relative float ops in 166E970/16721F0/1685FB0 + pipeline helpers.
# Each tuple: (func, insn_rva, mnemonic, target_rva, value). Re-derived by verify_w5_18.py.
FLOAT_STAGES = [
    ('166E970', 0x166f943, 'mulss', 0x4c5ece4, 3.0),
    ('166E970', 0x166f96a, 'mulss', 0x4e22840, 2.25),
    ('166E970', 0x166f974, 'mulss', 0x4c83e10, 1.5),
    ('166E970', 0x166fa43, 'movss', 0x4de7e88, 1.0499999523162842),
    ('166E970', 0x166fe26, 'movss', 0x4c9cd50, 2.0),
    ('166E970', 0x166ff75, 'mulss', 0x4dfd068, 0.8999999761581421),
    ('166E970', 0x16700fd, 'movss', 0x4c58a74, 1.0),
    ('166E970', 0x1670149, 'movss', 0x4c5d400, 1.100000023841858),
    ('166E970', 0x167016a, 'mulss', 0x4e51bd0, 1.350000023841858),
    ('166E970', 0x1670183, 'mulss', 0x4dfa0a8, 0.800000011920929),
    ('166E970', 0x167026d, 'movss', 0x4c5ed64, 0.949999988079071),
    ('166E970', 0x16702c5, 'movss', 0x4c5ece4, 3.0),
    ('166E970', 0x16708c0, 'mulss', 0x4de7e80, 1.25),
    ('166E970', 0x16708ce, 'mulss', 0x4c9cd58, 1.149999976158142),
    ('166E970', 0x1670958, 'mulsd', 0x4dfd120, 1.25),
    ('166E970', 0x16709f5, 'mulsd', 0x4c9d328, 1.2),
    ('166E970', 0x1670bd2, 'mulss', 0x4c594d0, 0.75),
    ('166E970', 0x167133a, 'mulsd', 0x4dfd078, 0.2),
    ('166E970', 0x1671380, 'mulsd', 0x4dfd078, 0.2),
    ('166E970', 0x1671533, 'divss', 0x4c58a78, 100.0),
    ('166E970', 0x167160f, 'mulsd', 0x4c9d328, 1.2),
    ('166E970', 0x1671683, 'mulsd', 0x4c8d848, 1.1),
    ('166E970', 0x1671715, 'mulsd', 0x4c8d848, 1.1),
    ('166E970', 0x1671b57, 'divss', 0x4c58a78, 100.0),
    ('166E970', 0x1671c4d, 'mulss', 0x4de7e80, 1.25),
    ('166E970', 0x1671d8f, 'mulss', 0x4c5bfe0, 1.2000000476837158),
    ('166E970', 0x1671ea6, 'movss', 0x4c5ed64, 0.949999988079071),
    ('166E970', 0x1671f01, 'mulss', 0x4dfd118, 0.6499999761581421),
    ('166E970', 0x1671f23, 'mulss', 0x4dfa0a8, 0.800000011920929),
    ('166E970', 0x1671f3b, 'mulss', 0x4c594d0, 0.75),
    ('166E970', 0x1671f5a, 'mulss', 0x4c786c0, 0.8500000238418579),
    ('166E970', 0x1671f6e, 'mulss', 0x4c786c0, 0.8500000238418579),
    ('166E970', 0x1671f89, 'mulss', 0x4dfd068, 0.8999999761581421),
    ('166E970', 0x1671fa2, 'movss', 0x4c786c0, 0.8500000238418579),
    ('166E970', 0x167214d, 'mulss', 0x4de7e88, 1.0499999523162842),
    ('166E970', 0x1672166, 'mulss', 0x4de7e80, 1.25),
    ('166E970', 0x1672186, 'mulss', 0x4de7e80, 1.25),
    ('166E970', 0x16721a0, 'mulss', 0x4de7e88, 1.0499999523162842),
    ('166E970', 0x16721aa, 'mulss', 0x4c5d400, 1.100000023841858),
    ('16721F0', 0x167247a, 'divss', 0x4e216c8, 500.0),
    ('16721F0', 0x167248e, 'subss', 0x4c5bcd8, 9.223372036854776e+18),
    ('16721F0', 0x16724cd, 'mulss', 0x4c5d400, 1.100000023841858),
    ('16721F0', 0x1672562, 'mulss', 0x4de7e88, 1.0499999523162842),
    ('16721F0', 0x1672626, 'divss', 0x4e216c8, 500.0),
    ('16721F0', 0x16726b1, 'mulss', 0x4c5ed64, 0.949999988079071),
    ('16721F0', 0x16726da, 'mulss', 0x4dfd068, 0.8999999761581421),
    ('16721F0', 0x16726f8, 'mulss', 0x4c594d0, 0.75),
    ('16721F0', 0x1672726, 'mulsd', 0x4c58c00, 0.5),
    ('16721F0', 0x1672739, 'mulss', 0x4c609a4, 0.5),
    ('16721F0', 0x16727d2, 'divss', 0x4c58a78, 100.0),
    ('16721F0', 0x16728bf, 'mulsd', 0x4dfd040, 0.75),
    ('16721F0', 0x1672a92, 'mulss', 0x4dfd068, 0.8999999761581421),
    ('16721F0', 0x1672ae4, 'divss', 0x4c91078, 1000.0),
    ('16721F0', 0x1672aec, 'maxss', 0x4c5ed0c, 0.009999999776482582),
    ('16721F0', 0x1672af4, 'minss', 0x4c58a74, 1.0),
    ('16721F0', 0x1672b0c, 'mulss', 0x4c609a4, 0.5),
    ('16721F0', 0x1672c03, 'divss', 0x4c91078, 1000.0),
    ('16721F0', 0x1672c0b, 'maxss', 0x4c5ed0c, 0.009999999776482582),
    ('16721F0', 0x1672c23, 'minss', 0x4c58a74, 1.0),
    ('16721F0', 0x1672c2b, 'mulss', 0x4c609a4, 0.5),
    ('16721F0', 0x1672e2c, 'mulss', 0x4c5ed44, 0.10000000149011612),
    ('1685FB0', 0x1686178, 'divss', 0x4e216c8, 500.0),
    ('1685FB0', 0x16861da, 'mulss', 0x4c5ed64, 0.949999988079071),
    ('1685FB0', 0x16861f7, 'mulss', 0x4dfd068, 0.8999999761581421),
    ('1685FB0', 0x1686205, 'mulss', 0x4c594d0, 0.75),
    ('1685FB0', 0x1686233, 'mulsd', 0x4c58c00, 0.5),
    ('1685FB0', 0x1686246, 'mulss', 0x4c609a4, 0.5),
    ('1685FB0', 0x1686276, 'mulss', 0x4dfd068, 0.8999999761581421),
    ('1687620', 0x1687956, 'movss', 0x4c609a4, 0.5),
    ('1687620', 0x1687970, 'movss', 0x4c609ac, 0.699999988079071),
    ('1687620', 0x1687adf, 'movss', 0x4dfd140, 0.550000011920929),
    ('1687620', 0x1687ae9, 'movss', 0x4c58a74, 1.0),
    ('1687620', 0x1687af3, 'movss', 0x4c5d400, 1.100000023841858),
    ('1687620', 0x1687afd, 'movss', 0x4dfd068, 0.8999999761581421),
    ('1687620', 0x1687b07, 'movss', 0x4c5bfe0, 1.2000000476837158),
    ('1687620', 0x1687b11, 'movss', 0x4c609ac, 0.699999988079071),
    ('1687620', 0x1687b1b, 'movss', 0x4c609a4, 0.5),
    ('1687620', 0x1687b81, 'movss', 0x4dfd068, 0.8999999761581421),
    ('1687620', 0x1687d69, 'movss', 0x4dfd068, 0.8999999761581421),
    ('1687620', 0x1687ffb, 'mulss', 0x4c786c0, 0.8500000238418579),
    ('1687620', 0x168801b, 'addss', 0x4e891f0, -0.30000001192092896),
    ('1687620', 0x1688038, 'addss', 0x4c5ed44, 0.10000000149011612),
    ('1687620', 0x1688042, 'addss', 0x4e1df74, -0.10000000149011612),
    ('1687620', 0x168804c, 'addss', 0x4e1df7c, -0.20000000298023224),
    ('1687620', 0x16880af, 'addss', 0x4e22854, -0.3499999940395355),
    ('1688520', 0x16886ea, 'movss', 0x4c58a74, 1.0),
    ('1688520', 0x168873d, 'movss', 0x4c5d400, 1.100000023841858),
    ('1688520', 0x168877e, 'movss', 0x4de7e88, 1.0499999523162842),
    ('1688520', 0x16887a3, 'movss', 0x4dfa0a8, 0.800000011920929),
    ('1688520', 0x16887b0, 'movss', 0x4c609a4, 0.5),
    ('1688520', 0x1688808, 'movss', 0x4dfd068, 0.8999999761581421),
    ('1688520', 0x1688878, 'movss', 0x4c9cd54, 1.2999999523162842),
    ('1688520', 0x1688882, 'movss', 0x4c5bfe0, 1.2000000476837158),
    ('1688520', 0x168888c, 'movss', 0x4e89290, 1.4000000953674316),
    ('1688520', 0x1688896, 'movss', 0x4e89280, 1.3499999046325684),
    ('1688520', 0x16888ac, 'movss', 0x4c609a4, 0.5),
    ('1688520', 0x16888e0, 'addss', 0x4ca58e0, 0.25),
    ('1688520', 0x1688948, 'movsd', 0x4dfd128, 1.05),
    ('1688520', 0x168895a, 'mulsd', 0x4e89298, 1.03),
    ('1688520', 0x1688968, 'addss', 0x4ca58e0, 0.25),
    ('1688520', 0x1688972, 'addss', 0x4c609a4, 0.5),
    ('1688520', 0x168897d, 'maxss', 0x4c609a4, 0.5),
    ('1688520', 0x16889a9, 'divss', 0x4e4df28, -200.0),
    ('1688520', 0x16889b1, 'addss', 0x4c58a74, 1.0),
    ('16881D0', 0x1688321, 'divss', 0x4e216c8, 500.0),
    ('16881D0', 0x1688329, 'maxss', 0x4c5ed0c, 0.009999999776482582),
    ('16881D0', 0x1688331, 'minss', 0x4c58a74, 1.0),
    ('16881D0', 0x1688475, 'divss', 0x4e21674, 300.0),
    ('16881D0', 0x168847d, 'maxss', 0x4c5ed0c, 0.009999999776482582),
    ('16881D0', 0x1688485, 'minss', 0x4c58a74, 1.0),
    ('16881D0', 0x16884f7, 'mulss', 0x4c9cd58, 1.149999976158142),
    ('1686290', 0x168638a, 'movss', 0x4dfd068, 0.8999999761581421),
    ('1686290', 0x16864de, 'movss', 0x4dff0e8, 0.44999998807907104),
    ('1686290', 0x168651c, 'divss', 0x4e89274, 1825.0),
    ('1686290', 0x1686524, 'maxss', 0x4c5ed44, 0.10000000149011612),
    ('1686290', 0x168652c, 'minss', 0x4dfd068, 0.8999999761581421),
    ('1686290', 0x1686538, 'mulss', 0x4c609a4, 0.5),
    ('1686560', 0x16867a2, 'divss', 0x4e2167c, 600.0),
    ('1686560', 0x16867aa, 'maxss', 0x4c5ed0c, 0.009999999776482582),
    ('1686560', 0x16867b2, 'movss', 0x4c58a74, 1.0),
    ('1686560', 0x168685a, 'divss', 0x4c9b010, 450.0),
    ('1686560', 0x168686a, 'addss', 0x4c5d3d8, 0.20000000298023224),
    ('1686560', 0x1686872, 'maxss', 0x4c5ed0c, 0.009999999776482582),
    ('1686560', 0x168687a, 'movss', 0x4c58a74, 1.0),
    ('1686560', 0x16869c7, 'mulss', 0x4c83e10, 1.5),
    ('1686560', 0x16869e4, 'mulsd', 0x4dff020, 0.9),
    ('1686560', 0x1686a08, 'mulss', 0x4dfd068, 0.8999999761581421),
    ('16A4460', 0x16a4510, 'divss', 0x4e21688, 10000.0),
    ('16A4460', 0x16a4518, 'addss', 0x4c58a74, 1.0),
    ('16A4460', 0x16a459f, 'mulsd', 0x4c9d330, 0.8),
    ('16A4460', 0x16a45b3, 'mulsd', 0x4dff020, 0.9),
    ('16A4460', 0x16a465c, 'movss', 0x4dfd068, 0.8999999761581421),
    ('16A4460', 0x16a4669, 'addss', 0x4c5ed44, 0.10000000149011612),
    ('16A4460', 0x16a4671, 'movss', 0x4c58a74, 1.0),
    ('16A4460', 0x16a4680, 'divss', 0x4c83e10, 1.5),
    ('16A4460', 0x16a4849, 'mulsd', 0x4dfa0a0, 0.1),
    ('16A4460', 0x16a4fa6, 'divss', 0x4e216c8, 500.0),
    ('16A4460', 0x16a4fba, 'subss', 0x4c5bcd8, 9.223372036854776e+18),
    ('16A4460', 0x16a4ff6, 'mulss', 0x4c5d400, 1.100000023841858),
    ('16A4460', 0x16a5055, 'divss', 0x4e216c8, 500.0),
    ('16A4460', 0x16a50d4, 'divss', 0x4c58a78, 100.0),
    ('16880C0', 0x16881a5, 'mulss', 0x4ca58e0, 0.25),
]

FLOAT_UNIQUE_VALUES = sorted(set(v for *_, v in FLOAT_STAGES))

# Diag sink events: call 0x3494330(arg5, {code, value, aux}) with code imm at [rsp+0x11c]
# (or packed movabs qword). (code, anchor_rva). Anchor insn must contain the imm token.
DIAG_EVENTS = [
    (2, 0x166E9C6), (1, 0x166EA0D), (44, 0x166EE92), (4, 0x166EF5B), (40, 0x166F049),
    (17, 0x166F6C5), (15, 0x166F78B), (8, 0x166F9B1), (9, 0x166FB24), (10, 0x166FB9A),
    (11, 0x1672113), (12, 0x1670317), (13, 0x167009F), (14, 0x16705E8), (16, 0x1670916),
    (18, 0x1671B06), (19, 0x1670F71), (20, 0x1671060), (21, 0x16710DF), (3, 0x16703C9),
    (29, 0x1671B7C), (30, 0x1671DA7), (31, 0x16711F2), (32, 0x16713C3), (34, 0x1670BF1),
    (37, 0x1671FC2), (38, 0x167155C), (39, 0x16719C4), (41, 0x1671C69), (42, 0x1670DD2),
    (43, 0x16701A2), (45, 0x166FFA0), (5, 0x16704FF), (15, 0x1671844), (28, 0x16718D3),
    (25, 0x167178C), (27, 0x1672045),
]



# --------------------------------------------------------------------------
# Empirical estimator [L4] -- NOT the native engine. Log-target gradient boosting
# over snapshot-observable features; UID-fold protocol as in W4-01.
FEATURES = ['ca', 'pa', 'rep', 'home', 'world', 'age', 'expiry_days', 'has_contract',
            'has_team', 'hybrid', 'b275', 'height', 'wage', 'team_rep_proxy',
            'team_ca_proxy', 'team_n', 'pos0', 'f244_pos', 'f244_log', 'd250sent',
            'mask0', 'mask1', 'pa_ca', 'static_quote']


def train_empirical_log_gbm(train_df, test_df, folds=5, seed=42):
    from sklearn.ensemble import HistGradientBoostingRegressor
    CAPV = CAP
    ord_tr = (train_df.value > 0) & (train_df.value < CAPV)
    ord_te = (test_df.value > 0) & (test_df.value < CAPV)
    pred = np.full(len(test_df), np.nan)
    for fold in range(folds):
        kept = train_df[ord_tr & (train_df.index % folds != fold)]
        sel = np.where(ord_te & (test_df.index % folds == fold))[0]
        if not len(sel):
            continue
        mdl = HistGradientBoostingRegressor(max_iter=500, max_leaf_nodes=127,
                                            min_samples_leaf=10, learning_rate=0.06,
                                            random_state=seed, early_stopping=False)
        mdl.fit(kept[FEATURES], np.log1p(kept.value))
        pred[sel] = np.expm1(mdl.predict(test_df.iloc[sel][FEATURES]))
    return pred
