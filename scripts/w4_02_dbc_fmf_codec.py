#!/usr/bin/env python3
"""Offline CBD codec. Diagnostic XML preserves wire types, not editor import XML."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import secrets
import struct
import sys
import zlib

from Crypto.Cipher import AES
from lxml import etree as ET
import zstandard as zstd

import fm27_config as cfg
import w4_01_fmf_codec as legacy

WORK = cfg.SCRATCH_DIR / 'w4_02_cbd_fmf'
DBC6 = b'\x03\x01cbd.\x06\x00'
DBC5 = legacy.DBC5
EXTRA = {13: 4, 19: 1}
WIDTH = {k: v[1] for k, v in legacy.FIXED.items()} | EXTRA
ZMAGIC = cfg.ZSTD_MAGIC
NAMES = {b'dchc': 'change_count', b'dtty': 'database_table_type',
         b'duni': 'db_unique_id', b'prty': 'property_code',
         b'nwvl': 'new_value', b'odvl': 'old_value', b'rdui': 'db_random_id',
         b'vers': 'version', b'desc': 'description', b'auth': 'author',
         b'fles': 'files', b'beta': 'beta'}


class Reader(legacy.Reader):
    def node(self, depth=0):
        if self.data[self.pos:self.pos+1] == b'\1' and self.pos+1 < len(self.data):
            typ = self.data[self.pos+1]
            if typ in EXTRA:
                self.take(2)
                return [typ, self.take(EXTRA[typ]).hex()]
        return super().node(depth)


def emit_node(node):
    typ, val = node
    if typ == 10:
        b = fields_bytes(val)
    elif typ == 11:
        b = legacy.count(len(val)) + b''.join(map(emit_node, val))
    elif typ in (12, 26):
        b = bytes.fromhex(val)
        b = legacy.count(len(b)) + b
    else:
        legacy.require(typ in WIDTH, f'unknown wire type {typ}')
        b = legacy.exact_hex(val, WIDTH[typ])
    return bytes((1, typ)) + b


def fields_bytes(fields):
    return legacy.count(len(fields)) + b''.join(
        legacy.exact_hex(k, 4)[::-1] + emit_node(v) for k, v in fields)


def expected_rows(header):
    found = [node for key, node in header if key == '64636863']
    legacy.require(len(found) == 1 and found[0][0] in (2, 24), 'missing or incompatible dchc')
    return int.from_bytes(bytes.fromhex(found[0][1]), 'little')


def parse_plain(data):
    r = Reader(data)
    header = r.fields(0)
    metadata = r.fields(0)
    n = r.count(4)
    legacy.require(expected_rows(header) == n, 'conflicting change counts')
    changes = [r.fields(0) for _ in range(n)]
    legacy.require(r.pos == len(data), f'trailing plaintext at 0x{r.pos:x}')
    return dict(header=header, metadata=metadata, db_changes=changes)


def build_plain(ast):
    rows = ast['db_changes']
    header = ast['header']
    legacy.require(expected_rows(header) == len(rows), 'dchc does not match db_changes')
    return (fields_bytes(header) + fields_bytes(ast['metadata']) + legacy.count(len(rows))
            + b''.join(map(fields_bytes, rows)))


def aes(data, key, iv):
    return AES.new(key, AES.MODE_CTR, nonce=b'', initial_value=iv).encrypt(data)


def zframe(data):
    stream = zstd.ZstdDecompressor().decompressobj()
    plain = stream.decompress(data)
    legacy.require(stream.eof and not stream.unused_data and not stream.unconsumed_tail,
                   'invalid or extra data in Zstd frame')
    return plain


def unzip_dbc(data):
    if data.startswith(DBC5):
        version = 5
        envelope, kind = legacy.inflate(data[len(DBC5):])
        legacy.require(kind == 'zlib', 'v5 requires zlib')
    elif data.startswith(DBC6):
        version = 6
        envelope = data[len(DBC6):]
    else:
        raise ValueError('not an observed cbd. v5/v6 header')
    r = Reader(envelope)
    legacy.require(r.take(1) == b'\1' and r.u32() == r.u32() == 16,
                   'unsupported encryption header')
    key, iv = r.take(16), r.take(16)
    decrypted = aes(r.take(len(envelope)-r.pos), key, iv)
    if version == 5:
        return version, 'outer-zlib', decrypted
    if decrypted.startswith(ZMAGIC):
        return version, 'zstd', zframe(decrypted)
    r = Reader(decrypted)
    parts = []
    while r.pos < len(decrypted):
        frame = r.take(r.u32())
        legacy.require(frame.startswith(ZMAGIC), 'invalid block Zstd frame')
        part = zframe(frame)
        legacy.require(0 < len(part) <= 131072 and (len(part) == 131072 or r.pos == len(decrypted)),
                       'invalid block Zstd plain size')
        parts.append(part)
    legacy.require(bool(parts), 'missing Zstd payload')
    return version, 'block-zstd', b''.join(parts)


def pack_dbc(ast, version, compression=None):
    plain = build_plain(ast)
    key, iv = secrets.token_bytes(16), secrets.token_bytes(16)
    head = b'\1' + struct.pack('<II', 16, 16) + key + iv
    if version == 5:
        legacy.require(compression in (None, 'outer-zlib'), 'v5 requires outer-zlib')
        return DBC5 + zlib.compress(head + aes(plain, key, iv))
    legacy.require(version == 6, f'unsupported cbd. version {version}')
    if compression == 'block-zstd':
        compressor = zstd.ZstdCompressor()
        blocks = [compressor.compress(plain[i:i+131072]) for i in range(0, len(plain), 131072)]
        frame = b''.join(legacy.count(len(b)) + b for b in blocks)
    else:
        legacy.require(compression in (None, 'zstd'), 'unknown v6 compression mode')
        frame = zstd.ZstdCompressor(write_checksum=True, write_content_size=False).compress(plain)
    return DBC6 + head + aes(frame, key, iv)


def description(code, node):
    typ, val = node
    if typ in (10, 11):
        return None
    b = bytes.fromhex(val)
    if typ == 26:
        return b.decode('utf-8', 'backslashreplace')
    if typ == 15:
        return ' / '.join(map(str, struct.unpack('<II', b)))
    if typ == 2 and code == b'prty':
        return b[::-1].decode('ascii', 'backslashreplace')
    if typ == 3 and b in (b'\0', b'\1'):
        return 'true' if b == b'\1' else 'false'
    if typ in (1, 2, 17, 18, 24, 32):
        return str(int.from_bytes(b, 'little', signed=typ in (1, 17, 18)))
    return None


def diagnostic_xml(doc):
    root = ET.Element('cbd_wire', version=str(doc['version']))

    def child(parent, tag, node, key=None):
        typ, val = node
        e = ET.SubElement(parent, tag, type=str(typ))
        code = bytes.fromhex(key) if key is not None else b''
        if key is not None:
            e.set('key', key)
            if all(32 <= c < 127 for c in code):
                e.set('fourcc', code.decode('ascii'))
            if code in NAMES:
                e.set('label', NAMES[code])
        if typ == 10:
            record(e, val)
        elif typ == 11:
            for item in val:
                child(e, 'item', item)
        else:
            e.set('hex', val)
            text = description(code, node)
            if text is not None:
                e.text = ''.join(c if c in '\n\r\t' or (ord(c) >= 32 and ord(c) not in (0xfffe, 0xffff))
                                 else f'\\x{ord(c):02x}' for c in text)

    def record(parent, fields):
        for k, v in fields:
            child(parent, 'field', v, k)

    for name in ('header', 'metadata'):
        record(ET.SubElement(root, name), doc['ast'][name])
    parent = ET.SubElement(root, 'db_changes')
    for row in doc['ast']['db_changes']:
        record(ET.SubElement(parent, 'change'), row)
    return ET.tostring(root, pretty_print=True, encoding='UTF-8', xml_declaration=True)


def parse_xml(data):
    root = legacy.xml(data)
    legacy.require(root.tag == 'cbd_wire' and [c.tag for c in root] == ['header', 'metadata', 'db_changes'],
                   'only diagnostic cbd_wire XML is supported for pack')

    def node(e):
        typ = int(e.attrib['type'])
        if typ == 10:
            v = record(e)
        elif typ == 11:
            legacy.require(all(c.tag == 'item' for c in e), 'expected item')
            v = [node(c) for c in e]
        else:
            legacy.require(len(e) == 0, 'unexpected scalar children')
            v = e.attrib['hex']
        return [typ, v]

    def record(e):
        legacy.require(all(c.tag == 'field' for c in e), 'expected field')
        return [[c.attrib['key'], node(c)] for c in e]

    legacy.require(all(c.tag == 'change' for c in root[2]), 'expected change')
    return dict(version=int(root.attrib['version']), ast=dict(
        header=record(root[0]), metadata=record(root[1]), db_changes=[record(c) for c in root[2]]))


def check_closure():
    root = cfg.DB_DIR.parent / 'dbc'
    files = sorted(root.rglob('*.dbc'))
    legacy.require(len(files) == 22, f'expected 22 official DBC files, found {len(files)}')
    results = []
    for p in files:
        v, mode, plaintext = unzip_dbc(p.read_bytes())
        ast = parse_plain(plaintext)
        doc = dict(version=v, ast=ast)
        j = json.loads(json.dumps(doc))
        xml_doc = parse_xml(diagnostic_xml(doc))
        rebuilt = build_plain(j['ast'])
        legacy.require(rebuilt == plaintext and xml_doc == doc, f'{p.name}: plaintext/XML closure failed')
        new_v, new_mode, new_plain = unzip_dbc(pack_dbc(xml_doc['ast'], v, mode))
        legacy.require((new_v, new_mode, new_plain) == (v, mode, plaintext),
                       f'{p.name}: repack plaintext or framing differs')
        row = dict(file=p.relative_to(root).as_posix(), version=v, compression=mode,
                   changes=len(ast['db_changes']), bytes=len(plaintext), plaintext_diff=0,
                   plaintext_sha256=sha256(plaintext).hexdigest(), rebuilt_sha256=sha256(rebuilt).hexdigest())
        if p.name in {'youthleague.dbc', 'j_league_transfers_fm27.dbc', 'd0_wf_assorted_data_changes.dbc'}:
            row['first_changes'] = [{bytes.fromhex(k).decode('ascii'): dict(type=node[0], value=description(bytes.fromhex(k), node), wire=node[1])
                                    for k, node in change} for change in ast['db_changes'][:2]]
        results.append(row)
    return results


def check_v4():
    archive = legacy.Archive((cfg.GAME_DIR / 'shared/data/sicomps/comps.dbc').read_bytes())
    legacy.require(len(archive.content) == 1340, 'unexpected comps.dbc member count')
    rebuilt = {i: legacy.encode_v4(legacy.decode_v4(raw)) for i, raw in archive.content.items()}
    legacy.require(rebuilt == archive.content and archive.build(rebuilt) == archive.prefix + archive.raw,
                   'cbd. v4 archive closure failed')
    return len(rebuilt)


def put(path, data):
    path = path.resolve()
    legacy.require(path.is_relative_to(WORK.resolve()) and path != WORK.resolve(),
                   f'output must be under {WORK}')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def jbytes(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False) + '\n').encode('utf-8')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--selftest', action='store_true', help='validate all 22 official v5/v6 samples')
    sub = p.add_subparsers(dest='cmd')
    for cmd in ('unpack', 'pack', 'inspect'):
        sp = sub.add_parser(cmd)
        sp.add_argument('input', type=Path)
        if cmd != 'inspect':
            sp.add_argument('--out', required=True, type=Path)
    args = p.parse_args()
    if not args.cmd and not args.selftest:
        p.error('specify --selftest or a subcommand')
    try:
        if args.selftest:
            rows = check_closure()
            members = check_v4()
            put(WORK / 'out' / 'dbc_22_closure.json', jbytes(dict(plaintext_closed=len(rows), total=22,
                                                               v4_comps_members_closed=members, L4=0, files=rows)))
            print(f'22/22 official CBD v5/v6 plaintext diff == 0; {members} CBD v4 members closed')
            return 0
        data = args.input.read_bytes()
        if args.cmd == 'pack':
            doc = parse_xml(data) if args.input.suffix.lower() == '.xml' else json.loads(data)
            legacy.require(args.out.suffix.lower() == '.dbc', 'pack supports .dbc output only; user FMF is held')
            put(args.out, pack_dbc(doc['ast'], doc['version'], doc.get('compression')))
        elif data.startswith(legacy.DBC4) or data.startswith(legacy.MAGIC):
            if args.cmd != 'inspect':
                raise ValueError('use w4_01_fmf_codec.py for CBD v4/resource FMF')
            if data.startswith(legacy.DBC4 + legacy.MAGIC) or data.startswith(legacy.MAGIC):
                print(json.dumps(dict(kind='resource_fmf', members=len(legacy.Archive(data).entries))))
            else:
                print(json.dumps(dict(kind=legacy.decode_v4(data)['kind'], version=4)))
        else:
            v, mode, plain = unzip_dbc(data)
            ast = parse_plain(plain)
            if args.cmd == 'unpack':
                doc = dict(version=v, ast=ast)
                put(args.out / 'patch.json', jbytes(doc))
                put(args.out / 'patch.xml', diagnostic_xml(doc))
            else:
                print(json.dumps(dict(kind='cbd', version=v, compression=mode,
                                      changes=len(ast['db_changes']), plaintext_sha256=sha256(plain).hexdigest())))
        return 0
    except (OSError, ValueError, KeyError, TypeError, zlib.error, zstd.ZstdError, ET.XMLSyntaxError) as exc:
        print(exc, file=sys.stderr)
        return 1 if args.selftest else 2


if __name__ == '__main__':
    sys.exit(main())
