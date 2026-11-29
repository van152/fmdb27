"""FM27 v4000 extra members, checked against editor.exe static readers."""
from __future__ import annotations

import argparse
import hashlib
import json
from struct import Struct, error as StructError
import sys
from time import perf_counter

import fm27_config as cfg
from w2_04_extra_tables import FmfArchive

OUT = cfg.SCRATCH_DIR / 'w3_05_extra_l3' / 'out'
HEADER = Struct('<6sH')
COUNT = Struct('<I')


class WireError(ValueError):
    pass


def check(ok, message):
    if not ok:
        raise WireError(message)


def header(data):
    check(len(data) >= HEADER.size, 'truncated tad. header')
    check(HEADER.unpack_from(data) == (cfg.DAT_MAGIC, cfg.DB_VERSION), 'expected v4000 tad. header')


# TEAM extra 0x140A9AA10, from split caller 0x140705980.
# Order follows the reader, not the physical layout of TEAM_IN_GAME_DATA.
TEAM_FIELDS = (
    ('ordinal', 'I'), ('ref', 'I'), ('tag', 'B'),
    *((f'mem_{x}', 'B') for x in (276, 277, 278)),
    *((f'mem_{x}', 'H') for x in (268, 270, 274, 272)),
    ('mem_279', 'B'),
    *((f'mem_{x}', 'H') for x in (260, 262, 264, 266)),
    *((f'date_bits_{x}', 'I') for x in (240, 244, 248, 252, 256)),
    ('ring_132_count', 'I'), ('vector_104_count', 'I'),
    ('date_bits_148', 'I'), ('mem_280', 'B'), ('children_176_count', 'H'),
    ('present_160', 'B'), ('present_168', 'B'), ('vector_152_count', 'I'),
    ('array_232_count', 'I'),
    *((f'mem_{232+i}', 'B') for i in range(8)),
)
TEAM_ROW = Struct('<' + ''.join(t for _, t in TEAM_FIELDS))
TEAM_KEYS = tuple(k for k, _ in TEAM_FIELDS)
TEAM_GATES = {TEAM_KEYS.index(k): v for k, v in {
    'ring_132_count': 0, 'vector_104_count': 0, 'children_176_count': 0,
    'present_160': 0, 'present_168': 0, 'vector_152_count': 0,
    'array_232_count': 8,
}.items()}


def team_row(row, i):
    check(row[0] == i, f'TEAM row {i}: ordinal {row[0]}')
    for field, expected in TEAM_GATES.items():
        if row[field] != expected:
            raise WireError(f'TEAM row {i}: unsupported {TEAM_KEYS[field]}={row[field]}')
    return row


def decode_extra24(data: bytes) -> list[tuple[int, ...]]:
    """Return TEAM field tuples in TEAM_KEYS order (observed branch only)."""
    header(data)
    check(len(data) >= 12, 'missing TEAM row count')
    (n,) = COUNT.unpack_from(data, 8)
    check(len(data) == 12 + n * TEAM_ROW.size, 'TEAM size does not match the observed branch')
    return [team_row(row, i) for i, row in enumerate(TEAM_ROW.iter_unpack(memoryview(data)[12:]))]


def encode_extra24(rows) -> bytes:
    out = bytearray(12 + len(rows) * TEAM_ROW.size)
    HEADER.pack_into(out, 0, cfg.DAT_MAGIC, cfg.DB_VERSION)
    COUNT.pack_into(out, 8, len(rows))
    for i, row in enumerate(rows):
        TEAM_ROW.pack_into(out, 12 + i * TEAM_ROW.size, *team_row(row, i))
    return bytes(out)


# 0x140705110 opens simple_vars; 0x1406E40F0 consumes the common prefix
# and continues into the server extension. Field suffixes are DB object offsets.
SIMPLE_PRE = Struct('<HIHHI')
SIMPLE_POST = Struct('<IIQH')
U8 = Struct('<B')
U16 = Struct('<H')
U32 = Struct('<I')
U64 = Struct('<Q')


