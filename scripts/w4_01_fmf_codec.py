#!/usr/bin/env python3
"""Offline FMF v8 and SI cbd. v4 rule-stream tools (no game/editor execution)."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import struct
import sys
import zlib

import zstandard
from lxml import etree as ET
import fm27_config as cfg
from w2_02_containers import (compress_frame, decompress_region, flatten_files,
                              parse_directory_tree, serialize_directory_tree, sha256)

WORK = cfg.SCRATCH_DIR / 'w4_01_fmf'
OUT = WORK / 'out'
DBC4 = b'\x03\x01cbd.\x04\x00'
DBC5 = b'\x02\x01cbd.\x05\x00\x00'
MAGIC = cfg.FMF_MAGIC
FIXED = {0: ('null', 0), 1: ('integer', 4), 2: ('flags', 4), 3: ('boolean', 1),
         5: ('real64', 8), 15: ('pair32', 8), 17: ('int8', 1), 18: ('int16', 2),
         24: ('wire64', 8), 25: ('real32', 4), 32: ('wire32', 4)}
NAMES = {k: v[0] for k, v in FIXED.items()} | {10: 'record', 11: 'list', 12: 'bytes12', 26: 'string'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def write(path, data):
    path = Path(path).resolve()
    require(path.is_relative_to(WORK.resolve()) and path != WORK.resolve(),
            f'output must be under {WORK}')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def dump(path, obj):
    write(path, (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))


def xml(data):
    root = ET.fromstring(data, parser=ET.XMLParser(resolve_entities=False, load_dtd=False, no_network=True))
    require(not root.getroottree().docinfo.doctype, 'DTD is not supported')
    return root


def inflate(blob):
    if blob.startswith(cfg.ZSTD_MAGIC):
        plain, used = decompress_region(blob)
        require(used == len(blob), 'extra bytes after Zstd stream')
        return plain, 'zstd'
    if len(blob) >= 2 and blob[0] & 15 == 8 and int.from_bytes(blob[:2], 'big') % 31 == 0:
        d = zlib.decompressobj()
        plain = d.decompress(blob)
        require(d.eof and not d.unused_data and not d.unconsumed_tail, 'invalid zlib extent')
        return plain, 'zlib'
    raise ValueError('unknown frame signature')


def compress(data, kind):
    if kind == 'zstd':
        return compress_frame(data)
    if kind == 'zlib':
        return zlib.compress(data)
    require(kind == 'stored', 'unknown frame kind')
    return data


class Archive:
    def __init__(self, data):
        self.prefix = DBC4 if data.startswith(DBC4 + MAGIC) else b''
        self.raw = raw = data[len(self.prefix):]
        require(raw.startswith(MAGIC), 'not an observed FMF v8 container')
        toc, base = (9 + x for x in struct.unpack_from('<QQ', raw, 9))
        require(25 <= base <= toc <= len(raw)-9 and raw[toc:toc+9] == MAGIC, 'bad FMF offsets')
        self.extra = raw[25:base]
        self.toc_frame = raw[toc+9:]
        self.dir, self.dir_kind = inflate(self.toc_frame)
        self.tree, used = parse_directory_tree(self.dir)
        require(used == len(self.dir) and serialize_directory_tree(self.tree) == self.dir, 'TOC not closed')
        self.entries = list(flatten_files(self.tree))
        self.order = sorted(range(len(self.entries)), key=lambda i: self.entries[i]['offset'])
        self.frames = {}
        self.content = {}
        self.gaps = {}
        cursor = base
        for i in self.order:
            f = self.entries[i]
            start = base + f['offset']
            end = start + f['packed_size']
            require(cursor <= start <= end <= toc, f'invalid member extent: {f["path"]}')
            self.gaps[i] = raw[cursor:start]
            frame = raw[start:end]
            if frame or f['size']:
                try:
                    plain, kind = inflate(frame)
                except ValueError:
                    require(len(frame) == f['size'] and not frame.startswith(cfg.ZSTD_MAGIC)
                            and not (len(frame) >= 2 and frame[0] & 15 == 8
                                     and int.from_bytes(frame[:2], 'big') % 31 == 0),
                            f'unsupported member frame: {f["path"]}')
                    plain, kind = frame, 'stored'
            else:
                plain, kind = b'', 'stored'
            require(len(plain) == f['size'], f'size mismatch: {f["path"]}')
            self.frames[i] = (frame, kind)
            self.content[i] = plain
            cursor = end
        self.tail = raw[cursor:toc]

    def build(self, replacements=None, *, recompress=False):
        replacements = replacements or {}
        require(replacements.keys() <= self.content.keys(), 'unknown member index')
        tree, _ = parse_directory_tree(self.dir)
        entries = list(flatten_files(tree))
        body = bytearray()
        for i in self.order:
            f = entries[i]
            body.extend(self.gaps[i])
            plain = replacements.get(i, self.content[i])
            frame, kind = self.frames[i]
            if recompress or plain != self.content[i]:
                frame = compress(plain, kind)
            f.update(offset=len(body), packed_size=len(frame), size=len(plain))
            body.extend(frame)
        body.extend(self.tail)
        toc = serialize_directory_tree(tree)
        toc_frame = self.toc_frame if toc == self.dir and not recompress else compress(toc, self.dir_kind)
        return assemble(self.prefix, self.extra, body, toc_frame)


def assemble(prefix, extra, body, toc):
    base = 25 + len(extra)
    return prefix + MAGIC + struct.pack('<QQ', base+len(body)-9, base-9) + extra + body + MAGIC + toc


def resource_fmf(root, files):
    """Build a resource FMF; this is NOT the editor-data save format."""
    require(bool(re.fullmatch(r'[a-zA-Z0-9_ -]+', root)), 'invalid root')
    tree = {'name': root, 'files': [], 'subdirs': []}
    body = bytearray()
    for name, data in files.items():
        require(bool(re.fullmatch(r'[a-zA-Z0-9_ -]+\.[a-zA-Z0-9]+', name)), 'invalid filename')
        stem, ext = name.rsplit('.', 1)
        frame = compress_frame(data)
        tree['files'].append(dict(name=stem, ext='.'+ext, offset=len(body),
                                  packed_size=len(frame), size=len(data), t1=0, t2=0))
        body.extend(frame)
    return assemble(b'', b'\x03', body, compress_frame(serialize_directory_tree(tree)))


class Reader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def take(self, n):
        require(0 <= n <= len(self.data)-self.pos, f'truncated at 0x{self.pos:x}')
        self.pos += n
        return self.data[self.pos-n:self.pos]

    def u32(self):
        return int.from_bytes(self.take(4), 'little')

    def count(self, stride):
        n = self.u32()
        require(n <= (len(self.data)-self.pos)//stride, f'invalid count at 0x{self.pos-4:x}')
        return n

    def fields(self, depth):
        return [[self.take(4)[::-1].hex(), self.node(depth+1)] for _ in range(self.count(6))]

    def node(self, depth=0):
        require(depth < 96, 'wire nesting limit')
        marker, typ = self.take(2)
        require(marker == 1 and typ in NAMES, f'unknown node {marker:02x}/{typ:02x} at 0x{self.pos-2:x}')
        if typ == 10:
            value = self.fields(depth)
        elif typ == 11:
            value = [self.node(depth+1) for _ in range(self.count(2))]
        else:
            value = self.take(self.u32() if typ in (12, 26) else FIXED[typ][1]).hex()
        return [typ, value]


def decode_v4(data):
    r = Reader(data)
    require(r.take(8) == DBC4, 'not cbd. v4')
    prefix = r.take(4)
    if prefix[0] == 9:
        header_byte = r.take(1).hex()
        rows = [r.take(25).hex() for _ in range(r.count(25))]
        ast = dict(kind='fixtures', prefix=prefix.hex(), header_byte=header_byte, rows=rows)
    else:
        key = r.node()
        dbid = None
        if data[r.pos:r.pos+4] == b'DIBD':
            r.take(4)
            dbid = r.node()
        ast = dict(kind='rules', prefix=prefix.hex(), key=key, dbid=dbid, fields=r.fields(0))
    require(r.pos == len(data), f'trailing bytes at 0x{r.pos:x}')
    return ast


def exact_hex(text, width):
    data = bytes.fromhex(text)
    require(len(data) == width, f'expected {width} bytes')
    return data


def count(n):
    return struct.pack('<I', n)


def emit_fields(items):
    return count(len(items)) + b''.join(exact_hex(k, 4)[::-1]+emit_node(v) for k, v in items)


def emit_node(node):
    typ, val = node
    if typ == 10:
        payload = emit_fields(val)
    elif typ == 11:
        payload = count(len(val))+b''.join(map(emit_node, val))
    elif typ in (12, 26):
        value = bytes.fromhex(val)
        payload = count(len(value))+value
    else:
        require(typ in FIXED, 'unknown node type')
        payload = exact_hex(val, FIXED[typ][1])
    return bytes((1, typ))+payload


def encode_v4(ast):
    prefix = exact_hex(ast['prefix'], 4)
    if ast['kind'] == 'fixtures':
        require(prefix[0] == 9, 'bad fixture prefix')
        rows = ast['rows']
        return DBC4+prefix+exact_hex(ast['header_byte'], 1)+count(len(rows))+b''.join(exact_hex(x, 25) for x in rows)
    require(ast['kind'] == 'rules' and prefix[0] != 9, 'bad rules AST')
    dbid = b'DIBD'+emit_node(ast['dbid']) if ast['dbid'] is not None else b''
    return DBC4+prefix+emit_node(ast['key'])+dbid+emit_fields(ast['fields'])


def id_text(hexkey):
    return bytes.fromhex(hexkey).decode('ascii', errors='replace')


def to_wire_xml(ast):
    """Lossless, editable diagnostic XML; not the editor's import dialect."""
    root = ET.Element('si-cbd-v4', kind=ast['kind'], prefix=ast['prefix'])

    def add(parent, node, **attrs):
        typ, val = node
        e = ET.SubElement(parent, NAMES[typ], **attrs)
        if typ == 10:
            fields(e, val)
        elif typ == 11:
            for item in val:
                add(e, item)
        else:
            e.set('hex', val)
            raw = bytes.fromhex(val)
            if typ == 26 and raw and all(32 <= b < 127 for b in raw):
                e.set('preview', raw.decode('ascii'))
            elif typ in (1, 17, 18):
                e.set('preview', str(int.from_bytes(raw, 'little', signed=True)))

    def fields(parent, xs):
        for k, v in xs:
            add(parent, v, key_hex=k, id=id_text(k) if all(32 <= b < 127 for b in bytes.fromhex(k)) else k)

    if ast['kind'] == 'rules':
        add(ET.SubElement(root, 'key'), ast['key'])
        if ast['dbid'] is not None:
            add(ET.SubElement(root, 'dbid'), ast['dbid'])
        fields(ET.SubElement(root, 'fields'), ast['fields'])
    else:
        root.set('header_byte', ast['header_byte'])
        for row in ast['rows']:
            ET.SubElement(root, 'fixture', hex=row)
    return ET.tostring(root, encoding='UTF-8', xml_declaration=True, pretty_print=True)


