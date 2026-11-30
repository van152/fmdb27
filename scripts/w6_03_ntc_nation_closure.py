#!/usr/bin/env python3
"""Build and verify the read-only FM27 W6-03 NTC/NATION L3 schema delta."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
import math
import re
import struct
import sys
from xml.etree import ElementTree

import capstone
import pefile
import fm27_config as cfg
import w2_01_fm27_reader as wire
import w3_03_named_export as named
import w6_03_bindings as b

WORK, OUT = b.WORK, b.WORK / 'out'
IDA = WORK / 'ida'
BASELINE = cfg.SCRATCH_DIR / 'w5_01_league6_wire' / 'out' / 'league6_wire_schema.json'
DELTA = OUT / 'ntc_nation_l3_delta.json'
FIXTURES = {110: ('China PR', 2000169488, 1291, 1408975000),
            765: ('England', 2000169621, 1040, 57690300)}


class Invalid(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise Invalid(message)


def load(path):
    return json.loads(path.read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rel(path):
    return path.relative_to(cfg.ROOT).as_posix()


def dump(doc):
    return json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False)+'\n'


def save(path, text):
    temp = path.with_suffix('.tmp')
    temp.write_text(text, encoding='utf8', newline='\n')
    temp.replace(path)


@lru_cache(None)
def corpus(fn):
    source = IDA / f'{fn:x}.c'
    coord = load(source.with_suffix('.json'))
    return source, source.read_text(encoding='utf8').splitlines(), coord


class Proof:
    def __init__(self, baseline):
        self.editor = pefile.PE(str(cfg.EDITOR_EXE), fast_load=True)
        self.image_base = self.editor.OPTIONAL_HEADER.ImageBase
        self.digest = sha(self.editor.__data__)
        need(self.digest == baseline['editor_sha256'] and baseline['binary'] == cfg.EDITOR_EXE.name,
             'W5 editor fingerprint mismatch')
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.cs.detail = True
        self.vtables = load(IDA/'vtables.json')
        for name, slots in {'NATIONAL_TEAM_CONTAINER':{1:0x140AE0840,2:0x140ADCD50,17:b.NTC,18:0x140AD9070,19:0x140AD9660},
                            'NATION':{1:0x140AC09E0,2:0x140AC2910,17:b.NAT,18:0x140ABF5A0,19:0x140ABFC10},
                            'TEAM_CONTAINER':{2:0x140A8AB50,17:b.BASE},
                            'FUTURE_REGEN':{0:0x1407DE5D0,1:0x140F31E40}}.items():
            # TEAM_CONTAINER has multiple vtables for inherited classes; use the zero-adjustment owner.
            vt = next(x for x in self.vtables[name] if x['this_adjustment']==0)
            for slot, va in slots.items():
                actual, = struct.unpack('<Q',self.blob(vt['vtable_va']+8*slot,8))
                need(vt['slots'][slot] == actual == va, f'{name} slot[{slot}] mismatch')
        self.editor.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXCEPTION']])
        self.ends = {self.image_base+x.struct.BeginAddress:self.image_base+x.struct.EndAddress
                     for x in self.editor.DIRECTORY_ENTRY_EXCEPTION}

    def blob(self, va, width):
        return self.editor.get_data(va-self.image_base,width)

    @lru_cache(None)
    def cite(self, spec):
        fn, lo, hi, needle = spec
        path, rows, coord = corpus(fn)
        need(0 < lo <= hi <= len(rows), f'{path.name}: invalid citation {lo}–{hi}')
        hits = [i for i in range(lo, hi+1) if needle in rows[i-1]]
        need(hits, f'{path.name}:{lo}–{hi} does not contain {needle!r}')
        return dict(function_va=hex(fn), source=rel(path), search_lines=[lo,hi],
                    anchors=[dict(line=i,text=rows[i-1].strip(),machine_vas=coord.get(str(i),[])) for i in hits])

    @lru_cache(None)
    def compare(self, fn, code):
        imm = int.from_bytes(code.encode('ascii'),'big')
        source, rows, coords = corpus(fn)
        matches = []
        for i,line in enumerate(rows,1):
            for tok in re.findall(r'(?:case\s+|[!=]=\s*)(0x[0-9a-fA-F]+|\d+)\b',line):
                if int(tok,0)==imm:
                    matches.append(dict(line=i,text=line.strip(),ctree_vas=coords.get(str(i),[])))
                    break
        # Even when the compiler rebases a switch index, the cited case and the
        # case block are pinned by the original ctree locations. Never invent a cmp VA.
        need(matches,f'{source.name}: no scoped selection of {code}')
        exact = []
        end = self.ends.get(fn)
        if end:
            for ins in self.cs.disasm(self.blob(fn,end-fn),fn):
                if any(op.type==capstone.CS_OP_IMM and op.imm==imm for op in ins.operands):
                    exact.append(dict(va=hex(ins.address),asm=f'{ins.mnemonic} {ins.op_str}',bytes=ins.bytes.hex()))
        branches = []
        for m in matches:
            for i in range(m['line'],min(len(rows),m['line']+4)+1):
                if vas := coords.get(str(i)):
                    branches.extend(vas)
                    break
        need(exact or branches,f'{source.name}: no machine coordinate for {code}')
        return dict(function_va=hex(fn),fourcc=code,source=rel(source),selection=matches,
                    machine_immediates=exact,case_block_vas=list(dict.fromkeys(branches)))

    @lru_cache(None)
    def call(self, fn, ret, va):
        rn, pc = int(ret,16), int(va,16)
        data = self.blob(pc,rn-pc)
        ins = next(self.cs.disasm(data,pc,1),None)
        need(ins and ins.mnemonic=='call' and pc+ins.size==rn, f'{ret}: invalid reader instruction')
        return dict(function_va=fn,va=va,return_va=ret,asm=f'{ins.mnemonic} {ins.op_str}',bytes=data.hex())

    def reader(self, col):
        seen = {}
        for observation in col['evidence']:
            for p in observation['parts']:
                s = p['reader']
                if not s.get('insn_va') or not s.get('va'):
                    continue
                sig = (p['caller'], p['read_slice_off'], p['n'])
                if sig in seen:
                    continue
                read = self.call(s['va'],p['caller'],s['insn_va'])
                if (IDA/f'{int(s["va"],16):x}.c').is_file() and s.get('line') and s.get('text'):
                    # W5 line numbering need not equal this export's numbering.
                    hits = [i for i,t in enumerate(corpus(int(s['va'],16))[1],1)
                            if t.strip() == s['text'].strip()]
                else:
                    hits = []
                seen[sig] = dict(**read, trace_line=s.get('line'),trace_source=s.get('source'),
                                 trace_text=s.get('text'),local_lines=hits,slice_offset=p['read_slice_off'],width=p['n'])
        return list(seen.values())


def canonical(tid, path, side):
    if side=='server':
        return path
    flag,index,*tail = path.split('/')
    return '/'.join((flag,str(b.MIRROR[tid][int(index)]),*tail))


def signatures(col):
    return {(p['caller'], p['n'], p['read_slice_off']) for ev in col['evidence'] for p in ev['parts']}


def storage_hint(col):
    for ev in col['evidence']:
        for p in ev['parts']:
            if p['mem_off'] is not None:
                return col['row_class']+'+'+p['mem_off']
    return None


def describe_gap(tid,path,col):
    lane = int(path.split('/')[1])
    if tid==9:
        if lane in (42,43):
            return '两路 FUTURE_REGEN 构造和按版本读入已定位；尚无 4CC 或可穷尽的属性转接反证。', [b.REGEN,b.CP,b.CG,0x140F31E40]
        if lane==19 or lane==18:
            return '持久化环形/队列槽，尚未证同一 receiver 的属性处理器。', [0x140AD88A0,b.NTC,b.CP]
        if lane==20:
            return '+400 向量按尾部索引分发；一个 wire 路径覆盖多个私有码，不强塞单 4CC。', [b.NTC,b.CP,b.CG]
        if lane in (46,47,48,49,52):
            return '复杂可选结构的读入已定位，但未证对应属性及子项；空分支不作为负证据。', [b.NTC,b.CP]
        if lane in (53,61,108,109,110,111,112,113,114,115,116):
            return '容器引用或组合载荷；已检查 NTC/TEAM_CONTAINER 分发，未证整列 4CC。', [b.NTC,b.BASE,b.CP,0x140A8AB50]
        return '已定位 wire 或成员，缺少同 owner、同 lane 的可核验属性链。', [b.NTC,b.CP,b.CG]
    if lane==16:
        return '税则尾 WORD 在 eytr 分支写入 +22；FM27 schema 未给该私有码语义，暂保留 held。', [0x1414B9E20,0x1414BA9F0]
    if lane==18:
        return 'NATION+120 持久化列表；没有证明绑定现有 4CC 的元素分发。', [0x140ACD110,0x140AEE7A0,b.NP]
    if lane in (*range(4,16),26,*range(32,44),*range(44,55)):
        return '统计/地理/名称派生数据的具体含义未由同对象属性链证明；不按数值范围命名。', [b.NAT,b.NP,b.NG,0x140ABF5A0]
    return '已定位 reader 分支，但没有唯一的属性 4CC 或可靠的无 4CC 反证。', [b.NAT,b.NP,b.NG]


def apply_partial(proof, tid, path, field):
    ev = field['evidence']
    if tid==9 and path in ('0/109','0/115/*/1','0/45/*/3'):
        if path=='0/109':
            specs = [('PLgn',b.BASE,0x140A8AB50,0xff00,8,'Player Gender','球员性别',
                      b.loc(b.BASE,220,231,'a1 + 185'),b.loc(0x140A8AB50,335,352,'*v13 = v12'))]
        elif path=='0/115/*/1':
            specs = [('leve',b.BASE,0x140FDECA0,0xff00000000,32,'Level','宿敌程度',
                      b.loc(b.BASE,941,946,'v124 + v122 - 8'),b.loc(0x140FDECA0,119,132,'a1 + 12'))]
        else:
            specs = [('side',b.NTC,b.CP,0x07,0,'Side','惯用侧',
                      b.loc(b.NTC,1586,1595,'v160 + 11'),b.loc(b.CP,3277,3281,'a1: *v272')),
                     ('perm',b.NTC,b.CP,0x08,3,'Permanent','永久',
                      b.loc(b.NTC,1586,1595,'v160 + 11'),b.loc(b.CP,3306,3312,'0xF7'))]
        ev['partial_bindings'] = [dict(fourcc=code,reader_va=hex(r),handler_va=hex(fn),mask=hex(mask),
                                       shift=shift,english_name=en,chinese_name=zh,reader=proof.cite(rs),
                                       dispatch=proof.compare(fn,code),handler=proof.cite(ps))
                                  for code,r,fn,mask,shift,en,zh,rs,ps in specs]
        ev['residual_mask'] = hex(((1<<(8*field['wire_width']))-1)^sum(x[3] for x in specs))


def columns(base, schema, diffs, proof):
    rules = b.rules()
    fields = []
    for key,(total,named0,internal0,held0) in b.TABLES.items():
        side,t = key.split('/')
        tid=int(t)
        table=base[key]['columns']
        counts=Counter(c['status'] for c in table.values())
        need((len(table),counts['named'],counts['internal_persisted'],counts['held'])==(total,named0,internal0,held0),
             f'{key} baseline changed')
        server=base[f'server/{tid}']['columns']
        for path,col in table.items():
            peer=canonical(tid,path,side)
            src = server[peer]
            if side=='client':
                need((col['wire_kind'],col['width'],col['signed_control'],signatures(col))==
                     (src['wire_kind'],src['width'],src['signed_control'],signatures(src)),f'{key}/{path} reader mirror')
            if col['status']!='held':
                continue
            calls=proof.reader(col)
            rva=calls[0]['function_va'] if calls else col['reader_slot_va']
            ev=dict(archive_reads=calls,reader_slot_va=col['reader_slot_va'],w5_reason=col['held_reason'],
                    observed_in_w5=bool(col['evidence']))
            d=dict(table=key,path=path,status='held',fourcc=None,english_name=None,chinese_name=None,
                   value_type=f'{col["wire_kind"]}:{col["width"]}',wire_kind=col['wire_kind'],wire_width=col['width'],
                   reader_va=rva,handler_va=None,storage_path=storage_hint(col),evidence=ev,sample_values=[])
            if side=='client':
                ev['server_mirror_path']=peer
            if rule := rules[tid].get(peer):
                code=rule['fourcc']
                hit=schema.get(code,{})
                label=rule['english_name'] or hit.get('name')
                need(label,f'{key}/{path}: missing label {code}')
                h=rule['handler_va']
                d.update(status='named',fourcc=code,english_name=label,chinese_name=rule['chinese_name'],
                         value_type=rule['value_type'],storage_path=rule['storage_path'],handler_va=hex(h),
                         parent_fourcc=rule['parent_fourcc'],wire_role=rule['wire_role'])
                if rule['reference'] is not None:
                    d['reference_table']=f'server/{rule["reference"]}'
                if code=='nati' and rule['parent_fourcc']=='Nrvn':
                    d['wire_guard']={'sibling_path':'0/115/*/1','byte_2':2,'byte_3':6}
                if spec := rule['static_read']:
                    need(not calls, f'{key}/{path}: dormant branch now has W5 data')
                    ev['static_read']=proof.cite(spec)
                    d['reader_va']=hex(spec[0])
                else:
                    need(calls,f'{key}/{path}: named row lacks read witness')
                ev.update(conclusion=rule['notes'],binding=proof.compare(h,code),
                          chain=[proof.cite(s) for s in rule['chain']],
                          fm27_schema=hit or None,fm24_comparison=diffs.get(code))
                if src['status']=='named':
                    need(src['fourcc']==code and signatures(src), f'{key}/{path} disagrees with W5 server')
                    ev['w5_server_binding']={k:src[k] for k in ('fourcc','prop_handler','mem_off','component')}
                if code in ('CNPN','Ncpi','Npop'):
                    ev['read_only_binding']=True
                if code in ('Ncpi','Npop'):
                    ev['label_source']={'Ncpi':'FM24 scripts/t22_nation_capital.py (commented Ncpi record)',
                                        'Npop':'FM24 scripts/t140_fm24_roundtrip.py (raw population)'}[code]
            elif rec := b.DORMANT_TAGS.get((tid,peer)):
                spec,writer,line,addr,val,owner=rec
                need(not calls and proof.blob(addr,1)==bytes([val]),f'{key}/{path}: dormant tag changed')
                d.update(status='internal_persisted_field',value_type='version_u8',reader_va=hex(spec[0]),
                         storage_path=f'{owner} serialized tag (no receiver member)')
                ev.update(static_read=proof.cite(spec),negative_evidence='Reader discards the temporary tag; writer uses a fixed byte. Branch not exercised in either official payload.',
                          writer_constant=dict(va=hex(addr),value=val,writer=proof.cite(b.loc(writer,line,line,f'{addr:X}'))))
            elif rec := b.INTERNAL.get((tid,peer)):
                fn,writer,line,addr,val,owner=rec
                need(calls and rva==hex(fn), f'{key}/{path}: missing version read')
                d.update(status='internal_persisted_field',value_type='version_u8',storage_path=f'{owner} serialized tag (no receiver member)')
                ev['negative_evidence']='Tag is consumed only by the archive reader, never becomes a receiver member or goes to the property chain.'
                if fn==b.REGEN:
                    ev['tag_use']=[proof.cite(b.loc(fn,lo,hi,f'v62 >= {ver}u'))
                                   for lo,hi,ver in ((99,102,2),(269,272,5),(317,320,3),(323,326,4),(329,332,6))]
                if writer:
                    need(proof.blob(addr,1)==bytes([val]),f'{owner} writer constant changed')
                    ev['writer_constant']=dict(va=hex(addr),value=val,
                        writer=proof.cite(b.loc(writer,line,line,f'{addr:X}')))
                else:
                    ev['tag_use']=proof.cite(b.loc(fn,51,61,'v18 >= 2u'))
            else:
                why,blockers=describe_gap(tid,peer,col)
                d['blocking_vas']=list(dict.fromkeys([rva,*col.get('blocking_vas',[]),*(hex(x) for x in blockers)]))
                ev['conclusion']=why
                if tid==9 and peer.startswith(('0/42','0/43')):
                    head,*tail=peer.split('/')[1:]
                    outer=1480 if head=='42' else 1488
                    d['storage_path']=f'NTC+{outer:#x} → FUTURE_REGEN*'
                    if tail:
                        sub='/'.join(tail[1:])
                        if sub in b.REGEN_OFFSETS:
                            d['storage_path']+=f' → FUTURE_REGEN+{b.REGEN_OFFSETS[sub]:#x}'
                        elif sub.startswith('0/1/1/*/'):
                            index=int(sub.rsplit('/',1)[1])
                            d['storage_path']+=(' → wire-only nested tag' if index==0 else f' → +0x8 / stride 8 +{(0,0,4)[index]}')
                    ev['regen_route']=proof.cite(b.loc(b.NTC,1073 if head=='42' else 1111,1092 if head=='42' else 1130,'sub_140F31610'))
                    if not calls and tail:
                        d['reader_va']=hex(b.REGEN)
                if tid==10 and peer=='0/16/*/10':
                    ev['verified_private_binding']=proof.compare(0x1414BA9F0,'eytr')
                    d.update(storage_path='NATION+0x60 → stride 0x18 / element+0x16', value_type='i16')
                apply_partial(proof,tid,peer,d)
            fields.append(d)
    need(len(fields)==368, 'W5 held inventory not fully represented')
    return fields


def decode_value(value, raw, field):
    typ=field['value_type']
    if typ=='f32':
        number,=struct.unpack('<f',raw)
        return number if math.isfinite(number) else raw.hex()
    if typ in ('i8','i16','i32','enum_i8','enum_i16','person_ref_i32'):
        return int.from_bytes(raw,'little',signed=True)
    if typ.endswith('uid32'):
        v=int.from_bytes(raw,'little')
        return None if v==0xffffffff else v
    if typ=='fmdate32':
        return {'year':value>>16,'day_of_year':value&511,'month_lane':(value>>9)&127}
    if typ.startswith('ordinal'):
        return None if value in (0xffffffff,0xffffffffffffffff) else value
    return value


def real_samples(base, fields):
    by_key=defaultdict(dict)
    for f in fields:
        by_key[f['table']][f['path']]=f
    arcs={side:wire.FM27Archive(side) for side in ('server','client')}
    domains={}
    for tid in {int(f['reference_table'].split('/')[1]) for f in fields if f.get('reference_table')}:
        arc=arcs['server']
        state={}
        domains[tid]={r['ordinal']:r['uid'] for r in wire._walk(arc,tid,arc.payload(tid),state,False,True)}
        need(state['diff']==0 and state['footer_closed'], f'reference table {tid}: footer')
    lang=named.FmfArchive('lang')
    labels={tid:named.english(lang,tid) for tid in (2,9,21)}
    labels[10]=labels[9]  # lang member types use 9 for geography, numbered table is 10.
    uids=set(FIXTURES)|{d[1] for d in FIXTURES.values()}
    all_cells, ids, anchors, aggregates = {}, {}, {}, {}
    for key in b.TABLES:
        side,s=key.split('/')
        tid=int(s)
        arc=arcs[side]
        payload=arc.payload(tid)
        digest=sha(payload)
        need(digest==base[key]['payload_sha256'],f'{key}: W5 payload differs')
        ops, st=named.grammar(side,tid),{}
        cells, lookup, showcase={}, {}, {}
        counts=defaultdict(Counter)
        shown=defaultdict(Counter)
        for row in wire._walk(arc,tid,payload,st,False,True):
            uid,ord_,flag=row['uid'],row['ordinal'],row['flag']
            need(uid not in lookup,f'{key}/{uid}: duplicate identity')
            lookup[uid]=ord_
            cols=list(named.read_columns(ops[flag],flag,payload,row))
            raw_cells={occ:(payload[off:off+size],v) for _,occ,off,size,v in cols}
            need(len(raw_cells)==len(cols), f'{key}/{uid}: non-unique column occurrence')
            if uid in uids:
                nation=uid if uid in FIXTURES else next(k for k,d in FIXTURES.items() if d[1]==uid)
                showcase[uid]=dict(uid=uid,ordinal=ord_,flag=flag,name=labels[9][nation][0],cells={})
                need(showcase[uid]['name']==FIXTURES[nation][0], f'{key}/{uid}: English lang archive disagrees')
            for path,occ,off,size,v in cols:
                current=base[key]['columns'][path]
                raw=payload[off:off+size]
                need(size==current['width'] or current['wire_kind']=='string',f'{key}/{path}: width differs')
                if side=='server' or int(path.split('/')[1]) in b.MIRROR[tid]:
                    cells[uid,canonical(tid,occ,side)]=raw
                if uid in showcase and path.count('/')==1:
                    showcase[uid]['cells'][canonical(tid,path,side)]=v
                if (f:=by_key[key].get(path)) is None:
                    continue
                sx=counts[path]
                sx['occurrences']+=1
                if f.get('wire_guard'):
                    tail=raw_cells[occ[:-1]+'1'][0]
                    need(tail[2:4]==bytes((2,6)) and v <= 0xffffffff, f'{key}/{path}: Nrvn kind or ordinal guard')
                value=decode_value(v,raw,f)
                target=None
                if f.get('reference_table') and value is not None:
                    rt=int(f['reference_table'].split('/')[1])
                    target=domains[rt].get(value)
                    sx['live_reference']+=1
                    sx['reference_resolved']+=target is not None
                if f.get('wire_role')=='presence' and f['fourcc']=='NCro':
                    sx[f'presence_{v}']+=1
                if f['value_type']=='version_u8':
                    sx[f'version_{value}']+=1
                    const=f['evidence'].get('writer_constant')
                    need(not const or const['value']==value,f'{key}/{path}: unexpected serialized version')
                shard=uid if uid in uids else 'other'
                if shown[path][shard] >= 2:
                    continue
                shown[path][shard]+=1
                reference=None
                if target is not None:
                    text=labels.get(rt,{}).get(target)
                    reference=dict(ordinal=value,uid=target,name=text[0] if text else None)
                item=dict(uid=uid,ordinal=ord_,occurrence=occ,member_offset=off,
                          row_offset=off-row['offset'],wire_hex=raw.hex(),value=value)
                snippets=f['evidence'].get('partial_bindings')
                if snippets:
                    item['partial_values']={p['fourcc']:(v&int(p['mask'],16))>>p['shift'] for p in snippets}
                if reference:
                    item['reference']=reference
                f['sample_values'].append(item)
        need(st['footer_closed'] and st['diff']==0 and st['rows_decoded']==base[key]['rows'],f'{key}: footer/rows')
        expected=uids if tid==9 else set(FIXTURES)
        need(set(showcase)==expected,f'{key}: showcase identities missing')
        for p,f in by_key[key].items():
            x=counts[p]
            f['sample_values'].sort(key=lambda item:(item['uid'] not in uids,item['uid'],item['member_offset']))
            f['l2_profile']=dict(occurrences=0)|dict(x)
            if f.get('reference_table'):
                need(x['live_reference']==x['reference_resolved'], f'{key}/{p} reference mismatch')
            if f['fourcc'] in ('NTCn','Ncpi','Nnsi'):
                need(x['live_reference']>0,f'{key}/{p} requires live reference witness')
            if f['status'] in ('named','internal_persisted_field'):
                need(bool(x['occurrences']) != ('static_read' in f['evidence']),
                     f'{key}/{p} must have either real reads or an explicitly dormant branch')
        all_cells[key], ids[key], anchors[key] = cells, lookup, showcase
        aggregates[key]=dict(rows=st['rows_decoded'],footer_diff=st['diff'],payload_sha256=digest,footer_offset=st['footer_off'])

    comparisons={}
    for tid in (9,10):
        k,k2=f'client/{tid}',f'server/{tid}'
        need(ids[k]==ids[k2],f'{tid} archives have different identity ordinals')
        acc=defaultdict(Counter)
        published={str(i) for i in b.MIRROR[tid].values()}
        left,right=all_cells[k],{(uid,occ):raw for (uid,occ),raw in all_cells[k2].items() if occ.split('/')[1] in published}
        for index in left.keys() | right.keys():
            lane=index[1].split('/')[1]
            state=('absent_on_server' if index not in right else 'absent_on_client' if index not in left
                   else 'equal' if left[index]==right[index] else 'different')
            acc[lane][state]+=1
        comparisons[k]={f'0/{v}':dict(sorted(acc[str(v)].items())) for v in sorted(b.MIRROR[tid].values())}
        need(all(set(row)=={'equal'} for row in comparisons[k].values()), f'{k}: published mirror bytes differ')
    for side in ('server','client'):
        cells=all_cells[f'{side}/9']
        ntc_owners=[int.from_bytes(cells[uid,'0/61'],'little') for uid in ids[f'{side}/9']]
        need(Counter(ntc_owners)==Counter({n:2 for n in ids[f'{side}/10'].values()}),f'{side} NTC ownership not 2:1')
        for uid,(name,women,capital,pop) in FIXTURES.items():
            nat=anchors[f'{side}/10'][uid]
            need(nat['cells']['0/22']==capital, f'{side}/{name}: capital ordinal check')
            if side=='server':
                need(nat['cells']['0/39']==pop,f'{side}/{name}: population check')
            for owner,gender in ((uid,0),(women,1)):
                ntc=anchors[f'{side}/9'][owner]
                need(ntc['cells']['0/61']==nat['ordinal'] and ntc['cells']['0/109']>>8==gender,
                     f'{side}/{owner}: NTC/NATION or gender byte check')
    youth={str(uid):[anchors['server/9'][i]['cells']['0/73'] for i in (uid,details[1])]
           for uid,details in FIXTURES.items()}
    for uid,expected in ((110,[60,106]),(765,[135,161])):
        need(youth[str(uid)]==expected,f'NTC/{uid}: youth rating showcase')
    tax_counts={str(uid):anchors['server/10'][uid]['cells']['0/16'] for uid in FIXTURES}
    return dict(archives=aggregates,shared_reader_occurrence_comparisons=comparisons,youth_rating=youth,tax_rule_counts=tax_counts,
                anchors={k:[dict(uid=v['uid'],ordinal=v['ordinal'],flag=v['flag'],name=v['name']) for v in x.values()]
                         for k,x in anchors.items()},ntc_links_per_nation_per_archive=2)


def build_result():
    raw=load(BASELINE)
    need(raw['db_version']==cfg.DB_VERSION==4000 and raw['L4']==0,'baseline version or L4 mismatch')
    scope=raw['tables']
    schema=load(cfg.FM27_SCHEMA_INDEX)['fields']
    d=load(cfg.FM27_VS_FM24_FIELDS)
    diffs={r['code']:r for k in ('same_code_same_type','same_code_type_changed') for r in d[k]}
    moved=next(x['field_count'] for x in d['entity_move_summary'] if
               x['from']=='nation.xml' and x['to']=='national team container.xml')
    ntc_xml=cfg.SCRATCH_DIR/'ext3_deep_closure/work/xml/editor__format__database__national_team_container.xml'
    root=ElementTree.parse(ntc_xml)
    cnpn=[r for r in root.iter('record') if r.find("flags[@id='field'][@value='CNPN']") is not None]
    need(len(cnpn)==1 and cnpn[0].find("string[@id='name']").attrib['value']=='Number Of Players With Nationality' and
         cnpn[0].find("boolean[@id='is_read_only']").attrib['value']=='true', 'CNPN scoped XML changed')
    proof=Proof(raw)
    fs=columns(scope,schema,diffs,proof)
    l2=real_samples(scope,fs)
    coverage={}
    for key,(total,n0,i0,h0) in b.TABLES.items():
        x=Counter(f['status'] for f in fs if f['table']==key)
        need(sum(x.values())==h0,f'{key}: delta conservation')
        coverage[key]=dict(total=total,before=dict(named=n0,internal=i0,held=h0),
            after=dict(named=n0+x['named'],internal=i0+x['internal_persisted_field'],held=x['held']),
            newly_named=x['named'],newly_internal=x['internal_persisted_field'],
            static_only_paths=sum('static_read' in f['evidence'] for f in fs if f['table']==key))
    fr=proof.vtables['FUTURE_REGEN'][0]
    refs=load(IDA/'references.json')[hex(b.REGEN)]
    need({x['va'] for x in refs if x['function']}=={'0x140ad55f8','0x140ad56d0'},'FUTURE_REGEN reader xrefs changed')
    pair_count=sum(p.with_suffix('.json').is_file() for p in IDA.glob('*.c'))
    return dict(task='W6-03',binary=cfg.EDITOR_EXE.name,editor_sha256=proof.digest,db_version=cfg.DB_VERSION,L4=0,
                baseline=rel(BASELINE),decompilation_pairs=pair_count,coverage=coverage,
                fm24_nation_to_ntc_same_code_move_count=moved,l2=l2,
                future_regen=dict(receiver_bytes=112,vtable_va=hex(fr['vtable_va']),reader_xrefs=refs,
                    constructor_va='0x140f30640',reader_va=hex(b.REGEN),writer_va='0x140f31130',
                    ntc_member_offsets=['0x5c8','0x5d0'],
                    element_counts=[next(f['l2_profile']['occurrences'] for f in fs if
                                         f['table']=='server/9' and f['path']==p) for p in ('0/42/*/0','0/43/*/0')]),
                columns=fs)


def report(data):
    lines=['# W6-03 — NTC / NATION L3 静态增量','',
           f"`editor.exe` SHA-256 `{data['editor_sha256']}`；DB `{data['db_version']}`；L4 = 0。",
           f"复用断点已有语料，只补导缺失 helper；当前 `{data['decompilation_pairs']}` 对 `.c` / ctree 坐标。构建与自检不打开 IDA。",'',
           '| 成员 | 总列 | 具名：前 → 后 | 内部：前 → 后 | held：前 → 后 | 实际行 / footer 差 |',
           '|---|---:|---:|---:|---:|---:|']
    for key,v in data['coverage'].items():
        before,after=v['before'],v['after']
        arc=data['l2']['archives'][key]
        hist=' | '.join(f'{before[k]} → {after[k]}' for k in ('named','internal','held'))
        lines.append(f"| `{key}` | {v['total']} | {hist} | {arc['rows']} / {arc['footer_diff']} |")
    lines += ['', '## 关键证据及限制','',
        '- `NTCn`：`0x140ad6d20` 返回点 → NTC `+0x170` → `0x140ad9070` 解析 → `0x140ae0880` getter；两个档案各验证 502 个国家引用及每个国家恰好两个容器。',
        '- NTC 财政：`0x140ad46f0` 读入三个独立的声望分档数组；`0x140adcea0` → `0x1414bdc20` → `0x140af8700` → `0x1414be7b0` 按 selector 绑定转会、周薪、赞助的 `valu`。`repu` 是索引投影，不是独立 wire 列；工资 setter 可同步写赞助数组。',
        '- `NCro` 的 presence 已绑定，502 行全为 0。count、`comp` / `crep` 以及两个常量版本字节只经静态分支证明，样本留空。',
        '- `Ntxr`：`0x140abd160` → NATION `+0x60`，`0x140ac2960` → `0x1414ba9f0`。`perc` 实为 float32；+22 的私有 `eytr` 有绑定但无已核验公开标签，仍 held。',
        '- NATION `Nefr` / `Nnfr`：读入 `+0xa8` / `+0x90`，`0x140acfea0` 按标志选同一向量，`0x1414bbc70` 绑定各引用和两个日期。',
        '- `Nftb` 是 NATION `+0x170` 的 56B `FUTURE_BOARD_TAKEOVER`，`0x1414b9b60` → `0x140ad0a90` → `0x140aeeff0`；买家、国家、最喜欢的俱乐部三项是 UID 不是 ordinal。',
        f"- NTC 的两个 112B `FUTURE_REGEN` 向量（`+0x5c8` / `+0x5d0`）共有 {data['future_regen']['element_counts']} 个真实元素。`0x140f30640` 构造、`0x140f31610` 读、`0x140f31130` 写；外层版本常量为 6；空的内层列表另有静态确认的版本常量 1。只把这些 wire 标记转为内部。两个父列表与元素成员没有完整属性路径，仍 held；两槽 vtable 本身不证明外层没有属性转接。", 
        '- 复核 `affl` 时以三组转会偏好作用域 XML 为准：是 Affiliation Frequency（枚举），不是全局同码 Affiliated Club。`CNPN` 是只读调试项。`Ncpi`、`Npop` 是私有 getter，不声明可编辑。',
        '- `Nrvn` 的 `nati` 仅对 element `+11=6`、`+10=2` 分支成立；验证本版所有实存元素。相邻 8B 的 `leve`、Famous Players 的 `side` / `perm` 与共用 u16 的 `PLgn` 仅闭合部分位，整列不计为具名。',
        f"- FM24 → FM27 schema diff 发布的 nation.xml → national team container.xml 同码迁移计数为 {data['fm24_nation_to_ntc_same_code_move_count']}；只作版本旁证，不能用于填猜 code。",'',
        '## L2：真实底库样本','',
        '| 国家 | NATION UID / ordinal | 女子 NTC UID / ordinal | 首都 ordinal（两档） | 人口（server） | 税则数（server） | 青训评分：男 / 女 |',
        '|---|---|---|---:|---:|---:|---:|']
    anchors={k:{r['uid']:r for r in v} for k,v in data['l2']['anchors'].items()}
    fields={(f['table'],f['path']):f for f in data['columns']}
    for uid,(name,other,cap,pop) in FIXTURES.items():
        n=anchors['server/10'][uid]
        nts=anchors['server/9'][other]
        capital=next(z for z in fields['server/10','0/22']['sample_values'] if z['uid']==uid)
        c=capital['reference']
        # Independent observed byte values from the real archive, not schema defaults.
        youth=data['l2']['youth_rating'][str(uid)]
        tax=data['l2']['tax_rule_counts'][str(uid)]
        lines.append(f"| {name} | {uid} / {n['ordinal']} | {other} / {nts['ordinal']} | {cap} ({c['name']}, UID {c['uid']}) | {pop} | {tax} | {youth[0]} / {youth[1]} |")
    mirror={k:sum(v['equal'] for v in rows.values()) for k,rows in data['l2']['shared_reader_occurrence_comparisons'].items()}
    dormant=sum(c['static_only_paths'] for c in data['coverage'].values())
    lines += ['', f"按 UID 与元素位置逐字节比较：`client/9` {mirror['client/9']} 个、`client/10` {mirror['client/10']} 个已发布 occurrence，与各自 server 公共分支完全相同。仅出现在 server 的字段不纳入比较。共 {dormant} 列仅有静态证明，无真实样本。",'',
              '## 剩余 held 与阻塞 VA','',
              '逐 path 的精确 reader 调用点、已证存储、部分位及 `blocking_vas` 均在 JSON。下表按顶层 wire 分组；不省略无实测的分支。','']
    for key in b.TABLES:
        lines += [f'### `{key}`','', '| 顶层 path | held 列数 | 主要阻塞 VA |', '|---|---:|---|']
        groups=defaultdict(list)
        for f in data['columns']:
            if f['table']==key and f['status']=='held':
                groups['/'.join(f['path'].split('/')[:2])].append(f)
        for path,rs in groups.items():
            vas=list(dict.fromkeys(r for f in rs for r in f['blocking_vas']))
            lines.append(f"| `{path}` | {len(rs)} | {' / '.join(f'`{x}`' for x in vas)} |")
        lines.append('')
    return '\n'.join(lines)+'\n'


def main(argv=None):
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build',action='store_true',help='read real archives and emit JSON and REPORT.md')
    mode.add_argument('--selftest',action='store_true',help='independently replay and compare the emitted outputs')
    a=cli.parse_args(argv)
    try:
        data=build_result()
        encoded=dump(data)
        text=report(data)
        if a.build:
            OUT.mkdir(parents=True,exist_ok=True)
            save(DELTA,encoded)
            save(OUT/'REPORT.md',text)
        else:
            need(DELTA.read_bytes()==encoded.encode('utf8'),'emitted JSON differs from fresh evidence')
            need((OUT/'REPORT.md').read_bytes()==text.encode('utf8'),'emitted REPORT.md differs from fresh evidence')
        cov=data['coverage']
        print(f"PASS {'build' if a.build else 'selftest'}: {len(data['columns'])} W5-held paths; "
              f"{sum(v['newly_named'] for v in cov.values())} named, {sum(v['newly_internal'] for v in cov.values())} internal, "
              f"{sum(v['after']['held'] for v in cov.values())} held; footer diff=0; L4=0")
        return 0
    except (Invalid,wire.WireError,named.ValidationError) as exc:
        print(f'Validation failed: {exc}',file=sys.stderr)
        return 1
    except (OSError,ValueError,KeyError,IndexError,TypeError,struct.error,pefile.PEFormatError,capstone.CsError) as exc:
        print(f'Fatal: {exc}',file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