class _Cursor:
    def __init__(self, data, pos):
        self.data = data
        self.pos = pos

    def get(self, n):
        end = self.pos + n
        check(end <= len(self.data), f'truncated at {self.pos}: need {n}B')
        chunk = self.data[self.pos:end]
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


def _trace(name, c):
    pass


# sub_140001A00: u32 length, then length bytes when length > 0 (length-prefixed blob)
def sv_blob(c):
    _trace('blob', c)
    n = c.u32()
    if n > 0:
        c.get(n)
    return n


# sub_140ED1690: u8 + u32 count + count x u32
def sv_vec_u32(c):
    _trace('vec_u32', c)
    c.u8()
    n = c.u32()
    for _ in range(n):
        c.u32()


# sub_140EE31D0: u8 + u8 count + count x (u8; when u8==1: u8 + 69B)
def sv_ee31d0(c):
    _trace('ee31d0', c)
    c.u8()
    n = c.u8()
    for _ in range(n):
        tag = c.u8()
        if tag == 1:
            c.u8()
            c.get(69)


# sub_140ED2250: u8 + u32 count + count x sub_140ED1690
def sv_ed2250(c):
    _trace('ed2250', c)
    c.u8()
    n = c.u32()
    for _ in range(n):
        sv_vec_u32(c)


# sub_140F34E10: u8 + u32 count + count x (u32 + u8 + u32 + (u32 count x u32))
def sv_f34e10(c):
    _trace('f34e10', c)
    c.u8()
    n = c.u32()
    for _ in range(n):
        c.u32()
        c.u8()
        m = c.u32()
        c.get(4 * m)


# sub_140F350F0: u8 + u32 count + count x (3 u8 + u32 A + A x u32 + u8 + u32 B + B x u32 + u8)
def sv_f350f0(c):
    _trace('f350f0', c)
    c.u8()
    n = c.u32()
    for _ in range(n):
        c.u8(); c.u8(); c.u8()
        a = c.u32(); c.get(4 * a)
        c.u8()
        b = c.u32(); c.get(4 * b)
        c.u8()


# sub_140ED0C70: u8 + u8 count + count x (u8; when u8==1: u8 + 51/52B)
def sv_ed0c70(c):
    _trace('ed0c70', c)
    c.u8()
    n = c.u8()
    for _ in range(n):
        tag = c.u8()
        if tag == 1:
            c.u8()
            c.get(51)


# sub_140F33440: u16 + u32 count + count x (u32 + u16 + ...)  best-effort
def sv_f33440(c):
    _trace('f33440', c)
    c.u16()
    n = c.u32()
    for _ in range(n):
        c.get(4)
        c.u16()


# sub_140EED940: string object reader; per string: u32 length + bytes (best-effort)
def sv_eed940(c):
    _trace('eed940', c)
    n = c.u32()
    c.get(n)


def _simple_vars_common(c, side):
    """Common prefix (client+server), editor.exe 0x1406E40F0, ends at offset 44."""
    marker = c.u16()
    value_1776 = c.u32()
    value_1828 = c.u16()
    value_1830 = c.u16()
    length = c.u32()
    tag = c.get(length)
    date_1848, value_1852, value_1856, year = SIMPLE_POST.unpack_from(c.data, c.pos)
    c.get(SIMPLE_POST.size)
    return dict(marker=marker, value_1776=value_1776, value_1828=value_1828,
                value_1830=value_1830, build_tag=tag, date_1848=date_1848,
                value_1852=value_1852, value_1856=value_1856, year=year)


