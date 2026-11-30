#!/usr/bin/env python3
"""Join the eleven league wire grammars to editor.exe storage and scoped 4CC evidence."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import struct
import sys

import fm27_config as cfg
import w2_01_fm27_reader as wire
import w3_03_named_export as old
from w5_01_ida_lines import WORK, export
import w5_01_bindings as bind
from w5_01_replay import Replay, u

OUT = WORK / 'out'
EXT2 = cfg.SCRATCH_DIR / 'ext2_l3_semantics' / 'out'
BASE = old.OUT / 'fm27_named_columns_79of79.json'
IDS = {'server': (3, 9, 10, 21, 24, 25), 'client': (3, 9, 10, 21, 25)}
TABLES = {f'{a}/{i}' for a, ids in IDS.items() for i in ids}


def require(condition, message):
    if not condition:
        raise old.ValidationError(message)


def save(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=True, indent=2)+'\n', encoding='utf-8')
    temp.replace(path)


def discover():
    trace = old.load(wire.TRACE)
    image = u.Image()
    require(hashlib.sha256(image.raw).hexdigest() == trace['sha256'], 'editor.exe fingerprint differs from W1')
    factory = old.load(wire.FACTORY)
    require(factory['sha256'] == trace['sha256'], 'RTTI factory fingerprint mismatch')
    variants = {t['table_id']: {f: v for v in t['variants'] for f in v['flags']}
                for t in factory['tables']}
    work = {}
    emu = Replay(image, (v['vtable_va'] for c in factory['classes'] for v in c['vtables']))
    for arch, ids in IDS.items():
        arc = wire.FM27Archive(arch)
        for source in (t for t in trace['tables'] if t['archive'] == arch):
            tid = source['table_id']
            if arch == 'client' and tid > max(ids):
                break
            key = f'{arch}/{tid}'
            payload = arc.payload(tid)
            emu.archive(source)
            if tid not in ids:
                # W1 shares runtime pool initialization across members.
                if source['reader_slot'] != 17:
                    u.trace(emu, arch, tid, payload)
                    emu.archive(source)
                for sample in source['wire_traces']:
                    emu.payload, emu.pos, emu.end = payload, sample['row_start']+int(source['reader_slot']==17), len(payload)-9
                    emu.row(tid, sample['flag'], int(arch=='server'), sample['row'], source['reader_slot'])
                continue
            require(hashlib.sha256(payload).hexdigest() == source['payload_sha256'], f'{key}: payload hash mismatch')
            programs = old.grammar(arch, tid)
            columns = {p: d for f, ops in programs.items() for p,d in old.describe(ops,(f,))}
            samples = {r['row']: r for r in source['wire_traces']}
            missing = set(columns)
            evidence = defaultdict(dict)
            observed = Counter()
            errors = []
            state = {}
            replays = 0
            empty_reads = Counter()
            for row in wire._walk(arc, tid, payload, state, False, True):
                ordinal, flag = row['ordinal'], row['flag']
                sample = samples.get(ordinal)
                if sample is None and (not missing or not any(p.startswith(f'{flag}/') for p in missing)):
                    continue
                cells = list(old.read_columns(programs[flag], flag, payload, row))
                if sample is None and not any(p in missing for p, *_ in cells):
                    continue
                missing.difference_update(p for p, *_ in cells)
                observed.update(set(p for p, *_ in cells))
                if sample:
                    require((row['offset'], flag, row['end_offset']-row['offset']-1) ==
                            (sample['row_start'], sample['flag'], sample['row_len']), f'{key} row {ordinal}: W1 row mismatch')
                variant = variants[tid][flag]
                try:
                    rr = emu.row_paths(arch, tid, payload, row, sample['reads'] if sample else None)
                except u.Fault as exc:
                    if sample:
                        raise
                    errors.append(dict(row=ordinal, va=hex(exc.va), reason=exc.reason,
                                       paths=sorted({p for p,*_ in cells})))
                    continue
                require((emu.last_vtable, emu.last_slot) == (variant['vtable_va'], variant['slots']['17']),
                        f'{key} row {ordinal}: unexpected RTTI dispatch')
                replays += 1
                # Zero-length archive calls carry no wire bytes. Keep the count
                # explicitly and verify they occur at the current cursor.
                i = 0
                for path, occurrence, pos, size, val in cells:
                    start, end = pos, pos+size
                    parts = []
                    while i < len(rr)-1 and pos < end:
                        rd, loc = rr[i]
                        delta = pos-rd['wire_pos']
                        if delta == 0 and rd['n'] == 0:
                            empty_reads[rd['caller']] += 1
                            i += 1
                            continue
                        require(0 <= delta < rd['n'], f'{key} row {ordinal} {path}: read does not tile field {pos=} {rd=}')
                        taken = min(end-pos, rd['n']-delta)
                        parts.append(dict(caller=rd['caller'], n=taken, dst_kind=rd['dst_kind'],
                                          obj_off=None if rd['obj_off'] is None else rd['obj_off']+delta,
                                          read_n=rd['n'], read_slice_off=delta,
                                          allocation=None if loc is None else {**loc, 'inner': loc['inner']+delta}))
                        pos += taken
                        if delta+taken == rd['n']:
                            i += 1
                    require(pos == end and parts, f'{key} row {ordinal} {path}: missing bytes')
                    if columns[path]['wire_kind'] == 'string':
                        require(parts[0]['dst_kind'] == 'str_len' and parts[0]['n'] == 4 and
                                (len(parts) == 1 or len(parts) == 2 and parts[1]['dst_kind'] == 'str_body' and
                                 parts[1]['caller'] == parts[0]['caller'] and parts[1]['allocation'] == parts[0]['allocation']),
                                f'{key} row {ordinal} {path}: invalid string trace')
                        parts = parts[:1]
                    sig = json.dumps(parts, sort_keys=True)
                    if sig not in evidence[path]:
                        evidence[path][sig] = dict(row=ordinal, occurrence=occurrence, offset=start,
                                                   value=val, parts=parts, reader_slot_va=hex(emu.last_slot),
                                                   row_class=variant['class_name'], count=0)
                    evidence[path][sig]['count'] += 1
                require(i == len(rr)-1, f'{key} row {ordinal}: unassigned stream reads')
            require(state.get('footer_closed'), f'{key}: W2 footer not closed')
            work[key] = dict(columns=columns, evidence={p: list(v.values()) for p,v in evidence.items()},
                             observed=dict(observed), unobserved=sorted(missing), replay_failures=errors,
                             replays=replays, zero_byte_calls=dict(empty_reads), state=state, payload_sha256=source['payload_sha256'],
                             variants={str(f): dict(row_class=v['class_name'], slot17=hex(v['slots']['17']))
                                       for f,v in variants[tid].items() if f in programs})
            print(f'{key}: {replays} replayed, {len(evidence)}/{len(columns)} paths with evidence, {len(errors)} replay faults', flush=True)
    return work


def rtti_bases(image, factory):
    """Zero-displacement non-virtual base PMDs from the MSVC x64 COL/CHD/BCD."""
    eligible = {v['class_name'] for t in factory['tables'] if any(t['table_id'] in i for i in IDS.values()) for v in t['variants']}
    def u32(va):
        return struct.unpack('<I',image.data(va,4))[0]
    out = {}
    for cls in factory['classes']:
        name = cls['class_name']
        if name not in eligible:
            continue
        col = next(v['col_va'] for v in cls['vtables'] if v['this_adjustment']==0)
        base = image.base
        require(u32(col)==1 and base+u32(col+20)==col,f'invalid x64 RTTI COL for {name}')
        chd = base+u32(col+16)
        arr = base+u32(chd+12)
        n = u32(chd+8)
        require(1 <= n <= 32, f'invalid RTTI base count for {name}')
        entries = []
        for i in range(n):
            desc = base+u32(arr+i*4)
            mdisp, pdisp, vdisp = struct.unpack('<iii',image.data(desc+8,12))
            td = base+u32(desc)
            code = image.data(td+16,100).split(b'\0',1)[0].decode('ascii')
            if (mdisp,pdisp,vdisp)==(0,-1,0) and code.startswith('.?AV') and code.endswith('@db@@'):
                entries.append(dict(owner_class=code[4:-5], col_va=hex(col), bcd_va=hex(desc), pmd=[mdisp,pdisp,vdisp]))
        require(any(e['owner_class']==name for e in entries), f'RTTI self descriptor mismatch for {name}')
        out[name] = entries
    return out


def semantic(work, lines, previous, xml, fmap, negative, plan, factory, bases):
    nodes = bind.index(fmap)
    direct = bind.direct_index(nodes)
    line_sets = defaultdict(set)
    texts = {}
    for cite in lines.values():
        if 'line' in cite:
            line_sets[cite['va']].add(cite['line'])
            if cite['va'] not in texts:
                texts[cite['va']] = (cfg.SCRATCH_DIR/cite['source']).read_text(encoding='utf8').splitlines()
    classes = {hex(v['vtable_va']): c['class_name'] for c in factory['classes'] for v in c['vtables']}
    negatives = {(r['table'], r['caller'], r['obj_off']):r for r in negative['clusters']
                 if r['verdict'] == 'internal_persisted_field' and r['disasm_confirms_offset'] and
                 not r['fourcc_binding_scan']['all_candidates']}
    plans = {r['class']:r['slots'].get('slot17_read_archive') for r in plan['tables']}
    schemas = {}
    for ident,t in work.items():
        cols = {}
        for path, shape in t['columns'].items():
            flag = path.split('/')[0]
            variant = t['variants'][flag]
            row_cls = variant['row_class']
            base_set = {e['owner_class'] for e in bases[row_cls]}
            prev = previous['tables'][ident]['columns'][path]
            col = {**shape, 'path':path, 'row_class':row_cls, 'status':'held',
                   'sample_rows':t['observed'].get(path,0), 'foreign_keys':prev.get('foreign_keys',[]),
                   'evidence':[], 'reader_slot_va':variant['slot17']}
            if '*' in path:
                col['vector_indices'] = [i for i,v in enumerate(path.split('/')) if v=='*']
            ev = t['evidence'].get(path,[])
            keys = []
            for obs in ev:
                parts = []
                hits = {}
                for part in obs['parts']:
                    cite = lines[part['caller']]
                    p = {**part, 'reader':cite}
                    if cite.get('va'):
                        cls = (row_cls if row_cls in bind.OWNERS.get(cite['va'],()) else bind.DELEGATES.get(cite['va']))
                        if cls not in base_set:
                            cls = None
                        loc = p['allocation']
                        if loc and p['obj_off'] is None:
                            p['allocation_class'] = classes.get(loc['vptr'])
                        off, store = (bind.root_storage(p,cite,texts[cite['va']],line_sets[cite['va']])
                                      if 'line' in cite else (p['obj_off'],None))
                        p.update(owner_class=cls, mem_off=hex(off) if off is not None else None)
                        if store:
                            p['store'] = store
                        special = bind.SPECIAL.get(int(part['caller'],16))
                        if len(obs['parts']) == 1 and special and cls and (cls==special[0] or
                                (special[0] in ('CLUB','TEAM') and cls in bind.OWNERS[cite['va']])):
                            _, code, off, reason = special
                            p['mem_off'] = hex(off)
                            ns = nodes.get((cls,code)) or nodes.get((special[0],code))
                            require(ns, f'property case missing: {cls}/{code}')
                            h = bind.prop(cls,code,bind.choose_node(ns,off),off,'audited_same_slot')
                            h['join_reason'] = reason
                            hits[code] = h
                        elif cls and off is not None and len(obs['parts']) == 1:
                            if (cls,off) in bind.DISAMBIGUATED:
                                for code in bind.DISAMBIGUATED[cls,off]:
                                    ns = nodes[cls,code]
                                    if ns:
                                        hits[code] = bind.prop(cls,code,bind.choose_node(ns,off),off,'audited_same_slot')
                            elif p['dst_kind'] != 'str_len':
                                hs = direct.get((cls,off,part['n']),{})
                                if store and part['n']==4:
                                    hs = hs | direct.get((cls,off,8),{})
                                hits.update(hs)
                    parts.append(p)
                # Static array/component mappings are indexed by real callsite,
                # not by the distance from a pointer field.
                if len(parts) == 1:
                    part = parts[0]
                    record = bind.components(ident, row_cls, path, part, nodes)
                    if record:
                        hits = {record['fourcc']:record}
                for code,h in hits.items():
                    require(h['owner_class'] in base_set and h['prop_handler']['va']==bind.PROP_VA[h['owner_class']],
                            f'{ident} {path}: not a same-object property handler')
                    if not (xml['fields'].get(code) or {}).get('name'):
                        col.setdefault('verified_4cc_without_xml_name', {})[code] = h
                hits = {c:h for c,h in hits.items() if (xml['fields'].get(c) or {}).get('name')}
                keys.append(hits)
                col['evidence'].append({**obs,'parts':parts})
            chosen = {tuple((c,h['owner_class'],h['mem_off']) for c,h in sorted(hs.items())) for hs in keys}
            if len(chosen)==1 and keys[0]:
                if len(keys[0])==1:
                    code,h = next(iter(keys[0].items()))
                    if code != 'play' or h['mem_off'] != '0x8':
                        scope = h['owner_class'] if h['match_via']=='audited_exact_route' else None
                        col.update(h, **bind.labels(code,xml,scope), status='named')
                        if code in ('Cnti','cnti'):
                            col['aliases'] = ['Cnat' if code=='Cnti' else 'cnat']
                else:
                    col['same_owner_candidates'] = list(keys[0].values())
            if col['status']=='held':
                parts = [p for e in col['evidence'] for p in e['parts']]
                nk = {(ident,p['caller'],p.get('mem_off')) for p in parts}
                if nk and nk <= negatives.keys():
                    neg = [negatives[k] for k in sorted(nk)]
                    col.update(status='internal_persisted', mem_off=neg[0]['obj_off'], owner_class=row_cls,
                               negative_evidence=[{k:r[k] for k in ('caller','owner_func','obj_off','semantics','fourcc_binding_scan','fm24_cross_version')}
                                                  for r in neg])
                else:
                    blocked = {p['reader'].get('va',p['caller']) for p in parts} or {variant['slot17']}
                    blocked.add(bind.PROP_VA[row_cls])
                    col['blocking_vas'] = sorted(blocked)
                    if not ev:
                        reason = 'branch not exercised by any row in the v4000 member'
                    elif len(chosen)>1:
                        reason = 'reader destinations or property evidence disagree across occurrences'
                    elif any(keys):
                        reason = 'multiple same-owner properties; no unique whole-column 4CC'
                    elif any(p.get('mem_off') for p in parts):
                        reason = 'memory destination proven; no unique width- and class-scoped 4CC'
                    else:
                        reason = 'pointer/vector path or temporary is observed; property handler link not proven'
                    if col['sample_rows'] and not ev:
                        reason = 'grammar branch exercised but targeted emulator replay failed'
                    col['held_reason'] = reason
            if col['status']=='held':
                if slices := bind.partial_finance(row_cls,col['evidence'],xml):
                    col['verified_slices'] = slices
                    col['held_reason'] = 'exact finance subfields attached; not a single whole-column property'
                if ident=='server/24' and path in ('10/22','11/43','10/27','11/48'):
                    col['structural_evidence'] = dict(
                        meaning='parent_kind_discriminator' if path in ('10/22','11/43') else 'parent_owner_ordinal',
                        reader_store=dict(va='0x140be82d0',line=39 if path in ('10/22','11/43') else 73),
                        fixup=dict(va='0x140f9d980',line=12),
                        reason='slot[17] stores +47/+48; fixup routes the same +48 through two resolvers using +47. No slot[2] setter proven.')
                if row_cls=='NATIONAL_TEAM_CONTAINER' and path.split('/')[1] in ('42','43') and ident=='server/9':
                    child = path.split('/')[1]=='42'
                    col['structural_evidence'] = dict(storage_class='FUTURE_REGEN', owner_mem_off=1480 if child else 1488,
                        parent_reader=dict(va='0x140ad46f0',line=1081 if child else 1119),
                        constructor=dict(va='0x140f30640',line=3),
                        reason='These two storage vectors share a record reader; neither a parent property route nor leaf 4CC is proven.')
            rejects = [x for x in prev.get('master_candidates',[]) if x['match_via'] in ('global_exact_primary','array_region')]
            if rejects:
                col['rejected_historical_matches'] = rejects
            cols[path] = col
        schemas[ident] = dict(classes=previous['tables'][ident]['classes'], rows=t['state']['rows_decoded'],
                              reader_vas=t['state']['reader_vas'], reader_slot=17, variants=t['variants'],
                              slot17_static_plan={c:(plans.get(c) or {}).get('func') for c in previous['tables'][ident]['classes']},
                              closure=t['state'], payload_sha256=t['payload_sha256'], replays=t['replays'],
                              zero_byte_calls=t['zero_byte_calls'], rtti_zero_adjustment={v['row_class']:bases[v['row_class']] for v in t['variants'].values()},
                              replay_failures=t['replay_failures'], columns=cols)
    return dict(binary='editor.exe', db_version=cfg.DB_VERSION, editor_sha256=factory['sha256'],
                table_count=len(schemas), evidence_level='L3', L4=0, tables=schemas)


def showcase(schema):
    arc = wire.FM27Archive('server')
    lang = old.FmfArchive('lang')
    names = {i:old.english(lang,i) for i in (2,3,9,21,25)}
    prior = old.load(old.OUT/'showcase_entities.json')
    clubs = {x['uid']:x for x in prior['clubs']}
    nations = {110,765,769,771,776,796}
    wanted = {3:set(clubs), 9:set(), 10:nations, 21:set(old.SHOW_STADIUM),
              24:set(clubs),25:set(old.SHOW_LEAGUE) | {130931}}
    by_ordinal = defaultdict(dict)
    groups = defaultdict(list)
    ntc_ordinals = defaultdict(list)
    extra = {3:('0/0','0/4','0/6','0/7'), 9:('0/61',), 10:(), 21:('0/72',),
             24:('10/3','10/6','10/27','11/48'), 25:('0/11',)}
    for tid in (10,9,3,24,25,21,2):
        raw = arc.payload(tid)
        key = f'server/{tid}'
        spec = old.grammar('server',tid)
        if tid != 2:
            require(hashlib.sha256(raw).hexdigest()==schema['tables'][key]['payload_sha256'], f'{key}: showcase payload changed')
        nation_ords = {c['ordinal'] for c in groups[10]}
        selected = []
        state = {}
        for row in wire._walk(arc,tid,raw,state,False,True):
            uid, ordinal = row['uid'], row['ordinal']
            if tid == 2:
                by_ordinal[tid][ordinal] = uid
                continue
            if tid in (9,25,21):
                by_ordinal[tid][ordinal] = uid
            if tid != 9 and uid not in wanted[tid]:
                continue
            rec = dict(uid=uid, ordinal=ordinal, flag=row['flag'], dbid=row['dbid'], fields=[])
            vals = list(old.read_columns(spec[row['flag']],row['flag'],raw,row))
            refs = {p:v for p,occ,_,_,v in vals if p in extra[tid]}
            if tid == 9:
                if refs['0/61'] not in nation_ords:
                    continue
                ntc_ordinals[refs['0/61']].append(uid)
                wanted[24].add(uid)
            label_tid = 9 if tid==10 else tid
            if tid == 24:
                label_tid = 3 if uid in clubs else 9
            label_uid = uid
            if tid==9:
                label_uid = next(c['uid'] for c in groups[10] if c['ordinal']==refs['0/61'])
            elif tid==24 and uid not in clubs:
                parent = next((c for c in groups[9] if c['ordinal']==refs.get('11/48')), None)
                if parent:
                    label_uid = next(c['uid'] for c in groups[10] if c['ordinal']==parent['references_raw']['0/61'])
            langrec = names[label_tid].get(label_uid)
            if langrec:
                rec['name'] = langrec[0]
            if tid==3:
                require(langrec and (refs['0/6'],refs['0/7'],refs['0/0'])==(langrec[0],langrec[2],langrec[11]), f'CLUB English comparison failed for {uid}')
                rec['category'] = {0:'men',1:'women'}[langrec[10]]
            for path,occ,pos,width,v in vals:
                c = schema['tables'][key]['columns'][path]
                for sub in c.get('verified_slices',[]):
                    start = pos + sub['wire_slice_off']
                    piece = raw[start:start+sub['width']]
                    rec.setdefault('verified_slices',[]).append(dict(path=path,occurrence=occ,row_offset=start-row['offset'],
                        fourcc=sub['fourcc'],name=sub['name'],name_zh=sub['name_zh'],wire_value=int.from_bytes(piece,'little'),
                        prop_handler=sub['prop_handler'],component=sub['component']))
                if c['status'] != 'named':
                    continue
                cell = {k:c[k] for k in ('fourcc','name','name_zh')}
                cell.update(path=path, occurrence=occ, row_offset=pos-row['offset'], wire_value=v)
                if 'component' in c:
                    cell['component'] = c['component']
                    if cell['component']['role']=='three_5bit_components_to_packed_colour':
                        cell['expanded_colour_bytes_le'] = [((v>>shift)&31)*8 for shift in (0,5,10)]+[255]
                    if cell['component']['role']=='packed_element_flags':
                        cell['decoded_flags'] = {f['fourcc']:bool(v & f['mask']) ^ f['inverted'] for f in cell['component']['flags']}
                labels = sorted({e['label'] for enum in c['enums'].values() for e in enum['values']
                                 if e['enum']==str(v) and e.get('label')})
                if labels:
                    cell['enum_labels'] = labels
                if c['fourcc'] in ('Slat','Slon'):
                    cell['decoded_value'] = struct.unpack('<f', raw[pos:pos+width])[0]
                rec['fields'].append(cell)
            if tid==24 and uid in clubs:
                require(refs['10/27']==clubs[uid]['ordinal'], f'TEAM parent mismatch {uid}')
            rec['references_raw'] = refs
            selected.append(rec)
        require(state.get('footer_closed'), f'showcase member not closed: {tid}')
        groups[tid] = selected
    nel = {c['ordinal']:c for c in groups[10]}
    for n in groups[10]:
        pair = ntc_ordinals[n['ordinal']]
        require(len(pair)==2 and pair.count(n['uid'])==1, f'NTC UID pair failed {n["name"]}')
        n['ntc_pair'] = [{'uid':u,'category':'men' if u==n['uid'] else 'women',
                          'evidence':'L2 UID-equality convention, not an independently named gender bit'} for u in pair]
    for t in groups[24]:
        refs = t['references_raw']
        if t['uid'] in clubs:
            stad = by_ordinal[21][refs['10/6']]
            div = by_ordinal[25][refs['10/3']]
            require(stad==old.EXPECTED_HOME[t['uid']] and div==clubs[t['uid']]['division']['uid'], f'TEAM stadium/division fixture mismatch: {t["uid"]}')
            t['references'] = {'home_stadium':names[21][stad][0], 'division':names[25][div][0]}
        else:
            require(by_ordinal[9][refs['11/48']]==t['uid'], f'NATIONAL_TEAM parent ordinal mismatch {t["uid"]}')
    for club in groups[3]:
        ground = next((c['wire_value'] for c in club['fields'] if c['fourcc']=='Ctsi'),None)
        if ground is not None and ground in by_ordinal[21]:
            uid = by_ordinal[21][ground]
            if uid in names[21]:
                club['training_ground'] = {'uid':uid,'name':names[21][uid][0],'ordinal':ground}
    for league in groups[25]:
        parent = nel.get(league['references_raw']['0/11'])
        if parent:
            league['nation'] = parent['name']
    for n in groups[9]:
        parent = nel[n['references_raw']['0/61']]
        n['nation'] = parent['name']
        n['category'] = 'men' if n['uid']==parent['uid'] else 'women'
    for s in groups[21]:
        city = by_ordinal[2][s['references_raw']['0/72']]
        s['city'] = names[2][city][0]
    def value(rec, code):
        return next((f['wire_value'] for f in rec['fields'] if f['fourcc']==code),None)
    trafford = next(c for c in groups[21] if c['uid']==680)
    require(trafford['name']=='Old Trafford' and trafford['city']=='Manchester' and
            isinstance(value(trafford,'Scpy'),int) and 70000 <= value(trafford,'Scpy') <= 80000,
            'Old Trafford name/city/capacity assertion')
    prem = next(c for c in groups[25] if c['uid']==11)
    require(prem['name']=='Premier League' and nel[prem['references_raw']['0/11']]['name']=='England' and
            value(prem,'levl')==0, 'Premier League name/nation/archive-zero-based-level assertion')
    require(any(c['uid']==130931 and c['name']=='Chinese Super League' and c.get('nation')=='China PR' for c in groups[25]) and
            any(c['uid']==67 and c['name']=='Spanish First Division' for c in groups[25]), 'China/Spain league fixture mismatch')
    require(any(c['name']=='China PR' for c in groups[10]) and len(groups[9])==2*len(nations) and
            all(groups[i] for i in wanted), 'showcase incomplete')
    return dict(L4=0, evidence_level='L2 sample cross-check + L3 wire bindings',
                name_source='lang_db.dat English language 8 (UID keyed)',
                tables={f'server/{tid}':groups[tid] for tid in wanted})


def coverage(schema, previous, master, wave1):
    tables = {}
    historical = {(t['archive'],t['table_id']): t['fields'] for t in master['tables']}
    for ident,t in schema['tables'].items():
        prev = previous['tables'][ident]['columns']
        cols = t['columns']
        require(cols.keys()==prev.keys(), f'{ident}: grammar column set changed')
        total = len(cols)
        was = {p for p,c in prev.items() if c['status']=='named'}
        now = {p for p,c in cols.items() if c['status']=='named'}
        arch, tid = ident.split('/')
        before = historical[arch,int(tid)]
        rejected = []
        for f in before:
            if f.get('match_source')=='global_exact_primary' or f.get('match_via')=='array_region':
                rejected.append({k:f.get(k) for k in ('row_class','matched_class','fourcc','mem_off','wire_pos','wire_len','caller','match_source','match_via')})
        non_this_named = sum(any(p['dst_kind']!='this' for e in cols[k]['evidence'] for p in e['parts']) for k in now)
        status = Counter(c['status'] for c in cols.values())
        wave1_entries = wave1[ident]
        require(all(p in now and [cols[p][k] for k in ('fourcc','owner_class','mem_off')]==signature
                    for p,signature in wave1_entries.items()),f'{ident}: W5-01 named binding regressed')
        tables[ident] = dict(total=total, old_named=len(was), new_named=len(now), w5_01_named=len(wave1_entries),
                             w5_01b_gained_paths=sorted(now-wave1_entries.keys()),
                             held_with_verified_slices=sum(bool(c.get('verified_slices')) for c in cols.values()),
                             old_ratio=len(was)/total, new_ratio=len(now)/total,
                             delta_pp=100*(len(now)-len(was))/total, gained_paths=sorted(now-was),
                             withdrawn_paths=sorted(was-now),
                             named_with_non_this_read=non_this_named,
                             historical_rejections=dict(Counter('global_exact_primary' if r['match_source']=='global_exact_primary' else 'array_region' for r in rejected)),
                             rejected_ext2_fields=rejected, accepted_global_exact_primary=0, held=status['held'],
                             internal_persisted=status['internal_persisted'],
                             held_paths={p:dict(reason=c['held_reason'],blocking_vas=c['blocking_vas']) for p,c in cols.items() if c['status']=='held'},
                             internal_persisted_paths={p:c['negative_evidence'] for p,c in cols.items() if c['status']=='internal_persisted'})
        t['coverage'] = dict(named=len(now),total=total,ratio=len(now)/total,held=status['held'], internal_persisted=status['internal_persisted'])
    server = {k:sum(r[k] for t,r in tables.items() if t.startswith('server/')) for k in ('total','old_named','new_named','w5_01_named','held','internal_persisted','named_with_non_this_read','held_with_verified_slices')}
    server.update(old_ratio=server['old_named']/server['total'], new_ratio=server['new_named']/server['total'])
    server['named_plus_internal_ratio'] = (server['new_named']+server['internal_persisted'])/server['total']
    server['meets_w5_01b_target'] = server['new_named'] >= 450 or server['named_plus_internal_ratio'] >= .65
    return dict(L4=0, server=server, tables=tables,
                historical_rejections_total=dict(sum((Counter(t['historical_rejections']) for t in tables.values()),Counter())))


def report(schema, delta, cards):
    s = delta['server']
    rows = ['# W5-01B — FM27 联赛主表 held 续攻', '',
            f'二进制：`editor.exe` (`{schema["editor_sha256"]}`)，L3 静态反编译与离线 Unicorn；L4=0。', '',
            f'6 张 server 表具名 **{s["w5_01_named"]} → {s["new_named"]} / {s["total"]}（{s["new_ratio"]:.1%}）**；'
            f'确证内部字段 {s["internal_persisted"]}，合计 {s["named_plus_internal_ratio"]:.1%}，held {s["held"]}。'
            + ('达到 W5-01B 量化目标。' if s['meets_w5_01b_target'] else '**未达到 ≥450 具名或 ≥65% 综合门槛。**'), '',
            '| 表 | 列 | W5-01 具名 | W5-01B 具名 | 本轮新增 | 已证内部 | held | Unicorn 行 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for k,v in delta['tables'].items():
        rows.append(f'| {k} | {v["total"]} | {v["w5_01_named"]} | {v["new_named"]} | +{len(v["w5_01b_gained_paths"])} | {v["internal_persisted"]} | {v["held"]} | {schema["tables"][k]["replays"]} |')
    rows += ['', '## 证据与边界', '',
             f'- W2 按行和成员 footer 闭合；逐条对比 W1 并补 replay，共 {sum(t["replays"] for t in schema["tables"].values())} 行。逐字段对齐半开字节区间；字符串长度及正文单独核对；合并读按确切字节位移拆分。',
             '- 非 `this` 保留临时量、分配内偏移与可重复观测的指针路径；指针同值不等同类归属。转存可追踪的 stack 字段优先连接同一对象的属性处理器。',
             f'- 不使用全局偏移兜底或区间贴码。旧 EXT2 剔除记录：{delta["historical_rejections_total"]}；包括 CLUB `this+0x8` 身份尾块被误挂 `play`。',
             f'- 主表具名列中有 {s["named_with_non_this_read"]} 条含非 `this` 读。`STADIUM_SIDE_LIST` 8 个元素按 stride 8 绑定 `capc` / `sage` / `cond` 与逐位属性；`Sscl` 按字节索引绑定。',
             '- `CPdl` 仅将确切的向量计数归入主表具名数。另列 0x1410e3aa0 / 0x1410e3cf0 的静态叶子布局；真实成员未走该分支，未知前缀 tag 保持未确定。',
             '- `held` 明细含阻塞 VA；未命中提取器不等同于没有 4CC。内部字段仅沿用 EXT3 同表、同偏移、同调用点的静态负证据。',
             '- FK 候选保留来源及命中率，不把统计 UID 命中当成 4CC。读取业务码按原始 wire 值输出，不自动将 ordinal 误当数据库 UID。',
             '- 具名列提供人工中译；枚举仅发出 XML 索引中有精确关联的定义。终态堆指针扫描只给存储路径候选，不用于按邻近偏移命名。',
             '- COMP：`0x1407ee200` → `0x14080b800`，闭合赛事父子引用、地区联赛边界、球员角色、4×5 媒体设置、注册球队记录、冬季用球及 VAR/门线技术叶子；记录版本字节未贴码。',
             '- CLUB：`0x1408c9f00:1411` ↔ `0x1408ed8b0:2919` 证实训练基地；`Coin`（`0x1408c3710` → `0x1408ed560`）与 `Crdl`（`0x1408ed8b0:4261–4327`）闭合已确认的列表叶字段。`CLUB_FINANCE_BASE` 通过 vtable `0x141d6ab78+24` 进入 `0x14115fe40`，独立切片不计整列为具名。',
             '- NATION：`0x140abd160` ↔ `0x140ac2960` 证实大洲、语言/百分比和协议/起止日期；NTC：`0x140ad46f0` ↔ `0x140adcea0` 与三个叶处理器证实国家/大洲/地区三组转会偏好。',
             '- 仍未闭合：COMP 赛制/历史/奖金等剩余列表；CLUB 其它财务、球衣/设施路径；NTC 两个 FUTURE_REGEN 向量只确认到构造器 `0x140f30640` 和 reader `0x140f31610`，未找到完整属性链；TEAM 仍为 26 具名列，+47/+48 的引用路由虽有证据，但没有确认可写 4CC。没有新增 `internal_persisted`，不把缺失证据当反证。', '',
             '## 真实样本（L2）', '']
    for k, records in cards['tables'].items():
        rows.append(f'- `{k}`：{len(records)} 行。')
        for r in records:
            if r['uid'] in (11,67,110,602,680,765,1708,130931) or k=='server/9' and r.get('nation') in ('England','China PR'):
                selected = [f'{c["name"]}={c.get("expanded_colour_bytes_le",c["wire_value"])}' for c in r['fields']
                            if c['fourcc'] in ('Scpy','levl','Trep','Cnti','NYRt','Ccty','Tsti','Ttyp','Ncti','Ctsi',
                                               'Chsd','Coin','Crdl','Nntp','Nctp','Nrtp','crep','CTty','VARt','cfcl','cbcl','ctcl')]
                rows.append(f'  - UID {r["uid"]} {r.get("name",r.get("nation",""))}：'+('；'.join(selected) or '参见抽样 JSON'))
    rows += ['', '样本逐行复核英超级别、曼联/阿森纳等一线队的联赛和主场、老特拉福德的城市与容量，以及英格兰/中国的 NATION–NTC–TEAM 引用。', '']
    return '\n'.join(rows)


def run(build):
    needed = ('replay.json','calls.json','reader_lines.json')
    if build:
        prepare()
    else:
        require(all((WORK/n).is_file() for n in needed),'run --build before --selftest')
    work, lines = [old.load(WORK/n) for n in ('replay.json','reader_lines.json')]
    previous = old.load(BASE)
    fmap = old.load(EXT2/'fourcc_mem_map.json')
    plan = old.load(EXT2/'static_read_plan.json')
    negative = old.load(cfg.SCRATCH_DIR/'ext3_deep_closure/out/wire_closure_v2.json')
    factory = old.load(wire.FACTORY)
    image = u.Image()
    require(hashlib.sha256(image.raw).hexdigest()==factory['sha256'], 'editor fingerprint changed')
    bases = rtti_bases(image,factory)
    schema = semantic(work,lines,previous,old.load(cfg.FM27_SCHEMA_INDEX),fmap,negative,plan,factory,bases)
    require(struct.unpack('<Q',image.data(0x141d6ab78+24,8))[0]==0x14115fe40, 'CLUB_FINANCE_BASE property dispatch changed')
    delta = coverage(schema,previous,old.load(old.MASTER),old.load(WORK/'w5_01_named_baseline.json'))
    require(schema['tables'].keys()==TABLES and schema['L4']==0, 'table set/L4 mismatch')
    require((delta['server']['total'],delta['server']['old_named'])==(877,90), '6-table baseline mismatch')
    require(delta['server']['w5_01_named']==159 and delta['server']['new_named']>159, 'W5-01B baseline/coverage mismatch')
    for ident,path,code in [('server/25','0/35/0/9','Pmn1'),('server/25','0/32/*/1','Ttea'),
                            ('server/9','0/67/*/1','sckn'),('server/10','0/31/*/1','NGsd'),
                            ('server/3','0/17','Ctsi'),('server/3','0/13/0/1','Chsd'),
                            ('server/3','0/14/*/5','cash'),('server/3','0/15/*/2','comp')]: 
        c = schema['tables'][ident]['columns'][path]
        require(c['status']=='named' and c['fourcc']==code,f'{ident} {path}: exact route regression')
    require(schema['tables']['server/24']['columns']['11/48']['status']=='held', 'TEAM owner reference has no 4CC proof')
    for t in schema['tables'].values():
        require(t['closure']['diff']==0 and t['closure']['footer_closed'], 'wire not closed')
        for c in t['columns'].values():
            if c['status']=='named':
                require('prop_handler' in c and c['evidence'] and c['match_via'].startswith(('class_exact','audited_')) and
                        c['owner_class'] in {c['row_class'],'TEAM_BASE','TEAM_CONTAINER'} and
                        c['prop_handler']['va'] == bind.PROP_VA[c['owner_class']] and
                        bool(c['name_zh']) and
                        all('line' in p['reader'] for e in c['evidence'] for p in e['parts']) and
                        not (c['fourcc']=='play' and c['mem_off']=='0x8'), 'unsafe property binding')
    require(any(f['fourcc']=='play' and f['mem_off']=='0x8' and f['matched_class']=='APPEARANCE_MONEY_INFO'
                for f in delta['tables']['server/3']['rejected_ext2_fields']), 'missing historical CLUB play rejection')
    stadium = schema['tables']['server/21']['columns']
    require(all({c['fourcc'] for c in stadium.values() if c.get('component',{}).get('element_index')==i} ==
                {'capc','sage','cond','Ssds'} for i in range(8)), 'stadium side member closure')
    require(schema['tables']['server/25']['columns']['0/40']['component']['role']=='vector_count' and
            all(c['match_via']=='audited_vector_count' for c in schema['tables']['server/25']['columns'].values()
                if c.get('fourcc')=='CPdl'), 'competition deduction list pinned to exact role')
    samples = showcase(schema)
    docs = {'league6_wire_schema.json':schema, 'league6_showcase_samples.json':samples, 'coverage_delta.json':delta}
    body = report(schema,delta,samples)
    verdict = ('语义门槛达到' if delta['server']['meets_w5_01b_target'] else '部分完成：未达到 W5-01B 语义覆盖门槛')
    done = ('# W5-01B DONE\n\n'+verdict+'。L4=0。\n\n'
            '产物：`league6_wire_schema.json`、`league6_showcase_samples.json`、`coverage_delta.json`、`REPORT.md`。\n\n'
            '`--build` 重放并重建；`--selftest` 复算产物，复核 W5-01 具名绑定、禁止全局/区间兜底、精确子字段与真实样本。CLI 通过不等同于全部 held 已解决。\n')
    if build:
        OUT.mkdir(parents=True,exist_ok=True)
        for n,d in docs.items():
            save(OUT/n,d)
        (OUT/'REPORT.md').write_text(body,encoding='utf8')
        (OUT/'DONE.md').write_text(done,encoding='utf8')
    else:
        for n,d in docs.items():
            require(old.load(OUT/n)==d,f'stale or invalid artifact: {n}')
        for n,text in (('REPORT.md',body),('DONE.md',done)):
            require((OUT/n).read_text(encoding='utf8')==text,f'stale artifact: {n}')
    summary = delta['server']
    print(f'11 tables; server named {summary["w5_01_named"]} -> {summary["new_named"]}/{summary["total"]}; '
          f'internal {summary["internal_persisted"]}; held {summary["held"]}; L4=0')
    return 0


def prepare():
    work = discover()
    save(WORK/'replay.json', work)
    calls = sorted({p['caller'] for t in work.values() for es in t['evidence'].values() for e in es for p in e['parts']})
    save(WORK/'calls.json', calls)
    export(WORK/'calls.json',WORK/'reader_lines.json')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    m = p.add_mutually_exclusive_group(required=True)
    m.add_argument('--build', action='store_true')
    m.add_argument('--selftest', action='store_true')
    m.add_argument('--discover', action='store_true', help='diagnostic: replay without semantic join')
    a = p.parse_args(argv)
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        if a.discover:
            prepare()
        else:
            return run(a.build)
    except (old.ValidationError, wire.WireError) as e:
        print(f'Validation failed: {e}', file=sys.stderr)
        return 1
    except Exception as e:
        print(f'Fatal: {e}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