def from_wire_xml(data):
    root = xml(data)
    require(root.tag == 'si-cbd-v4', 'not diagnostic SI XML')
    types = {name: k for k, name in NAMES.items()}

    def node(e):
        typ = types[e.tag]
        if typ == 10:
            value = fields(e)
        elif typ == 11:
            value = [node(x) for x in e]
        else:
            require(len(e) == 0, 'unexpected scalar children')
            value = e.attrib['hex']
        return [typ, value]

    def fields(e):
        return [[x.attrib['key_hex'], node(x)] for x in e]

    ast = dict(kind=root.attrib['kind'], prefix=root.attrib['prefix'])
    if ast['kind'] == 'rules':
        tags = [e.tag for e in root]
        require(tags in (['key', 'fields'], ['key', 'dbid', 'fields']) and len(root[0]) == 1
                and ('dbid' not in tags or len(root[1]) == 1), 'invalid diagnostic XML envelope')
        ast.update(key=node(root[0][0]), dbid=node(root[1][0]) if 'dbid' in tags else None,
                   fields=fields(root[-1]))
    else:
        require(ast['kind'] == 'fixtures' and all(e.tag == 'fixture' and not len(e) for e in root),
                'invalid fixture XML')
        ast.update(header_byte=root.attrib['header_byte'], rows=[e.attrib['hex'] for e in root])
    return ast


