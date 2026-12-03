#!/usr/bin/env python3
"""Build T07 evidence or independently reparse read-only inputs and verify it."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import asdict
import hashlib
import io
import json
import math
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib'))
import afe_codec
import bta_codec
import fm27_config as cfg
import jsb_codec
import pkm_codec
import tac_semantic
import zstandard

OUT = ROOT / 'tracks/t07_tac_pkm_bta/out'
SIMATCH = 'shared/data/simatch.fmf'
TACTICS = 'simatch/tactics/'
BALL = 'simatch/physics/ball/ball_physics_22_0_5_0.bta'
REPLAY_DIR = 'data/game_simulation/test match'
FORMATION_COUNTS = {
    # Expected from names/shape convention, not built from observed slot values.
    # GK, FB, CB, WB, DM, WM, CM, WA, AM, ST
    '4-3-3 DM Wide':         [1,2,2,0,1,0,2,2,0,1],
    '4-2-3-1 DM AM Wide':    [1,2,2,0,2,0,0,2,1,1],
    '4-1-4-1 DM':            [1,2,2,0,1,2,2,0,0,1],
    '4-4-2 2DM':             [1,2,2,0,2,2,0,0,0,2],
    '4-4-1-1 2DM':           [1,2,2,0,2,2,0,0,1,1],
    '4-2-4 DM Wide':         [1,2,2,0,2,0,0,2,0,2],
    '4-3-2-1 DM AM Narrow':  [1,2,2,0,1,0,2,0,2,1],
    '4-4-2 Diamond Narrow':  [1,2,2,0,1,0,2,0,1,2],
    '5-2-3 DM Wide':         [1,0,3,2,2,0,0,2,0,1],
    '5-2-2-1 DM AM':         [1,0,3,2,2,0,0,0,2,1],
    '5-2-1-2 DM AM':         [1,0,3,2,2,0,0,0,1,2],
    '5-3-2 DM WB':           [1,0,3,2,1,0,2,0,0,2],
}
FAMILIES = 'GK FB CB WB DM WM CM WA AM ST'.split()


def require(flag, message):
    if not flag:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def distribution(values):
    return {str(k): v for k, v in sorted(Counter(values).items())}


def reject(fn, raw):
    try:
        fn(raw)
    except (ValueError, struct.error):
        return
    raise AssertionError(f'{fn.__name__} accepted corrupted probe')


def _attributes(rec, list_id):
    node = rec.find(f"list[@id='{list_id}']")
    result, comment = [], None
    if node is not None:
        for child in node:
            if child.tag is ET.Comment:
                comment = (child.text or '').strip()
            elif child.tag == 'record':
                result.append({'id': int(child.attrib['id']), 'symbol': comment,
                               **{n.attrib['id']: int(n.attrib['value']) for n in child.findall('integer')}})
            elif child.tag == 'integer':
                result.append({'id': int(child.attrib['value']), 'symbol': comment})
    return result


def styles_xml(raw):
    root = ET.fromstring(raw, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    return {rec.attrib['folder']: {'xml_style_id': int(rec.attrib['id']),
                                 'xml_symbol': rec.get('tactical_style_id'),
                                 **{k: _attributes(rec, k) for k in (
                                     'attribute_template', 'tendency_template', 'preferred_roles')}}
            for rec in root.findall('record')}


def tac_evidence(members, archive_sha):
    xml = members[TACTICS + 'styles.xml']
    styles = styles_xml(xml)
    tactics, strategies, raw_by_short = [], {}, {}
    by_formation = defaultdict(lambda: defaultdict(list))
    settings_cmp = defaultdict(Counter)
    comparisons = defaultdict(list)
    for path, raw in sorted(members.items()):
        if not path.startswith(TACTICS) or not path.endswith(('.stra', '.tac')):
            continue
        ast = tac_semantic.decode_tac_semantic(raw)
        require(tac_semantic.encode_tac_semantic(ast) == raw, f'{path} roundtrip')
        row = {'path': path, 'size_bytes': len(raw), 'sha256': digest(raw),
               'roundtrip_diff': 0, 'decoded': ast}
        if ast['format'] == 'stra':
            folder = Path(path).stem
            require(ast['style']['label'] in (folder, f'LATEST_{folder}'), path)
            strategies[folder] = row
            continue
        folder, filename = path[len(TACTICS):].split('/')
        index, name = filename[:-4].partition('--')[::2]
        ip, oop = name.rstrip().removesuffix(f' - {folder}').split(' _ ')
        row.update(style_folder=folder, index=int(index), ip_filename=ip.strip(), oop_filename=oop.strip())
        for phase in ('ip', 'oop'):
            formation = row[phase + '_filename']
            counts = Counter(slot[phase]['position_family_inferred'] for slot in ast['slots'])
            require([counts[k] for k in FAMILIES] == FORMATION_COUNTS[formation], f'{path} {phase} counts')
            signature = tac_semantic.formation_signature(ast, phase)
            by_formation[formation][signature].append({'path': path, 'phase': phase})
        tactics.append(row)
        raw_by_short[folder, int(index)] = raw
        comparisons[folder, row['ip_filename']].append(row)
    require(len(tactics) == 90 and len(strategies) == 11, 'TAC/STRA inventory')
    require(set(strategies) == set(styles), 'styles.xml folder set')
    require(all(Counter(row['index'] for row in tactics if row['style_folder'] == folder)
                == Counter(range(1, 10)) for folder in set(styles) - {'clean_slate'}), 'style inventory')
    require(all(len(signatures) == 1 for signatures in by_formation.values()), 'formation consistency')
    require(len({next(iter(v)) for v in by_formation.values()}) == len(FORMATION_COUNTS), 'formation uniqueness')
    for row in tactics:
        folder = row['style_folder']
        x = row['decoded']['style']
        y = strategies[folder]['decoded']['style']
        require(x['style_code_wire_hex'] == y['style_code_wire_hex'], row['path'])
        a, b = (bytes.fromhex(z['unknown_style_settings_hex']) for z in (x,y))
        require(a[6:] == b[6:], row['path'])
        diff = tuple((i, u, v) for i, (u, v) in enumerate(zip(a,b)) if u != v)
        row['settings_delta_vs_stra_index_tac_stra'] = [list(d) for d in diff]
        settings_cmp[folder][diff] += 1
    controls = []
    for (folder, ip), rows in sorted(comparisons.items()):
        rows = sorted(rows, key=lambda row: row['index'])
        for left, right in zip(rows, rows[1:]):
            one, two = (x['decoded'] for x in (left, right))
            controls.append({'style': folder, 'ip_filename': ip,
                             'paths': [x['path'] for x in (left, right)],
                             'ip_position_changes': sum(a['ip']['position_code'] != b['ip']['position_code']
                                                        for a,b in zip(one['slots'], two['slots'])),
                             'oop_position_changes': sum(a['oop']['position_code'] != b['oop']['position_code']
                                                         for a,b in zip(one['slots'], two['slots']))})
    require(len(controls) == 60 and all(c['ip_position_changes']==0 and c['oop_position_changes']>0
                                        for c in controls), 'ordered same-IP control pairs')
    style_controls = []
    by_shape = defaultdict(list)
    for row in tactics:
        by_shape[row['ip_filename'], row['oop_filename']].append(row)
    for group in by_shape.values():
        for i, left in enumerate(group):
            for right in group[i+1:]:
                if left['style_folder'] == right['style_folder']:
                    continue
                x,y = (r['decoded'] for r in (left,right))
                count = {}
                for phase in ('ip','oop'):
                    # Align by unique formation code rather than serialization index.
                    a,b = ({tuple(s[phase]['position_code']):s[phase] for s in q['slots']} for q in (x,y))
                    require(len(a) == len(b) == 11 and a.keys() == b.keys(), 'same-shape code alignment')
                    count[phase] = {
                        'unknown_suffix_changes': sum(a[k]['unknown_suffix_hex'] != b[k]['unknown_suffix_hex'] for k in a),
                        'unknown_subrecord_changes': sum(a[k]['unknown_subrecords_hex'] != b[k]['unknown_subrecords_hex'] for k in a),
                    }
                style_controls.append({'paths': [left['path'],right['path']], **count})
    src, donor = (raw_by_short['gegenpress', i] for i in (1,2))
    obj, target = map(tac_semantic.decode_tac_semantic, (src, donor))
    edited = deepcopy(obj)
    allowed = set()
    for old, new in zip(edited['slots'], target['slots']):
        at = old['oop']['position_offset']
        allowed.update(range(at, at+4))
        old['oop']['position_code'] = new['oop']['position_code']
    modified = tac_semantic.encode_tac_semantic(edited)
    diff = [i for i, (a,b) in enumerate(zip(src,modified)) if a != b]
    reparsed = tac_semantic.decode_tac_semantic(modified)
    signature = tac_semantic.formation_signature
    require(len(modified) == len(src) and diff and set(diff) <= allowed, 'OOP mutation byte isolation')
    require(signature(reparsed,'ip') == signature(obj,'ip') and signature(reparsed,'oop') == signature(target,'oop')
            and signature(reparsed,'oop') != signature(obj,'oop'), 'independent OOP mutation reparse')
    edited = deepcopy(obj)
    edited['tactic_name'] += ' / T07'
    require(tac_semantic.decode_tac_semantic(tac_semantic.encode_tac_semantic(edited))['tactic_name'] ==
            edited['tactic_name'], 'length-changing name roundtrip')
    broken = bytearray(src)
    broken[obj['slots'][0]['ip']['record_span'][0]+10] = 255
    reject(tac_semantic.decode_tac_semantic, bytes(broken))
    resources = []
    for path, raw in sorted(members.items()):
        if not re.search('instruction|tactical_styles|styles.xml|oop_', path, re.I):
            continue
        item = {'path': path, 'size_bytes': len(raw), 'sha256': digest(raw)}
        if path.endswith('.jsb'):
            try:
                nodes = jsb_codec.decode_jsb(raw)
                item.update(decoded_nodes=len(nodes), roundtrip_equal=jsb_codec.encode_jsb(nodes)==raw)
            except (ValueError, struct.error) as exc:
                item['unsupported_jsb'] = str(exc)
        resources.append(item)
    return {'format': 'fm27_tac_stra', 'schema_version': 1,
            'source': {'path': SIMATCH, 'sha256': archive_sha}, 'resources': resources,
            'field_table': {
                'tac': {'signature': [0,6], 'unknown_prologue': [6,9], 'head_marker_and_unknown_tag': [9,16],
                        'tactic_name': 'u32le length at 16, UTF-8 at 20',
                        'style': 'style block begins immediately after tactic name',
                        'slots': '11 successive IP/OOP pairs; see slot fields',
                        'unknown_tail': 'after last OOP ordinal to EOF; candidate ID banks and optional D 00 records'},
                'unknown_hypotheses': {
                    'settings_byte0': 'possible mentality: 04 also occurs in embedded tactic named Positive; no alternate labeled control',
                    'settings_bytes1_to17': 'candidate enum/bitset mix; settings byte 1 differs in same-style controls; XML templates are not the same serialization',
                    'slot_suffix_and_subrecords': 'candidate role/instruction blocks; same-formation cross-style changes need a labeled role control',
                    'tail': 'candidate lookup arrays/set-piece settings; no independent labels at these offsets',
                },
                'stra': {'signature': [0,6], 'style': 'block begins at 6; prefix 8 bytes or 14 in clean_slate'},
                'style_relative': {'unknown_prefix': '12 bytes TAC; 8/14 STRA',
                                   'unknown_style_settings': '18 bytes, byte 1 varies against some STRA presets',
                                   'style_label': 'FF + u32le length + UTF-8', 'style_code': '4 bytes, reversed ASCII'},
                'slot_record_relative': {'marker_tag': [0,3], 'position_base_u16le': [3,5],
                                         'position_variant_u16le': [5,7], 'unknown_u8x3': [7,10],
                                         'subrecord_count_u8': [10,11],
                                         'unknown_subrecords': 'count × 24 bytes starting at +11; FF at +22 within each',
                                         'unknown_suffix': '15 bytes after subrecords; candidate role/instruction mask(s)',
                                         'slot_index_u8': 'one extra byte after OOP only, sequence 0..10'}},
            'unknown_semantics': ['position coordinate scale and left/right sign', 'role and duty enum IDs',
                                  'mentality', 'individual team instruction bits including transition and pressing',
                                  'set pieces and tail dictionaries'],
            'styles_xml_cross_reference': styles, 'stra': list(strategies.values()), 'tac': tactics,
            'formation_catalog': {k: {'position_multiset': [list(p) for p in next(iter(v))],
                                      'families': dict(zip(FAMILIES, FORMATION_COUNTS[k])),
                                      'evidence': next(iter(v.values()))} for k,v in sorted(by_formation.items())},
            'same_style_and_ip_controls': controls, 'same_ip_and_oop_cross_style_controls': style_controls,
            'distribution': {'wire_marker_count_tac': distribution(raw_by_short[k].count(b'D\0') for k in raw_by_short),
                             'slot_subrecord_count': {phase: distribution(len(s[phase]['unknown_subrecords_hex'])
                                                                         for t in tactics for s in t['decoded']['slots'])
                                                      for phase in ('ip','oop')},
                             'unknown_settings_each_byte_u8': [distribution(bytes.fromhex(t['decoded']['style']['unknown_style_settings_hex'])[i]
                                                                            for t in tactics) for i in range(18)],
                             'unknown_tail_size_bytes': distribution(len(bytes.fromhex(t['decoded']['opaque_tail']['unknown_hex']))
                                                                     for t in tactics),
                             'unknown_settings_rel_byte6_to17_stra_matches': len(tactics),
                             'full_settings_matches': sum(v[()] for v in settings_cmp.values())},
            'in_memory_oop_mutation': {'path': next(t['path'] for t in tactics if t['style_folder']=='gegenpress' and t['index']==1),
                                       'from': '4-3-3 DM Wide', 'to': '4-4-2 2DM', 'same_ip': True,
                                       'changed_offsets': diff, 'reencoded_sha256': digest(modified)}}


def entropy(raw):
    counter = Counter(raw)
    return {'bits_per_byte': -sum((n/len(raw))*math.log2(n/len(raw)) for _, n in sorted(counter.items())),
            'histogram_u8': [counter[k] for k in range(256)]}


def compression_probes(raw, full_zlib=False):
    signatures = {'zstd': b'\x28\xb5\x2f\xfd', 'gzip': b'\x1f\x8b\x08',
                  'lz4_frame': b'\x04\x22\x4d\x18', 'fmf': cfg.FMF_MAGIC,
                  'pkm': pkm_codec.MAGIC, 'observed_ball_bta_prefix': bytes.fromhex('0908000016000104')}
    hits = {k: [m.start() for m in re.finditer(re.escape(magic), raw)] for k, magic in signatures.items()}
    zlib_headers = [i for i in range(len(raw)-1) if raw[i]&15==8 and raw[i]>>4<=7
                    and (raw[i]*256+raw[i+1])%31==0 and not raw[i+1]&32]
    # Bounded probes; the BTA structure tiles the entire source, so exhaustive
    # zlib candidate attempts inside its known rows would be uninformative.
    limit = 8 * 1024 * 1024
    attempts = []
    for kind, offsets, wbits in (('zlib', sorted(set([0]+(zlib_headers if full_zlib else zlib_headers[:8]))),15),
                                 ('gzip', sorted(set([0]+hits['gzip'])),31), ('raw_deflate',[0],-15)):
        for offset in offsets:
            try:
                obj = zlib.decompressobj(wbits)
                region = memoryview(raw)[offset:]
                dest = obj.decompress(region, limit)
                result = {'status': 'complete' if obj.eof else 'not_closed_under_limit',
                          'output_bytes': len(dest), 'trailing_bytes': len(obj.unused_data)}
            except zlib.error:
                result = {'status': 'rejected'}
            attempts.append({'codec': kind, 'offset': offset, **result})
    for offset in sorted(set([0]+hits['zstd'])):
        try:
            with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(raw[offset:])) as stream:
                dest = stream.read(limit)
            status = {'status': 'read_under_limit_eof_not_verified', 'output_bytes': len(dest)}
        except zstandard.ZstdError:
            status = {'status': 'rejected'}
        attempts.append({'codec': 'zstd','offset': offset, **status})
    try:
        import lz4.frame
    except ImportError:
        attempts.append({'codec': 'lz4_frame','offset': 0,'status': 'magic_scan_only_module_missing'})
    else:
        for offset in sorted(set([0]+hits['lz4_frame'])):
            try:
                obj = lz4.frame.LZ4FrameDecompressor()
                data = obj.decompress(raw[offset:], max_length=limit)
                status = {'status':'complete' if obj.eof else 'not_closed_under_limit', 'output_bytes':len(data)}
            except RuntimeError:
                status = {'status': 'rejected'}
            attempts.append({'codec': 'lz4_frame', 'offset': offset, **status})
    # Stable static reproducibility: shipped runs use the locally installed lz4.
    return {'marker_offsets': hits, 'zlib_header_candidate_count': len(zlib_headers),
            'zlib_scan': 'all candidates' if full_zlib else 'offset zero and first eight candidates',
            'decompression_limit_bytes': limit, 'attempts': attempts}


def pkm_evidence(tac_doc):
    samples = []
    objects = []
    raw_inputs = []
    formation_names = {tuple(map(tuple, v['position_multiset'])):k for k,v in tac_doc['formation_catalog'].items()}
    stra_by_code = {s['decoded']['style']['style_code_wire_hex']:s for s in tac_doc['stra']}
    expected = [(['Arsenal', 'Manchester City'], 'Emirates Stadium', 79, 6, [17,15]),
                (['VfL Wolfsburg','FC Bayern München'], 'Rudolf-Harbig-Stadion', 76, 27, [5,3])]
    for index, name in enumerate(('match.pkm', 'match_female.pkm')):
        path = f'{REPLAY_DIR}/{name}'
        raw = (cfg.GAME_DIR / path).read_bytes()
        obj = pkm_codec.decode_pkm(raw)
        raw_inputs.append(raw)
        objects.append(obj)
        clubs, venue, people, tactics, refs = expected[index]
        require([t['name'] for t in obj['teams']] == clubs, path)
        require(obj['venue']['name']==venue and len(obj['people'])==people and len(obj['embedded_tactics'])==tactics, path)
        require([len(t['pre_lineup_references']) for t in obj['teams']]==refs, path)
        require(sum('display_names' in p for p in obj['people'])==people-23, f'{path} display name fields')
        for t in obj['embedded_tactics']:
            ordinals = [s['oop']['slot_index_u8'] for s in t['slots']]
            require(sorted(ordinals)==list(range(11)), f'{path} embedded tactic ordinals')
            t['oop_slot_ordinal_order'] = ordinals
            t['formation_catalog_matches'] = {phase: formation_names.get(tac_semantic.formation_signature(t,phase))
                                              for phase in ('ip','oop')}
            if t['style_code_wire_hex'] != '4c4c554e' and t['style_code_wire_hex'] in stra_by_code:
                s = stra_by_code[t['style_code_wire_hex']]
                other = s['decoded']['style']['unknown_style_settings_hex']
                t['stra_cross_reference'] = {'path':s['path'], 'settings_bytes_equal': t['unknown_settings_hex']==other}
        require([t['first_embedded_tactic']['formation_catalog_matches']['ip'] for t in obj['teams']]==
                (['4-3-3 DM Wide','4-2-3-1 DM AM Wide'] if index==0 else ['4-2-3-1 DM AM Wide']*2),
                f'{path} first tactic IP shape cross-check')
        require(len(obj['injury_dictionary'])==93 and obj['sentinel_count']==40, path)
        require(pkm_codec.encode_pkm(obj)==raw, f'{path} byte coverage')
        for team, overlap in zip(obj['teams'], (11,11) if index == 0 else (5,10)):
            lineup = team['lineup']
            ids = {p['person_id_u32'] for p in lineup}
            require(len(ids) == 11, f'{path} unique ID in XI')
            matched = ids.intersection(team['post_lineup_person_ids_in_wire_order'])
            require(len(matched)==overlap, f'{path} club person cross-reference')
            team['lineup_ids_also_in_post_lineup_person_list'] = sorted(matched)
            team['lineup_ids_not_found_in_post_lineup_person_list'] = sorted(ids-matched)
            require(all(p['unknown_gender_candidate_u8']==2*index for p in lineup), f'{path} gender candidate')
        require(obj['teams'][0]['unknown_score_pair_candidate']['values'] ==
                obj['teams'][1]['unknown_score_pair_candidate']['values'][::-1], f'{path} reciprocal counters')
        blocks = [{'kind': k, 'span': [pos,pos+len(chunk)], 'sha256': digest(chunk),
                   'first_16_hex':chunk[:16].hex()}
                  for k,pos,chunk in obj['blocks']]
        samples.append({'source_path': path, 'sha256': digest(raw), 'roundtrip_diff':0,
                        **{k:v for k,v in obj.items() if k != 'blocks'}, 'block_layout': blocks,
                        'unknown_span_total_bytes': sum(b['span'][1]-b['span'][0] for b in blocks if b['kind']=='unknown'),
                        'person_gender_candidate_distribution': distribution(p['unknown_gender_candidate_u8'] for p in obj['people']),
                        'byte_distribution': entropy(raw), 'compression': compression_probes(raw, full_zlib=True)})
        reject(pkm_codec.decode_pkm, raw[:3600])
    left, right = raw_inputs
    span_a = next(pos for kind,pos,chunk in objects[0]['blocks'] if kind=='injury_dictionary')
    span_b = next(pos for kind,pos,chunk in objects[1]['blocks'] if kind=='injury_dictionary')
    suffix_a = next(pos+len(chunk) for kind,pos,chunk in objects[0]['blocks'] if kind=='injury_sentinels')
    suffix_b = next(pos+len(chunk) for kind,pos,chunk in objects[1]['blocks'] if kind=='injury_sentinels')
    require(left[span_a:suffix_a] == right[span_b:suffix_b], 'paired PKM injury and sentinel blocks')
    require(objects[1]['teams'][1]['first_embedded_tactic']['stra_cross_reference']['settings_bytes_equal'],
            'PKM Bayern Tiki-Taka settings must match standalone STRA')
    return {'format':'fm27_pkm', 'schema_version': 1, 'samples':samples,
            'cross_sample': {**pkm_codec.compare_pkm(*objects),
                             'identical_injury_dictionary_and_sentinel_spans': [[span_a,suffix_a],[span_b,suffix_b]],
                             'absolute_header_differences_0_to_31': [i for i in range(32) if left[i]!=right[i]]},
            'layout_rules': {'signature':'03 01 6d 6b 70 2e at 0', 'text':'u32le byte length and UTF-8',
                             'injury':'01 + u16le lookup code + text + 5 unknown bytes',
                             'venue':'02 + 8 unknown bytes + text; repeated byte-exactly in each sample',
                             'club':'two texts + 27 unknown bytes + u8 reference count + count × 17 bytes + 76 unknown bytes + 11 compact person prefixes',
                             'person':'16-byte tagged header + 3 texts + 45 bytes; ID at +7 repeated at +10 after third text; third tagged ID may precede 2 display names',
                             'embedded_tactic':'43/44 00 1a 08 … + text + style block + 11 slot pairs; subrecord count may be zero and OOP ordinals may be reordered'},
            'timeline': {'status':'unresolved', 'events': None, 'position_frames': None, 'keyframes_or_deltas':None,
                         'kickoff_and_elapsed_time': None, 'score_confirmed':None, 'statistics':None,
                         'note':'Club reciprocal counters and person-level gender-correlated candidates are not confirmed match fields.'}}


def _word_stats(rows):
    candidates = [(0,10),(0,14),(0,19),(0,20),(0,26),(10,10),(20,6),(26,6)]
    result = []
    for lo,width in candidates:
        mask = (1<<width)-1
        n = same = desc = 0
        minimum, maximum = None, None
        for row in rows:
            prev = None
            for val in row:
                x = (val>>lo)&mask
                minimum = x if minimum is None else min(minimum,x)
                maximum = x if maximum is None else max(maximum,x)
                if prev is not None:
                    n += 1
                    same += prev == x
                    desc += prev > x
                prev = x
        result.append({'bit_offset': lo, 'bit_count':width, 'adjacent_pairs':n,
                       'descending': desc, 'equal':same, 'range': [minimum, maximum]})
    return result


def _word_float_probe(rows):
    # Reinterpret exponents rather than emitting misleading physical float values.
    exponents = Counter((word >> 23) & 255 for row in rows for word in row)
    return {'finite': sum(exponents.values())-exponents[255], 'infinite_or_nan': exponents[255],
            'zero_or_subnormal': exponents[0],
            'exponent_histogram_u8': {str(k): v for k,v in sorted(exponents.items())}}


def bta_evidence(members, archive_sha):
    raw = members[BALL]
    tbls = bta_codec.decode_bta(raw)
    require(bta_codec.encode_bta(tbls) == raw, 'BTA byte roundtrip')
    dims = [(10,25,200),(10,25,75),(5,12,200),(5,12,50),(5,25,165),(2,25,150),(5,12,10)]
    require([tuple(a.samples for a in t.axes) for t in tbls]==dims, 'BTA dimensions')
    stats = []
    for table in tbls:
        rows = table.rows
        valid = [i for i,row in enumerate(rows) if row]
        sample_indices = sorted({0, 1, len(rows)//2, len(rows)-1, *valid[:2], *valid[-2:]})
        data = raw[table.rows_offset:table.axes_offset]
        stats.append({'header_offset':table.header_offset,'rows_span':[table.rows_offset,table.axes_offset],
                      'axis_footer_span': [table.axes_offset,table.end_offset], 'row_limit':table.row_limit,
                      'unknown_u16':table.unknown_u16, 'bounds_tenths':list(table.bounds_tenths),
                      'axes_abc': [asdict(a) for a in table.axes], 'row_count':len(rows),
                      'word_count':sum(map(len,rows)), 'row_count_by_word_count':distribution(map(len,rows)),
                      'row_region_byte_distribution':entropy(data), 'row_region_sha256':digest(data),
                      'candidate_word_field_statistics': _word_stats(rows),
                      'packed_words_as_f32le_probe': _word_float_probe(rows),
                      'first_width_groups_nonempty_counts': [sum(bool(r) for r in rows[i:i+table.axes[1].samples])
                                                             for i in range(0, 10*table.axes[1].samples, table.axes[1].samples)],
                      'row_samples':[{'index':i,'offset':table.row_offsets[i],
                                      'packed_u32le_hex':[f'{w:08x}' for w in table.row_at(i)]}
                                     for i in sample_indices]})
    require([i for i,t in enumerate(stats) if t['word_count']==0]==[1,3], 'BTA empty tables')
    monotone_widths = [26,None,20,None,10,14,20]
    for table, width in zip(stats, monotone_widths):
        if width is not None:
            x = next(c for c in table['candidate_word_field_statistics'] if c['bit_offset']==0 and c['bit_count']==width)
            require(x['adjacent_pairs'] and x['descending']==x['equal']==0, 'BTA packed low bits ordering')
    reject(bta_codec.decode_bta, raw[:-1])
    broken = bytearray(raw)
    broken[tbls[0].rows_offset] = 255
    reject(bta_codec.decode_bta, bytes(broken))
    peers = [{'path':p,'size_bytes':len(r),'sha256':digest(r),'head_hex':r[:24].hex()}
             for p,r in sorted(members.items()) if p.startswith(('simatch/physics/','simatch/events/')) and p!=BALL]
    return {'format':'fm27_ball_bta', 'schema_version':1, 'source':{'archive':SIMATCH,'archive_sha256':archive_sha,
                                                                  'member':BALL,'sha256':digest(raw)},
            'size_bytes':len(raw), 'roundtrip_diff':0, 'tables': stats, 'peer_members':peers,
            'layout':{'unknown_file_prefix_hex':raw[:8].hex(), 'header_struct':'<HB6iBHB, 31 bytes',
                      'header_fields':['unknown_u16','axis_B_sample_count_u8','A_lo_x10','A_hi_x10',
                                       'B_lo_x10','B_hi_x10','C_lo_x10','C_hi_x10','row_word_limit_u8',
                                       'repeat_unknown_u16','repeat_axis_B_sample_count_u8'],
                      'row':'u8 count then count × packed u32le',
                      'footer':'<9f, three [lower, upper_exclusive, step] triplets',
                      'axis_physical_meanings':None, 'linearization_order':None,
                      'linearization_hypothesis':'C outer, A middle, B inner; width-group nonempty profiles repeat every A samples in table index 2; insufficient to label all axes uniquely',
                      'candidates':'axis C may represent speed (ranges 3 through 70), not unit-verified; other axes could be binned angle/spin/etc. Packed words may encode sorted quantized trajectory samples, not yet demonstrated.'},
            'byte_distribution':entropy(raw), 'compression':compression_probes(raw)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--build', action='store_true')
    group.add_argument('--selftest', action='store_true')
    args = parser.parse_args()
    raw = (cfg.GAME_DIR / SIMATCH).read_bytes()
    archive = afe_codec.Archive(raw)
    members = {e['path']:archive.content[i] for i,e in enumerate(archive.entries)}
    archive_sha = digest(raw)
    require(len(members) == len(archive.entries), 'simatch duplicate path')
    tac_doc = tac_evidence(members,archive_sha)
    docs = [('tac_semantic_spec.json', tac_doc), ('pkm_format_spec.json', pkm_evidence(tac_doc)),
            ('bta_physics_spec.json', bta_evidence(members,archive_sha))]
    for name, obj in docs:
        path = OUT / name
        if args.build:
            path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf-8')
        else:
            require(json.loads(path.read_text(encoding='utf-8'))==obj, f'stale or corrupt artifact: {path}')
    if args.selftest:
        for name in ('REPORT.md','DONE.md'):
            require((OUT/name).read_text(encoding='utf-8').strip(), f'missing or empty {name}')
    print('T07: TAC 90/90 + STRA 11/11 diff=0; OOP formation mutation confirmed')
    print('T07: PKM 2/2 parsed, 4 x XI, byte coverage diff=0; timeline unresolved')
    print(f'T07: BTA 7/7 tables, {sum(t["row_count"] for t in docs[2][1]["tables"]):,} rows, diff=0')
    print('T07: JSON artifacts ' + ('built' if args.build else 'recomputed and verified'))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