def decode_simple_vars(data: bytes, *, side: str) -> dict:
    header(data)
    check(side in ('server', 'client'), 'invalid simple_vars side')
    c = _Cursor(data, 8)
    fields = _simple_vars_common(c, side)
    if side == 'client':
        check(c.pos == len(data), f'simple_vars client: trailing {len(data)-c.pos}B at {c.pos}')
        return fields
    # server extension, editor.exe 0x1406E40F0, a3=1 a5=1 a6=0, DB version 4000
    c.u16()                      # v172 (a1+1834 not stored since a5=1)
    c.u32()                      # v175 -> global dword_142021838
    c.u32()                      # a1+1968
    c.u8()                       # a1+1929
    c.u8()                       # a1+1930
    c.u32()                      # a1+1924
    sv_ee31d0(c)                 # a1+2192
    sv_ed2250(c)                 # a1+2200
    sv_f33440(c)                 # a1+2336
    sv_f34e10(c)                 # a1+2344
    sv_f350f0(c)                 # a1+2352
    sv_ed0c70(c)                 # a1+2208
    n1 = c.u32()
    for _ in range(n1):
        sv_blob(c)
    n2 = c.u32()
    for _ in range(n2):
        sv_blob(c)
    n3 = c.u32()
    for _ in range(n3):
        sv_eed940(c)
    check(c.pos == len(data), f'simple_vars server: trailing {len(data)-c.pos}B at {c.pos}')
    return fields


def encode_simple_vars(fields: dict, *, side: str) -> bytes:
    check(side == 'client', 'simple_vars server extension unresolved')
    tag = fields['build_tag']
    return (HEADER.pack(cfg.DAT_MAGIC, cfg.DB_VERSION)
            + SIMPLE_PRE.pack(fields['marker'], fields['value_1776'], fields['value_1828'], fields['value_1830'], len(tag))
            + tag + SIMPLE_POST.pack(fields['date_1848'], fields['value_1852'], fields['value_1856'], fields['year']))


class Cursor:
    def __init__(self, data, pos):
        self.data = data
        self.pos = pos

    def get(self, fmt):
        end = self.pos + fmt.size
        check(end <= len(self.data), f'truncated transfer at {self.pos}: {fmt.format}')
        vals = fmt.unpack_from(self.data, self.pos)
        self.pos = end
        return vals

    def string(self):
        n, = self.get(COUNT)
        end = self.pos + n
        check(end <= len(self.data), f'truncated string of {n} bytes at {self.pos}')
        value = self.data[self.pos:end]
        self.pos = end
        return value


ORDINAL = COUNT
CLUB_PREFIX = Struct('<HI')  # Cyfn at CLUB+256 -> +216; reference bits at +204
CONTAINER_SCALAR = Struct('<H')  # +172
KIT_COUNT = Struct('<B')
KIT = Struct('<BB5HBIIHI')  # tag, colour tag, RGB555s, +20, +24/+28/+32/+34
CONTAINER_FLAGS = Struct('<8B')  # +171,170,169,168,163,162,161,160


FAN_BAN = Struct('<BII3BII')
CONTAINER_ENTRY = Struct('<BIB')
CONTAINER_SERVER_SCALARS = Struct('<4I')  # +116, +104, +108, +112
U16 = Struct('<H')
S16 = Struct('<h')
S8 = Struct('<b')


def get_container_server(c):
    n, = c.get(S16)
    check(n >= 0, f'negative FAN_BAN count at {c.pos-2}')
    bans = [c.get(FAN_BAN) for _ in range(n)]
    n, = c.get(S8)
    check(n >= 0, f'negative container vector +48 count at {c.pos-1}')
    links = [c.get(CONTAINER_ENTRY) for _ in range(n)]
    scalars = c.get(CONTAINER_SERVER_SCALARS)
    n, = c.get(U16)
    check(n == 0, f'held polymorphic container count {n} at {c.pos-2}')
    present, = c.get(KIT_COUNT)
    check(present != 1, f'held container +72 at {c.pos-1}')
    return bans, links, scalars, present


