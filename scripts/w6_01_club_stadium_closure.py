#!/usr/bin/env python3
"""Build and audit W6-01's callsite-scoped CLUB/STADIUM L3 delta from the real FM27 archives."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
import hashlib
import json
import math
import re
import struct
import sys

import capstone
import pefile
import fm27_config as cfg
import w2_01_fm27_reader as wire
import w3_03_named_export as named
import w6_01_bindings as bind
import w6_01_ida as ida

WORK, OUT = ida.WORK, ida.OUT
W5 = cfg.SCRATCH_DIR / 'w5_01_league6_wire'
EXT = cfg.SCRATCH_DIR / 'ext2_l3_semantics' / 'out' / 'ida' / 'funcs'
BASE = W5 / 'out' / 'league6_wire_schema.json'
STATIC = OUT / 'static'
TABLES = {'server/3':(131,30,101), 'client/3':(21,12,9), 'server/21':(78,68,10), 'client/21':(8,5,3)}
CLUBS = {602:'Arsenal',680:'Manchester United',1708:'Barcelona'}
STADIUMS = {680:'Old Trafford'}
SHOW = {3:CLUBS, 21:STADIUMS}
MIRRORS = {3:{**bind.CLUB_CLIENT,**bind.CLUB_CLIENT12},21:bind.STAD_CLIENT}
SCOPED_XML = cfg.SCRATCH_DIR/'ext3_deep_closure/work/xml/editor__format__database__club.xml'


class Invalid(Exception):
    pass


def require(ok, message):
    if not ok:
        raise Invalid(message)


def load(path):
    return json.loads(path.read_bytes())


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def save(path, text):
    temp = path.with_suffix(path.suffix+'.tmp')
    temp.write_text(text, encoding='utf8', newline='\n')
    temp.replace(path)


@lru_cache(None)
def lines(fn, prior=''):
    if prior == 'reader':
        source = W5/'ida'/'funcs'/f'{fn:x}.c'
    elif prior == 'property':
        source = EXT/f'{fn:x}.c'
    else:
        source = STATIC/f'{fn:x}.c'
    return source, source.read_text(encoding='utf8').splitlines()


class Proof:
    def __init__(self, baseline):
        self.baseline = baseline
        self.image = pefile.PE(str(cfg.EDITOR_EXE), fast_load=True)
        self.base = self.image.OPTIONAL_HEADER.ImageBase
        self.digest = sha(self.image.__data__)
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.cs.detail = True
        self.manifest = load(STATIC/'manifest.json')
        self.calls = load(W5/'reader_lines.json')
        require(self.digest == baseline['editor_sha256'] == self.manifest['sha256'], 'editor fingerprint mismatch')
        for name, expect in {'CLUB_FINANCE_BASE':{2:bind.FG,3:bind.FP,4:bind.FIN},
                             'CLUB':{2:bind.CP,17:bind.CLUB},'LEAGUE_BODY_CLUB':{2:bind.CP,17:0x140F8B760},
                             'STADIUM':{2:bind.SP,17:bind.STAD},'TEAM_CONTAINER':{2:bind.TP,17:bind.CONT}}.items():
            v = self.manifest['vtables'][name]
            base = int(v['vtable_va'],16)
            for slot, va in expect.items():
                require(int(v['slots'][str(slot)],16) == va == struct.unpack('<Q',self.blob(base+slot*8,8))[0],
                        f'{name} vtable slot {slot} changed')
        for name,expect in {'CLUB_FINANCE':{3:0x1411608B0,4:0x14115B190}}.items():
            v = self.manifest['vtables'][name]
            for slot, va in expect.items():
                require(int(v['slots'][str(slot)],16)==va==struct.unpack('<Q', self.blob(int(v['vtable_va'],16)+slot*8,8))[0],
                        f'{name} vtable slot {slot} changed')

    def blob(self, va, size):
        return self.image.get_data(va-self.base,size)

    @lru_cache(None)
    def dis(self, fn):
        return load(STATIC/f'{fn:x}.asm.json')

    @lru_cache(None)
    def cite(self, fn, first, last=None, prior=''):
        last = first if last is None else last
        source, text = lines(fn,prior)
        require(1 <= first <= last <= len(text), f'invalid pseudocode citation {fn:#x}:{first}-{last}')
        return dict(va=hex(fn), source=source.relative_to(cfg.ROOT).as_posix(), lines=[first,last],
                    excerpt=[s.strip() for s in text[first-1:last] if s.strip()])

    @lru_cache(None)
    def insn(self, fn, va):
        rec = self.dis(fn)[hex(va)]
        raw = bytes.fromhex(rec['bytes'])
        require(raw == self.blob(va,len(raw)), f'IDB instruction differs from PE {va:#x}')
        ins = next(self.cs.disasm(raw,va),None)
        require(ins is not None and ins.size==len(raw),f'bad instruction {va:#x}')
        return dict(va=hex(va), bytes=raw.hex(), asm=ins.mnemonic+' '+ins.op_str,
                    length=ins.size, dests=rec['dests'])

    @lru_cache(None)
    def recall(self, ret, fn):
        item = self.calls.get(hex(ret),{})
        if item.get('insn_va'):
            va = int(item['insn_va'],16)
        else:
            candidates = [int(addr,16) for addr,r in self.dis(fn).items()
                          if int(addr,16)+len(r['bytes'])//2==ret and r['asm'].strip().startswith('call')]
            require(len(candidates)==1, f'{fn:#x} cannot locate predecessor of {ret:#x}')
            va = candidates[0]
        ins = self.insn(fn,va)
        require(va+ins['length']==ret and ins['asm'].startswith('call '),f'not reader call {ret:#x}')
        return dict(**ins, function_va=hex(fn), return_va=hex(ret))

    @lru_cache(None)
    def case_vas(self, fn, code):
        key = int.from_bytes(code.encode('ascii'),'big')
        blob = key.to_bytes(4,'little')
        hits = []
        for ea,rec in self.dis(fn).items():
            if blob.hex() not in rec['bytes']:
                continue
            ins = next(self.cs.disasm(bytes.fromhex(rec['bytes']),int(ea,16)),None)
            if ins and any(op.type==capstone.CS_OP_IMM and op.imm==key for op in ins.operands):
                hits.append(self.insn(fn,int(ea,16)))
        return hits

    def cite_range(self, fn, nums, role):
        if not nums:
            return None
        prior = 'reader' if role=='reader' else 'property'
        if not (W5/'ida'/'funcs'/f'{fn:x}.c' if prior=='reader' else EXT/f'{fn:x}.c').is_file():
            prior = ''
        if len(nums)==1:
            return self.cite(fn,nums[0],prior=prior)
        return self.cite(fn,min(nums),max(nums),prior)

    def handlers(self, r):
        fn, code = r['handler'], r.get('fourcc') or r.get('verified_private_fourcc')
        if not fn:
            return None
        where = dict(function_va=hex(fn), machine_4cc_immediates=self.case_vas(fn,code) if code else [],
                     pseudocode=self.cite_range(fn,r.get('plines',()),'handler'))
        if code:
            require(where['pseudocode'] is not None,'uncited scoped 4CC '+code)
        return where

    def prove(self, r, col, key, path, peer):
        rs, fn = r['returns'], r['reader']
        seen = {int(a['caller'],16) for e in col['evidence'] for a in e['parts']}
        check = r.get('observed_returns',rs)
        require(not seen or seen <= set(check),f'unexpected callsite {key} {path}: {seen-set(check)}')
        if not seen and r.get('status','named')=='named':
            require(peer != path and (r.get('mirror_branch',True)),f'no archive witness: {key}/{path}')
        read = [self.recall(v,fn) for v in rs]
        handler = self.handlers(r)
        outer = None
        if 'outer' in r:
            ofn, line = r['outer']
            outer = self.cite_range(ofn,(line,), 'reader')
            target = hex(fn)
            # Exact VA for selected nested paths; otherwise show all callers and cite the selected decompiled arm.
            options = [self.insn(ofn,int(ea,16)) for ea, rec in self.dis(ofn).items() if target in rec['dests']]
            if r.get('outer_call'):
                options = [i for i in options if i['va']==hex(r['outer_call'])]
                require(len(options)==1, f'{path}: missing exact parent call')
            outer['direct_calls_to_leaf'] = options
        chain = []
        for cfn,a,b in r.get('parent_chain',[]):
            chain.append(self.cite_range(cfn,(a,b),'reader' if cfn in (bind.CLUB,bind.CONT,bind.STAD) else 'handler'))
        evidence = dict(conclusion=r['detail'], wire_reader=read, reader_pseudocode=self.cite_range(fn,r['rlines'],'reader'),
                        reader_parent=outer, handler=handler, chain=chain, observed_in_w5=bool(seen))
        if r.get('getter'):
            getter = r['getter']
            evidence['getter_va']=hex(getter)
            if r.get('fourcc'):
                evidence['getter_4cc_immediates']=self.case_vas(getter,r['fourcc'])
        if 'constant' in r:
            va,value,load_va = r['constant']
            actual = self.blob(va,1)
            require(actual==bytes([value]),f'writer constant changed {va:#x}')
            evidence['writer_constant']=dict(va=hex(va),wire_hex=actual.hex(),value=value,
                                              instruction=self.insn(0x1408CC5C0,load_va))
        if not seen:
            evidence['static_mirror_of']=peer
            evidence['mirror_dispatch']=self.cite(0x140F8B760,36,37,'property') if path.startswith('12/') else None
        return evidence


def normalize(key, path):
    if key == 'server/3':
        return bind.CLUB_12.get(path,path)
    if key == 'client/3':
        return MIRRORS[3][path]
    if key == 'client/21':
        return MIRRORS[21][path]
    return path


def storage_hint(key, c):
    for e in c['evidence']:
        for p in e['parts']:
            if p.get('mem_off') is not None:
                return c['row_class']+'+'+p['mem_off']
            loc = p.get('allocation')
            routes = loc and loc.get('routes')
            if routes:
                # Allocation aliases are not proof of structural ownership.
                return {'allocation_inner':hex(loc['inner']), 'candidate_routes':routes}
    return None


def columns(base, proof):
    out = []
    for key in TABLES:
        count, before, held = TABLES[key]
        cols = base['tables'][key]['columns']
        status = Counter(c['status'] for c in cols.values())
        require((len(cols),status['named'],status['held']) == (count,before,held),f'baseline changed: {key}')
        rules = bind.CLUB0 if key.endswith('/3') else bind.STAD0
        for path,c in cols.items():
            if c['status']!='held':
                continue
            peer = normalize(key,path)
            r = rules.get(peer)
            archive, tid = key.split('/')
            srv = base['tables'][f'server/{tid}']['columns'][peer]
            current = dict(table=key,path=path,status='held',fourcc=None,english_name=None,chinese_name=None,
                           value_type=f'{c["wire_kind"]}:{c["width"]}',reader_va=None,handler_va=None,
                           reader_slot_va=c['reader_slot_va'],storage_path=storage_hint(key,c),evidence={},sample_values=[],
                           wire_width=c['width'],w5_status='held')
            if r:
                current.update({k:r[k] for k in ('fourcc','english_name','chinese_name','value_type','storage_path')})
                current.update(status=r.get('status','named'),reader_va=hex(r['reader']),
                               handler_va=hex(r['handler']) if r['handler'] else None,
                               evidence=proof.prove(r,c,key,path,peer))
                for field in ('aliases','label_source','verified_private_fourcc','negative_evidence'):
                    if field in r:
                        current[field]=r[field]
                if 'slices' in r:
                    covered = 0
                    slices=[]
                    for sl in r['slices']:
                        off,n = sl['byte_offset'],sl['byte_width']
                        mask = sl['mask'] if sl['mask'] is not None else (1<<(8*n))-1
                        require(0<=off and 0<n and off+n<=c['width'] and mask>>(8*n)==0,f'{key} {path}: invalid slice')
                        covered |= mask << (8*off)
                        slices.append({k:v for k,v in sl.items() if k not in ('handler','plines')} |
                                      dict(handler_va=hex(sl['handler']),binding=proof.handlers(sl),sample_values=[]))
                    residual = ((1<<(8*c['width']))-1)^covered
                    current.update(verified_slices=slices,residual_unverified_wire_mask=hex(residual))
                if current['status']=='held':
                    current['blocking_vas']=list(dict.fromkeys(x for x in [current['handler_va'],current['reader_va']] if x))
            else:
                observed = c['evidence'] or srv['evidence']
                reader = list(dict.fromkeys((p['reader'].get('va'),p['caller']) for e in observed for p in e['parts']))
                gaps = bind.GAPS if tid=='3' else bind.STAD_GAPS
                note,vas = gaps.get(peer,('W5 已闭合 wire；未证同一接收对象的属性绑定。',()))
                reader_fn = next((a for a,b in reader if a),None) or c['reader_slot_va']
                current.update(reader_va=reader_fn, blocking_vas=list(dict.fromkeys([hex(v) for v in vas] +
                               [a for a,b in reader if a]+[reader_fn,c['reader_slot_va']])),
                               evidence=dict(conclusion=note, archive_call_returns=[b for a,b in reader],
                                             observed_in_w5=bool(c['evidence']),
                                             observed_canonical_server=bool(srv['evidence']),
                                             w5_reason=c.get('held_reason')))
                if not current['storage_path']:
                    current['storage_path']=storage_hint(key,srv)
            out.append(current)
    require(len(out)==sum(v[2] for v in TABLES.values()), 'held inventory not fully accounted for')
    return out


def unpack_value(raw, field):
    typ = field['value_type']
    if 'byte_offset' in field:
        start = field['byte_offset']
        raw = raw[start:start+field['byte_width']]
    val = int.from_bytes(raw,'little')
    if field.get('mask') is not None:
        return bool(val & field['mask']) ^ field.get('invert',False)
    if typ == 'f32':
        v = struct.unpack('<f', raw)[0]
        return v if math.isfinite(v) else ('nan' if math.isnan(v) else 'inf' if v>0 else '-inf')
    if typ in ('i8','i16','i32'):
        return int.from_bytes(raw,'little',signed=True)
    if typ == 'bool8':
        return bool(val)
    if typ == 'fmdate32':
        year, day, month = val>>16, val&511, (val>>9)&127
        # Day is a year-day; month is a nonsemantic hint/sentinel in some archives.
        try:
            d = date(year,1,1)+timedelta(days=day-1)
            iso = d.isoformat() if day and d.year==year else None
        except (ValueError,OverflowError):
            iso = None
        return dict(year=year,day_of_year=day,packed_month_component=month,approx_iso=iso)
    if typ.startswith('ordinal32:'):
        return None if val==0xffffffff else val
    return val if len(raw) in (1,2,4,8) else raw.hex()


class Samples:
    def __init__(self, fields):
        self.fields = {(f['table'],f['path']):f for f in fields}
        self.first = defaultdict(dict)
        self.stats = defaultdict(Counter)
        self.uid = defaultdict(dict)
        self.mirror = defaultdict(dict)
        self.anchors = defaultdict(dict)
        self.rows = {}
        l = named.FmfArchive('lang')
        self.names = {k:named.english(l,k) for k in (2,3,21,25)}
        self.refs = defaultdict(dict)

    def lookup(self, tid, ord_):
        if ord_ is None or ord_==0xffffffff:
            return None
        uid = self.refs[tid].get(ord_)
        if uid is None:
            return {'ordinal':ord_,'unresolved':True}
        n = self.names[tid].get(uid)
        return {'ordinal':ord_,'uid':uid,'name':n[0] if n else None}

    def crossref(self, field, value):
        m = {'ordinal32:club':3,'ordinal32:stadium':21,'ordinal32:competition':25,'ordinal32:city':2}
        typ=field['value_type']
        if typ not in m:
            return None
        return self.lookup(m[typ],value)

    def targets(self, archives):
        for tid in (2,3,21,25):
            arc = archives['server']
            raw = arc.payload(tid)
            state={}
            for row in wire._walk(arc,tid,raw,state,False,True):
                self.refs[tid][row['ordinal']]=row['uid']
            require(state.get('footer_closed') and state['diff']==0, f'FK table {tid}: footer')

    def scan(self, key, baseline, arc):
        _,tid = key.split('/')
        tid=int(tid)
        raw = arc.payload(tid)
        digest = sha(raw)
        require(digest==baseline['payload_sha256'],f'{key}: payload hash differs from W5')
        spec, state = named.grammar(arc.arch,tid),{}
        mirror = MIRRORS[tid] if arc.arch=='client' else {p:p for p in MIRRORS[tid].values()}
        anchor_paths = {'server/3':('0/0','0/6','0/7'), 'client/3':('0/0','0/6','0/7'),
                        'server/21':('0/0','0/72'), 'client/21':('0/2',)}[key]
        watch = {p:f for (k,p),f in self.fields.items() if k==key}
        raw_paths = set(mirror)
        for row in wire._walk(arc,tid,raw,state,False,True):
            flag,uid,ord_ = row['flag'],row['uid'],row['ordinal']
            selected = uid in SHOW[tid]
            if selected:
                self.anchors[key][uid] = dict(uid=uid,ordinal=ord_,flag=flag,name=self.names[tid][uid][0])
            mult = self.uid[key]
            for path,occ,pos,width,_ in named.read_columns(spec[flag],flag,raw,row):
                if path not in watch and path not in raw_paths and not (selected and path in anchor_paths):
                    continue
                cell = raw[pos:pos+width]
                if path in raw_paths:
                    mult[uid,mirror[path]]=cell
                if selected and path in anchor_paths:
                    self.anchors[key][uid][path]=cell.hex()
                if path not in watch:
                    continue
                field = watch[path]
                require(width==field['wire_width'], f'{key} {path}: unexpected width')
                for index, view in enumerate([field]+field.get('verified_slices',[])):
                    sid=(key,path,index)
                    x = unpack_value(cell,view)
                    stats = self.stats[sid]
                    stats['occurrences'] += 1
                    if x not in (0,False,None,'000000000000'):
                        stats['nonzero_or_nonnull'] += 1
                    resolved = self.crossref(view,x)
                    if resolved is not None:
                        stats['reference_unresolved' if resolved.get('unresolved') else 'reference_resolved'] += 1
                    if isinstance(x,dict):
                        stats['valid_year_day' if x['approx_iso'] else 'invalid_or_unset_year_day'] += 1
                    if isinstance(x,(int,float)) and not isinstance(x,bool):
                        stats['min'] = min(x,stats.get('min',x))
                        stats['max'] = max(x,stats.get('max',x))
                    if isinstance(x,str) and view['value_type']=='f32':
                        stats['nonfinite'] += 1
                    # Bounded real witnesses: at most two per requested UID and a few disjoint examples.
                    kind = ('anchor',uid) if selected else ('nonzero',) if x not in (0,False,None) else ('zero',)
                    records = self.first[sid].setdefault(kind,[])
                    if len(records)<(2 if selected and '*' in path else 1):
                        label=self.names[tid].get(uid)
                        records.append(dict(uid=uid,ordinal=ord_,name=label[0] if label else None,occurrence=occ,
                                            offset=pos,row_offset=pos-row['offset'],wire_hex=cell.hex(),value=x,
                                            **({'reference':resolved} if resolved is not None else {})))
        require(state.get('footer_closed') and state['diff']==0, f'{key}: footer not closed')
        require(set(self.anchors[key])==set(SHOW[tid]),f'{key}: missing real showcase UIDs')
        self.rows[key]=dict(payload_sha256=digest,rows=state['rows_decoded'],footer_diff=state['diff'],footer_offset=state['footer_off'])

    def finish(self):
        for tid in (3,21):
            server,client = self.uid[f'server/{tid}'],self.uid[f'client/{tid}']
            for (uid,p), cbytes in client.items():
                k = f'client/{tid}'
                stat=self.mirror[k].setdefault(p,Counter())
                if (uid,p) not in server:
                    stat['missing_server'] += 1
                elif server[uid,p]==cbytes:
                    stat['equal'] += 1
                else:
                    stat['different'] += 1
            require(all(s.get('equal') for s in self.mirror[f'client/{tid}'].values()),f'no cross-archive overlap table {tid}')
        for k,pairs in self.anchors.items():
            for uid,a in pairs.items():
                if k.endswith('/3'):
                    lang = self.names[3][uid]
                    require(a['name']==CLUBS[uid] or a['name'].startswith(CLUBS[uid]), f'{k} {uid}: unexpected English name {a["name"]}')
                    # CLUB+192 and CLUB+200 string frames: verify text independent of W5 samples.
                    for path,lid in [('0/6',0),('0/7',2)]:
                        b = bytes.fromhex(a[path])
                        require(len(b)==4+int.from_bytes(b[:4],'little') and b[4:].decode('utf8')==lang[lid],
                                f'{k}/{uid}: English name/short name disagreement')
                    require(int.from_bytes(bytes.fromhex(a['0/0']),'little')==lang[11], f'{k}/{uid}: language nation ordinal differs')
                    a['english_and_nation_match']=True
                else:
                    require(a['name']=='Old Trafford','Old Trafford UID/name mismatch')
                    b=bytes.fromhex(a['0/72' if k.startswith('server') else '0/2'])
                    city=self.lookup(2,int.from_bytes(b,'little'))
                    require(city and city.get('name')=='Manchester','Old Trafford city mismatch')
                    a['city']=city
                    if '0/0' in a:
                        v=int.from_bytes(bytes.fromhex(a['0/0']),'little')
                        require(70000<=v<=80000,'Old Trafford capacity outside showcase bound')
                        a['capacity_raw']=v
        for (key,path),f in self.fields.items():
            for ix,s in enumerate([f]+f.get('verified_slices',[])):
                sid=(key,path,ix)
                s['sample_values'] = [v for recs in self.first[sid].values() for v in recs]
                s['sample_values'].sort(key=lambda x:(x['uid'] not in SHOW[int(key.split('/')[1])], x['ordinal'],x['offset']))
                s['l2_profile'] = dict(self.stats[sid])
                if f['status']=='internal_persisted_field':
                    expect=f['evidence']['writer_constant']['value']
                    stats=self.stats[sid]
                    if stats['occurrences']:
                        require(stats['min']==stats['max']==expect, f'{key}/{path}: static writer/real archive revision mismatch')
                        s['l2_state']='real archive byte matches PE writer constant for every occurrence'
                    else:
                        s['l2_state']='static mirror; no live leaf in this archive/selector'
                if f['status']=='named' or ix:
                    n=self.stats[sid]['occurrences']
                    if not n:
                        require(path.startswith('12/') and key=='server/3',f'missing FM27 sample {key}/{path}/{ix}')
                        s['l2_state']='static mirror; no live leaf in this archive/selector'
                    else:
                        s['l2_state']='actual archive bytes, UID-keyed English lookup when available'
                        require(not self.stats[sid]['reference_unresolved'], f'invalid ordinal domain {key}/{path}/{ix}: {self.stats[sid]}')
        return dict(tables=self.rows, anchors=dict(self.anchors), mirror_comparisons=dict(self.mirror),
                    reference_policy='Ordinal to UID through independently framed target table; target names from English lang_db.dat; 0xffffffff sentinel kept separate.')


def coverage(fields):
    out={}
    for k, (total,before,held) in TABLES.items():
        c=Counter(f['status'] for f in fields if f['table']==k)
        require(sum(c.values())==held and set(c)<= {'named','held','internal_persisted_field'},f'bad delta state {k}')
        out[k]=dict(total=total,before_named=before,before_held=held,after_named=before+c['named'],
                    after_held=c['held'],internal_persisted_field=c['internal_persisted_field'],
                    held_with_verified_slices=sum(bool(f.get('verified_slices')) for f in fields if f['table']==k and f['status']=='held'))
    return out


def make_report(delta):
    cov=delta['coverage']
    text=['# W6-01 — CLUB / STADIUM L3 静态闭合', '',
          f'`editor.exe` SHA-256 `{delta["editor_sha256"]}`。FM27 DB 4000；L4=0。', '',
          '| 表 | 总列 | 具名前 → 后 | 已证内部 | 剩余 held | held 含已证切片 | 行数 | footer diff |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for k,v in cov.items():
        t=delta['L2']['tables'][k]
        text.append(f'| {k} | {v["total"]} | {v["before_named"]} → {v["after_named"]} | {v["internal_persisted_field"]} | {v["after_held"]} | {v["held_with_verified_slices"]} | {t["rows"]:,} | {t["footer_diff"]} |')
    text += ['', '## L3 证据链', '',
             '- `CLUB` 与 `LEAGUE_BODY_CLUB` 的 slot[2] 同为 `0x1408ed8b0`；后者经 `0x140f8b760` 调用同一 CLUB 与 TEAM_CONTAINER reader。静态镜像未观测的子项单独标注，不能冒充样本。',
             '- 财务：`CLUB+0x150` → `0x141d6ab78`；slot[4] `0x14115ae40` 读 subtype 0，slot[2] `0x14115f350` getter、slot[3] `0x14115fe40` setter。余额为 +0x0c `Ccba`。另一 subtype 指向 `CLUB_FINANCE` 的 slot[4] `0x14115b190`；未观测该分支，不编造 wire。',
             '- `Ctbu` / `Cwwb` 在 `0x1408ed8b0` 的资金校验后转到 `0x140fc54b0` 的起始财务对象，不等于 subtype 0 的 `+0x08`。`Cffp` 走 `CLUB+0x100` 的 `0x1408c3710`，不是同一个对象。票价、禁令日期与标志仅作经证切片，不计整列具名。',
             '- `0/14/*`、`0/15/*` 分别由独立 reader 分配 `CLUB_OTHER_INCOME` 与 `CLUB_REGIONAL_DIVISION`；不是球衣／队徽颜色。后者 `Crdl` 和前者 `Coin` 的 W5 具名不重复计入。',
             '- `Calt` 用 `club.xml` 作用域（避免与 City 的同码 Altitude 混淆）。`0x140a69b90` 在 `+0xa8` 组装 `ALTERNATIVE_STADIUM`，`0x140a8ab50` → `0x140a66e40` 操作同一列表。',
             '- `STADIUM`：`Sowi` 是 `+0x90` CLUB ordinal；`Ssds` 的 presence 字节不等于看台数；`SplR` 是真实分派拼写，`Splr` 仅为 schema 显示别名。flags 按作用域和掩码输出，不把未证位命名。',
             '', '### 新具名列（精确读点见 JSON）','', '| 表 | 路径 | 4CC | 语义 | reader / handler | 真实出现 |', '|---|---|---|---|---|---:|']
    for f in delta['fields']:
        if f['status']=='named':
            text.append(f'| {f["table"]} | `{f["path"]}` | `{f["fourcc"]}` | {f["chinese_name"]} | `{f["reader_va"]}` / `{f["handler_va"]}` | {f["l2_profile"].get("occurrences",0):,} |')
    text += ['', '## L2 真实样本', '',
             '从四个原始成员逐行解码并关闭 footer；英名与国家来自独立英文语言成员，引用用独立目标表的 ordinal→UID 对照。实际值和非默认样本见 JSON；数值可读不等于能独立证明其语义。跨档只对静态同路径按 UID 比较，不假设所有值必须相同。','']
    for k, rows in delta['L2']['anchors'].items():
        for uid,a in rows.items():
            facts=[]
            for f in delta['fields']:
                if f['table'] != k or f['status']!='named':
                    continue
                for v in f['sample_values']:
                    if v['uid']==uid and len(facts)<11:
                        val=v.get('reference') or v['value']
                        if isinstance(val,dict):
                            val=val.get('name') or val.get('approx_iso') or val
                        facts.append(f'{f["fourcc"]}={val}')
            extra=(f'；{a["city"]["name"]}' if 'city' in a else '')+(f'；容量 {a["capacity_raw"]:,}' if 'capacity_raw' in a else '')
            text.append(f'- `{k}` UID {uid} {a["name"]}{extra}：'+('，'.join(facts) or '英文语言成员及公共区对照见 JSON。'))
    for k, prof in delta['L2']['mirror_comparisons'].items():
        same=sum(p.get('equal',0) for p in prof.values())
        different=sum(p.get('different',0) for p in prof.values())
        missing=sum(p.get('missing_server',0) for p in prof.values())
        text.append(f'- `{k}` 镜像逐字段字节比较：一致 {same:,}，不同 {different:,}，无对应行或路径 {missing:,}。')
    text += ['', '## 剩余 held 与阻塞 VA', '',
             '未建立可验证的完整属性链的字段继续标 `held`；无 4CC 的结论仅用于具有正向存储用途与作用域负证据的字段。列表见下及 JSON。','',
             '| 表 | 路径 | 阻塞 VA | 结论 |','|---|---|---|---|']
    for f in delta['fields']:
        if f['status']=='held':
            msg=f['evidence']['conclusion'].replace('|','\\|')
            text.append(f'| {f["table"]} | `{f["path"]}` | '+', '.join(f'`{v}`' for v in f['blocking_vas'])+f' | {msg} |')
    return '\n'.join(text)+'\n'


def compute():
    base=load(BASE)
    require(base['L4']==0 and base['db_version']==cfg.DB_VERSION,'unexpected baseline')
    proof=Proof(base)
    records=columns(base,proof)
    s=Samples(records)
    archives={a:wire.FM27Archive(a) for a in ('server','client')}
    s.targets(archives)
    for k in TABLES:
        s.scan(k,base['tables'][k],archives[k.split('/')[0]])
    l2=s.finish()
    return dict(schema_version=1, binary='editor.exe',editor_sha256=proof.digest,db_version=cfg.DB_VERSION,
                baseline=BASE.relative_to(cfg.ROOT).as_posix(),evidence_grade='L3 static + L2 real samples + L1 wire closure',
                L4=0,coverage=coverage(records),L2=l2, fields=records)


def run(build):
    if build and not (STATIC/'manifest.json').is_file():
        ida.export()
    d=compute()
    output={'club_stadium_l3_delta.json': json.dumps(d,ensure_ascii=True,indent=2,allow_nan=False)+'\n',
            'REPORT.md':make_report(d)}
    if build:
        for n,content in output.items():
            save(OUT/n,content)
    else:
        for n,content in output.items():
            require((OUT/n).read_text(encoding='utf8')==content,f'output drift: {n}')
    print('; '.join(f'{k}: {v["before_named"]}->{v["after_named"]}/{v["total"]}, held {v["after_held"]}'
                    for k,v in d['coverage'].items())+'; L4=0')


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build',action='store_true',help='build the delta and report in scratch/w6_01_club_stadium/out')
    mode.add_argument('--selftest',action='store_true',help='re-walk real archives, verify PE evidence and compare build outputs')
    args=ap.parse_args(argv)
    try:
        run(args.build)
    except (Invalid,wire.WireError,named.ValidationError) as exc:
        print(f'Validation failed: {exc}',file=sys.stderr)
        return 1
    except Exception as exc:
        print(f'Fatal: {exc}',file=sys.stderr)
        return 2
    return 0


if __name__=='__main__':
    raise SystemExit(main())
