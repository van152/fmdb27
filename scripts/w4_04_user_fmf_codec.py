#!/usr/bin/env python3
"""Static afe v8 / pmt v6 / cbd codec. Diagnostic XML is not editor import XML."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys
import zlib

from lxml import etree as ET
import zstandard as zs

import fm27_config as cfg
import w4_01_fmf_codec as wire
import w4_02_dbc_fmf_codec as cbd

WORK = cfg.SCRATCH_DIR / 'w4_04_user_migration'
AFE = b'\x02\x01afe.\x08\0\0'
PMT = b'\x03\x01pmt.\x06\0\0'
INNER = cbd.DBC6 + b'\0'
EXTRA = {6: 0, 7: 0, 20: 2, 21: 4, 27: 8}
WIDTH = cbd.WIDTH | EXTRA


def user_dir(game):
    """Optional BYOG sample location; never inferred from a personal profile."""
    root = os.environ.get('FM27_SAMPLE_DIR')
    return Path(root) / game / 'editor data' if root else None


def put(path, data):
    root = cfg.SCRATCH_DIR / WORK.name
    path = path.resolve()
    wire.require(WORK.resolve() == root == root.resolve() and path.is_relative_to(root) and path != root,
                 'output must stay in FM27_WORK_DIR')
    wire.require(not path.exists() or (path.is_file() and path.stat().st_nlink == 1), 'unsafe existing output')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


class Reader(cbd.Reader):
    def node(self, depth=0):
        if self.data[self.pos:self.pos+1] == b'\1' and self.pos + 1 < len(self.data):
            typ = self.data[self.pos+1]
            if typ in EXTRA:
                self.take(2)
                return [typ, self.take(EXTRA[typ]).hex()]
        return super().node(depth)


def fields_bytes(fields):
    return wire.count(len(fields)) + b''.join(wire.exact_hex(k, 4)[::-1] + node_bytes(v) for k, v in fields)


def node_bytes(node):
    typ, val = node
    if typ == 10:
        data = fields_bytes(val)
    elif typ == 11:
        data = wire.count(len(val)) + b''.join(node_bytes(v) for v in val)
    elif typ in (12, 26):
        raw = bytes.fromhex(val)
        data = wire.count(len(raw)) + raw
    else:
        wire.require(typ in WIDTH, f'unknown type {typ}')
        data = wire.exact_hex(val, WIDTH[typ])
    return bytes((1, typ)) + data


def parse_plain(plain):
    r = Reader(plain)
    header, metadata = r.fields(0), r.fields(0)
    n = r.count(4)
    wire.require(cbd.expected_rows(header) == n, 'conflicting change counts')
    rows = [r.fields(0) for _ in range(n)]
    wire.require(r.pos == len(plain), f'trailing record bytes at 0x{r.pos:x}')
    return dict(header=header, metadata=metadata, db_changes=rows)


def build_plain(ast):
    rows = ast['db_changes']
    wire.require(cbd.expected_rows(ast['header']) == len(rows), 'conflicting change counts')
    return (fields_bytes(ast['header']) + fields_bytes(ast['metadata']) + wire.count(len(rows))
            + b''.join(map(fields_bytes, rows)))


def frame(data):
    return zs.ZstdCompressor(write_checksum=True, write_content_size=False).compress(data)


@dataclass
class Member:
    entry: dict
    key: bytes
    iv: bytes
    content: bytes

    def build(self):
        return struct.pack('<II', 16, 16) + self.key + self.iv + cbd.aes(self.content, self.key, self.iv)


class Archive:
    """Observed encrypted-member archive; unsupported flags/extents fail closed."""
    def __init__(self, data):
        r = Reader(data)
        wire.require(r.take(9) == AFE, 'expected afe v8')
        toc, base = (9 + x for x in struct.unpack('<QQ', r.take(16)))
        wire.require(base == 26 and r.take(1) == b'\0' and base <= toc <= len(data)-9
                     and data[toc:toc+9] == wire.MAGIC, 'unsupported afe archive header')
        self.directory_frame = data[toc+9:]
        directory = cbd.zframe(self.directory_frame)
        self.tree, used = wire.parse_directory_tree(directory)
        wire.require(used == len(directory) and wire.serialize_directory_tree(self.tree) == directory,
                     'directory did not close')
        entries = sorted(wire.flatten_files(self.tree), key=lambda e: e['offset'])
        self.members = []
        for e in entries:
            wire.require(r.pos == base + e['offset'] and e['packed_size'] == e['size'] + 40,
                         f'unsupported member extent: {e["path"]}')
            wire.require(r.u32() == r.u32() == 16, 'unsupported AES parameters')
            key, iv = r.take(16), r.take(16)
            self.members.append(Member(e, key, iv, cbd.aes(r.take(e['size']), key, iv)))
        wire.require(r.pos == toc, 'archive members did not close')
        patches = [m for m in self.members if m.entry['ext'] == '.dbc']
        wire.require(len(patches) == 1, 'expected one DBC member')
        self.patch = patches[0]

    def build(self, plain=None):
        # With no mutation this reconstructs ciphertext from decrypted member bytes.
        # With mutation this uses observed archive parameters, not a claim of importability.
        tree, _ = wire.parse_directory_tree(wire.serialize_directory_tree(self.tree))
        entries = sorted(wire.flatten_files(tree), key=lambda e: e['offset'])
        body = bytearray()
        for e, m in zip(entries, self.members, strict=True):
            if m is self.patch and plain is not None:
                m = Member(e, os.urandom(16), os.urandom(16), INNER + frame(plain))
            packed = m.build()
            e.update(offset=len(body), size=len(m.content), packed_size=len(packed))
            body.extend(packed)
        directory = self.directory_frame if plain is None else frame(wire.serialize_directory_tree(tree))
        return AFE + struct.pack('<QQ', 17 + len(body), 17) + b'\0' + body + wire.MAGIC + directory


def decode(data):
    if data.startswith(AFE):
        a = Archive(data)
        content = a.patch.content
        wire.require(content.startswith(INNER), 'unsupported inner DBC framing')
        kind, plain = 'afe8', cbd.zframe(content[len(INNER):])
    elif data.startswith((PMT, INNER)):
        kind = 'pmt6' if data.startswith(PMT) else 'cbd6-clear'
        plain = cbd.zframe(data[9:])
    else:
        v, _, plain = cbd.unzip_dbc(data)
        kind = f'cbd{v}-encrypted'
    return kind, plain, parse_plain(plain)


def diagnostic_xml(ast):
    return cbd.diagnostic_xml(dict(version=6, ast=ast, compression='zstd'))


def sample_paths():
    """Return explicitly supplied samples; an empty set is a blocked selftest."""
    root = os.environ.get('FM27_SAMPLE_DIR')
    if not root:
        return []
    base = Path(root)
    return sorted(path for path in base.rglob('*')
                  if path.is_file() and path.suffix.lower() in {'.fmf', '.tmp'})


def row_identity_comparison(ast, root):
    """Compare independently decoded scalar fields; never claim value-tree equality."""
    names = ('database_table_type', 'db_unique_id', 'property', 'version', 'db_random_id')
    keys = ('dtty', 'duni', 'prty', 'vers', 'rdui')
    b = Counter()
    for row in ast['db_changes']:
        fields = {bytes.fromhex(k).decode('ascii'): (t, v) for k, (t, v) in row}
        wire.require(len(fields) == len(row), 'duplicate row key in paired sample')
        values = []
        for key in keys:
            t, v = fields[key]
            wire.require(t in (1, 2, 15, 17, 18), f'unexpected identity type for {key}')
            values.append(int.from_bytes(bytes.fromhex(v), 'little', signed=key == 'rdui'))
        b[tuple(values)] += 1
    x = Counter()
    for row in root.findall('./list[@id="db_changes"]/record'):
        x[tuple(int(row.find(f'./*[@id="{n}"]').get('value')) for n in names)] += 1
    return dict(fields=names, matched=sum((b & x).values()), binary_only=sum((b-x).values()),
                xml_only=sum((x-b).values()))


def wire_types(ast):
    observed = Counter()

    def visit(node):
        t, v = node
        observed[f'0x{t:02x}'] += 1
        if t == 10:
            for _, child in v:
                visit(child)
        if t == 11:
            for child in v:
                visit(child)

    for record in (ast['header'], ast['metadata'], *ast['db_changes']):
        for _, node in record:
            visit(node)
    return dict(sorted(observed.items()))


def selftest():
    paths = sample_paths()
    if not paths:
        raise ValueError('BYOG selftest blocked: set FM27_SAMPLE_DIR to a directory '
                         'containing your own .fmf samples (and paired XML for AFE)')
    results = []
    for path in paths:
        raw = path.read_bytes()
        kind, plain, ast = decode(raw)
        # Both test paths must parse every node, and independently re-emit the plaintext.
        wire.require(build_plain(ast) == plain, 'wire roundtrip failed')
        xml = diagnostic_xml(ast)
        xml_ast = cbd.parse_xml(xml)['ast']
        wire.require(xml_ast == ast and build_plain(xml_ast) == plain, 'diagnostic XML roundtrip failed')
        if kind == 'afe8':
            a = Archive(raw)
            wire.require(a.build() == raw, 'observed archive rebuild differs')
            rebuilt = a.build(build_plain(xml_ast))
            root = wire.xml(path.with_suffix('.xml').read_bytes())
            standard_rows = len(root.findall('./list[@id="db_changes"]/record'))
            identities = row_identity_comparison(ast, root)
        else:
            rebuilt = PMT + frame(build_plain(xml_ast))
            standard_rows = None
            identities = None
        wire.require(decode(rebuilt) == (kind, plain, ast), 'fresh compression did not roundtrip')
        rows = len(ast['db_changes'])
        results.append(dict(file=path.name, kind=kind, bytes=len(raw), plain_bytes=len(plain),
                            plain_sha256=sha256(plain).hexdigest(), rows=rows, plaintext_diff=0,
                            fresh_repack_plaintext_diff=0, original_archive_diff=0 if kind == 'afe8' else None,
                            standard_xml_rows=standard_rows, standard_xml='held', paired_identity=identities,
                            wire_types=wire_types(ast)))
        print(f'{path.name}: {rows} changes, {len(plain)} plaintext bytes, diff=0 (diagnostic XML + re-encoding); '
              f'paired standard XML rows={standard_rows}, matched row identities={identities and identities["matched"]}')
    put(WORK / 'out' / 'codec_selftest.json', cbd.jbytes(dict(L4=0, samples=results)))
    print('Supported scope PASS; standard Editor XML conversion and FM27 user archive acceptance held; L4=0')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--selftest', action='store_true')
    sub = p.add_subparsers(dest='cmd')
    sub.add_parser('inspect-fmf').add_argument('input', type=Path)
    for name in ('to-xml', 'to-fmf'):
        a = sub.add_parser(name)
        a.add_argument('input', type=Path)
        a.add_argument('--out', type=Path, required=True)
        a.add_argument('--diagnostic', action='store_true', help='use lossless cbd_wire XML, not standard XML')
        if name == 'to-fmf':
            a.add_argument('--template', type=Path, required=True, help='observed v8 AFE layout; not an FM27 compatibility claim')
    a = p.parse_args()
    if a.selftest == bool(a.cmd):
        p.error('choose exactly one subcommand or --selftest')
    try:
        if a.selftest:
            selftest()
        elif a.cmd == 'inspect-fmf':
            raw = a.input.read_bytes()
            k, plain, ast = decode(raw)
            members = [m.entry for m in Archive(raw).members] if k == 'afe8' else []
            print(json.dumps(dict(kind=k, plaintext_sha256=sha256(plain).hexdigest(), members=members,
                                  rows=len(ast['db_changes'])), ensure_ascii=False, indent=2))
        elif not a.diagnostic:
            print('held: standard Editor XML conversion not proven', file=sys.stderr)
            return 1
        elif a.cmd == 'to-xml':
            put(a.out, diagnostic_xml(decode(a.input.read_bytes())[2]))
        else:
            template = Archive(a.template.read_bytes())
            ast = cbd.parse_xml(a.input.read_bytes())['ast']
            plain = build_plain(ast)
            raw = template.build(plain)
            wire.require(decode(raw) == ('afe8', plain, ast), 'archive verification failed')
            put(a.out, raw)
        return 0
    except (ValueError, OSError, KeyError, TypeError, struct.error, zlib.error, zs.ZstdError, ET.LxmlError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 1 if a.selftest else 2


if __name__ == '__main__':
    sys.exit(main())