def put_container_server(out, extra):
    bans, links, scalars, present = extra
    out.extend(S16.pack(len(bans)))
    for ban in bans:
        out.extend(FAN_BAN.pack(*ban))
    out.extend(S8.pack(len(links)))
    for link in links:
        out.extend(CONTAINER_ENTRY.pack(*link))
    out.extend(CONTAINER_SERVER_SCALARS.pack(*scalars))
    out.extend(U16.pack(0))
    check(present != 1, 'held container +72')
    out.extend(KIT_COUNT.pack(present))


def decode_container_archive(data, club, server=False):
    header(data)
    c = Cursor(data, 8)
    n, = c.get(COUNT)
    rows = []
    for i in range(n):
        start = c.pos
        ordinal, = c.get(ORDINAL)
        check(ordinal == i, f'row {i}: ordinal {ordinal} at {start}')
        prefix = c.get(CLUB_PREFIX) if club else ()
        first = None if club else c.string()
        scalar, = c.get(CONTAINER_SCALAR)
        second = c.string()
        count, = c.get(KIT_COUNT)
        kits = [c.get(KIT) for _ in range(count)]
        flags = c.get(CONTAINER_FLAGS)
        extra = get_container_server(c) if server else None
        rows.append((ordinal, prefix, first, scalar, second, kits, flags, extra))
    check(c.pos == len(data), f'{len(data)-c.pos} unresolved bytes at offset {c.pos}: {data[c.pos:c.pos+16].hex()}')
    return rows


def encode_container_archive(rows, club, server=False):
    out = bytearray(HEADER.pack(cfg.DAT_MAGIC, cfg.DB_VERSION))
    out.extend(COUNT.pack(len(rows)))
    for i, (ordinal, prefix, first, scalar, second, kits, flags, extra) in enumerate(rows):
        check(ordinal == i, f'row {i}: ordinal {ordinal}')
        out.extend(ORDINAL.pack(ordinal))
        if club:
            out.extend(CLUB_PREFIX.pack(*prefix))
        else:
            out.extend(COUNT.pack(len(first)))
            out.extend(first)
        out.extend(CONTAINER_SCALAR.pack(scalar))
        out.extend(COUNT.pack(len(second)))
        out.extend(second)
        out.extend(KIT_COUNT.pack(len(kits)))
        for kit in kits:
            out.extend(KIT.pack(*kit))
        out.extend(CONTAINER_FLAGS.pack(*flags))
        if server:
            put_container_server(out, extra)
    return bytes(out)


def decode_extra3(data: bytes, *, side: str):
    check(side == 'client', 'CLUB server extension unresolved (row reader 0x1408CCDC0)')
    return decode_container_archive(data, True)


def encode_extra3(rows, *, side: str):
    check(side == 'client', 'CLUB server extension unresolved')
    return encode_container_archive(rows, True)


def decode_extra9(data: bytes, *, side: str):
    check(side in ('server', 'client'), 'invalid NTC side')
    return decode_container_archive(data, False, side == 'server')


def encode_extra9(rows, *, side: str):
    check(side in ('server', 'client'), 'invalid NTC side')
    return encode_container_archive(rows, False, side == 'server')


CODECS = {
    'table_extra_3': (decode_extra3, encode_extra3, 0x1408CCDC0),
    'table_extra_9': (decode_extra9, encode_extra9, 0x140A6C150),
    'table_extra_24': (decode_extra24, encode_extra24, 0x140A9AA10),
    'simple_vars': (decode_simple_vars, encode_simple_vars, 0x1406E40F0),
}


