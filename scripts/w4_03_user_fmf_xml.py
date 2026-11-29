#!/usr/bin/env python3
"""Inspect editor-data wire formats; only diagnostic CBD XML is losslessly supported."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import zlib

from lxml import etree as ET
import zstandard

import fm27_config as cfg
import w4_01_fmf_codec as wire
import w4_02_dbc_fmf_codec as cbd

WORK = cfg.SCRATCH_DIR / 'w4_03_user_fmf'
BINARY_XML = b'\x02\x01xml.'


class Held(ValueError):
    """A format or transformation is not statically closed."""


def read_cbd(data):
    """Decode a standalone v5/v6 DBC by signature, not extension."""
    if not data.startswith((cbd.DBC5, cbd.DBC6)):
        raise Held('expected a standalone cbd. v5/v6 stream')
    version, compression, plain = cbd.unzip_dbc(data)
    return dict(version=version, compression=compression, ast=cbd.parse_plain(plain)), plain


def change_refs(ast):
    """Extract only structurally established row references; do not guess UID domains."""
    for index, row in enumerate(ast['db_changes']):
        by_key = {}
        for key, node in row:
            by_key.setdefault(bytes.fromhex(key), []).append(node)

        def scalar(key, typ, width):
            values = by_key.get(key, [])
            if len(values) == 1 and values[0][0] == typ:
                return wire.exact_hex(values[0][1], width)
            return None

        prop = scalar(b'prty', 2, 4)
        uid = scalar(b'duni', 15, 8)
        yield dict(row=index, code=prop[::-1].decode('latin-1') if prop is not None else None,
                   dtty=by_key.get(b'dtty', []), uid_pair=list(struct.unpack('<II', uid)) if uid else None)


def inspect(data):
    """Inventory bytes without treating a resource FMF as an editor patch."""
    if data.startswith((cbd.DBC5, cbd.DBC6)):
        doc, plain = read_cbd(data)
        return dict(kind='standalone_cbd', version=doc['version'], compression=doc['compression'],
                    changes=len(doc['ast']['db_changes']), plaintext_sha256=sha256(plain).hexdigest())
    if data.startswith((wire.MAGIC, wire.DBC4 + wire.MAGIC)):
        arc = wire.Archive(data)
        members = []
        for i, entry in enumerate(arc.entries):
            member = arc.content[i]
            kind = 'binary_xml_held' if member.startswith(BINARY_XML) else 'cbd_v5_v6' if member.startswith(
                (cbd.DBC5, cbd.DBC6)) else wire.kind(member)
            members.append(dict(path=entry['path'], kind=kind, size=len(member)))
        return dict(kind='fmf_v8_container', user_patch='unverified', members=members)
    if data.startswith(wire.DBC4):
        doc = wire.decode_v4(data)
        return dict(kind=doc['kind'], version=4)
    if data.startswith(BINARY_XML):
        return dict(kind='binary_xml_held')
    if wire.kind(data) == 'xml':
        return dict(kind='text_xml', root=wire.xml(data).tag)
    raise Held('unrecognized file signature')


def put(path, data):
    path = path.resolve()
    wire.require(path.is_relative_to(WORK.resolve()) and path != WORK.resolve(),
                 f'output must be under {WORK}')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def types_in(ast):
    counts = Counter()

    def visit(node):
        typ, value = node
        counts[typ] += 1
        if typ == 10:
            for _, member in value:
                visit(member)
        if typ == 11:
            for member in value:
                visit(member)

    for fields in [ast['header'], ast['metadata'], *ast['db_changes']]:
        for _, node in fields:
            visit(node)
    return {f'0x{typ:02x}': n for typ, n in sorted(counts.items())}


def selftest():
    root = cfg.DB_DIR.parent / 'dbc'
    files = sorted(root.rglob('*.dbc'))
    wire.require(len(files) == 22, f'expected 22 official DBC files, found {len(files)}')
    rows = []
    for p in files:
        doc, plain = read_cbd(p.read_bytes())
        roundtrip = cbd.parse_xml(cbd.diagnostic_xml(doc))
        rebuilt = cbd.build_plain(roundtrip['ast'])
        wire.require(roundtrip['version'] == doc['version'] and rebuilt == plain, f'{p.name}: XML wire mismatch')
        rows.append(dict(file=p.relative_to(root).as_posix(), version=doc['version'],
                         changes=len(doc['ast']['db_changes']), observed_wire_types=types_in(doc['ast']),
                         diagnostic_xml_plaintext_diff=0, plaintext_sha256=sha256(plain).hexdigest(),
                         standard_editor_xml='held', standard_xml_plaintext_diff=None))
    changes = sum(row['changes'] for row in rows)
    wire.require(changes == 16126, f'unexpected total change count {changes}')
    distinct = [struct.unpack('<f', struct.pack('<I', bits))[0] for bits in (0x3f800000, 0x3f800001)]
    wire.require(distinct[0] != distinct[1] and format(distinct[0], 'f') == format(distinct[1], 'f'),
                 'float export collision witness changed')
    example = wire.resource_fmf('inspection fixture', {'sample.xml': b'<record/>'})
    wire.require(inspect(example)['members'][0]['kind'] == 'xml' and inspect(BINARY_XML)['kind'] == 'binary_xml_held',
                 'signature classification failed')
    put(WORK / 'out' / 'dbc_22_xml_roundtrip.json', cbd.jbytes(dict(
        L4=0, diagnostic_xml_closed=len(rows), standard_xml_closed=0, standard_xml_status='held',
        total_changes=changes, files=rows)))
    print('22/22 diagnostic XML plaintext diff == 0; standard XML / user FMF / binary XML held; L4=0')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selftest', action='store_true', help='verify the supported diagnostic XML scope')
    subs = parser.add_subparsers(dest='command')
    subs.add_parser('inspect-fmf').add_argument('input', type=Path)
    to_xml = subs.add_parser('to-xml')
    to_fmf = subs.add_parser('to-fmf')
    for sub in (to_xml, to_fmf):
        sub.add_argument('input', type=Path)
        sub.add_argument('--out', required=True, type=Path)
    to_xml.add_argument('--diagnostic', action='store_true', help='emit cbd_wire XML, not editor import XML')
    args = parser.parse_args()
    if args.selftest == bool(args.command):
        parser.error('choose one subcommand or --selftest')
    try:
        if args.selftest:
            selftest()
        elif args.command == 'to-fmf':
            raise Held('user FMF writer is not statically closed; no file written')
        elif args.command == 'inspect-fmf':
            print(json.dumps(inspect(args.input.read_bytes()), ensure_ascii=False, indent=2))
        else:
            if not args.diagnostic:
                raise Held('standard editor XML conversion is not statically closed; use --diagnostic if appropriate')
            doc, _ = read_cbd(args.input.read_bytes())
            put(args.out, cbd.diagnostic_xml(doc))
        return 0
    except Held as exc:
        print(f'held: {exc}', file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, struct.error, zlib.error,
            zstandard.ZstdError, ET.LxmlError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 1 if args.selftest else 2


if __name__ == '__main__':
    sys.exit(main())