def kind(data):
    if data.startswith((MAGIC, DBC4+MAGIC)):
        return 'fmf'
    if data.startswith(DBC4):
        return 'cbd4'
    if data.startswith(DBC5):
        return 'cbd5-zlib'
    if data.startswith(b'\x03\x01cbd.\x06\x00\x01'):
        return 'held-cbd6'
    if data.lstrip(b'\xef\xbb\xbf \r\n\t').startswith(b'<'):
        return 'xml'
    return 'held'


def verify_wire(data):
    ast = decode_v4(data)
    from_xml = from_wire_xml(to_wire_xml(ast))
    from_json = json.loads(json.dumps(ast))
    require(ast == from_xml == from_json and encode_v4(from_xml) == data and encode_v4(from_json) == data,
            'wire roundtrip mismatch')
    return ast


def unpack(data, folder):
    k = kind(data)
    if k == 'fmf':
        a = Archive(data)
        write(folder/'archive.bin', data)
        dump(folder/'manifest.json', {'kind': k, 'members': [f['path'] for f in a.entries]})
        for i, payload in a.content.items():
            unpack(payload, folder/f'{i:04d}')
    elif k == 'cbd4':
        ast = decode_v4(data)
        dump(folder/'wire.json', ast)
        write(folder/'wire.xml', to_wire_xml(ast))
    elif k == 'cbd5-zlib':
        plain, compression = inflate(data[len(DBC5):])
        require(compression == 'zlib', 'unexpected cbd5 compression')
        write(folder/'wrapper.bin', data)
        write(folder/'held-inner.bin', plain)
        dump(folder/'manifest.json', dict(kind=k, semantic_status='held', sha256=sha256(plain)))
    elif k == 'xml':
        xml(data)
        write(folder/'document.xml', data)
    else:
        write(folder/'held.bin', data)
        dump(folder/'manifest.json', dict(kind=k, semantic_status='held', sha256=sha256(data)))