def validate():
    result = {}
    for side in ('server', 'client'):
        archive = FmfArchive(side)
        for name, (decode, encode, va) in CODECS.items():
            if side == 'client' and name == 'table_extra_24':
                check(not archive.has_member(name), 'unexpected client TEAM extra')
                continue
            src = archive.member_payload(name)
            start = perf_counter()
            entry = dict(size=len(src), reader=f'editor.exe 0x{va:X}',
                         payload_sha256=hashlib.sha256(src).hexdigest())
            try:
                args = {} if name == 'table_extra_24' else {'side': side}
                fields = decode(src, **args)
                rebuilt = encode(fields, **args)
                entry.update(encoded_sha256=hashlib.sha256(rebuilt).hexdigest(),
                             diff=sum(a != b for a, b in zip(src, rebuilt)) + abs(len(src)-len(rebuilt)),
                             status='closed' if rebuilt == src else 'failed')
            except WireError as exc:
                entry.update(status='held', reason=str(exc))
            entry['seconds'] = round(perf_counter() - start, 3)
            result[f'{side}/{name}'] = entry
    return result


def run_selftest() -> int:
    """合成字节自检，不依赖归档；验证已确证子读取器与 simple_vars 客户端前缀的字节可逆。"""
    checks = []

    def ck(name: str, cond: bool, detail: str = "") -> None:
        checks.append((name, bool(cond)))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))

    # 1. simple_vars 客户端公共前缀往返（44B，editor.exe 0x1406E40F0）
    marker, v1776, v1828, v1830 = 0, 2048, 3753, 9
    tag = b"2700"
    date_1848, v1852, v1856, year = 0x07EA371F, 0x00084679, 0xEA00003A244C4A7E, 2007
    src = (HEADER.pack(cfg.DAT_MAGIC, cfg.DB_VERSION)
           + SIMPLE_PRE.pack(marker, v1776, v1828, v1830, len(tag))
           + tag + SIMPLE_POST.pack(date_1848, v1852, v1856, year))
    f = decode_simple_vars(src, side='client')
    rebuilt = encode_simple_vars(f, side='client')
    ck("sv client roundtrip diff==0", rebuilt == src,
       f"len={len(src)} diff={sum(a != b for a, b in zip(src, rebuilt))}")

    # 2. sub_140001A00：u32 长度 + 长度字节（长度>0 时）
    blob = b"\x05\x00\x00\x00hello"
    c = _Cursor(blob, 0)
    n = sv_blob(c)
    ck("blob len", n == 5 and c.pos == len(blob))

    # 3. sub_140EE31D0：u8 + u8 计数 + 计数 x (u8；==1 时再读 u8 + 69B)
    body = bytes([1, 3, 1, 0] + [0] * 69 + [1, 1] + [0] * 69 + [0])
    c = _Cursor(body, 0)
    sv_ee31d0(c)
    ck("ee31d0 exact consume", c.pos == len(body))

    # 4. sub_140ED1690：u8 + u32 计数 + 计数 x u32
    body = bytes([0]) + U32.pack(3) + U32.pack(11) + U32.pack(22) + U32.pack(33)
    c = _Cursor(body, 0)
    sv_vec_u32(c)
    ck("vec_u32 exact consume", c.pos == len(body))

    # 5. sub_140ED2250：u8 + u32 计数 + 计数 x vec_u32
    inner = bytes([0]) + U32.pack(2) + U32.pack(5) + U32.pack(6)
    body = bytes([0]) + U32.pack(1) + inner
    c = _Cursor(body, 0)
    sv_ed2250(c)
    ck("ed2250 exact consume", c.pos == len(body))

    bad = [n for n, ok in checks if not ok]
    print(f"selftest: {len(checks) - len(bad)}/{len(checks)} pass")
    return 0 if not bad else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--build', action='store_true')
    g.add_argument('--selftest', action='store_true')
    args = p.parse_args()
    if args.selftest:
        return run_selftest()
    try:
        result = validate()
        passed = all(r['status'] == 'closed' for r in result.values())
        if args.build:
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT / 'extra_l3_closure.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        for name, r in result.items():
            print(f"{name}: {r['status']} {r.get('reason', r.get('encoded_sha256', ''))}")
        return 0 if passed else 1
    except (WireError, OSError, ValueError, KeyError, StructError) as exc:
        print(f'fatal: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
