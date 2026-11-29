#!/usr/bin/env python3
"""FM27 v4000 extended server member readers and in-memory roundtrip checks.

Covers server/simple_vars, server/table_extra_9 and server/table_extra_3.
Unknown branches fail closed. No game or editor process is launched. Runtime
reports are written under FM27_WORK_DIR (default .work).

CLI: --build | --selftest; exit 0 = all closed, 1 = held/failed, 2 = fatal.
The optional named-club sample join uses FM27_EXT5_SAMPLE_DBIDS (comma-separated
IDs from your own database); names are always replaced with Example Club labels.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path
from struct import Struct, error as StructError
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402

OUT = cfg.SCRATCH_DIR / 'ext5_server_extra' / 'out'
HEADER = Struct('<6sH')
COUNT = Struct('<I')
U8 = Struct('<B')
U16 = Struct('<H')
U32 = Struct('<I')
U64 = Struct('<Q')
S8 = Struct('<b')
S32 = Struct('<i')
SIMPLE_PRE = Struct('<HIHHI')
SIMPLE_POST = Struct('<IIQH')
CLUB_LOAN = Struct('<BIIIIIBBBI')  # 0x14141F000; 0x1408A0670 date words


class WireError(ValueError):
    pass


def check(ok, message):
    if not ok:
        raise WireError(message)


def header(data):
    check(len(data) >= HEADER.size, 'truncated tad. header')
    check(HEADER.unpack_from(data) == (cfg.DAT_MAGIC, cfg.DB_VERSION),
          'expected v4000 tad. header')


class Cursor:
    def __init__(self, data, pos=0):
        self.data = memoryview(data)
        self.pos = pos

    def take(self, n):
        end = self.pos + n
        if end > len(self.data):
            raise WireError(f'truncated at {self.pos}: need {n}B')
        chunk = self.data[self.pos:end].tobytes()
        self.pos = end
        return chunk

    def u8(self):
        v = U8.unpack_from(self.data, self.pos)[0]
        self.pos += 1
        return v

    def u16(self):
        v = U16.unpack_from(self.data, self.pos)[0]
        self.pos += 2
        return v

    def u32(self):
        v = U32.unpack_from(self.data, self.pos)[0]
        self.pos += 4
        return v

    def u64(self):
        v = U64.unpack_from(self.data, self.pos)[0]
        self.pos += 8
        return v

    def s8(self):
        v = S8.unpack_from(self.data, self.pos)[0]
        self.pos += 1
        return v

    def s32(self):
        v = S32.unpack_from(self.data, self.pos)[0]
        self.pos += 4
        return v

    def blob(self):
        n = self.u32()
        return n, self.take(n)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ==================================================================== #
#  A. server/simple_vars — editor.exe 0x1406E40F0                       #
# ==================================================================== #

def sv_ee31d0(c):
    """sub_140EE31D0: u8 v16; u8 n; n x (u8 tag; tag==1 -> u8 + 69B)."""
    v16 = c.u8()
    n = c.u8()
    elems = []
    for _ in range(n):
        tag = c.u8()
        if tag == 1:
            elems.append((tag, c.u8(), c.take(69)))
        else:
            elems.append((tag,))
    return v16, elems


def sv_ed1690(c):
    """sub_140ED1690: u8; u32 n; n x u32."""
    flag = c.u8()
    n = c.u32()
    return flag, [c.u32() for _ in range(n)]


def sv_ed2250(c):
    """sub_140ED2250: u8; u32 n; n x sub_140ED1690."""
    flag = c.u8()
    n = c.u32()
    return flag, [sv_ed1690(c) for _ in range(n)]


def sv_f33440(c):
    """sub_140F33440: u16 head; u32 outer; outer x (u32; u16; u32 mid;
    mid x (u16; u32 in; in x (s8, s32)))."""
    head = c.u16()
    outer = c.u32()
    groups = []
    for _ in range(outer):
        a = c.u32()
        b = c.u16()
        mid = c.u32()
        mids = []
        for _ in range(mid):
            key = c.u16()
            nin = c.u32()
            entries = [(c.s8(), c.s32()) for _ in range(nin)]
            mids.append((key, entries))
        groups.append((a, b, mids))
    return head, groups


def sv_f34e10(c):
    """sub_140F34E10: u8; u32 n; n x (u32; u8; u32 m<=0x46; m x u32)."""
    flag = c.u8()
    n = c.u32()
    elems = []
    for _ in range(n):
        a = c.u32()
        b = c.u8()
        m = c.u32()
        check(m <= 0x46, f'f34e10 array {m} > 0x46 (VA 0x140F34F51)')
        elems.append((a, b, [c.u32() for _ in range(m)]))
    return flag, elems


def sv_f350f0(c):
    """sub_140F350F0: u8; u32 n; n x (3 u8; u32 A<=0x46 + 4A; u8; u32 B + 4B;
    u8; u32 C + 4C)."""
    flag = c.u8()
    n = c.u32()
    elems = []
    for _ in range(n):
        x, y, z = c.u8(), c.u8(), c.u8()
        a = c.u32()
        check(a <= 0x46, 'f350f0 A > 0x46')
        av = [c.u32() for _ in range(a)]
        w1 = c.u8()
        b = c.u32()
        check(b <= 0x46, 'f350f0 B > 0x46')
        bv = [c.u32() for _ in range(b)]
        w2 = c.u8()
        cc = c.u32()
        check(cc <= 0x46, 'f350f0 C > 0x46')
        cv = [c.u32() for _ in range(cc)]
        elems.append((x, y, z, av, w1, bv, w2, cv))
    return flag, elems


def sv_1495e0(c):
    """sub_1401495E0: u32 n; n x u8 (byte vector)."""
    n = c.u32()
    return c.take(n)


def sv_ed0c70(c):
    """sub_140ED0C70: u8; u8 n; n x (u8 tag; tag==1 -> u8 sel; 52B if sel>9
    else 51B)."""
    v26 = c.u8()
    n = c.u8()
    elems = []
    for _ in range(n):
        tag = c.u8()
        if tag == 1:
            sel = c.u8()
            elems.append((tag, sel, c.take(52 if sel > 9 else 51)))
        else:
            elems.append((tag,))
    return v26, elems


def sv_eed940(c):
    """sub_140EED940 string object (DB 4000 = 0x0FA0): u8; sub_140777D50 4B id;
    16B SSO; u8; u16; u8 wide-n; n x 8B; u8 v92; u8 v87; u32 n31; n31 x 31B;
    sub_140C41A00 (u8 tag; u32 m; m x u8; 2B or 4B); sub_140C41DF0."""
    c.u8()
    strid = c.u32()
    sso = c.take(16)
    c.u8()
    c.u16()
    wide_n = c.u8()
    wides = [c.take(8) for _ in range(wide_n)]
    v92 = c.u8()
    check(v92 == 0, f'eed940 v92={v92} unhandled (VA 0x140EED940)')
    v87 = c.u8()
    check(v87 == 0, f'eed940 v87={v87} unhandled (VA 0x140EED940)')
    n31 = c.u32()
    blocks = [c.take(31) for _ in range(n31)]
    tag = c.u8()
    m = c.u32()
    bytesm = [c.u8() for _ in range(m)]
    c.take(2 if tag <= 2 else 4)
    c.take(12)
    c.take(8)
    m2 = c.u32()
    check(m2 == 0, f'eed940 C41DF0 entries {m2} unhandled')
    c.u8()
    c.take(4)
    c.take(7)
    c.take(8)
    c.take(4)
    c.u8()
    return dict(id=strid, sso=sso, wides=wides, blocks=blocks)


def decode_simple_vars_server(data: bytes) -> dict:
    """server/simple_vars, editor.exe 0x1406E40F0 (a3=1, a5=1; a6 tail =
    u8 flag + 4 height tables per sub_140EDFF60).  66,669B consumed exactly."""
    header(data)
    c = Cursor(data, 8)
    f = {}
    f['marker'] = c.u16()
    f['value_1776'] = c.u32()
    f['value_1828'] = c.u16()
    f['value_1830'] = c.u16()
    tl, tag = c.blob()
    f['build_tag'] = tag
    f['date_1848'] = c.u32()
    f['value_1852'] = c.u32()
    f['value_1856'] = c.u64()
    f['year'] = c.u16()
    f['v172'] = c.u16()
    f['v175'] = c.u32()
    f['f1968'] = c.u32()
    f['f1929'] = c.u8()
    f['f1930'] = c.u8()
    f['f1924'] = c.u32()
    f['ee31d0'] = sv_ee31d0(c)
    f['ed2250'] = sv_ed2250(c)
    f['f33440'] = sv_f33440(c)
    f['f34e10'] = sv_f34e10(c)
    f['f350f0'] = sv_f350f0(c)
    f['bytes_1495e0'] = sv_1495e0(c)
    f['ed0c70'] = sv_ed0c70(c)
    n1, blobs1 = c.u32(), []
    for _ in range(n1):
        blobs1.append(c.blob())
    n2, blobs2 = c.u32(), []
    for _ in range(n2):
        blobs2.append(c.blob())
    n3 = c.u32()
    check(n3 == 0, 'nonempty 0x140EED940 string objects not supported')
    f['blobs1'] = blobs1
    f['blobs2'] = blobs2
    f['flag_2184'] = c.u8()
    tables = []
    for _ in range(4):
        n = c.u32()
        tables.append([c.take(6) for _ in range(n)])
    f['height_tables'] = tables
    check(c.pos == len(data),
          'simple_vars server: trailing bytes at %d' % c.pos)
    return f


def encode_simple_vars_server(f):
    out = bytearray(HEADER.pack(cfg.DAT_MAGIC, cfg.DB_VERSION))
    tag = f['build_tag']
    out += SIMPLE_PRE.pack(f['marker'], f['value_1776'], f['value_1828'],
                           f['value_1830'], len(tag))
    out += tag
    out += SIMPLE_POST.pack(f['date_1848'], f['value_1852'], f['value_1856'],
                            f['year'])
    out += U16.pack(f['v172']) + U32.pack(f['v175']) + U32.pack(f['f1968'])
    out += U8.pack(f['f1929']) + U8.pack(f['f1930']) + U32.pack(f['f1924'])
    v16, ee = f['ee31d0']
    out += U8.pack(v16) + U8.pack(len(ee))
    for e in ee:
        out += U8.pack(e[0])
        if e[0] == 1:
            out += U8.pack(e[1]) + e[2]
    ed_flag, ed_vecs = f['ed2250']
    out += U8.pack(ed_flag) + U32.pack(len(ed_vecs))
    for vec_flag, vec in ed_vecs:
        out += U8.pack(vec_flag) + U32.pack(len(vec))
        for v in vec:
            out += U32.pack(v)
    f33_head, f33 = f['f33440']
    out += U16.pack(f33_head) + U32.pack(len(f33))
    for a, b, mids in f33:
        out += U32.pack(a) + U16.pack(b) + U32.pack(len(mids))
        for key, entries in mids:
            out += U16.pack(key) + U32.pack(len(entries))
            for k, v in entries:
                out += S8.pack(k) + S32.pack(v)
    f34_flag, f34 = f['f34e10']
    out += U8.pack(f34_flag) + U32.pack(len(f34))
    for a, b, arr in f34:
        out += U32.pack(a) + U8.pack(b) + U32.pack(len(arr))
        for v in arr:
            out += U32.pack(v)
    f35_flag, f35 = f['f350f0']
    out += U8.pack(f35_flag) + U32.pack(len(f35))
    for x, y, z, av, w1, bv, w2, cv in f35:
        out += U8.pack(x) + U8.pack(y) + U8.pack(z)
        out += U32.pack(len(av))
        for v in av:
            out += U32.pack(v)
        out += U8.pack(w1) + U32.pack(len(bv))
        for v in bv:
            out += U32.pack(v)
        out += U8.pack(w2) + U32.pack(len(cv))
        for v in cv:
            out += U32.pack(v)
    out += U32.pack(len(f['bytes_1495e0'])) + f['bytes_1495e0']
    v26, elems = f['ed0c70']
    out += U8.pack(v26) + U8.pack(len(elems))
    for e in elems:
        out += U8.pack(e[0])
        if e[0] == 1:
            out += U8.pack(e[1]) + e[2]
    out += U32.pack(len(f['blobs1']))
    for _, b in f['blobs1']:
        out += U32.pack(len(b)) + b
    out += U32.pack(len(f['blobs2']))
    for _, b in f['blobs2']:
        out += U32.pack(len(b)) + b
    out += U32.pack(0)  # no 0x140EED940 objects in this archive
    out += U8.pack(f['flag_2184'])
    for table in f['height_tables']:
        out += U32.pack(len(table))
        for entry in table:
            if len(entry) != 6:
                raise WireError('height-table entry must be 6B')
            out += entry
    return bytes(out)


# =================================================================== #
#  B. server/table_extra_9 - editor.exe 0x140A6C150                     #
# =================================================================== #

def ntc_kit(c):
    """TEAM_KIT_FOR_YEAR (27B): u8 tag; u8 colour; 5 x u16 RGB555; u8; 14B raw.
    sub_1410D61D0 (12B) + kit-loop tag byte + 14B raw."""
    tag = c.u8()
    colour = c.u8()
    rgbs = [c.u16() for _ in range(5)]
    extra = c.u8()
    raw = c.take(14)
    return (tag, colour, rgbs, extra, raw)


def ntc_fan_ban(c):
    """FAN_BAN (20B): u8; 8B@+4; u8@+0; u8@+1; u8@+2; u32@+12; u32@+16."""
    blk = c.u8()
    raw4 = c.take(8)
    a = c.u8()
    b = c.u8()
    d = c.u8()
    w12 = c.u32()
    w16 = c.u32()
    return (blk, raw4, a, b, d, w12, w16)


def ntc_link(c):
    """Container +48 entry (6B): u8; u32; u8."""
    a = c.u8()
    w = c.u32()
    b = c.u8()
    return (a, w, b)


def poly_starting_player_record(c):
    """sub_1410208A0 (STARTING_PLAYER_RECORD_INFO, tag 9): 8B; u16; 8B; u16;
    4 x sub_140001A00 strings.  0x1410208A0."""
    q1 = c.take(8)
    w1 = c.u16()
    q2 = c.take(8)
    w2 = c.u16()
    strs = []
    for _ in range(4):
        n, b = c.blob()
        strs.append(b)
    return ('STARTING_PLAYER_RECORD', q1, w1, q2, w2, strs)


def poly_next_sale_percentage(c):
    """sub_14101EF30 (NEXT_SALE_PERCENTAGE_INFO, tag 5): 8B; u32; u8;
    ver>=0xE7A -> u16; u32; u32; u8; u8 = 25B."""
    return ('NEXT_SALE_PCT', c.take(8), c.u32(), c.u8(), c.u16(), c.u32(),
            c.u32(), c.u8(), c.u8())


def poly_award_bonus(c):
    """editor.exe 0x14101E5C0, tag 1: 0x14078EBA0 uses the server archive's
    compact u32 reference (stream flag 2, context +1874, 32-bit index mode).
    Row 586 body at 634889 ends at 634912, immediately before real tag 6.
    The noncompact reference grammar falsely turns later payload into tag 55.
    """
    return ('AWARD_BONUS', c.take(8), c.u16(), c.u32(), c.u32(),
            c.u8(), c.u32())


def _encode_poly(p):
    kind = p[0]
    if kind in _POLY_KIND_TO_TAG:
        return U8.pack(_POLY_KIND_TO_TAG[kind]) + _encode_poly_fields(p)
    raise WireError('poly %s encode unimplemented' % kind)


def _encode_poly_fields(p):
    kind = p[0]
    if kind == 'STARTING_PLAYER_RECORD':
        _, q1, w1, q2, w2, strs = p
        out = bytearray(q1 + U16.pack(w1) + q2 + U16.pack(w2))
        for s in strs:
            out += U32.pack(len(s)) + s
        return bytes(out)
    if kind == 'NEXT_SALE_PCT':
        _, q8, u1, b1, w, u2, u3, b2, b3 = p
        return (q8 + U32.pack(u1) + U8.pack(b1) + U16.pack(w)
                + U32.pack(u2) + U32.pack(u3) + U8.pack(b2) + U8.pack(b3))
    if kind == 'COMP_BONUS':
        _, head8, sub, tail = p
        return (head8 + sub[0] + U32.pack(sub[1]) + U32.pack(sub[2])
                + U32.pack(sub[3]) + U16.pack(sub[4]) + U8.pack(sub[5])
                + U32.pack(sub[6]) + U32.pack(sub[7]) + U8.pack(sub[8])
                + U32.pack(sub[9]) + U8.pack(sub[10]) + U32.pack(tail))
    if kind == 'BUY_BACK':
        _, q8, u1, u2, u3, u4 = p
        return q8 + U32.pack(u1) + U32.pack(u2) + U32.pack(u3) + U32.pack(u4)
    if kind == 'APP_MONEY':
        _, q8, u1, u2, w1, w2, b1 = p
        return (q8 + U32.pack(u1) + U32.pack(u2) + U16.pack(w1)
                + U16.pack(w2) + U8.pack(b1))
    if kind == 'CUP_POINTS':
        _, entries = p
        out = bytearray(U8.pack(len(entries)))
        for a, b in entries:
            out += U16.pack(a) + U16.pack(b)
        return bytes(out)
    if kind == 'AWARD_BONUS':
        _, head8, w, ref, a, b, d = p
        return head8 + U16.pack(w) + U32.pack(ref) + U32.pack(a) + U8.pack(b) + U32.pack(d)
    if kind == 'TESTIMONIAL':
        _, entries = p
        out = bytearray(U32.pack(len(entries)))
        for entry in entries:
            out += U8.pack(entry[0])
            out += U32.pack(len(entry[1]))
            for t in entry[1]:
                out += _encode_typed_value(t)
            out += (U32.pack(entry[2]) + U32.pack(entry[3])
                    + U32.pack(entry[4]) + U8.pack(entry[5]) + U8.pack(entry[6])
                    + U32.pack(len(entry[7])))
            for v in entry[7]:
                out += U32.pack(v)
        return bytes(out)
    raise WireError('poly fields %s encode unimplemented' % kind)


_POLY_KIND_TO_TAG = {
    'STARTING_PLAYER_RECORD': 9, 'NEXT_SALE_PCT': 5, 'COMP_BONUS': 4,
    'BUY_BACK': 7, 'APP_MONEY': 6, 'CUP_POINTS': 16,
    'AWARD_BONUS': 1, 'TESTIMONIAL': 38,
}


def poly_appearance_money(c):
    """sub_14101F980 (APPEARANCE_MONEY_INFO, tag 6): 8B; u32; u32;
    ver>=0xE57 -> u16; u16; u8 = 21B."""
    return ('APP_MONEY', c.take(8), c.u32(), c.u32(), c.u16(), c.u16(), c.u8())


def poly_competition_bonus(c):
    """sub_14101DFC0 (COMPETITION_BONUS_INFO, tag 4): 8B; sub_141529D80
    (31B: 2B; u32; u32; u32; u16; u8; u32; u32; u8; u32; u8); u32 = 43B."""
    head8 = c.take(8)
    sub = (c.take(2), c.u32(), c.u32(), c.u32(), c.u16(), c.u8(), c.u32(),
           c.u32(), c.u8(), c.u32(), c.u8())
    tail = c.u32()
    return ('COMP_BONUS', head8, sub, tail)


def poly_player_buy_back(c):
    """editor.exe 0x14101D2F0, PLAYER_BUY_BACK_INFO (tag 7, vtable 0x141D54168)."""
    return ('BUY_BACK', c.take(8), c.u32(), c.u32(), c.u32(), c.u32())


def poly_club_cup_points(c):
    """sub_1410225D0 (CLUB_CUP_POINTS, tag 16): u8 n; n x (u16, u16)."""
    n = c.u8()
    return ('CUP_POINTS', [(c.u16(), c.u16()) for _ in range(n)])


def club_typed_value(c):
    """sub_1408C0B80: u8 type; payload per type (0x1408C0B80 switch:
    0/6/7/10/11/14/26 none; 1/2 u32; 3 u8; 5 u64; 15 u64; 17 u8; 18/20 u16;
    19 u8; 21 u32; 24 u64; 25 u32; 27 u64)."""
    t = c.u8()
    if t in (0, 6, 7, 10, 11, 14, 26):
        return (t,)
    if t in (1, 2):
        return (t, c.u32())
    if t in (3, 17, 19):
        return (t, c.u8())
    if t in (18, 20):
        return (t, c.u16())
    if t in (5, 15, 24, 27):
        return (t, c.u64())
    if t in (21, 25):
        return (t, c.u32())
    raise WireError('club_typed_value type %d unimplemented' % t)


def club_vector16(c):
    """sub_1408C1700: u32 n; n x sub_1408C0B80 typed values."""
    n = c.u32()
    return [club_typed_value(c) for _ in range(n)]


def club_u32vec(c):
    """sub_140147940: u32 n; n x u32."""
    n = c.u32()
    return [c.u32() for _ in range(n)]


def poly_testimonial(c):
    """sub_141025640 (TESTIMONIAL_INFO, tag 38): u32 n; n x { u8;
    club_vector16; u32; u32; u32; u8; u8; club_u32vec }."""
    n = c.u32()
    entries = []
    for _ in range(n):
        entries.append((c.u8(), club_vector16(c), c.u32(), c.u32(), c.u32(),
                        c.u8(), c.u8(), club_u32vec(c)))
    return ('TESTIMONIAL', entries)


def ntc_responsibilities(c):
    """sentinel==1 body: sub_1410E0730 = u32 v12 + sub_1410E1340;
    sub_1410E1340 = u32 n + n x NEW_RESPONSIBILITY (12B):
    u16 ver; u32; u8; u8; (ver<2 -> u8 else 2B); u8; (ver>=3 -> u8)."""
    v12 = c.u32()
    n = c.u32()
    entries = []
    for _ in range(n):
        ver = c.u16()
        a = c.u32()
        b = c.u8()
        d = c.u8()
        e = c.u8() if ver < 2 else c.u16()
        f = c.u8()
        g = c.u8() if ver >= 3 else None
        entries.append((ver, a, b, d, e, f, g))
    return (v12, entries)


_POLY_DISPATCH = {
    4: poly_competition_bonus,
    5: poly_next_sale_percentage,
    6: poly_appearance_money,
    7: poly_player_buy_back,
    9: poly_starting_player_record,
    1: poly_award_bonus,
    16: poly_club_cup_points,
    38: poly_testimonial,
}


def ntc_container_server(c, tags_seen):
    """Server section after the 8 flag bytes (a3=1), VA 0x140A6C150:
    s16 bans; bans(20B); s8 links; links(6B); u32@+116; 12B@+104;
    u16 poly_n; poly x (u8 tag + reader); u8 sentinel; ==1 -> resp."""
    lo = c.u8()
    hi = c.u8()
    ban_n = (hi << 8) | lo
    if ban_n >= 0x8000:
        ban_n -= 0x10000
    bans = [ntc_fan_ban(c) for _ in range(ban_n)] if ban_n > 0 else []
    link_n = c.u8()
    if link_n >= 0x80:
        link_n -= 0x100
    links = [ntc_link(c) for _ in range(link_n)] if link_n > 0 else []
    scal_116 = c.u32()
    scal_104 = c.take(12)
    poly_n = c.u16()
    polys = []
    for _ in range(poly_n):
        tag = c.u8()
        tags_seen.add(tag)
        fn = _POLY_DISPATCH.get(tag)
        if fn is not None:
            polys.append(fn(c))
        else:
            raise WireError('poly tag %d unimplemented at offset %d'
                            % (tag, c.pos - 1))
    sentinel = c.u8()
    resp = None
    if sentinel == 1:
        resp = ntc_responsibilities(c)
    return (bans, links, scal_116, scal_104, polys, sentinel, resp)


def _ntc_client_fields(data, **_kw):
    """Client rows: ordinal + first str + u16 scalar + second str + kits(27B)
    + flags(8B) -- editor.exe 0x140A6C150 a3=0."""
    header(data)
    n = int.from_bytes(data[8:12], 'little')
    c = Cursor(data, 12)
    rows = []
    for i in range(n):
        ordinal = c.u32()
        first = c.blob()[1]
        scalar = c.u16()
        second = c.blob()[1]
        kit_n = c.u8()
        kits = [ntc_kit(c) for _ in range(kit_n)]
        flags = c.take(8)
        rows.append((ordinal, first, scalar, second, kits, flags, None))
    check(c.pos == len(data), 'extra9 client: trailing at %d' % c.pos)
    return rows


def decode_table_extra_9(data, *, side):
    header(data)
    n = int.from_bytes(data[8:12], 'little')
    c = Cursor(data, 12)
    rows = []
    tags_seen = set()
    for i in range(n):
        ordinal = c.u32()
        first = c.blob()[1]
        scalar = c.u16()
        second = c.blob()[1]
        kit_n = c.u8()
        kits = [ntc_kit(c) for _ in range(kit_n)]
        flags = c.take(8)
        extra = ntc_container_server(c, tags_seen) if side == 'server' else None
        rows.append((ordinal, first, scalar, second, kits, flags, extra))
    check(c.pos == len(data),
          'extra9 %s: %dB trailing at %d' % (side, len(data) - c.pos, c.pos))
    if side == 'server':
        decode_table_extra_9.tags_seen = tags_seen
    return rows


def encode_table_extra_9(rows, *, side):
    out = bytearray(HEADER.pack(cfg.DAT_MAGIC, cfg.DB_VERSION))
    out += COUNT.pack(len(rows))
    for ordinal, first, scalar, second, kits, flags, extra in rows:
        out += U32.pack(ordinal)
        out += U32.pack(len(first)) + first
        out += U16.pack(scalar)
        out += U32.pack(len(second)) + second
        out += U8.pack(len(kits))
        for tag, colour, rgbs, extra8, raw in kits:
            if len(raw) != 14:
                raise WireError('kit raw must be 14B')
            out += U8.pack(tag) + U8.pack(colour)
            for v in rgbs:
                out += U16.pack(v)
            out += U8.pack(extra8) + raw
        out += flags
        if side == 'client':
            continue
        bans, links, scal_116, scal_104, polys, sentinel, resp = extra
        out += U16.pack(len(bans) & 0xFFFF)
        for blk, raw4, a, b, d, w12, w16 in bans:
            out += U8.pack(blk) + raw4 + U8.pack(a) + U8.pack(b) + U8.pack(d)
            out += U32.pack(w12) + U32.pack(w16)
        out += U8.pack(len(links) & 0xFF)
        for a, w, b in links:
            out += U8.pack(a) + U32.pack(w) + U8.pack(b)
        out += U32.pack(scal_116) + scal_104
        out += U16.pack(len(polys))
        for p in polys:
            out += _encode_poly(p)
        out += U8.pack(sentinel)
        if sentinel == 1:
            v12, entries = resp
            out += U32.pack(v12) + U32.pack(len(entries))
            for ver, a, b, d, e, f_, g in entries:
                out += U16.pack(ver) + U32.pack(a) + U8.pack(b) + U8.pack(d)
                out += U8.pack(e) if ver < 2 else U16.pack(e)
                out += U8.pack(f_)
                if ver >= 3:
                    out += U8.pack(g)
    return bytes(out)


# =================================================================== #
#  C. server/table_extra_3 - editor.exe 0x1408CCDC0 (CLUB rows)         #
# =================================================================== #

def club_f64f0(c):
    """sub_1413F64F0: u8 ver; ver>=3 -> u32,u16,u16; always 5 x u8 (+8..+12);
    ver>=2 -> +13 u8; then (6 - (ver<3)) x u8."""
    ver = c.u8()
    f = []
    if ver >= 3:
        f.append(c.u32())
        f.append(c.u16())
        f.append(c.u16())
    for _ in range(5):
        f.append(c.u8())
    if ver >= 2:
        f.append(c.u8())
    for _ in range(6 - (1 if ver < 3 else 0)):
        f.append(c.u8())
    return ver, f


def club_d3680(c):
    """sub_1410D3680: u8 v19; v19>1 -> 7 x u8 else 6 x u8."""
    v19 = c.u8()
    body = [c.u8() for _ in range(7 if v19 > 1 else 6)]
    return v19, body


def club_block_count(c):
    """0x1408CCDC0: u8 Block; (Block<2 -> 12, ==2 -> 13, else 15) x u8."""
    blk = c.u8()
    n = 12 if blk < 2 else (13 if blk == 2 else 15)
    return blk, [c.u8() for _ in range(n)]


def club_election(c):
    """sub_1413FA5B0 (ELECTION, 19B): u32; u32; u32; u16; u8 x5."""
    return (c.u32(), c.u32(), c.u32(), c.u16(), c.u8(), c.u8(), c.u8(),
            c.u8(), c.u8())


def club_uefa(c):
    """sub_140F38450 (UEFA_TEAM_COEFFICIENT): u8 ver; ver<2 -> u16 else
    u32@+68; u8@+72; u8@+73; u32@+48; u32@+52; ver>0 -> u32@+56; u32@+60;
    ver>0 -> u32@+64; u8 n; n x u32."""
    ver = c.u8()
    a68 = c.u16() if ver < 2 else c.u32()
    a72 = c.u8()
    a73 = c.u8()
    a48 = c.u32()
    a52 = c.u32()
    a56 = c.u32() if ver > 0 else None
    a60 = c.u32()
    a64 = c.u32() if ver > 0 else None
    n = c.u8()
    hist = [c.u32() for _ in range(n)]
    return (ver, a68, a72, a73, a48, a52, a56, a60, a64, hist)


def club_responsibilities(c):
    """sub_1410E0730 -> sub_1410E1340: u32; u32 n; n x NEW_RESPONSIBILITY."""
    v12 = c.u32()
    n = c.u32()
    entries = []
    for _ in range(n):
        ver = c.u16()
        a = c.u32()
        b = c.u8()
        d = c.u8()
        e = c.u8() if ver < 2 else c.u16()
        f = c.u8()
        g = c.u8() if ver >= 3 else None
        entries.append((ver, a, b, d, e, f, g))
    return (v12, entries)


def decode_club_server_row(c, tags_seen):
    """Server CLUB body (a3=1), editor.exe 0x1408CCDC0, verified against
    Unicorn row traces (row 0 = 585B; row 33; row 46; row 49)."""
    f = {}
    f['b288'] = c.take(3)                    # 3B @CLUB+288
    v265 = c.u16()
    f['v265'] = v265
    # v265 != 0 -> v265 x u32 vector (0x1408CCDC0 LABEL_36/39 loop),
    # sitting between v265 and head5 (row 481 machine trace)
    f['v265_vec'] = [c.u32() for _ in range(v265)]
    f['head5'] = [c.u8() for _ in range(5)]
    f['b291'] = c.u8()
    f['f192'] = c.u32()
    f['o136'] = c.take(24)                   # 24B @CLUB+136
    flag = c.u8()
    f['flag160'] = flag
    f['o160'] = c.take(24) if flag == 1 else None
    f['f222'] = c.u16()
    f['f184'] = c.u32()
    f['f293'] = c.u8()
    f['f132'] = c.u32()
    f['f128'] = c.u32()
    elect_flag = c.u8()
    f['elect_flag'] = elect_flag
    f['election'] = club_election(c) if elect_flag == 1 else None
    # NOTE: CLUB+312..326 in traces = the ELECTION object's own fields
    f['b294'] = c.take(5)
    f['f64f0_1'] = club_f64f0(c)
    f['f64f0_2'] = club_f64f0(c)
    f['d3680'] = club_d3680(c)
    f['block_count'] = club_block_count(c)
    f['f188'] = c.u32()
    f['o196'] = c.take(8)
    f['b299'] = c.take(5)
    f['o208'] = c.take(8)
    v272 = c.u8()
    f['v272'] = v272
    f['v272_entries'] = []
    for _ in range(v272 if v272 < 0x80 else v272 - 0x100):
        f['v272_entries'].append((c.u8(), c.take(8), c.u8(), c.take(8),
                                  c.u32()))
    v273 = c.u8()
    f['v273'] = v273
    f['v273_entries'] = []
    for _ in range(v273 if v273 < 0x80 else v273 - 0x100):
        f['v273_entries'].append((c.u8(), c.take(8), c.u8(), c.take(8),
                                  c.u32()))
    v267 = c.u8()
    f['uefa_flag'] = v267
    f['uefa'] = club_uefa(c) if v267 == 1 else None
    v268 = c.u8()
    f['v268_flag'] = v268
    check(v268 == 0, 'CLUB v268 (KNOWLEDGE_ARRAY)=%d unimplemented' % v268)
    v269 = c.u8()
    f['v269_flag'] = v269
    check(v269 == 0, 'CLUB v269 (VISION_OBJECTIVE_ARRAY)=%d unimplemented' % v269)
    v274 = c.u8()
    f['v274'] = v274
    # v274 = group count (row 481 trace: 3 groups x (u32@352, u32@356,
    # u8@360, u8@361) at CLUB+352..); each group = 10B
    f['v274_groups'] = [(c.u32(), c.u32(), c.u8(), c.u8())
                        for _ in range(v274)]
    # LABEL_468: u32 LOAN count; n x sub_14141F000(28B); u16 v266;
    # v266 x (u8 v261; v261<=1 -> u32,u32,2B else 10B)
    loan_n = c.u32()
    f['loans'] = [CLUB_LOAN.unpack(c.take(CLUB_LOAN.size)) for _ in range(loan_n)]
    v266 = c.u16()
    v266_entries = []
    for _ in range(v266):
        v261 = c.u8()
        if v261 <= 1:
            v266_entries.append((v261, c.u32(), c.u32(), c.take(2)))
        else:
            v266_entries.append((v261, c.take(10)))
    f['v266_entries'] = v266_entries
    f['f220'] = c.u16()
    f['cyfn'] = c.u16()                      # Cyfn at CLUB+216
    f['f204'] = c.u32()
    # nested 0x140A6C150 container (a3 propagated)
    scalar = c.u16()
    second = c.blob()[1]
    kit_n = c.u8()
    kits = [ntc_kit(c) for _ in range(kit_n)]
    flags = c.take(8)
    extra = ntc_container_server(c, tags_seen)
    f['nested'] = (scalar, second, kit_n, kits, flags, extra)
    return f


def _encode_typed_value(t):
    kind = t[0]
    if kind in (0, 6, 7, 10, 11, 14, 26):
        return U8.pack(kind)
    if kind in (1, 2, 21, 25):
        return U8.pack(kind) + U32.pack(t[1])
    if kind in (3, 17, 19):
        return U8.pack(kind) + U8.pack(t[1])
    if kind in (18, 20):
        return U8.pack(kind) + U16.pack(t[1])
    if kind in (5, 15, 24, 27):
        return U8.pack(kind) + U64.pack(t[1])
    raise WireError('typed value %d encode unimplemented' % kind)


def encode_club_f64f0(ver, vals):
    out = bytearray(U8.pack(ver))
    idx = 0
    if ver >= 3:
        out += U32.pack(vals[0]) + U16.pack(vals[1]) + U16.pack(vals[2])
        idx = 3
    for v in vals[idx:]:
        out += U8.pack(v)
    return bytes(out)


def encode_club_container(nested):
    scalar, second, kit_n, kits, flags, extra = nested
    bans, links, scal_116, scal_104, polys, sentinel, resp = extra
    out = bytearray()
    out += U16.pack(scalar)
    out += U32.pack(len(second)) + second
    out += U8.pack(len(kits))
    for tag, colour, rgbs, extra8, raw in kits:
        out += U8.pack(tag) + U8.pack(colour)
        for v in rgbs:
            out += U16.pack(v)
        out += U8.pack(extra8) + raw
    out += flags
    out += U16.pack(len(bans) & 0xFFFF)
    for blk, raw4, a, b, d, w12, w16 in bans:
        out += U8.pack(blk) + raw4 + U8.pack(a) + U8.pack(b) + U8.pack(d)
        out += U32.pack(w12) + U32.pack(w16)
    out += U8.pack(len(links) & 0xFF)
    for a, w, b in links:
        out += U8.pack(a) + U32.pack(w) + U8.pack(b)
    out += U32.pack(scal_116) + scal_104
    out += U16.pack(len(polys))
    for p in polys:
        out += _encode_poly(p)
    out += U8.pack(sentinel)
    if sentinel == 1:
        v12, entries = resp
        out += U32.pack(v12) + U32.pack(len(entries))
        for ver, a, b, d, e, f_, g in entries:
            out += U16.pack(ver) + U32.pack(a) + U8.pack(b) + U8.pack(d)
            out += U8.pack(e) if ver < 2 else U16.pack(e)
            out += U8.pack(f_)
            if ver >= 3:
                out += U8.pack(g)
    return bytes(out)


def encode_club_row_fields(f):
    out = bytearray()
    out += f['b288'] + U16.pack(f['v265'])
    for v in f['v265_vec']:
        out += U32.pack(v)
    for b in f['head5']:
        out += U8.pack(b)
    out += U8.pack(f['b291']) + U32.pack(f['f192']) + f['o136']
    out += U8.pack(f['flag160'])
    if f['o160'] is not None:
        out += f['o160']
    out += U16.pack(f['f222']) + U32.pack(f['f184']) + U8.pack(f['f293'])
    out += U32.pack(f['f132']) + U32.pack(f['f128'])
    out += U8.pack(f['elect_flag'])
    if f['election'] is not None:
        e = f['election']
        out += U32.pack(e[0]) + U32.pack(e[1]) + U32.pack(e[2]) + U16.pack(e[3])
        for v in e[4:]:
            out += U8.pack(v)
    out += f['b294']
    for ver, vals in (f['f64f0_1'], f['f64f0_2']):
        out += encode_club_f64f0(ver, vals)
    v19, body = f['d3680']
    out += U8.pack(v19)
    for v in body:
        out += U8.pack(v)
    blk, bbody = f['block_count']
    out += U8.pack(blk)
    for v in bbody:
        out += U8.pack(v)
    out += U32.pack(f['f188']) + f['o196'] + f['b299'] + f['o208']
    out += U8.pack(f['v272'])
    for a, r1, b, r2, w in f['v272_entries']:
        out += U8.pack(a) + r1 + U8.pack(b) + r2 + U32.pack(w)
    out += U8.pack(f['v273'])
    for a, r1, b, r2, w in f['v273_entries']:
        out += U8.pack(a) + r1 + U8.pack(b) + r2 + U32.pack(w)
    out += U8.pack(f['uefa_flag'])
    if f['uefa'] is not None:
        ver, a68, a72, a73, a48, a52, a56, a60, a64, hist = f['uefa']
        out += U8.pack(ver)
        out += U16.pack(a68) if ver < 2 else U32.pack(a68)
        out += U8.pack(a72) + U8.pack(a73) + U32.pack(a48) + U32.pack(a52)
        if ver > 0:
            out += U32.pack(a56)
        out += U32.pack(a60)
        if ver > 0:
            out += U32.pack(a64)
        out += U8.pack(len(hist))
        for v in hist:
            out += U32.pack(v)
    out += U8.pack(f['v268_flag']) + U8.pack(f['v269_flag'])
    out += U8.pack(f['v274'])
    for a, b, c_, d in f['v274_groups']:
        out += U32.pack(a) + U32.pack(b) + U8.pack(c_) + U8.pack(d)
    out += U32.pack(len(f['loans']))
    for loan in f['loans']:
        out += CLUB_LOAN.pack(*loan)
    out += U16.pack(len(f['v266_entries']))
    for ver, *values in f['v266_entries']:  # 0x1408CCDC0, v261 gate
        out += U8.pack(ver)
        if ver <= 1:
            a, b, flags = values
            out += U32.pack(a) + U32.pack(b) + flags
        else:
            out += values[0]  # exact 10-byte reader destination
    out += U16.pack(f['f220']) + U16.pack(f['cyfn']) + U32.pack(f['f204'])
    out += encode_club_container(f['nested'])
    return bytes(out)


def iter_club_rows(data):
    """Yield (ordinal, start, end, fields); row boundaries come from the reader."""
    header(data)
    n = COUNT.unpack_from(data, 8)[0]
    c = Cursor(data, 12)
    tags_seen = set()
    for i in range(n):
        start = c.pos
        ordinal = None
        try:
            ordinal = c.u32()
            if ordinal != i:
                raise WireError(f'expected ordinal {i}, got {ordinal}')
            fields = decode_club_server_row(c, tags_seen)
        except (WireError, StructError) as exc:
            failure = dict(row=i, ordinal=ordinal, start=start, offset=c.pos,
                           reason=str(exc), remaining=len(data) - c.pos)
            raise WireError(failure) from exc
        yield ordinal, start, c.pos, fields
    check(c.pos == len(data), f'extra3: {len(data) - c.pos}B trailing at {c.pos}')


def decode_table_extra_3(data):
    """Compatibility API: return (rows, first_failure)."""
    rows = []
    try:
        for ordinal, _, _, fields in iter_club_rows(data):
            rows.append((ordinal, fields))
    except WireError as exc:
        if isinstance(exc.args[0], dict):
            return rows, exc.args[0]
        raise
    return rows, None


def decode_server_table_extra_3(data):
    """Strict whole-member decoder; use iter_club_rows for bounded memory."""
    return [(i, f) for i, _, _, f in iter_club_rows(data)]


def encode_table_extra_3(rows):
    out = bytearray(HEADER.pack(cfg.DAT_MAGIC, cfg.DB_VERSION))
    out += COUNT.pack(len(rows))
    for ordinal, fields in rows:
        out += U32.pack(ordinal)
        out += encode_club_row_fields(fields)
    return bytes(out)


encode_server_table_extra_3 = encode_table_extra_3
encode_server_simple_vars = encode_simple_vars_server
decode_server_simple_vars = decode_simple_vars_server


def decode_server_table_extra_9(data):
    return decode_table_extra_9(data, side='server')


def encode_server_table_extra_9(rows):
    return encode_table_extra_9(rows, side='server')


def _client_container_rows(data, club):
    """Client rows via 0x1408CCDC0 (club) / 0x140A6C150: ordinal + prefix
    (u16 Cyfn + u32 ref for club) + u16 scalar + second str + kits + flags."""
    header(data)
    n = int.from_bytes(data[8:12], 'little')
    c = Cursor(data, 12)
    rows = []
    for i in range(n):
        ordinal = c.u32()
        cyfn = c.u16() if club else None
        ref = c.u32() if club else None
        first = None if club else c.blob()[1]
        scalar = c.u16()
        second = c.blob()[1]
        kit_n = c.u8()
        kits = [ntc_kit(c) for _ in range(kit_n)]
        flags = c.take(8)
        rows.append((ordinal, (cyfn, ref, first), scalar, second, kits,
                     flags, None))
    check(c.pos == len(data),
          'client container: %dB trailing at %d' % (len(data) - c.pos, c.pos))
    return rows


def _encode_client_container(rows, club):
    out = bytearray(HEADER.pack(cfg.DAT_MAGIC, cfg.DB_VERSION))
    out += COUNT.pack(len(rows))
    for ordinal, prefix, scalar, second, kits, flags, _ in rows:
        out += U32.pack(ordinal)
        if club:
            cyfn, ref, first = prefix
            out += U16.pack(cyfn) + U32.pack(ref)
        else:
            out += U32.pack(len(prefix)) + prefix
        out += U16.pack(scalar) + U32.pack(len(second)) + second
        out += U8.pack(len(kits))
        for tag, colour, rgbs, extra8, raw in kits:
            out += U8.pack(tag) + U8.pack(colour)
            for v in rgbs:
                out += U16.pack(v)
            out += U8.pack(extra8) + raw
        out += flags
    return bytes(out)


def validate():
    """Run all closure and mutation checks; return the member summaries."""
    return run_checks()[0]['members']


def _roundtrip(source, rebuilt, start, **extra):
    diff = 0 if source == rebuilt else (
        abs(len(source) - len(rebuilt)) + sum(a != b for a, b in zip(source, rebuilt)))
    return dict(size=len(source), rebuilt_size=len(rebuilt),
                payload_sha256=_sha(source), rebuilt_sha256=_sha(rebuilt),
                diff=diff, status='closed' if diff == 0 else 'failed',
                seconds=round(perf_counter() - start, 3), **extra)


# editor.exe 0x141018940 factory, vtable slot 18. Only observed branches
# are accepted; labels are class-level, not inferred meanings for scalar slots.
POLY_INFO = {
    1: ('AWARD_BONUS_INFO', '0x14101E5C0', '奖项奖金'),
    4: ('COMPETITION_BONUS_INFO', '0x14101DFC0', '赛事奖金'),
    5: ('NEXT_SALE_PERCENTAGE_INFO', '0x14101EF30', '下次出售分成'),
    6: ('APPEARANCE_MONEY_INFO', '0x14101F980', '出场费用'),
    7: ('PLAYER_BUY_BACK_INFO', '0x14101D2F0', '球员回购条款'),
    9: ('STARTING_PLAYER_RECORD_INFO', '0x1410208A0', '球员纪录'),
    16: ('CLUB_CUP_POINTS', '0x1410225D0', '俱乐部杯赛积分'),
    38: ('TESTIMONIAL_INFO', '0x141025640', '纪念赛数据'),
}


def _poly_stats(counts):
    return {tag: dict(class_name=POLY_INFO[tag][0], reader_va=POLY_INFO[tag][1],
                      count=n, semantic=POLY_INFO[tag][2])
            for tag, n in sorted(counts.items())}


# Optional caller-selected sample identities. Never export real display names.
CLUBS = {
    int(item.strip()): (f"Example Club {item.strip()}", None)
    for item in os.environ.get("FM27_EXT5_SAMPLE_DBIDS", "").split(",")
    if item.strip()
}


def _sample_identities(server):
    from w2_01_fm27_reader import iter_rows

    samples = {}
    for row in iter_rows('server', 3, decode_fields=False):
        uid = row['dbid']
        if uid not in CLUBS:
            continue
        ordinal = row['ordinal']
        samples[ordinal] = dict(club=CLUBS[uid][0], dbid=uid,
                                uid=row['uid'], ordinal=ordinal,
                                reference_year=CLUBS[uid][1])
    check(len(samples) == len(CLUBS), 'CLUB identity join incomplete')
    return samples


def _sample_extensions(info, f, client_year):
    scalar, second, kit_n, kits, flags, extra = f['nested']
    counts = Counter(_POLY_KIND_TO_TAG[p[0]] for p in extra[4])
    year = f['cyfn']
    return dict(**info, Cyfn=year, client_Cyfn=client_year,
                reference_match=year == info['reference_year'],
                kit_count=len(kits), first_kit_rgb555=kits[0][2] if kits else None,
                uefa_coefficient_history_count=len(f['uefa'][-1]) if f['uefa'] else None,
                club_loan_count=len(f['loans']), poly_tags=_poly_stats(counts),
                finance_and_facility_scalars='unmapped')


def _ntc_breakdown(rows, client_rows):
    from w2_01_fm27_reader import iter_rows

    identities = list(iter_rows('server', 9, decode_fields=False))
    check(len(identities) == len(rows) == len(client_rows) == 502, 'NTC join count')
    groups = {'men': Counter(), 'women': Counter()}
    tags = {g: Counter() for g in groups}
    for ident, srv, cli in zip(identities, rows, client_rows):
        ordinal = ident['ordinal']
        check(ordinal == srv[0] == cli[0], f'NTC ordinal mismatch {ordinal}')
        # reports/ext2_l3_report.md: table_9 female synthetic DBIDs start at row 251.
        group = 'women' if 2000000000 <= ident['dbid'] < 2100000000 else 'men'
        check((group == 'women') == (ordinal >= 251), f'NTC gender split {ordinal}')
        bans, links, _, _, polys, flag, resp = srv[-1]
        c = groups[group]
        c['rows'] += 1
        c['server_kits'] += len(srv[4]); c['client_kits'] += len(cli[4])
        c['rows_with_kits'] += bool(srv[4])
        c['fan_bans'] += len(bans); c['links'] += len(links)
        c['poly_objects'] += len(polys); c['rows_with_poly'] += bool(polys)
        c['responsibility_objects'] += (flag == 1)
        c['responsibility_entries'] += len(resp[1]) if resp is not None else 0
        c['server_only_bytes'] += len(encode_table_extra_9([srv], side='server')) - len(
            encode_table_extra_9([(*srv[:-1], None)], side='client'))
        tags[group].update(_POLY_KIND_TO_TAG[p[0]] for p in polys)
    return {g: dict(**c, poly_tags=_poly_stats(tags[g])) for g, c in groups.items()}


def _stage2_mutation(original, rebuilt, old, new, got, second_encode, **extra):
    check(new != old and len(new) != len(old) and got == new, 'mutation readback mismatch')
    check(len(rebuilt) - len(original) == len(new) - len(old), 'mutation length delta mismatch')
    check(second_encode == rebuilt, 'mutation re-encode changed bytes')
    return dict(status='passed', old_length=len(old), new_length=len(new),
                size_delta=len(rebuilt) - len(original), rebuilt_sha256=_sha(rebuilt), **extra)


def run_checks():
    from w2_04_extra_tables import FmfArchive

    server, client = FmfArchive('server'), FmfArchive('client')
    identities = _sample_identities(server)
    members, stage2 = {}, {}
    marker = b' [EXT5 in-memory]'
    key = 'server/simple_vars'
    data = server.member_payload('simple_vars')
    t0 = perf_counter()
    f = decode_server_simple_vars(data)
    members[key] = _roundtrip(data, encode_server_simple_vars(f), t0)
    old = f['build_tag']
    new = f['build_tag'] = old + marker
    mutated = encode_server_simple_vars(f)
    back = decode_server_simple_vars(mutated)
    check(back == f, 'simple_vars unrelated fields changed')
    stage2[key] = _stage2_mutation(data, mutated, old, new, back['build_tag'],
                                   encode_server_simple_vars(back), field='build_tag')

    ntc = {}
    for side, archive in (('client', client), ('server', server)):
        data = archive.member_payload('table_extra_9')
        t0 = perf_counter()
        rows = ntc[side] = decode_table_extra_9(data, side=side)
        members[f'{side}/table_extra_9'] = _roundtrip(
            data, encode_table_extra_9(rows, side=side), t0, rows=len(rows))
    genders = _ntc_breakdown(ntc['server'], ntc['client'])
    edited = ntc['server'].copy()
    row = edited[0]
    old = row[1]
    new = old + marker
    edited[0] = (row[0], new, *row[2:])
    mutated = encode_server_table_extra_9(edited)
    back = decode_server_table_extra_9(mutated)
    check(back == edited, 'NTC unrelated fields changed')
    stage2['server/table_extra_9'] = _stage2_mutation(
        data, mutated, old, new, back[0][1], encode_server_table_extra_9(back),
        field='first_string', ordinal=row[0])

    data = client.member_payload('table_extra_3')
    t0 = perf_counter()
    rows = _client_container_rows(data, club=True)
    members['client/table_extra_3'] = _roundtrip(
        data, _encode_client_container(rows, club=True), t0, rows=len(rows))
    years = [row[1][0] for row in rows]
    check(all(row[0] == i for i, row in enumerate(rows)), 'client CLUB ordinal mismatch')
    del rows

    data = server.member_payload('table_extra_3')
    t0 = perf_counter()
    n = COUNT.unpack_from(data, 8)[0]
    check(n == len(years) == 100432, 'CLUB row count mismatch')
    rebuilt = bytearray(HEADER.pack(cfg.DAT_MAGIC, cfg.DB_VERSION) + COUNT.pack(n))
    counts, samples = Counter(), []
    probe = None
    for ordinal, start, end, f in iter_club_rows(data):
        check(f['cyfn'] == years[ordinal], f'Cyfn cross-member mismatch: {ordinal}')
        counts.update(_POLY_KIND_TO_TAG[p[0]] for p in f['nested'][-1][4])
        rebuilt += U32.pack(ordinal)
        rebuilt += encode_club_row_fields(f)
        if ordinal in identities:
            samples.append(_sample_extensions(identities[ordinal], f, years[ordinal]))
        if ordinal == 586:
            probe = (start, end, f)
    members['server/table_extra_3'] = _roundtrip(
        data, rebuilt, t0, rows=n, cyfn_crosschecked=n, poly_tags=_poly_stats(counts))
    del rebuilt

    start, end, f = probe
    scalar, old, _, kits, flags, extra = f['nested']
    new = old + marker
    f['nested'] = (scalar, new, len(kits), kits, flags, extra)
    body = encode_club_row_fields(f)
    mutated = data[:start + 4] + body + data[end:]
    c = Cursor(mutated, start)
    ordinal = c.u32()
    back = decode_club_server_row(c, set())
    check(back == f and ordinal == 586 and c.pos == end + len(marker) and c.u32() == 587,
          'CLUB mutation changed the row, ordinal or next boundary unexpectedly')
    stage2['server/table_extra_3'] = _stage2_mutation(
        data, mutated, old, new, back['nested'][1],
        data[:start + 4] + encode_club_row_fields(back) + data[end:],
        field='nested.second_string', ordinal=ordinal)

    check(len(samples) == len(CLUBS), 'CLUB sample join incomplete')
    traces = {12: (8552, 9492), 33: (32063, 33375), 79: (78028, 79405),
              258: (226118, 227004), 586: (633967, 635508)}
    return dict(db_version=cfg.DB_VERSION, L4=0, members=members,
                stage2=stage2, ntc_gender=genders,
                club_unicorn_traces={i: dict(reader='0x1408CCDC0', body_start=s, end=e,
                                             file=f'trace_row{i}_resume.json')
                                      for i, (s, e) in traces.items()}), samples


SYNTHETIC_CLUB_YEARS = tuple(range(1800, 1816))
SYNTHETIC_BASELINE = {
    'server/simple_vars': (460, 'afa269af6b1b5f16a11d87f0bc761afd7fb6c448d149ae8b45fe9920d965fece'),
    'client/table_extra_9': (352, 'a344b36002fed5e630e65631e3b1de8a8ad132386abf45c5fe00a011f32b91b8'),
    'server/table_extra_9': (1692, '4ffc7f09a814ffb28ef674deb372c6935d5752fbdee44fcfe0a04e9df7105933'),
    'client/table_extra_3': (1538, 'b2782e0a496b629beb477ed998911f275e21ed8bb505641f143774a13fff204e'),
    'server/table_extra_3': (12018, 'b68f5e57dc2d265598fbc4e12b823378c5fe2157b2daa0136ebb630b6cab696f'),
}


def _synthetic_polys(seed):
    """One of every supported polymorphic tag; no game-derived values."""
    return [
        ('AWARD_BONUS', bytes([seed]) * 8, seed, 1000 + seed, 2000 + seed, 3, 3000 + seed),
        ('COMP_BONUS', bytes([seed + 1]) * 8,
         (b'ab', 11, 12, 13, 14, 15, 16, 17, 18, 19, 20), 21),
        ('NEXT_SALE_PCT', bytes([seed + 2]) * 8, 22, 23, 24, 25, 26, 27, 28),
        ('APP_MONEY', bytes([seed + 3]) * 8, 29, 30, 31, 32, 33),
        ('BUY_BACK', bytes([seed + 4]) * 8, 34, 35, 36, 37),
        ('STARTING_PLAYER_RECORD', b'12345678', 38, b'abcdefgh', 39,
         [b'one', b'two', b'three', b'four']),
        ('CUP_POINTS', [(40, 41), (42, 43)]),
        ('TESTIMONIAL', [(1, [(2, 44), (3, 45)], 46, 47, 48, 49, 50, [51, 52])]),
    ]


def _synthetic_extra(seed):
    polys = _synthetic_polys(seed)
    responsibilities = (53, [(1, 54, 55, 56, 57, 58, None),
                             (2, 59, 60, 61, 62, 63, None),
                             (3, 64, 65, 66, 67, 68, 69)])
    return ([(1, b'12345678', 2, 3, 4, 5, 6)], [(7, 8, 9)], 70,
            bytes(range(12)), polys, 1, responsibilities)


def _synthetic_kit(seed):
    return (seed % 256, (seed + 1) % 256,
            [(seed + i) & 0xFFFF for i in range(2, 7)], seed % 256,
            bytes((seed + i) % 256 for i in range(14)))


def _synthetic_club(ordinal):
    extra = _synthetic_extra(ordinal)
    kits = [_synthetic_kit(ordinal), _synthetic_kit(ordinal + 1)]
    return {
        'b288': bytes((ordinal, 1, 2)), 'v265': 1, 'v265_vec': [73],
        'head5': [1, 2, 3, 4, 5], 'b291': 6, 'f192': 74,
        'o136': bytes(range(24)), 'flag160': 1, 'o160': bytes(range(24)),
        'f222': 75, 'f184': 76, 'f293': 7, 'f132': 77, 'f128': 78,
        'elect_flag': 1, 'election': (79, 80, 81, 82, 83, 84, 85, 86, 87),
        'b294': bytes(range(5)),
        'f64f0_1': (3, list(range(88, 103))),
        'f64f0_2': (2, list(range(103, 114))),
        'd3680': (2, list(range(115, 122))),
        'block_count': (2, list(range(122, 135))), 'f188': 135,
        'o196': bytes(range(8)), 'b299': bytes(range(5)),
        'o208': bytes(range(8)), 'v272': 1,
        'v272_entries': [(1, b'abcdefgh', 2, b'ijklmnop', 135)],
        'v273': 0, 'v273_entries': [], 'uefa_flag': 1,
        'uefa': (2, 136, 8, 9, 137, 138, 139, 140, 141, [142, 143]),
        'v268_flag': 0, 'v269_flag': 0, 'v274': 1,
        'v274_groups': [(144, 145, 10, 11)],
        'loans': [(1, 146, 147, 148, 149, 150, 12, 13, 14, 151)],
        'v266_entries': [(1, 152, 153, b'\0\0'), (2, b'0123456789')],
        'f220': 154, 'cyfn': SYNTHETIC_CLUB_YEARS[ordinal], 'f204': 10000 + ordinal,
        'nested': (155 + ordinal, f'synthetic-club-{ordinal}'.encode(), 2,
                   kits, bytes((16 + i) % 256 for i in range(8)), extra),
    }


def _synthetic_simple_vars():
    return {
        'marker': 1, 'value_1776': 2, 'value_1828': 3, 'value_1830': 4,
        'build_tag': b'synthetic-build', 'date_1848': 5, 'value_1852': 6,
        'value_1856': 7, 'year': 2026, 'v172': 8, 'v175': 9,
        'f1968': 10, 'f1929': 11, 'f1930': 12, 'f1924': 13,
        'ee31d0': (14, [(1, 15, b'x' * 69), (2,)]),
        'ed2250': (16, [(17, [18, 19])]),
        'f33440': (20, [(21, 22, [(23, [(-1, -2), (3, 4)])])]),
        'f34e10': (24, [(25, 26, [27, 28])]),
        'f350f0': (29, [(30, 31, 32, [33], 34, [35], 36, [37])]),
        'bytes_1495e0': bytes(range(38)),
        'ed0c70': (39, [(1, 40, b'y' * 52), (1, 41, b'z' * 52)]),
        'blobs1': [(3, b'abc')], 'blobs2': [(5, b'defgh')],
        'flag_2184': 44, 'height_tables': [[bytes(range(45, 51))],
                                          [bytes(range(51, 57))], [], []],
    }


def _synthetic_fixture():
    """Build deterministic tiny members and fixture-defined reference years."""
    simple = _synthetic_simple_vars()
    clubs = [_synthetic_club(i) for i in range(len(SYNTHETIC_CLUB_YEARS))]
    ntc = []
    for i, ordinal in enumerate((0, 1, 251, 252)):
        kits = [_synthetic_kit(100 + i)]
        ntc.append((ordinal, f'synthetic-ntc-{ordinal}'.encode(), 200 + i,
                    f'synthetic-second-{ordinal}'.encode(), kits,
                    bytes((50 + i + j) % 256 for j in range(8)),
                    _synthetic_extra(200 + i)))
    payloads = {
        'server/simple_vars': encode_server_simple_vars(simple),
        'server/table_extra_9': encode_server_table_extra_9(ntc),
        'client/table_extra_9': encode_table_extra_9(
            [(o, first, scalar, second, kits, flags, None)
             for o, first, scalar, second, kits, flags, _ in ntc], side='client'),
        'server/table_extra_3': encode_server_table_extra_3(list(enumerate(clubs))),
    }
    payloads['client/table_extra_3'] = _encode_client_container([
        (o, (f['cyfn'], f['f204'], None), f['nested'][0], f['nested'][1],
         f['nested'][3], f['nested'][4], None) for o, f in enumerate(clubs)
    ], club=True)
    identities = {
        o: dict(club=f'Example Club {900000 + o}', dbid=900000 + o, uid=o,
                ordinal=o, reference_year=SYNTHETIC_CLUB_YEARS[o])
        for o in range(len(clubs))
    }
    return payloads, identities


def run_offline_checks():
    """Byte-exact synthetic codec checks; explicitly not real-game validation."""
    payloads, identities = _synthetic_fixture()
    members, stage2, samples = {}, {}, []
    marker = b' [synthetic mutation]'

    def closed(key, source, rebuilt):
        member = _roundtrip(source, rebuilt, perf_counter())
        check(member['diff'] == 0 and member['payload_sha256'] == member['rebuilt_sha256'],
              f'{key}: synthetic roundtrip failed')
        members[key] = member

    simple_source = payloads['server/simple_vars']
    simple = decode_server_simple_vars(simple_source)
    closed('server/simple_vars', simple_source, encode_server_simple_vars(simple))
    old = simple['build_tag']
    new = simple['build_tag'] = old + marker
    mutated = encode_server_simple_vars(simple)
    back = decode_server_simple_vars(mutated)
    check(back == simple, 'synthetic simple_vars unrelated fields changed')
    stage2['server/simple_vars'] = _stage2_mutation(
        simple_source, mutated, old, new, back['build_tag'],
        encode_server_simple_vars(back), field='build_tag')

    server_ntc_source = payloads['server/table_extra_9']
    server_ntc = decode_server_table_extra_9(server_ntc_source)
    client_ntc = decode_table_extra_9(payloads['client/table_extra_9'], side='client')
    closed('server/table_extra_9', server_ntc_source, encode_server_table_extra_9(server_ntc))
    closed('client/table_extra_9', payloads['client/table_extra_9'],
           encode_table_extra_9(client_ntc, side='client'))
    check([r[0] for r in server_ntc] == [r[0] for r in client_ntc] == [0, 1, 251, 252],
          'synthetic NTC ordinals changed')
    edited = server_ntc.copy()
    row = edited[0]
    old = row[1]
    new = old + marker
    edited[0] = (row[0], new, *row[2:])
    mutated = encode_server_table_extra_9(edited)
    back = decode_server_table_extra_9(mutated)
    check(back == edited, 'synthetic NTC unrelated fields changed')
    stage2['server/table_extra_9'] = _stage2_mutation(
        server_ntc_source, mutated, old, new, back[0][1],
        encode_server_table_extra_9(back), field='first_string', ordinal=row[0])

    client_club_source = payloads['client/table_extra_3']
    client_clubs = _client_container_rows(client_club_source, club=True)
    closed('client/table_extra_3', client_club_source,
           _encode_client_container(client_clubs, club=True))
    years = [r[1][0] for r in client_clubs]
    check(years == list(SYNTHETIC_CLUB_YEARS), 'synthetic client year fixture changed')

    club_source = payloads['server/table_extra_3']
    rebuilt = bytearray(HEADER.pack(cfg.DAT_MAGIC, cfg.DB_VERSION) +
                        COUNT.pack(len(SYNTHETIC_CLUB_YEARS)))
    rows = list(iter_club_rows(club_source))
    check(len(rows) == len(SYNTHETIC_CLUB_YEARS), 'synthetic CLUB row count changed')
    for ordinal, start, end, fields in rows:
        check(fields['cyfn'] == years[ordinal] == SYNTHETIC_CLUB_YEARS[ordinal],
              f'synthetic Cyfn cross-member mismatch: {ordinal}')
        check(set(_POLY_KIND_TO_TAG[p[0]] for p in fields['nested'][-1][4]) ==
              set(_POLY_KIND_TO_TAG.values()), 'synthetic CLUB poly coverage incomplete')
        rebuilt += U32.pack(ordinal) + encode_club_row_fields(fields)
        if ordinal in identities:
            samples.append(_sample_extensions(identities[ordinal], fields, years[ordinal]))
    closed('server/table_extra_3', club_source, rebuilt)
    check(len(samples) == 16 and sum(s['reference_match'] for s in samples) == 16,
          'synthetic reference fixture must provide 16 exact matches')

    ordinal, start, end, fields = rows[1]
    scalar, old, _, kits, flags, extra = fields['nested']
    new = old + marker
    fields['nested'] = (scalar, new, len(kits), kits, flags, extra)
    mutated = club_source[:start + 4] + encode_club_row_fields(fields) + club_source[end:]
    cursor = Cursor(mutated, start)
    check(cursor.u32() == ordinal, 'synthetic CLUB mutation ordinal changed')
    back = decode_club_server_row(cursor, set())
    check(back == fields and cursor.pos == end + len(marker) and cursor.u32() == 2,
          'synthetic CLUB mutation changed the row or next boundary')
    stage2['server/table_extra_3'] = _stage2_mutation(
        club_source, mutated, old, new, back['nested'][1],
        club_source[:start + 4] + encode_club_row_fields(back) + club_source[end:],
        field='nested.second_string', ordinal=ordinal)
    check(len(stage2) == 3 and all(s['status'] == 'passed' for s in stage2.values()),
          'synthetic Stage 2 coverage incomplete')
    for key, expected in SYNTHETIC_BASELINE.items():
        member = members[key]
        check((member['size'], member['payload_sha256']) == expected,
              f'{key}: synthetic golden fixture changed')
    return dict(validation_scope='synthetic offline fixture; not real-game validation',
                L4=0, members=members, stage2=stage2, samples=samples)


BASELINE = {
    'server/simple_vars': (66669, '16f44f00f4c48e3c539f75f53c9b5017747477d3def4482ccd08f332c446dc44'),
    'client/table_extra_9': (229037, 'fcd4725415fba38d3d3044506d2ba06c57fdfe1cd79924d9e9c13b913d73b096'),
    'server/table_extra_9': (267948, 'bf15ea42527a2fdb3a64c7a04f86e166e2182b04c5fbef90e14dc1d1f86c8d44'),
    'client/table_extra_3': (17205714, '91697fa54c39bc94dc4dc2421afd83058b499b8e2853afd88e323e1bb552f859'),
    'server/table_extra_3': (43356551, '221e7895834e439cc3031c06950a46af27dc909943382c60325681b6abc77a44'),
}


def _report(doc, samples):
    lines = [
        '# EXT-5 — FM27 v4000 服务端扩展闭合', '',
        '## 验证范围', '',
        'L1：5 个成员逐字段重编码，长度、每字节及 SHA-256 一致。'
        'L2：100,432 个俱乐部的服务器与客户端 Cyfn 逐 ordinal 对照一致；'
        '名称再由 server_db/table_3 的 DBID 关联 lang_db。'
        'L3：editor.exe Hex-Rays 静态反编译及 Unicorn 行级读轨迹。'
        'L4=0：未启动、未挂载游戏或编辑器。', '',
        '| 成员 | 原始/重编码字节数 | 行数 | diff | 编解码秒数 | 两侧 SHA-256 |',
        '|---|---:|---:|---:|---:|---|',
    ]
    for k, v in doc['members'].items():
        lines.append(f"| {k} | {v['size']:,} | {v.get('rows', '—')} | {v['diff']} | "
                     f"{v['seconds']} | `{v['payload_sha256']}` |")
    lines += [
        '', '## Row 586：不是 tag 255', '',
        '行首 ordinal 在 633963，正文从 633967 开始。`0x140A6C150` 在 634886 '
        '读到多态计数 15，在 634888 读到 tag 1。`0x14101E5C0` 调用 `0x14078EBA0`；'
        '关键是归档流 flags & 2、上下文 +1874 和 32 位引用宽度。实际引用位于 '
        '634899–634902，随后是 u32 / u8 / u32；下一 tag 6 在 634912。'
        '把该引用当作非紧凑引用会错过 tag 6，并将 634919 的普通载荷误读成 tag 55，'
        '形成虚假的大数组及后续 tag 255（1249810 或 1249811）。这不是合法 tag 或哨兵。', '',
        '`trace_row586_resume.json`：566 次流读取，无 stream/memory error，恰好在 '
        '635508 返回；该位置即 ordinal 587。使用 `ext5_unicorn_trace.py` 的 '
        '`--reader 0x1408CCDC0 --offset 633967 --a3 1 --compact-refs` 可复现。', '',
        '下面五行覆盖全部八种实测 tag；逐对象核对 tag 起点、连续读取范围和下一字段起点。', '',
        '| Unicorn 验证行 | 正文开始 | 返回偏移 |', '|---:|---:|---:|',
    ]
    for i, t in doc['club_unicorn_traces'].items():
        lines.append(f"| {i} | {t['body_start']} | {t['end']} |")
    lines += [
        '', '## 读取文法和语义边界', '',
        '- `server/simple_vars`：`0x1406E40F0`。头、长度前缀构建串、标量和 '
        '`0x140EE31D0 / 0x140ED2250 / 0x140F33440 / 0x140F34E10 / 0x140F350F0 / '
        '0x1401495E0 / 0x140ED0C70` 子对象依序读取；最后是长度前缀向量和四个高度表 '
        '（`0x140EDFF60`）。`0x140EED940` 对象计数实测为零，非空时拒绝解析。',
        '- `table_extra_9`：`0x140A6C150`。两个长度前缀串（其间 u16）、球衣数组、8 个标记字节；'
        '服务端续接禁赛、链接、标量、u16 多态计数和可选职责对象（`0x1410E0730 / 0x1410E1340`）。'
        '每件球衣由 27 字节组成，5 个 RGB555 值由 `0x1410D61D0` 解码。',
        '- `table_extra_3`：`0x1408CCDC0`。服务端先读带门控和计数的 CLUB 字段：'
        '选举（`0x1413FA5B0`）、版本化子字段（`0x1413F64F0 / 0x1410D3680`）、'
        '可选 UEFA 系数（`0x140F38450`）、贷款（`0x14141F000`）等。'
        'Cyfn 是 CLUB+216 的 u16，接 `CLUB+204` 的 u32；再嵌套 `0x140A6C150` 容器。'
        '客户端从 Cyfn 开始读取 CLUB 公共投影。',
        '- 多态对象由 `0x141018940` 构造，通过 vtable slot 18 分派。'
        '纪念赛的类型化值由 `0x1408C0B80 / 0x1408C1700` 读取。未知 tag、'
        '未知类型以及未出现的 CLUB knowledge/vision 分支失败退出，不搜索 ordinal 以跳过内容。'
        '未独立证实的财政/设施及其他标量业务含义标为 `unmapped`；'
        '固定宽度原始字段对应独立读取目标，不是未知长度跳段。', '',
        '## CLUB 多态分布', '',
        '| tag | 类 | 读取器 VA | 次数 | 语义 |', '|---:|---|---|---:|---|',
    ]
    for tag, t in doc['members']['server/table_extra_3']['poly_tags'].items():
        lines.append(f"| {tag} | {t['class_name']} | `{t['reader_va']}` | {t['count']:,} | {t['semantic']} |")
    lines += [
        '', '## NTC 男足与女足', '',
        '通过 server_db/table_9 ordinal 关联；女足使用合成 DBID 段，对应 ordinal 251–501。'
        '下表服务端额外字节不含公共投影、ordinal 及文件头。两组禁赛和链接条目均为 0。', '',
        '| 组别 | 行数 | 球衣（服/客） | 有球衣行 | tag 9 球员纪录 | 职责对象/条目 | 服务端额外字节 |',
        '|---|---:|---:|---:|---:|---:|---:|',
    ]
    for label, group in (('男足', 'men'), ('女足', 'women')):
        g = doc['ntc_gender'][group]
        lines.append(f"| {label} | {g['rows']} | {g['server_kits']}/{g['client_kits']} | "
                     f"{g['rows_with_kits']} | {g['poly_objects']} | "
                     f"{g['responsibility_objects']}/{g['responsibility_entries']} | {g['server_only_bytes']} |")
    lines += [
        '', '## 俱乐部成立年样本', '',
        '英文及简中名称来自 `lang_db/8_3.dat` 与 `lang_db/1000002_3.dat` 的 s0；'
        '按 DBID 关联，不用子串模糊匹配。详表含球衣颜色与数量、贷款条目数、'
        'UEFA 系数历史长度及相关多态条款数量。参考年份是对照值，不用于替换数据库数据。', '',
        '| 俱乐部 | ordinal | DBID | Cyfn（服/客相同） | 参考 | 球衣件数 |',
        '|---|---:|---:|---:|---:|---:|',
    ]
    for s in samples:
        lines.append(f"| {s['club']} | {s['ordinal']} | {s['dbid']} | {s['Cyfn']} | "
                     f"{s['reference_year']} | {s['kit_count']} |")
    lines += [
        '', '样本仅保留调用方选择的 DBID、ordinal 与结构统计；显示名称统一替换为 Example Club 标签。',
        '', '## Stage 2 内存变长修改', '',
    ]
    for key, s in doc['stage2'].items():
        lines.append(f"- `{key}`：`{s['field']}` {s['old_length']} → {s['new_length']} B；"
                     f"精确回读并再次重编码一致（Δ{s['size_delta']:+d} B）。")
    lines += ['', 'CLUB 修改使用原故障行 586；核对完整行值和下行 ordinal 587 的新偏移。'
              '所有修改仅存在内存。', '']
    return '\n'.join(lines)


def _write_outputs(doc, samples):
    OUT.mkdir(parents=True, exist_ok=True)
    for name, obj in (('ext5_closure_summary.json', doc),
                      ('club_founded_years_sample.json', samples)):
        (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (OUT / 'REPORT.md').write_text(_report(doc, samples), encoding='utf-8')
    (OUT / 'DONE.md').write_text(
        '# EXT-5 完成\n\n5 个成员全量 diff=0，原始与重编码 SHA-256 均一致。'
        '服务端 CLUB 100,432 行全部闭合，19 家俱乐部名称与年份样本已导出。'
        '3 个服务端成员的 Stage 2 内存变长修改均通过。L4=0。\n\n'
        '详见 `REPORT.md` 和两个 JSON。\n', encoding='utf-8')


def main(argv=None):
    parser = argparse.ArgumentParser(description='FM27 v4000 EXT-5 field-exact closure')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build', action='store_true', help='verify 5 members and write the reports')
    mode.add_argument('--selftest', action='store_true',
                      help='verify synthetic byte-exact roundtrips without game assets')
    args = parser.parse_args(argv)
    try:
        offline = args.selftest
        if offline:
            doc = run_offline_checks()
            samples = doc['samples']
        else:
            doc, samples = run_checks()
        baseline = SYNTHETIC_BASELINE if offline else BASELINE
        for key, member in doc['members'].items():
            check((member['size'], member['payload_sha256']) == baseline[key], f'{key}: unexpected baseline')
            check(member['diff'] == 0 and member['payload_sha256'] == member['rebuilt_sha256'],
                  f'{key}: roundtrip failed')
            print(f"PASS {key}: {member['size']:,} B, diff=0 ({member['seconds']:.3f}s)")
        check(len(doc['stage2']) == 3, 'Stage 2 did not cover all server members')
        for key, status in doc['stage2'].items():
            check(status['status'] == 'passed', f'{key}: Stage 2 failed')
            print(f"PASS Stage 2 {key}: {status['field']} ({status['size_delta']:+d} B)")
        check(sum(s['reference_match'] for s in samples) >= 15, 'fewer than 15 reference matches')
        if offline:
            print('PASS validation scope: synthetic offline fixture; not real-game validation')
        if args.build:
            _write_outputs(doc, samples)
            print(f'Wrote {OUT}')
    except (WireError, StructError) as exc:
        print(f'Validation failed: {exc}', file=sys.stderr)
        return 1
    except (OSError, ImportError, KeyError, ValueError, cfg.ConfigurationError) as exc:
        print(f'Fatal: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