def pack(folder, representation='json'):
    if (folder/'archive.bin').is_file():
        a = Archive((folder/'archive.bin').read_bytes())
        return a.build({i: pack(folder/f'{i:04d}', representation) for i in a.content})
    if (folder/'wrapper.bin').is_file():
        raw = (folder/'wrapper.bin').read_bytes()
        require(raw.startswith(DBC5), 'unexpected wrapper')
        old, _ = inflate(raw[len(DBC5):])
        new = (folder/'held-inner.bin').read_bytes()
        manifest = json.loads((folder/'manifest.json').read_bytes())
        require(old == new and sha256(new) == manifest['sha256'], 'refusing to edit opaque inner payload')
        return DBC5+raw[len(DBC5):]
    if (folder/'wire.json').is_file() or (folder/'wire.xml').is_file():
        ast = (json.loads((folder/'wire.json').read_bytes()) if representation == 'json'
               else from_wire_xml((folder/'wire.xml').read_bytes()))
        data = encode_v4(ast)
        require(decode_v4(data) == ast, 'edited wire AST does not reparse')
        return data
    if (folder/'document.xml').is_file():
        data = (folder/'document.xml').read_bytes()
        xml(data)
        return data
    data = (folder/'held.bin').read_bytes()
    manifest = json.loads((folder/'manifest.json').read_bytes())
    require(sha256(data) == manifest['sha256'], 'refusing to edit held bytes')
    return data


def official():
    samples = {'format.fmf': cfg.EDITOR_FORMAT_FMF,
               'basic comps.fmf': cfg.EDITOR_DIR/'data/basic comps.fmf',
               'editor.fmf': cfg.EDITOR_FMF,
               'sicomps/comps.dbc': cfg.GAME_DIR/'shared/data/sicomps/comps.dbc'}
    dbc = cfg.DB_DIR.parent/'dbc'
    files = sorted(dbc.rglob('*.dbc'))
    require(len(files) == 22, f'expected 22 official db/*.dbc, got {len(files)}')
    samples.update((f'db/2700/dbc/{p.relative_to(dbc).as_posix()}', p) for p in files)
    return samples


