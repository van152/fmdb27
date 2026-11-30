#!/usr/bin/env python3
"""Rebuild and verify W6-04 static evidence and real-sample reports; no editor execution."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import re
import sqlite3
import struct
import subprocess
import sys

import pefile

import fm27_config as cfg
import w4_01_fmf_codec as wire
import w4_04_user_fmf_codec as user_fmf
import w6_04_ida as ida
import w6_04_rules_evidence as ev

OUT = ida.WORK / 'out'
DICT = cfg.SCRATCH_DIR / 'w5_02_rule_group_dict' / 'out' / 'fm27_rule_group_dictionary.json'
COMPS_REL = Path('shared/data/sicomps/comps.dbc')
WAREHOUSE = cfg.SCRATCH_DIR / 'w2_03_warehouse/out/fm27_warehouse.sqlite'
N_RANKED = 220
FIXTURE_STRUCT = struct.Struct('<' + ''.join(x[1] for x in ev.FIXTURE))
FIXTURE_HEAD = struct.Struct('<BII')
AOM_MAGIC = b'\x03\x01moa.\x04\x00'
STR_LEN = struct.Struct('<I')
AOM_TAIL = struct.Struct('<HH')
AOM_ENTRY = struct.Struct('<BQ')
ENGINE_NAMES = {'stgn': 'Stage name reference', 'id_1': 'Identifier 1', 'id_2': 'Identifier 2',
                'valu': 'Value', 'vers': 'Version value'}
EVIDENCE_TARGETS = '''140795a90 140818470 140856290 140828220 1408c1700 1408c0b80
140829530 140a3f1b0 140a3fca0 140bb1400 140bb0220 140bb18e0 140882f60 14003b920
14025a850 140257b30 140258af0 140001a00 140f33050 140f33180 140f33280 140355db0 140355f10
14231c960 14234710c 140229d00 140217900 140210780 140257d30 140c40a80 14025c0e0
1401bdbc0 1401c2520 1401c62a0 1401c5880 140892f60 1410c6430
140029460 140028c60 1401e9f00 140161da0 14016f5d0 140601480 140601cb0 140600cf0 140600b70
14001a450 14002a1f0 140152b90 140e2b890 1405f71b0 1405f6b80 1405f6e00'''.split()
OUTPUT_NAMES = ('comps_dbc_internal_codes_l3.json', 'fixture_record_25b_l3.json',
                'unresolved_enums_l3.json', 'details_aom_l3.json')


class CheckError(Exception):
    """An acceptance check failed (rather than a missing dependency)."""


def check(condition, message):
    if not condition:
        raise CheckError(message)


def js(path):
    return json.loads(path.read_text(encoding='utf-8'))


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + '\n'


def cc(code):
    return int.from_bytes(code.encode('ascii').ljust(4, b' '), 'big')


def sha(data):
    return wire.sha256(data)


class Static:
    def __init__(self):
        self.anchors = js(ida.OUT / 'anchors.json')
        check(self.anchors['binary_sha256'] == ida.digest(cfg.EDITOR_EXE), 'editor.exe hash differs from static evidence')
        self.pe = pefile.PE(str(cfg.EDITOR_EXE), fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        check(self.base == ida.BASE, 'wrong image base')
        self._text, self._instructions = {}, {}

    def data(self, va, size):
        return self.pe.get_data(int(va, 16) - self.base, size)

    def decomp(self, fn):
        fn = fn.removeprefix('0x')
        if fn not in self._text:
            self._text[fn] = (ida.OUT / f'{fn}.c').read_text(encoding='utf-8')
        return self._text[fn]

    def assembly(self, fn):
        fn = fn.removeprefix('0x')
        if fn not in self._instructions:
            lines = (ida.OUT / f'{fn}.asm').read_text(encoding='utf-8').splitlines()
            self._instructions[fn] = dict(line.split('  ', 1) for line in lines)
        return self._instructions[fn]

    def site(self, fn, va, excerpt=None):
        fn, va = fn.removeprefix('0x'), va.removeprefix('0x')
        ins = self.assembly(fn).get('0x'+va)
        check(ins is not None, f'missing instruction 0x{va} in 0x{fn}')
        if excerpt:
            check(excerpt in self.decomp(fn), f'decompilation fragment missing in 0x{fn}: {excerpt}')
        return dict(va='0x'+va, function_va='0x'+fn, instruction=ins, decompilation=excerpt,
                    artifacts=[f'ida/{fn}.c', f'ida/{fn}.asm'])

    def registry(self):
        fn = f'{ida.REGISTRY:x}'
        pattern = r'sub_140818470\([^,]+, "([^"\\]*)", (\d+), 0\);'
        pseudocode_by_key = defaultdict(list)
        for v, k in re.findall(pattern, self.decomp(fn)):
            pseudocode_by_key[int(k)].append(v)
        entries = defaultdict(list)
        asm = list(self.assembly(fn).items())
        calls = set(self.anchors['registry_calls'])
        observed = set()
        for i, (va, op) in enumerate(asm):
            if va not in calls:
                continue
            check(re.match(r'call\s+sub_140818470\b', op), f'bad registration call {va}')
            names = [m[1] for _, instr in asm[i-4:i] if (m := re.search(r'lea\s+rdx, .*; "([^"\\]*)"', instr))]
            keys = [(key_va, int(m[1], 16)) for key_va, instr in asm[i-4:i]
                    if (m := re.match(r'mov\s+r8d, ([0-9A-F]+)h\b', instr, re.I))]
            if len(keys) != 1:
                continue
            key_va, number = keys[0]
            cands = pseudocode_by_key.get(number, [])
            if len(names) == 1:
                matched = [c for c in cands if c == names[0] or c.startswith(names[0])]
            elif len(cands) == 1:
                matched = cands
            else:
                matched = []
            if len(matched) != 1:
                continue  # No claim from an instruction not backed by an exact decompilation pair.
            full_name = matched[0]
            code_bytes = number.to_bytes(4, 'big')
            if not code_bytes.isascii():
                continue
            code = code_bytes.decode('ascii')
            prologue = 'sub_140818470('
            fragment = next((line.strip() for line in self.decomp(fn).splitlines()
                             if prologue in line and f', "{full_name}", {number}, 0);' in line), None)
            check(fragment is not None, f'missing registration for {code}')
            # Compare the immediate bytes against the source PE (mov r8d, imm32).
            check(self.data(key_va, 6) == b'\x41\xb8' + code_bytes[::-1], f'PE immediate mismatch at {key_va}')
            observed.add(va)
            row = self.site(fn, va, fragment)
            row.update(code_raw=code, name=full_name, immediate_va=key_va)
            entries[code.strip()].append(row)
        check(len(observed) >= 1390, 'registration scan lost branches')
        return entries, len(observed)


def iter_fields(fields, path):
    for raw, (typ, value) in fields:
        code = wire.id_text(raw)
        here = (*path, code.strip())
        yield code, typ, value, here
        yield from iter_node((typ, value), here)


def iter_node(node, path):
    typ, value = node
    if typ == 10:
        yield from iter_fields(value, path)
    elif typ == 11:
        for item in value:
            yield from iter_node(item, (*path, '[]'))


def decode_fixture(data):
    r = wire.Reader(data)
    wire.require(r.take(8) == wire.DBC4, 'not cbd v4')
    tag, fixture_id, count = FIXTURE_HEAD.unpack(r.take(FIXTURE_HEAD.size))
    wire.require(tag == 9 and count * FIXTURE_STRUCT.size == len(data) - r.pos, 'fixture tag or count/extent mismatch')
    rows = [dict(zip((f[2] for f in ev.FIXTURE), row, strict=True))
            for row in FIXTURE_STRUCT.iter_unpack(r.take(count * FIXTURE_STRUCT.size))]
    return fixture_id, rows


def encode_fixture(fixture_id, rows):
    return (wire.DBC4 + FIXTURE_HEAD.pack(9, fixture_id, len(rows))
            + b''.join(FIXTURE_STRUCT.pack(*(row[f[2]] for f in ev.FIXTURE)) for row in rows))


def unpack(row_fmt, r):
    return row_fmt.unpack(r.take(row_fmt.size))


def decode_details(data, tail_version):
    r = wire.Reader(data)
    wire.require(r.take(len(AOM_MAGIC)) == AOM_MAGIC, 'unsupported details.aom format (only v4 is implemented)')
    spans, fields = {}, {}
    for name, fmt, *_ in ev.AOM_FIELDS:
        start = r.pos
        if fmt == 'str32':
            value = r.take(unpack(STR_LEN, r)[0])
        else:
            value = unpack(struct.Struct('<'+fmt), r)[0]
        fields[name] = value
        spans[name] = [start, r.pos - start]
    tail_start = r.pos
    count, revision = unpack(AOM_TAIL, r)
    wire.require(revision == tail_version, f'unsupported vector version {revision:#x}')
    wire.require(len(data)-r.pos == count*AOM_ENTRY.size, 'details vector count/extent mismatch')
    items = [unpack(AOM_ENTRY, r) for _ in range(count)]
    return fields, items, spans, tail_start


def encode_details(fields, items, tail_version):
    body = bytearray(AOM_MAGIC)
    for name, fmt, *_ in ev.AOM_FIELDS:
        value = fields[name]
        body.extend(STR_LEN.pack(len(value)) + value if fmt == 'str32' else struct.pack('<'+fmt, value))
    body.extend(AOM_TAIL.pack(len(items), tail_version))
    for item in items:
        body.extend(AOM_ENTRY.pack(*item))
    return bytes(body)


def scan_comps(baseline):
    path = cfg.GAME_DIR / COMPS_REL
    data = path.read_bytes()
    check(sha(data) == baseline['comps']['source_sha256'], 'official comps archive differs from W5-02 baseline')
    check(data == (cfg.EDITOR_DIR / COMPS_REL).read_bytes(), 'Game and Editor comps.dbc differ')
    archive = wire.Archive(data)
    check(archive.build() == data, 'archive did not round-trip')
    counts, tags, root_counts = Counter(), defaultdict(Counter), Counter()
    raw_codes, parents = defaultdict(Counter), defaultdict(Counter)
    fixture_members = []
    for idx, blob in archive.content.items():
        path_name = archive.entries[idx]['path']
        ast = wire.decode_v4(blob)
        check(wire.encode_v4(ast) == blob, f'legacy member round-trip failed: {path_name}')
        if ast['kind'] == 'fixtures':
            fixture_members.append((path_name, blob, ast))
            continue
        # W5-02 counts nested field occurrences, excluding those in root header metadata;
        # top-level tags are reported separately and must not be silently added to the rank.
        for key_hex, node in ast['fields']:
            key = wire.id_text(key_hex).strip()
            if not key:
                continue
            root_counts[key] += 1
            if key in {'ftye', 'comp', 'year', 'file', 'desc', 'SubF'}:
                continue
            for raw, typ, _, context in iter_node(node, (key,)):
                code = raw.strip()
                if not code or code in {'id', 'DBID', 'DIBD'}:
                    continue
                counts[code] += 1
                raw_codes[code][raw] += 1
                tags[code][typ] += 1
                parents[code]['/'.join(context[:-1])] += 1
    old = baseline['comps']
    check(counts == {x['code']: x['count'] for x in old['usage']}, 'independent rank/frequency replay differs from W5-02')
    check(all(root_counts[x['code']] == x['top_level_count'] for x in old['usage']), 'root field replay differs from W5-02')
    check((len(archive.content), len(fixture_members)) == (1340, 68), 'incorrect comps coverage')
    return (dict(archive_sha256=sha(data), members=len(archive.content), rule_members=1272,
                 game_editor_byte_identical=True, member_roundtrip_diff_bytes=0),
            counts, tags, root_counts, raw_codes, parents, fixture_members)


def rules_report(s, baseline, corpus):
    coverage, counts, tags, roots, raw_codes, parents, _ = corpus
    reg, reg_count = s.registry()
    names = set(baseline['field_index'])
    ranking = [(k, n) for k, n in sorted(counts.items(), key=lambda x: (-x[1], x[0])) if k not in names]
    check(len(ranking) == 899, 'top internal-code population changed')
    out = []
    for rank, (code, freq) in enumerate(ranking[:N_RANKED], 1):
        registration = [r for r in reg[code] if r['code_raw'] in raw_codes[code]]
        english = {x['name'] for x in registration}
        evidence = list(registration)
        status = 'unknown'
        stop_va = '0x14081851e'
        exact = None
        if len(english) == 1:
            exact = next(iter(english))
            status = 'registered_name'
        if code in ev.RULE_SITES:
            fn, va, excerpt, meaning = ev.RULE_SITES[code]
            site = s.site(fn, va, excerpt)
            check(re.search(rf'\b{cc(code):x}h\b', site['instruction'], re.I), f'wrong code at 0x{va}')
            site['interpretation'] = meaning
            evidence.append(site)
            stop_va = site['va']
            if exact or code in ENGINE_NAMES:
                status = 'static_use_verified' if code not in {'id_1', 'id_2', 'valu', 'vers'} else 'generic_role_verified'
        if code in {'stgn', 'CCin'}:
            more = [('140600cf0', '140600d13', 'result = 1937008494;'),
                    ('140601cb0', '140601cd8', 'sub_1407417C0(v3, v6)')] if code == 'stgn' else [
                    ('140e2b890', '140e2d2a0', 'while ( *(_DWORD *)v218 != 1128491374 )')]
            evidence.extend(s.site(*args) for args in more)
        out.append(dict(code=code, freq=freq, rank=rank, top_level_freq=roots[code],
                        status=status, owner_class='unknown',
                        owner_contexts=[{'path': k, 'observations': n} for k,n in parents[code].most_common(6)],
                        va=evidence[0]['va'] if evidence else stop_va, stop_va=stop_va,
                        value_type=[dict(tag=t, wire_type=wire.NAMES[t], occurrences=n) for t,n in sorted(tags[code].items())],
                        type_evidence='L1 observed tags; not a declared static type or exhaustive union',
                        meaning_en=exact or ENGINE_NAMES.get(code) or 'unknown',
                        meaning_zh=ev.ZH.get(code, '未知') if exact or code in ENGINE_NAMES else '未知',
                        evidence=evidence,
                        negative_search=s.anchors['immediate_hits'].get(code) if not evidence else None))
    check(sum(x['status'] == 'registered_name' for x in out) >= 200, 'insufficient registry coverage')
    return dict(**coverage, population=len(ranking), top=len(out), frequency_definition='nested field count, same exclusions as W5-02; no top-level counts included',
                status_counts=dict(Counter(x['status'] for x in out)), verified_registry_calls=reg_count,
                scope='A registry label is not proof of per-field owning C++ class or evaluation behavior. Owner contexts are observed wire paths, not RTTI.',
                shared_reader_chain=[s.site('140828220', next(k for k,v in s.assembly('140828220').items() if 'call    sub_1408C1700' in v),
                                           'sub_1408C1700(v67, v73, &v70)'),
                                     s.site('1408c1700', '1408c1846', 'sub_1408C0B80(a1, &v19, v20)'),
                                     s.site('140818470', '14081850c', '*(_DWORD *)(*(_QWORD *)a1 + 12LL) = a3')],
                codes=out)


def fixture_report(s, corpus):
    _, _, _, _, _, _, members = corpus
    check(FIXTURE_STRUCT.size == 25 and FIXTURE_HEAD.size == 9, 'fixture structure width changed')
    offset = 0
    fields = []
    for off, fmt, name, mem, read_va, use_va, meaning in ev.FIXTURE:
        check(off == offset, f'fixture field layout gap/overlap: {name}')
        width = struct.calcsize('<'+fmt)
        consumer = '140a3fca0' if use_va.startswith('0x140a') else '140bb0220'
        status = 'partial' if name in {'context_override', 'fixture_flag_byte', 'sequence_byte'} else 'static_use_verified'
        fields.append(dict(offset=off, width=width, name=name, memory_offset=mem, status=status,
                           type=('i' if fmt.islower() else 'u')+str(width*8),
                           bits=[0, width*8-1], meaning=meaning,
                           evidence=[s.site('140a3f1b0', read_va), s.site(consumer, use_va)]))
        offset += width
    check(offset == 25, 'fixture field coverage incomplete')
    evidence = [s.site('140829530', '1408296bc', 'LOBYTE(v39[0]) == 9'),
                s.site('140829530', '1408296e9', '(_DWORD)v37 == a2'),
                s.site('140a3f1b0', '140a3f623', '(_DWORD)v93 == 0'),
                s.site('140a3fca0', '140a3ffe5', 'sub_140882F60('),
                s.site('140bb0220', '140bb0d93', '*(_BYTE *)(v83 + 100) = a9')]
    stats = defaultdict(Counter)
    match_ids = Counter()
    inventory = []
    for path, blob, ast in members:
        fixture_id, rows = decode_fixture(blob)
        check(path.endswith(f'/fixtures_{fixture_id}.dbc'), f'fixture id vs member name mismatch: {path}')
        check(blob == encode_fixture(fixture_id, rows), f'fixture member has diff: {path}')
        check(ast['rows'] == [blob[i:i+25].hex() for i in range(17, len(blob), 25)], f'W4 record offset mismatch: {path}')
        examples = []
        for i, row in enumerate(rows):
            for k, v in row.items():
                stats[k][v] += 1
            dt = date(row['calendar_year'], row['month'], row['day_of_month'])
            hhmm = row['kickoff_hhmm']
            check(hhmm == -1 or (0 <= hhmm <= 2359 and hhmm % 100 < 60), f'invalid HHMM in {path} row {i}')
            check(0 <= row['weekday_override'] <= 7, f'unknown weekday override in {path} row {i}')
            match_ids.update((row['team_a_id'], row['team_b_id']))
            if i == 0 or row['weekday_override'] or row['fixture_flag_byte']:
                start = 17+25*i
                examples.append(dict(index=i, offset=start, raw=blob[start:start+25].hex(),
                                     input_date=dt.isoformat(), **row))
        inventory.append(dict(path=path, fixture_id=fixture_id, bytes=len(blob), count=len(rows), sha256=sha(blob),
                              diff_bytes=0, examples=examples))
    check(sum(m['count'] for m in inventory) == 16724, 'fixture row total changed')
    with sqlite3.connect(WAREHOUSE.as_uri() + '?mode=ro&immutable=1', uri=True) as db:
        team_ids = {uid for (uid,) in db.execute('SELECT uid FROM teams')}
    hits = set(match_ids) & team_ids
    observed = {k: dict(distinct=len(v), min=min(v), max=max(v), most_common=[list(x) for x in v.most_common(10)])
                for k, v in stats.items()}
    return dict(record_bytes=25, layout=fields, evidence=evidence,
                header=dict(magic_version='03016362642e0400', tag=dict(offset=8, width=1, value=9, va='0x1408296bc'),
                            fixture_id=dict(offset=9,width=4,type='u32',va='0x1408296e9'),
                            count=dict(offset=13,width=4,type='u32',va='0x140a3f623'), rows_offset=17),
                packed_bitfields='None demonstrated in the 25-byte wire record. Date conversion subsequently packs day/time internally (0x140882f60), not on wire.',
                samples=dict(blocks=len(inventory), records=16724, roundtrip_diff_bytes=0, all_input_dates_valid=True,
                             observations=observed, team_uid_join=dict(source='W2-03 warehouse teams.uid (read-only)',
                                unique_total=len(match_ids), unique_hits=len(hits), missing=sorted(set(match_ids)-hits),
                                occurrences_hit=sum(match_ids[k] for k in hits), occurrences_total=sum(match_ids.values())),
                             members=inventory))


def enums_report(s, baseline):
    check(set(baseline['unresolved_enum_refs']) == {'EdST', 'srdl', 'subs'}, 'unexpected unresolved enum set')
    fn = '1401bdbc0'
    edst_used = s.decomp(fn).split('sub_1401C62A0(&v252, 1);', 1)[1].split('sub_1405F6E00(v240, 1164202836', 1)[0]
    ids = {1, *(int(x, 0) for x in re.findall(r'sub_1401C62A0\([^,]+, (0x[\dA-F]+|\d+)\);', edst_used))}
    check(ids == {x for values in ev.EDST_GROUPS.values() for x in values}, 'EdST constructor direct values differ')
    check(all(x > 0 and x & (x-1) == 0 for x in ids), 'EdST direct entries are not masks')
    result = [dict(code='EdST', status='static_registry_with_resource_labels', va='0x1401c0893',
                   explicit_groups=ev.EDST_GROUPS,
                   dynamic_entries=[dict(value=256, names='current .dat archive listing'),
                                    dict(value=0x10000, names='filtered historical savegame/database listing')],
                   separator_value='0x2d2d2d2d (GUI separator; not a bit flag)',
                   evidence=[s.site(fn, '1401c0893', 'sub_1405F6E00(v240, 1164202836, v255)'),
                             s.site('1401c62a0', '1401c62a0', 'sub_1405DABD0(v7, a2)'),
                             s.site('1401c5880', '1401c5880', 'FM - Division Level 0')],
                   stop_va='0x1401c087e', limitation='Runtime inventory determines filenames of child choices; no claim about valid combinations of test masks.')]
    enum_c = s.decomp('1401c2520')
    check('while ( (_BYTE)v16 != 91 );' in enum_c and '(_BYTE)v16 != 31 && (unsigned __int8)v16 != 42' in enum_c
          and 'v28 = v16;' in enum_c, 'substitution enum loop changed')
    for code, start in [('srdl', '1401bf919'), ('subs', '1401bf90c')]:
        values = [i for i in range(91) if code == 'subs' or i not in {31,42}]
        result.append(dict(code=code, status='static_values_registered_runtime_loaded_labels', va='0x'+start,
                           integers=values, count=len(values), omitted=sorted(set(range(91))-set(values)),
                           evidence=[s.site(fn, start, f'sub_1401C2520(v240, {cc(code)})'),
                                     s.site('1401c2520', '1401c2756', 'v28 = v16;'),
                                     s.site('1401c2520','1401c27ce','while ( (_BYTE)v16 != 91 );'),
                                     s.site('1401c2520','1401c2860','sub_1405F6E00(v20, v17, v24)')],
                           label_va=['0x1410c6430','0x140892f60'], stop_va='0x1410c6430',
                           limitation='Enum IDs are generated statically. Display names use translation/resource calls; numeric IDs are not decoded to substitution tuples here.'))
    return dict(enums=result, source_xml_refs=[dict(code=f['code'], ref=f['enum_ref'],
                    file=f['source_file'], line=f['source_line']) for f in baseline['fields']
                    if f['enum_ref'] in baseline['unresolved_enum_refs']])


def display(raw):
    try:
        return dict(utf8=raw.decode('utf-8'), hex=raw.hex())
    except UnicodeDecodeError:
        return dict(utf8=None, hex=raw.hex())


def details_report(s):
    revision = int.from_bytes(s.data('141b75840', 2), 'little')
    check(revision == 1, 'editor vector constant is not 1')
    samples = []
    for game in ('Editor 27', 'Football Manager 2024'):
        root = user_fmf.user_dir(game)
        paths = [root/'fm27.fmf'] if game == 'Editor 27' else sorted(root.glob('*.fmf'))
        check(bool(paths), f'no .fmf samples for {game}')
        for path in paths:
            data = path.read_bytes()
            archive = user_fmf.Archive(data)
            check(archive.build() == data, f'encrypted archive reconstruction failed: {path.name}')
            details = [m for m in archive.members if m.entry['path'].lower().endswith('/_data/details.aom')]
            check(len(details) == 1, f'expected one _data/details.aom in {path.name}')
            m = details[0]
            fields, items, spans, start = decode_details(m.content, revision)
            check(encode_details(fields, items, revision) == m.content, f'details diff in {path.name}')
            samples.append(dict(source_family=game, archive=path.name, archive_sha256=sha(data),
                                member=m.entry['path'], member_sha256=sha(m.content), member_size=len(m.content),
                                fields={k:display(v) if isinstance(v,bytes) else v for k,v in fields.items()},
                                field_spans={k:dict(offset=v[0], size=v[1]) for k,v in spans.items()},
                                tail=dict(offset=start, hex=m.content[start:].hex(), count=len(items), revision=revision,
                                          entries=[dict(kind=k, payload_u64=f'0x{v:016x}') for k,v in items]), diff_bytes=0))
    check(any(not x['tail']['count'] for x in samples) and any(x['tail']['count'] for x in samples), 'sample set must include both empty and populated tails')
    return dict(format='moa. v4', byte_order='little',
                header=dict(signature=AOM_MAGIC.hex(), version_offset=6,
                            evidence=[s.site('14025a850','14025a8c6','"details"'),
                                      s.site('140257b30','140257b94','4,\n    0);'),
                                      s.site('140258af0','140258bed','sub_1408BFBD0(')]),
                serializer_va='0x140257b30', deserializer_va='0x140258af0',
                fields=[dict(name=k, type=('u32le length then raw string bytes' if f == 'str32' else {'B':'u8','Q':'u64le'}[f]),
                             object_offset=off, meaning=m, evidence=[s.site('140258af0',r), s.site('140257b30',w)])
                        for k,f,off,r,w,m in ev.AOM_FIELDS],
                tail=dict(structure='u16le count, u16le revision=1, count*(u8 kind + u64le payload)',
                          count=s.site('140355db0','140355df3','v17 = (unsigned int)(a1[2] - *a1) >> 4'),
                          revision=s.site('140355db0','140355e12','&unk_141B75840, 2'),
                          kind=s.site('140355db0','140355e72','(*(_QWORD *)*a2 + 40LL))(*a2, v7, 1)'),
                          payload=s.site('140355db0','140355ecb','(*(_QWORD *)*a2 + 40LL))(*a2, &v16, 8)'),
                          kind_dispatch=s.site('140355db0','140355db0','sub_140229D00(v9, *v7)'),
                          revision_data_va='0x141b75840',
                          semantic_boundary='Vector is copied from current type-handler context (0x140217900). Registered kind selects handler; payload may be transformed by the handler before write or passed through. Object domain and full kind map unknown.',
                          reader_stop_va='0x1423471b3',
                          reader_evidence=[s.site('140258af0','140258dc7','sub_140355F10'),
                                           s.site('14234710c','1423471b3')]),
                legacy_v3=dict(status='static_branch_unimplemented', size=8, va='0x140258d99', meaning='Reads one raw qword into kind 0 instead of the v4 vector; no v3 sample or semantic claim.'),
                samples=samples)


def compute():
    s = Static()
    baseline = js(DICT)
    corpus = scan_comps(baseline)
    reports = (rules_report(s, baseline, corpus), fixture_report(s, corpus), enums_report(s, baseline), details_report(s))
    return [dict(schema_version=1, binary='editor.exe', binary_sha256=s.anchors['binary_sha256'], image_base=hex(s.base),
                 l4=0, **report) for report in reports]


def test_invalid(fn, blob, label):
    try:
        fn(blob)
    except ValueError:
        return
    raise CheckError(f'decoder accepted {label}')


def parser_tests():
    row_bytes = bytes.fromhex('0ad813005f6ee500ea07d00700100affffffffff000001ffff')
    fixture = wire.DBC4 + FIXTURE_HEAD.pack(9, 0, 1) + row_bytes
    fid, rows = decode_fixture(fixture)
    check(rows[0] == dict(team_a_id=1300490, team_b_id=15035999, calendar_year=2026,
                         kickoff_hhmm=2000, weekday_override=0, day_of_month=16, month=10, venue_ref=-1,
                         context_override=-1, fixture_flag_byte=0, sequence_byte=0, use_explicit_pair=1,
                         team_a_goals=-1, team_b_goals=-1), 'golden row offsets wrong')
    check(encode_fixture(fid, rows) == fixture, 'golden fixture round-trip failed')
    for invalid in (fixture[:-1], fixture+b'\0', fixture[:8]+b'\x08'+fixture[9:], fixture[:13]+b'\0'*4+fixture[17:]):
        test_invalid(decode_fixture, invalid, 'invalid fixture header/count/extent')
    metadata = dict(handler_name=b'test', title=b'\xe8\xb5\x9b\xe7\xa8\x8b', description=b'desc', aux_string=b'path',
                    flag_80=3, flag_81=4, word_40=2, word_32=1, profile_string=b'test profile')
    items = [(2, 0x0110000134eb2875), (77, 0xffffffffffffffff)]
    example = encode_details(metadata, items, 1)
    f, decoded, _, start = decode_details(example, 1)
    check((metadata, items) == (f, decoded), 'nonempty multi-entry test did not close')
    check(example[start:] == bytes.fromhex('02000100027528eb34010010014dffffffffffffffff'), 'vector field offsets wrong')
    for invalid in (example[:-1], example+b'\0', example[:8]+b'\xff'*4+example[12:],
                    example[:start+2]+b'\2'+example[start+3:], example[:start]+b'\0\0'+example[start+2:]):
        test_invalid(lambda x: decode_details(x, 1), invalid, 'invalid AOM revision/count/extent')


def report_md(reports):
    rules, fixture, enums, aom = reports
    statuses = rules['status_counts']
    sample_counts = Counter(x['source_family'] for x in aom['samples'])
    join = fixture['samples']['team_uid_join']
    return f'''# W6-04 · 规则码、赛程记录和 `details.aom`

对象：`editor.exe` SHA-256 `{rules['binary_sha256']}`；基址 `{rules['image_base']}`。仅静态反编译与只读样本，**L4 = 0**。

| 子目标 | 已闭合 | 未闭合 |
|---|---|---|
| `comps.dbc` 内部码 | 899 个未具名码中覆盖 Top {rules['top']}；状态 `{json.dumps(statuses)}`。扫描游戏/编辑器同版档案，1,272 规则成员独立复现 W5-02 频次与节点 tag。 | 字典注册名不等于字段级 C++ owner、专用序列化器或所有上下文的业务语义；这些保留 `unknown`。 |
| Fixture 25B | 68 块、16,724 条逐字段解码并原字节重建，diff=0；与 W2-03 `teams.uid` 交叉命中 {join['unique_hits']}/{join['unique_total']} 不同球队 ID。 | `context_override`、`fixture_flag_byte`、`sequence_byte` 的完整领域含义未闭合；样本成绩/球场为缺省值，不声称验证了实际赛果分支。 |
| `EdST` / `srdl` / `subs` | 3 个静态注册点；`EdST` 有 {sum(map(len, ev.EDST_GROUPS.values()))} 个构建器中的显式整数项，另有动态文件名；`srdl` 89 项、`subs` 91 项。 | 未声称恢复所有本地化显示名称或换人规则组合。 |
| `details.aom` v4 | {len(aom['samples'])} 个 AFE v8 实档（FM27：{sample_counts['Editor 27']}；FM24：{sample_counts['Football Manager 2024']}）解密、解析并原字节重建。空和非空尾块均覆盖。 | 保留未知元数据槽和 handler 特定的 payload 域。v3 仅静态识别，不纳入读写承诺。 |

## 关键证据链

- **规则**：`0x140795a90 → 0x140818470` 将英文名字与 4CC 写入全局标识符索引。每个匹配同时复核反编译、调用点和 PE 中 `mov r8d, imm32`。`0x140828220 → 0x1408c1700 → 0x1408c0b80` 是通用字段表读取链，不意味着每个字段有同一实体 owner。`stgn` 不在该名字表；`0x1406014bf` 写引用、`0x140601cd8` 读取、`0x140600d13` 映射表号 23。
- **Fixture**：`0x1408296bc` 读标记、`0x1408296e9` 验证 4 字节块 ID（不是 W4 旧拆法的 4+1）、`0x140a3f623` 读计数。`0x140a3f895/8a8/8bb/8ce/8e4` 连续读取 8/7/4/4/2 字节，落到内存不同偏移。`0x140a3fca0` 分派；日期的位打包发生在 `0x140882f60`，不在 25B 磁盘记录中。
- **枚举**：`0x1401c0893` 写 `EdST`；`0x1401bf90c/919` 调用构造器；`0x1401c2756` 装入整数，`0x1401c27ce` 比较 91，并对 `srdl` 排除 31/42，最终在 `0x1401c2860` 写表。
- **AOM**：`0x14025a850` 初始化 `_data` / `details` / `.aom`，`0x140258af0` 读、`0x140257b30` 写。`0x140355db0` 证实尾块为 `u16 count + u16 revision(=1) + count × (u8 kind + u64 payload)`。写端有类型处理器分派；读端沿 `0x140355f10 → 0x14231c960 → 0x14234710c` 到 `0x1423471b3` 的间接跳转停止，未以样本推断完整 handler 语义。

逐项 VA、线型、样本偏移及 `ida/` 原始反编译/汇编证据均在本目录。`--selftest` 校验产物可重现、字节闭合、准确覆盖及畸形输入拒绝；不等于上述 held 项全部语义闭合。
'''


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build', action='store_true', help='build reports; extract missing static evidence from a private IDB copy')
    mode.add_argument('--selftest', action='store_true', help='replay real samples and compare all generated reports without writes')
    a = p.parse_args(argv)
    if a.build and (not (ida.OUT/'anchors.json').is_file()
                    or any(not (ida.OUT/f'{va}.{ext}').is_file() for va in EVIDENCE_TARGETS for ext in ('c','asm'))):
        subprocess.run(cfg.python_cmd(str(cfg.SCRIPTS_DIR/'w6_04_ida.py'), '--scan', *EVIDENCE_TARGETS), check=True)
    reports = compute()
    report = report_md(reports)
    if a.build:
        for name, data in zip(OUTPUT_NAMES, reports, strict=True):
            ida.put(OUT / name, dumps(data))
        ida.put(OUT / 'REPORT.md', report)
    else:
        parser_tests()
        for name, expected in zip(OUTPUT_NAMES, reports, strict=True):
            check(js(OUT / name) == expected, f'artifact stale or corrupted: {name}')
        check((OUT / 'REPORT.md').read_text(encoding='utf-8') == report, 'REPORT.md stale or corrupted')
    print(f"{'BUILD' if a.build else 'SELFTEST'} OK | {reports[0]['top']} codes | "
          f"{reports[1]['samples']['blocks']} fixtures / {reports[1]['samples']['records']} rows | "
          f"{len(reports[2]['enums'])} enums | {len(reports[3]['samples'])} AOM samples | L4=0")
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (CheckError, ValueError) as exc:
        print(f'Validation failed: {exc}', file=sys.stderr)
        sys.exit(1)
    except (OSError, RuntimeError, sqlite3.Error, subprocess.CalledProcessError, ImportError) as exc:
        print(f'Fatal error: {exc}', file=sys.stderr)
        sys.exit(2)