def catalog_and_test():
    results = []
    schema = []
    observed = defaultdict(lambda: defaultdict(set))
    inventory = []
    for name, path in official().items():
        raw = path.read_bytes()
        k = kind(raw)
        row = dict(source=name, bytes=len(raw), sha256=sha256(raw), kind=k)
        if k == 'fmf':
            a = Archive(raw)
            replacements = {}
            c = Counter()
            for i, data in a.content.items():
                member = a.entries[i]['path']
                mk = kind(data)
                c[mk] += 1
                if mk == 'cbd4':
                    ast = verify_wire(data)
                    data = encode_v4(ast)
                    item = dict(path=member, bytes=len(data), sha256=sha256(data), kind=ast['kind'],
                                prefix=ast['prefix'])
                    if ast['kind'] == 'rules':
                        fields = {id_text(key): val for key, val in ast['fields']}
                        item['fields'] = [id_text(key) for key, _ in ast['fields']]
                        for key in ('ftye', 'comp', 'year', 'vers', 'desc', 'file', 'EdbR', 'SubF', 'stgs'):
                            n = fields.get(key)
                            if n and n[0] in (1, 17, 18):
                                item[key] = int.from_bytes(bytes.fromhex(n[1]), 'little', signed=True)
                            elif n and n[0] == 26:
                                item[key] = bytes.fromhex(n[1]).decode('utf-8', errors='replace')
                            elif n and n[0] == 11:
                                item[key+'_count'] = len(n[1])
                        if 'stgs_count' in item:
                            item['stage_count'] = item.pop('stgs_count')
                    else:
                        item['rows'] = len(ast['rows'])
                    inventory.append(item)
                elif mk == 'xml':
                    root = xml(data)
                    if name == 'basic comps.fmf':
                        def walk(el, p=''):
                            if not isinstance(el.tag, str):
                                return
                            key = el.get('id', '[]')
                            observed[p][key].add(el.tag)
                            for child in el:
                                walk(child, p+'/'+key)
                        walk(root, '/basic')
                    else:
                        field_items = []
                        for field in root.xpath('.//flags[@id="field"] | .//record[@db_field or @field_id]'):
                            parent = field.getparent() if field.tag == 'flags' else field
                            meta = {e.get('id'): e.get('value') for e in parent.findall('flags')}
                            field_items.append(dict(key=field.get('value') if field.tag == 'flags'
                                else field.get('db_field') or field.get('field_id'), tag=meta.get('type'),
                                database_table_type=meta.get('database_table_type'),
                                schema_ids=list(reversed([e.get('id') for e in field.iterancestors() if e.get('id')])),
                                line=field.sourceline,
                                links=[e.get('value') for e in parent.findall('flags[@id="fields"]')],
                                enums=[dict(e.attrib) for e in parent.findall('list[@id="enum_values"]/record[@enum]')]))
                        schema.append(dict(source=name, member=member, definitions=field_items,
                            insert_fields=[dict(target=e.get('insert_fields'), line=e.sourceline)
                                           for e in root.xpath('.//record[@insert_fields]')]))
                    # Keep lexical XML as the authoritative bytes (BOM/comments/CRLF).
                    require(xml(data).tag == root.tag, 'text XML reread mismatch')
                replacements[i] = data
            rebuilt = a.build(replacements)
            reencoded = a.build(replacements, recompress=True)
            refreshed = Archive(reencoded)
            require(refreshed.content == a.content, f'{name}: recompressed plaintext mismatch')
            metadata_keys = ('path', 'name', 'ext', 'size', 't1', 't2')
            require([[f[x] for x in metadata_keys] for f in refreshed.entries] ==
                    [[f[x] for x in metadata_keys] for f in a.entries], 'recompressed directory metadata mismatch')
            row.update(members=len(a.entries), member_kinds=dict(c), recompressed_plaintext_equal=True,
                       recompressed_bytes=len(reencoded), recompressed_sha256=sha256(reencoded),
                       different_member_frames=sum(a.frames[i] != refreshed.frames[i] for i in a.frames),
                       different_directory_frame=a.toc_frame != refreshed.toc_frame)
        elif k == 'cbd5-zlib':
            plain, compression = inflate(raw[len(DBC5):])
            require(compression == 'zlib' and inflate(zlib.compress(plain))[0] == plain, 'cbd5 wrapper mismatch')
            row.update(semantic_status='held', verification='zlib wrapper only',
                       plaintext_sha256=sha256(plain), inner_prefix=plain[:9].hex())
            rebuilt = DBC5+raw[len(DBC5):]
        else:
            require(k == 'held-cbd6', f'unknown official variant {path}')
            row.update(semantic_status='held', verification='opaque preservation only', header=raw[:17].hex())
            rebuilt = raw[:17]+raw[17:]
        row['byte_exact'] = rebuilt == raw
        require(row['byte_exact'], f'{name}: archive roundtrip mismatch')
        results.append(row)
    counts = Counter(x['kind'] for x in inventory)
    require(len(inventory) == 1340 and counts == {'rules': 1272, 'fixtures': 68}, 'unexpected comps coverage')
    grouped = Counter((x.get('SubF') or '').strip('/.').split('/')[0] or 'unclassified' for x in inventory)
    dump(OUT/'sicomps_dbc_inventory.json', dict(total=len(inventory), kinds=dict(counts),
         by_source_region=dict(grouped), fixture_rows=sum(x.get('rows', 0) for x in inventory),
         selected=[x['path'] for x in inventory if re.search(
             r'eur_champ|champions_league|liber|eng_fa_cup|world_cup', x['path'])], entries=inventory))
    dump(OUT/'fm27_rules_schema_catalog.json', dict(definitions=schema,
         basic_observed={p: {k: sorted(v) for k, v in m.items()} for p, m in observed.items()},
         db_changes_status='editor schema declaration only; payload grammar held', l4=0))
    dump(OUT/'codec_evidence.json', dict(official=results, comps=dict(counts), l4=0))
    return results


def workspace_test():
    from tempfile import TemporaryDirectory

    with TemporaryDirectory(dir=WORK) as tmp:
        folder = Path(tmp)
        a = Archive(cfg.EDITOR_FORMAT_FMF.read_bytes())
        unpack(a.raw, folder/'format')
        require(pack(folder/'format') == a.raw, 'format workspace roundtrip')
        archive = Archive((cfg.GAME_DIR/'shared/data/sicomps/comps.dbc').read_bytes())
        member, data = next(iter(archive.content.items()))
        unpack(data, folder/'wire')
        require(pack(folder/'wire', 'xml') == pack(folder/'wire') == data, 'binary XML workspace roundtrip')
        new = b'<record><integer id="sample" value="1"/></record>'
        write(folder/'format'/'0000'/'document.xml', new)
        revised = Archive(pack(folder/'format'))
        require(revised.content == a.content | {0: new}, 'edited FMF changes wrong members')
        held = next(p for p in official().values() if p.name == 'youthleague.dbc').read_bytes()
        unpack(held, folder/'held')
        require(pack(folder/'held') == held, 'held workspace roundtrip')
        wrapper = next(p for p in official().values() if p.name == 'create a club.dbc').read_bytes()
        unpack(wrapper, folder/'wrapper')
        require(pack(folder/'wrapper') == wrapper, 'zlib workspace roundtrip')
        # Synthetic zlib member and directory exercise the generic framing branch.
        z = compress(new, 'zlib')
        tree = {'name': 'test', 'files': [dict(name='member', ext='.xml', offset=0,
                packed_size=len(z), size=len(new), t1=0, t2=0)], 'subdirs': []}
        blob = assemble(b'', b'\x03', z, compress(serialize_directory_tree(tree), 'zlib'))
        require(Archive(blob).content == {0: new} and Archive(blob).build() == blob, 'zlib FMF regression')


def cli():
    ap = argparse.ArgumentParser(description=__doc__)
    s = ap.add_mutually_exclusive_group(required=True)
    for key in ('unpack', 'pack', 'inspect'):
        s.add_argument('--'+key, type=Path)
    s.add_argument('--build-catalog', action='store_true')
    s.add_argument('--selftest', action='store_true')
    ap.add_argument('--out', type=Path)
    ap.add_argument('--representation', choices=('xml', 'json'), default='json')
    a = ap.parse_args()
    if a.selftest or a.build_catalog:
        try:
            rows = catalog_and_test()
            if a.selftest:
                workspace_test()
        except ValueError as e:
            print(e, file=sys.stderr)
            return 1
        print(f'{len(rows)} exact outer roundtrips; 22 db/2700 payloads held; 1340 comps members closed; L4=0')
    elif a.unpack or a.pack:
        if a.out is None:
            ap.error('--out is required')
        if a.unpack:
            require(not a.out.exists() or (a.out.is_dir() and not any(a.out.iterdir())),
                    'unpack output must be a fresh or empty folder')
            unpack(a.unpack.read_bytes(), a.out)
        else:
            write(a.out, pack(a.pack, a.representation))
    else:
        data = a.inspect.read_bytes()
        k = kind(data)
        info = dict(kind=k, size=len(data), sha256=sha256(data))
        if k == 'fmf':
            arc = Archive(data)
            info['members'] = arc.entries
        elif k == 'cbd4':
            ast = decode_v4(data)
            info.update(variant=ast['kind'], fields=[id_text(x[0]) for x in ast.get('fields', [])],
                        rows=len(ast.get('rows', [])))
        print(json.dumps(info, ensure_ascii=True, indent=2))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(cli())
    except (OSError, ValueError, KeyError, TypeError, struct.error, ET.LxmlError, zlib.error, zstandard.ZstdError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        raise SystemExit(2)
