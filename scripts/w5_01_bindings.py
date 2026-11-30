"""Class-scoped property index and audited FM27 archive field bindings."""
from __future__ import annotations

from collections import defaultdict
import re

import fm27_config as cfg

EXT2 = cfg.SCRATCH_DIR / 'ext2_l3_semantics' / 'out'

# Explicit groupings are used ONLY for the shared reader and property slot.
# A bare offset never authorizes a lookup in another class.
OWNERS = {
    '0x1408c9f00': {'CLUB','LEAGUE_BODY_CLUB'},
    '0x140f8b760': {'LEAGUE_BODY_CLUB'},
    '0x140a999b0': {'TEAM','NATIONAL_TEAM'},
    '0x140f9d460': {'NATIONAL_TEAM'},
    '0x1407ee200': {'COMP'},
    '0x140ad46f0': {'NATIONAL_TEAM_CONTAINER'},
    '0x140abd160': {'NATION'},
    '0x140ec4910': {'STADIUM'},
}


def index(fmap):
    result = defaultdict(list)
    for t in fmap['tables']:
        for code, node in t['fourccs'].items():
            while node:
                if node.get('slot') == 'slot02_get_set_prop' and node.get('line_no'):
                    f = EXT2/'ida'/node['file']
                    if f.is_file():
                        result[t['class'], code].append(node)
                node = node.get('alt')
    return result


def diagnostic(tables, lines, fmap, xml):
    byoff = defaultdict(set)
    for (cls,code), nodes in index(fmap).items():
        for n in nodes:
            if code not in xml['fields']:
                continue
            off = n.get('primary_off_int')
            if off is not None:
                byoff[cls,off].add((code,n['access_kind'],n.get('width'),n['func_va'],n['line_no']))
            for m in n.get('mem_offsets') or []:
                if 'write' in n.get('roles',{}).get(m['off'],[]) and m['off_int'] != off:
                    byoff[cls,m['off_int']].add((code,'write',m.get('width'),n['func_va'],m['line']))
    for ident,t in tables.items():
        if not ident.startswith('server'):
            continue
        yield f'\n{ident}\n'
        for path, c in t['columns'].items():
            es = t['evidence'].get(path,[])
            if not es:
                continue
            r = es[0]
            p = r['parts'][0]
            s = lines[p['caller']]
            v = p['obj_off']
            vv = hex(v) if v is not None else str(p['allocation'] and (p['allocation']['routes'],p['allocation']['inner']))
            hits = sorted(byoff[r['row_class'],v], key=str)
            opts = ','.join(f'{a}:{b[:3]}:{c}@{d[-5:]}:{e}' for a,b,c,d,e in hits)
            yield f"{path:15} {p['caller']}/{s.get('line',0):4} {p['dst_kind']:7} {vv:26} {p['n']:2} {opts} | {str(r['value'])[:90]}"


# Audited slot[2] special cases. Caller is the machine return VA, not a wire offset.
# (owner, code, object offset, reason). Exact callsite also covers archive mirrors.
SPECIAL = {
    0x1408c9f78: ('CLUB','Cnti',216,'compact ordinal extends into a1[27]; Cnat is the alternate handler'),
    0x1408ca070: ('CLUB','Ccty',248,'compact ordinal extends into a1[31]; property replaces the same city reference'),
    0x1408ca0fa: ('CLUB','Cnam',192,'length-prefixed string into a1+24 (QWORD index); Cnam dispatches TCln'),
    0x1408ca13a: ('CLUB','Csnm',200,'length-prefixed string into a1+25 (QWORD index); Csnm dispatches TCsn'),
    0x140a99a80: ('TEAM','Tdvi',80,'compact reference stored at +80; handler line 460 writes +80, not auxiliary +48'),
    0x140a99ab1: ('TEAM','Tldi',96,'compact reference stored at +96; handler line 547 writes +96'),
    0x140a99ae2: ('TEAM','Tndi',88,'compact reference stored at +88; handler line 218 writes +88'),
    0x140a99b13: ('TEAM','Tsti',120,'compact reference stored at +120; handler line 142 writes +120'),
    0x140ec4e6c: ('STADIUM','Scti',96,'compact reference written at +96; handler calls sub_140601B90 on +96'),
    0x140ec4e9e: ('STADIUM','Snbs',104,'compact reference written at +104; handler calls sub_140601BF0 on +104'),
    0x1407ee591: ('COMP','ccti',88,'compact continent reference stored at +88'),
    0x1407ee5c0: ('COMP','cnti',96,'compact nation reference stored at +96; cnat is the alternate handler'),
    0x140a99cc0: ('TEAM','Tcap',136,'compact reference stored at +136; property writes +136'),
    0x140a99cf4: ('TEAM','Tvcp',144,'compact reference stored at +144; property writes +144'),
    0x140a99bcf: ('TEAM','Todo',104,'compact ordinal stored at +104; property writes +104'),
    0x140a99dcf: ('TEAM','Tnod',112,'compact ordinal stored at +112; property writes +112'),
    0x1408c9ff4: ('CLUB','Cbni',232,'compact reference stored in a1[29]; property writes +232'),
    0x1408ca032: ('CLUB','Cccn',240,'compact reference stored in a1[30]; property writes +240'),
    0x1407ee72e: ('COMP','ccrt',352,'slot[2] updates the rating WORD at +352, not the auxiliary referenced object'),
    0x1407ee75c: ('COMP','crep',392,'slot[2] updates the reputation WORD at +392'),
    0x1407ee61e: ('COMP','cpcm',104,'slot[17]:451 extends the ordinal at +104; slot[2]:3340 writes the parent competition to +104'),
    0x1407efe2e: ('COMP','cnor',128,'slot[17]:1382 and slot[2]:3351 both write +128'),
    0x1407efe60: ('COMP','csou',136,'slot[17]:1392 and slot[2]:3795 both write +136'),
    0x1407efe92: ('COMP','cwes',144,'slot[17]:1402 and slot[2]:4692 both write +144'),
    0x1407efec4: ('COMP','ceas',152,'slot[17]:1412 and slot[2]:2238 both write +152'),
    0x140abdf92: ('NATION','Ncti',240,'slot[17]:790 writes +240; slot[2]:1327 is the shared store reached by the Ncti case at :1693'),
    0x140abdfd0: ('NATION','Nrgi',248,'slot[17]:797 writes +248; Nrgi writes the same member'),
    0x140abe04c: ('NATION','Ncur',256,'slot[17]:811 writes +256; slot[2]:1705 writes the resolved currency there'),
    0x1408cb7c1: ('CLUB','Ctsi',320,'slot[17]:1388 selects a1+40 (QWORD index), :1411 stores the ordinal; slot[2]:2919 writes the same training-ground reference'),
}

# Explicit offset interpretation for fields whose property has ancillary accesses.
DISAMBIGUATED = {
    ('STADIUM',136): ('Scas',), ('STADIUM',132): ('Sucy',),
    ('STADIUM',152): ('Spln',), ('STADIUM',154): ('Spwd',),
    ('STADIUM',156): ('SlIM',), ('STADIUM',158): ('SwIM',),
    ('STADIUM',171): ('Sdah','Sext','Sitg','Sovl'),
    ('STADIUM',182): ('Scov','Nucf','Srrf','Sush'),
    ('CLUB',362): ('Cprs',), ('LEAGUE_BODY_CLUB',362): ('Cprs',),
    ('NATION',491): ('Ngct',), ('NATION',492): ('Nsod',), ('NATION',493): ('Nygn',),
    ('NATION',496): ('Necf',),
    ('COMP',251): ('cuae',), ('COMP',252): ('csso',), ('COMP',253): ('cosr',),
    ('TEAM_BASE',44): ('Cmag',), ('TEAM_BASE',45): ('Cnag',),
}

# Parallel offsets are not class inheritance: only explicit shared slot/delegation.
DELEGATES = {
    '0x140be82d0': 'TEAM_BASE',
    '0x140a69b90': 'TEAM_CONTAINER',
}


def root_storage(part, reader, text, following_reader_lines=()):
    if part['obj_off'] is not None:
        return part['obj_off'], None
    if part['dst_kind'] != 'stack':
        return None, None
    # Trace a local directly into the immediately following member store. Stop
    # at the next archive read and do not propagate through arbitrary helpers.
    start = reader['line']-1
    call = ' '.join(text[start:start+5]).split(';',1)[0]
    arg = re.search(r'\ba2: (&v\d+|Block)(?:,|\))', call)
    if arg is None:
        return None, None
    local = arg[1].lstrip('&')
    rhs = re.escape(local) if local != 'Block' else r'LODWORD\(Block\[0\]\)'
    stop = min((n-1 for n in following_reader_lines if n > start+1), default=start+15)
    store = re.compile(rf'\*\(_(?:BYTE|WORD|DWORD|QWORD) \*\)\(a1 \+ (\d+)\) = (?:\(unsigned int\))?{rhs};\s*$')
    for i in range(start+1, min(stop, start+13, len(text))):
        s = text[i].strip()
        if re.search(rf'\b{local}\s*=', s) or ' + 40LL))(' in s:
            break
        if m := store.fullmatch(s):
            return int(m[1]), dict(va=reader['va'], line=i+1, text=s, source=reader['source'])
    return None, None


def offsets(node):
    for m in node.get('mem_offsets') or []:
        if 'write' in node.get('roles',{}).get(m['off'],[]):
            yield m['off_int'], m.get('width'), m.get('line')


PROP_VA = {
    'CLUB':'0x1408ed8b0', 'LEAGUE_BODY_CLUB':'0x1408ed8b0',
    'TEAM':'0x140aaf3f0', 'NATIONAL_TEAM':'0x140aaf3f0', 'TEAM_BASE':'0x140be8b90',
    'TEAM_CONTAINER':'0x140a8ab50', 'NATION':'0x140ac2960',
    'NATIONAL_TEAM_CONTAINER':'0x140adcea0', 'STADIUM':'0x140ec95f0', 'COMP':'0x14080b800',
}


def choose_node(nodes, off):
    return min(nodes, key=lambda n: (n.get('primary_off_int') != off, n.get('depth',0), n['line_no']))


def prop(cls, code, n, off, how, member_line=None):
    return dict(owner_class=cls, fourcc=code, mem_off=hex(off), match_via=how,
                prop_handler=dict(va=n['func_va'], line=n['line_no'], member_line=member_line,
                                  source='ext2_l3_semantics/out/ida/'+n['file']))


def direct_index(scoped):
    result = defaultdict(dict)
    for (cls,code), nodes in scoped.items():
        for n in nodes:
            off = n.get('primary_off_int')
            if n['func_va'] == PROP_VA.get(cls) and n['access_kind'] == 'direct_field' and off is not None:
                key = (cls,off,n.get('width'))
                result[key].setdefault(code, prop(cls,code,n,off,'class_exact_primary'))
            # Alternate destinations are not promoted by the broad EXT2 extractor.
            # Their exact member statements are audited separately when needed.
    return result


def audited(cls, code, off, line, reason, component=None):
    va = PROP_VA[cls]
    h = dict(owner_class=cls, fourcc=code, mem_off=hex(off), match_via='audited_exact_route',
             prop_handler=dict(va=va, line=line, source=f'ext2_l3_semantics/out/ida/funcs/{va[2:]}.c'),
             join_reason=reason)
    if component is not None:
        h['component'] = component
    return h


ROLE_BASE = {416: ('Pcsp',2165), 417: ('Pcsk',2162), 418: ('Pcsf',2156),
             419: ('Pcsr',2167), 420: ('Pcsb',2153), 421: ('Pcsh',2159), 422: ('Pcsy',2170)}
# (callsite, member width, slot[2] code stem, v22 write line, selector line for index 0).
PRESS = {
    0x1410e376e: (0,'Pfq',2123,37), 0x1410e378a: (1,'Pmn',2128,58),
    0x1410e37a6: (2,'Pmx',2134,73), 0x1410e37c2: (3,'Pob',2136,88),
    0x1410e3802: (4,'Pat',2121,10),
}
TECH = {
    0x1407ecc65: (0,4,'m',90), 0x1407ecc7f: (8,4,'s',96),
    0x1407ecccf: (20,1,'t',99), 0x1407ecce2: (21,1,'v',103),
    0x1407ecd01: (16,4,'d',63), 0x1407ecd35: (22,1,'f',81),
}


def leaf(role, parent, off, va, line):
    return dict(role=role, parent_fourcc=parent, inner_off=off,
                child_handler=dict(va=hex(va),line=line))


# Three distinct 16-byte transfer-preference records. The per-reader callsites
# identify stack temporaries; the parent branch separately pins the vector.
TRANSFERS = {
    '67': ('Nntp',240,0x140ad70ad,2310,1272,0x1414bd7d0,{
        0x1414bcc1b: ('nati',8,20), 0x1414bcc3f: ('sckn',4,14), 0x1414bcc5a: ('rati',0,17),
        0x1414bcc76: ('mina',2,36), 0x1414bcc92: ('maxa',1,33), 0x1414bccd2: ('affl',3,30)}),
    '68': ('Nctp',264,0x140ad7524,2433,2044,0x1414bd8d0,{
        0x1414bcd1b: ('cont',8,22), 0x1414bcd3e: ('rati',0,36), 0x1414bcd5a: ('mina',2,33),
        0x1414bcd76: ('maxa',1,30), 0x1414bcdb6: ('affl',3,14)}),
    '69': ('Nrtp',288,0x140ad786e,2556,993,0x1414bd9b0,{
        0x1414bcdfb: ('regi',8,36), 0x1414bce1e: ('rati',0,31), 0x1414bce3a: ('mina',2,28),
        0x1414bce56: ('maxa',1,20), 0x1414bce96: ('affl',3,14)}),
}


def components(ident, cls, path, p, scoped):
    ret, loc = int(p['caller'],16), p['allocation']
    segments = path.split('/')
    if cls=='NATIONAL_TEAM_CONTAINER' and (transfer := TRANSFERS.get(segments[1])):
        parent, outer, count_ret, reader_line, property_line, helper, leaves = transfer
        reason = f'0x140ad46f0:{reader_line} reads the 16-byte record for this+{outer}; slot[2]:{property_line} dispatches its exact element to {helper:#x}'
        if ret==count_ret and p['n']==1 and p['dst_kind']=='stack':
            return audited(cls,parent,outer,property_line,reason,dict(role='vector_count',stride=16))
        if ret in leaves and segments[2:3]==['*']:
            code, inner, helper_line = leaves[ret]
            if p['n']==(4 if inner==8 else 1):
                return audited(cls,code,outer,property_line,reason,leaf('element_member',parent,inner,helper,helper_line))
    if cls in ('CLUB','LEAGUE_BODY_CLUB'):
        if ret==0x14115ae84 and p['n']==1 and loc and loc['vptr']=='0x141d6ab78' and [[336,0]] in loc['routes'] and loc['inner']==52:
            return audited(cls,'Chsd',336,2353,'0x1408c9f00:532–544 constructs CLUB_FINANCE_BASE at this+336; 0x1408ed8b0:6344 dispatches Chsd through vtable 0x141d6ab78 + 24',
                           leaf('subobject_member',None,52,0x14115fe40,85))
        if ret==0x1408ca6bd and p['n']==1 and p['dst_kind']=='stack':
            return audited(cls,'Coin',304,4578,'0x1408c9f00:568–625 uses the count for OTHER_INCOME_ARRAY; 0x1408c3710:2706–2783 selects the same array under Coin',dict(role='vector_count'))
        income = {0x1408caa68:(20,1,'type',72),0x1408caa93:(0,4,'stdt',69),
                  0x1408caad7:(4,4,'endt',127),0x1408cab11:(21,1,'rnin',25),
                  0x1408cab33:(8,4,'cash',83),0x1408cab77:(22,1,'fxin',130)}.get(ret)
        if income and loc and any(len(r)==3 and r[:2]==[[304,0],[0,0]] for r in loc['routes']):
            inner,n,code,line = income
            if (loc['inner'],p['n'])==(inner,n):
                component = leaf('element_member','Coin',inner,0x1408ed560,line)
                component['dispatch_helper'] = dict(va='0x1408c3710',line=2827)
                return audited(cls,code,304,4578,'CLUB slot[17] allocates CLUB_OTHER_INCOME; Coin indexes this+304 and passes the same element to 0x1408ed560',component)
        if ret==0x1408cafea and p['n']==1 and p['dst_kind']=='stack':
            return audited(cls,'Crdl',312,4261,'0x1408c9f00:995–1057 sizes this+312 using the count; slot[2]:4261–4264 indexes that regional-division array',dict(role='vector_count'))
        regional = {0x1408cb368:(10,1,'leve',4319),0x1408cb393:(0,8,'comp',5136),0x1408cb3de:(8,2,'year',4309)}.get(ret)
        if regional and loc and any(len(r)==3 and r[:2]==[[312,0],[0,0]] for r in loc['routes']):
            inner,n,code,line = regional
            if (loc['inner'],p['n'])==(inner,n):
                return audited(cls,code,312,line,'0x1408c9f00:1178–1236 reads the exact CLUB_REGIONAL_DIVISION member into this+312 records; Crdl selects the same element',
                               dict(role='element_member',parent_fourcc='Crdl',inner_off=inner))
    if cls == 'COMP':
        off = p['obj_off']
        if off in ROLE_BASE and p['n']==1 and p['reader'].get('va')=='0x1410d3680':
            code, line = ROLE_BASE[off]
            return audited(cls,code,off,line,'0x1407ee200:246 passes this+416; 0x14080b800:2151–2173 selects the exact index and writes the same byte')
        if ret in PRESS and p['n']==1 and loc and loc['routes']==[[[200,0]]]:
            member, stem, line, select_line = PRESS[ret]
            index, inner = divmod(loc['inner'],5)
            if index < 4 and member == inner:
                return audited(cls,f'{stem}{index}',200,line,
                               '0x1407ee200:921–930 allocates this+200 and calls 0x1410e3720 for each five-byte record; slot[2]:2113 uses the exact selector below',
                               dict(role='element_member', stride=5, element_index=index, inner_off=inner,
                                    selector=dict(va='0x1410e38e0',line=select_line+2*index)))
        if ret in TECH:
            # The first two compressed references are stack reads with no allocation trace.
            # Disambiguate by the audited grammar ancestry and the caller of the shared reader.
            branch = '/'.join(path.split('/')[1:3])
            tech = {'37/0':(208,'VAR',2099,959), '38/0':(216,'HKE',1995,977)}.get(branch)
            if tech:
                outer, prefix, prop_line, call_line = tech
                inner, n, suffix, helper = TECH[ret]
                if prefix=='HKE' and suffix=='f':  # no goal-line equivalent of VAR's clear-stages flag
                    return None
                code = prefix+suffix
                if p['n']==n and (loc and loc['routes']==[[[outer,0]]] and loc['inner']==inner or
                                  not loc and p['dst_kind']=='stack' and inner in (0,8)) and scoped.get((cls,code)):
                    if suffix=='t':
                        prop_line, helper = ((2093, None) if prefix=='VAR' else (1989,None))
                    component = dict(role='subobject_member',inner_off=inner,
                                     parent_reader=dict(va='0x1407ee200',line=call_line))
                    if helper is not None:
                        component['child_handler'] = dict(va='0x1407ed1d0',line=helper)
                    if code=='HKEt':
                        component['editor_set_values'] = {'true':100,'false':5}
                    return audited(cls,code,outer,prop_line,'COMP slot[17] and slot[2] both use the same optional technology record',component)
        exact = {0x1407eff92: (336,4,'wbst',4325), 0x1407effd6: (340,4,'wben',4245)}.get(ret)
        if exact:
            storage,n,code,line = exact
            if (off,p['n'])==(storage,n) and line:
                return audited(cls,code,storage,line,'COMP slot[17] reads the exact member set by slot[2]')
        registered = {0x1410ae24e:(0,4,'Ttea',44),0x1410ae26a:(8,2,'year',14),0x1410ae286:(10,1,'info',35)}.get(ret)
        if (registered and loc and loc['alloc_size']==16 and segments[1:3]==['32','*'] and
                any(len(route)==2 and route[0]==[24,0] and route[1][1]==0 and route[1][0]%8==0
                    for route in loc['routes'])):
            inner,n,code,line = registered
            if (loc['inner'],p['n'])==(inner,n):
                return audited(cls,code,24,3049,'0x1407ee200:788–807 appends COMP_REGISTERED_TEAM to this+24; slot[2]:3007–3049 calls the exact member setter on that element',
                               leaf('element_member','crgt',inner,0x1410aea90,line))
        if ret==0x1407eecda and p['n']==4 and p['dst_kind']=='stack':
            return audited(cls,'crgt',24,3007,'0x1407ee200:760 reads v198; :763–808 fills COMP_REGISTERED_TEAM at this+24; slot[2]:3007 indexes the same vector',dict(role='vector_count'))
        if ret==0x1407eff34 and p['n']==2 and p['dst_kind']=='stack':
            return audited(cls,'wbcl',348,4333,'0x1407ee200:1434–1441 expands u16 at this+348; slot[2] stores the same packed colour',
                           dict(role='three_5bit_components_to_packed_colour',channel_shifts=[0,5,10],max_component=31))
    if cls=='NATION':
        if ret==0x140abe121 and p['n']==1 and segments[1:]==['28']:
            return audited(cls,'Nlns',72,837,'0x140abd160:839–853 appends 16-byte entries to this+72; slot[2]:837 inserts into the same vector',dict(role='vector_count',stride=16))
        langs = {0x140ad8f5b:(4,'lang',0,934),0x140ad8f85:(1,'perc',8,924)}.get(ret)
        if langs and segments[1:3]==['28','*']:
            n,code,inner,line = langs
            if p['n']==n:
                return audited(cls,code,72,line,'0x140abd160:839–853 appends the 16-byte language entry read by 0x140ad8f20 to this+72; slot[2]:881–933 selects and writes the exact member',
                               leaf('element_member','Nlns',inner,0x140ac2960,line))
        if ret==0x140abe50d and p['n']==4 and segments[1:]==['31']:
            return audited(cls,'Nagr',192,1403,'0x140abd160:911–920 counts this+192; slot[2]:1403–1406 selects from the same stride-16 vector',dict(role='vector_count',stride=16))
        agreements = {0x140ad8fdd:('NGag',0,113),0x140ad9009:('NGsd',8,63),0x140ad9050:('NGed',12,108)}.get(ret)
        if agreements and p['n']==4 and segments[1:3]==['31','*']:
            code,inner,line = agreements
            return audited(cls,code,192,1446,'0x140abd160:916–920 loads each agreement via 0x140ad8fb0; slot[2]:1403–1446 dispatches the same element to 0x140aedd80',
                           leaf('element_member','Nagr',inner,0x140aedd80,line))
    if cls == 'STADIUM' and p['reader'].get('va')=='0x141b1c1e0' and loc and [[32,0]] in loc['routes'] and loc['inner'] < 64:
        i, off = divmod(loc['inner'], 8)
        child = {0:('capc',77,4), 4:('sage',64,2), 6:('cond',82,1)}.get(off)
        flags = [('exis',1,112,False),('seat',2,26,False),('iuse',4,94,True),
                 ('tunn',8,38,False),('roof',16,58,False),('rofs',32,52,False),
                 ('tclo',64,32,False),('reno',128,102,False)]
        chain = [{'va':'0x140ec95f0','line':643}, {'va':'0x1415ed270','line':37},
                 {'va':'0x140ecc5e0','line':7}, {'va':'0x140ecdd80','line':141}]
        h = prop(cls,'Ssds',choose_node(scoped[cls,'Ssds'],32),32,'audited_vector_element')
        h['join_reason'] = 'slot[17] stores STADIUM_SIDE_LIST at +32 and reads 8 records of stride 8; slot[2] side iteration wraps the same array'
        h['prop_handler']['helper_chain'] = chain
        component = {'role':'element_member','parent_fourcc':'Ssds','element_index':i, 'storage_type':'STADIUM_SIDE_LIST',
                     'stride':8,'inner_off':off,'allocation_inner_off':loc['inner']}
        if child and p['n']==child[2]:
            code, line, _ = child
            h['fourcc'] = code
            component['child_handler'] = {'va':'0x1415ecc80','line':line}
        elif off==7 and p['n']==1:
            component['role'] = 'packed_element_flags'
            component['flags'] = [dict(fourcc=c, mask=m, inverted=inv,
                                       child_handler={'va':'0x1415ecc80','line':l}) for c,m,l,inv in flags]
        else:
            return None
        return {**h,'component':component}
    if cls == 'STADIUM' and ret == 0x1408a0698:
        dates = {48:'Sbld',52:'Srbd',56:'Doco',44:'Sprl'}
        off = p['obj_off']
        if off in dates:
            code = dates[off]
            return {**prop(cls,code,choose_node(scoped[cls,code],off),off,'audited_same_slot'),
                    'join_reason':'STADIUM slot[17] passes exactly this member to the date reader 0x1408a0670'}
    if cls == 'STADIUM' and ret in (0x140ec5323,0x140ec533f,0x140ec535b,0x140ec5380):
        off = p['obj_off']
        if off is not None and 120 <= off < 124:
            h = prop(cls,'Sscl',scoped[cls,'Sscl'][0],120,'audited_packed_component',622)
            return {**h, 'component':{'role':'byte_of_packed_colour','byte_index_le':off-120,
                                       'component_mem_off':hex(off)},
                    'join_reason':'slot[17] 0x140ec4910:163 passes this+120 to 0x140ec5300; slot[2] stores packed colour at +120'}
    comp_colour = {0x1410d6224:('cfcl',304,2259),0x1410d6269:('cbcl',308,2291),
                   0x1410d62af:('ctcl',312,3708)}
    if cls=='COMP' and ret in comp_colour and p['n']==2:
        code, off, line = comp_colour[ret]
        return {**prop(cls,code,choose_node(scoped[cls,code],off),off,'audited_packed_component',line),
                'component':{'role':'three_5bit_components_to_packed_colour', 'channel_shifts':[0,5,10], 'max_component':31},
                'join_reason':'0x1407ee200:213 passes this+304; 0x1410d61d0 expands packed u16 to 4 storage bytes at component-specific offset'}
    if cls == 'COMP' and ret == 0x1407ef6c1:
        return {**prop(cls,'CPdl',scoped[cls,'CPdl'][0],272,'audited_vector_count'),
                'component':{'role':'vector_count','element_stride_in_pointer_vector':8,
                             'unobserved_element_layout':[
                                 {'role':'unresolved_tag','width':1,'reader_line':13},
                                 {'role':'packed_team_reference','width':8,'inner_off':0,'reader_line':20,'child_fourcc':'team','prop_line':23},
                                 {'role':'year','width':2,'inner_off':8,'reader_line':31,'child_fourcc':'year','prop_line':13},
                                 {'role':'points','width':1,'inner_off':10,'reader_line':35,'child_fourcc':'pnts','prop_line':26},
                                 {'role':'reason','width':1,'inner_off':11,'reader_line':39,'child_fourcc':'reas','prop_line':33}],
                             'element_reader_va':'0x1410e3aa0','element_property_va':'0x1410e3cf0'}, 
                'join_reason':'0x1407ee200:1185 reads v197; :1192 gates allocation, :1243 stores vector at +272; :1272–1308 creates COMP_POINTS_DEDUCTION entries'}
    if cls in ('TEAM','NATIONAL_TEAM') and p['reader'].get('va')=='0x140be82d0':
        code = {0x140be82f6:'Ttyp',0x140be83f8:'Tlna',0x140be842c:'Tsna'}.get(ret)
        if code:
            off = {'Ttyp':40,'Tlna':24,'Tsna':32}[code]
            return {**prop('TEAM_BASE',code,scoped['TEAM_BASE',code][0],off,'audited_same_slot'),
                    'join_reason':'TEAM shared reader calls TEAM_BASE slot implementation with identical this; TEAM slot[2] delegates likewise'}
    return None


ZH = {
    'Name':'名称', 'Short Name':'简称', 'Nation':'国家', 'City':'城市', 'Continent':'大洲',
    'Division':'联赛级别所在赛事', 'Stadium':'球场', 'Nearby Stadium':'附近球场',
    'Capacity':'容量', 'Seating Capacity':'座席容量', 'Expansion Capacity':'扩建容量',
    'Used Capacity':'使用容量', 'Seat Colour':'座椅颜色', 'Date Built':'建成日期',
    'Next Division':'下赛季联赛', 'Last Division':'上赛季联赛', 'Team Type':'球队类别',
    'Captain':'队长', 'Vice-Captain':'副队长', 'Points Deductions':'扣分记录',
    'Reputation':'声望', 'Level':'级别', 'Youth Rating':'青训评分', 'Status':'状态',
    'Minimum Age':'最低年龄', 'Maximum Age':'最高年龄', 'Division Level':'联赛金字塔级别',
    'Stadium Sides':'球场看台', 'Controlled Attribute Difference':'受控属性差值（看台字段）',
    'Age':'年龄', 'Seated':'设有座位', 'In Use':'使用中', 'Temporarily Closed':'暂时关闭',
    'Has Tunnel':'有球员通道', 'Has Roof':'有顶棚', 'Has Roof Support':'有顶棚支柱',
    'Is Renovation':'是否翻新', 'International Slots Outgoing':'国际席位输出（XML 名称）',
    'Trophy Type':'奖杯类型', 'Based Nation':'所在地国家', 'Continental Cup Nation':'洲际杯赛归属国家',
    'Date Of Current Ownership':'当前所有权起始日期', 'Lowest Official Category Allowed':'允许的最低裁判级别',
    'Year Association Formed':'足协成立年份', 'Attacking':'进攻倾向', 'Currency':'货币',
    'Depth':'防线深度', 'Directness':'传球直接程度', 'Economic Factor':'经济因子',
    'FA Financial Power':'足协财力', 'Year Affiliated':'加入组织年份', 'Year Affiliated to Federation':'加入联合会年份',
    'Worldwide Governing Body Full Member':'全球管理组织正式成员', 'Flamboyancy':'华丽程度',
    'Flexibility':'灵活性', 'Foreign Manager Likelihood':'聘用外籍主教练倾向', 'FA Patience':'足协耐心',
    'Free Roles':'自由角色使用倾向', 'Ranking Points':'排名积分', 'Gain Nationality Type':'取得国籍方式',
    'Game Importance':'足球重视程度', 'Marking':'盯人倾向', 'Max. Youth Age':'青少年最高年龄',
    'Does Not Allow Dual Nationality':'不允许双重国籍', 'Offside':'越位战术倾向', 'Pressing':'压迫倾向',
    'Region':'地区', 'State Of Development':'发展程度', 'Sitting Back':'退守倾向', 'Tempo':'节奏',
    'Allow Multiple Assistant Managers':'允许多名助理教练', 'Use of Playmaker':'使用组织核心倾向',
    'Width':'战术宽度', 'Years To Gain Nationality':'取得国籍所需年数', 'Player Gender':'球员性别',
    'Build Date':'建成日期', 'Capacity For All-Seater Competitions':'全座席赛事容量', 'Stadium Decay':'球场老化程度',
    'Pitch Deterioration Rate':'草皮损耗率', 'Environment':'球场环境', 'Pitch Length for International Matches':'国际比赛场地长度',
    'Latitude':'纬度', 'Longitude':'经度', 'Minimum Pitch Length':'最短场地长度', 'Minimum Pitch Width':'最小场地宽度',
    'Maximum Pitch Length':'最大场地长度', 'Maximum Pitch Width':'最大场地宽度', 'Owner Type':'所有者类型',
    'Pitch Length':'场地长度', 'Pitch Relay Required Date':'场地需重铺日期', 'Pitch Recovery Rate':'草皮恢复率',
    'Pitch Condition':'草皮状况', 'Pitch Width':'场地宽度', 'Re-Build Date':'重建日期', 'Pitch Type':'球场草皮类型',
    'State':'状态', 'Used By National U19 Team':'国家 U19 队使用', 'Used By National U21 Team':'国家 U21 队使用',
    'Used By National Team':'国家队使用', 'Pitch Width for International Matches':'国际比赛场地宽度',
    'Next Other Division':'下一年度其他赛事', 'Division Entered In':'已报名参加的联赛', 'Type':'类型',
    'Uses Seated Stadiums Only':'只使用全座席球场', 'Uses Extra Officials':'使用额外裁判',
    'Overriden Subs Rules':'覆盖替补规则',
    'Foreground Colour':'前景色', 'Background Colour':'背景色', 'Trim Colour':'饰边色',
    'Stage Name':'阶段名称', 'Has Digital Ad Hoarding':'有数字广告牌',
    'Not Used In Continental Final':'不用于洲际决赛', 'Is Covered':'有遮盖',
    'Retractable Roof':'可伸缩顶棚', 'Has Undersoil Heating':'有地加热系统',
    'Extinct':'不再使用', 'Is Training Ground':'训练场', 'Training Ground':'训练基地',
    'Registered Teams':'注册球队', 'Parent Competition':'上级赛事',
    'Star Player':'明星球员', 'Important Player':'重要球员', 'Regular Starter':'常规首发',
    'Squad Player':'轮换球员', 'Fringe Player':'边缘球员', 'Hot Prospect':'潜力新秀', 'Youngster':'青年球员',
    'Manager Only':'仅主教练', 'Frequency':'频率', 'Minimum Questions':'最少问题数',
    'Maximum Questions':'最多问题数', 'Obligatory':'是否必需',
    'Winter Ball Start Date':'冬季用球启用日期', 'Winter Ball End Date':'冬季用球停用日期',
    'Winter Ball Colour':'冬季用球颜色', 'Uses Goal-line Technology':'使用门线技术',
    'Video Assistant Referee':'视频助理裁判', 'Enable VAR Database Settings':'启用数据库 VAR 设置',
    'VAR - From Date':'VAR 生效日期', 'VAR - TV Matches Only':'VAR 仅适用于电视转播比赛',
    'VAR - From Stage Onwards (Main Stage Name)':'VAR 起始主阶段',
    'VAR - From Stage Onwards (Sub Stage Name)':'VAR 起始子阶段',
    'Uses Goal-line Technology - From Date':'门线技术生效日期',
    'Uses Goal-line Technology - TV Matches Only':'门线技术仅适用于电视转播比赛',
    'Uses Goal-line Technology - From Stage Onwards (Main Stage Name)':'门线技术起始主阶段',
    'Uses Goal-line Technology - From Stage Onwards (Sub Stage Name)':'门线技术起始子阶段',
    'Languages':'语言', 'Agreements':'协议',
    'Nation Transfer Preferences':'国家转会偏好', 'Continent Transfer Preferences':'大洲转会偏好',
    'Region Transfer Preferences':'地区转会偏好', 'Language':'语言', 'Percentage':'百分比',
    'Agreement':'协议', 'Start Date':'开始日期', 'End Date':'结束日期',
    'Rating':'评级', 'Scouting Knowledge':'球探了解度', 'Affiliated Club':'附属俱乐部',
    'Team':'球队', 'Year':'年份', 'Info':'记录信息', 'Rich Benefactor':'富有资助者',
    'North Boundary (Regional Division)':'地区联赛北界', 'South Boundary (Regional Division)':'地区联赛南界',
    'East Boundary (Regional Division)':'地区联赛东界', 'West Boundary (Regional Division)':'地区联赛西界',
    'Rich Benefactor Increases Starting Finances':'富有资助者增加初始资金',
    'Transfer Embargo Type':'转会禁令类型', 'Transfer Embargo Age Restriction':'转会禁令年龄限制',
    'Transfer Embargo Start Date':'转会禁令开始日期', 'Transfer Embargo End Date':'转会禁令结束日期',
    'Transfer Embargo Appeal Date (Must Be Before Start)':'转会禁令申诉日期（必须早于开始日期）',
    'Average Match Ticket Price':'平均单场票价', 'Average Season Ticket Price':'平均季票价格',
    'Other Income':'其他收入', 'Total Value':'总金额', 'Renew Income':'续期收入', 'Fixed Value':'固定金额',
    'Regional Divisions':'地区联赛', 'Competition':'赛事',
}


# Wire blobs stay held: these slices do not name bytes they do not cover.
FINANCE_SLICES = {
    0x14115ae9a: (49,3,[(0,1,'Chaf',6344,69),(2,1,'Cpfa',4582,43)]),
    0x14115aeb0: (36,13,[(0,4,'Cesd',5716,213),(4,4,'Ceed',5692,177),
                          (8,4,'Cead',5984,139),(12,1,'CteA',2348,56)]),
    0x14115aed8: (16,20,[(0,4,'Cmtp',6455,91),(4,4,'Casp',8816,232)]),
}


def partial_finance(cls, evidence, xml):
    if cls not in ('CLUB','LEAGUE_BODY_CLUB') or not evidence:
        return []
    parts = [p for e in evidence for p in e['parts']]
    ret = int(parts[0]['caller'],16)
    if ret not in FINANCE_SLICES:
        return []
    off,n,fields = FINANCE_SLICES[ret]
    for p in parts:
        loc = p['allocation']
        if (int(p['caller'],16)!=ret or p['n']!=n or not loc or loc['inner']!=off or
                loc['vptr']!='0x141d6ab78' or [[336,0]] not in loc['routes']):
            return []
    return [dict(wire_slice_off=rel, width=width, inner_off=off+rel, **labels(code,xml),
                 **audited(cls,code,336,dispatch,
                           'CLUB slot[2] forwards through this+336 vtable offset 24 to CLUB_FINANCE_BASE; only this exact slice is linked',
                           leaf('subobject_member',None,off+rel,0x14115fe40,line)))
            for rel,width,code,dispatch,line in fields]


def labels(code, xml, owner=None):
    field = xml['fields'][code]
    name = field['name']
    file = {'CLUB':'club', 'LEAGUE_BODY_CLUB':'club', 'COMP':'comp', 'NATION':'nation',
            'NATIONAL_TEAM_CONTAINER':'national team container'}.get(owner)
    prefixes = [f'{f}::{name}' for f in field['files'] if file is None or f.endswith(f'/{file}.xml')]
    enums = {k:xml['enums'][k] for k in prefixes if k in xml['enums']}
    return dict(name=name, name_zh=ZH.get(name), xml=field, enums=enums)


def main():
    import argparse
    import json
    from w5_01_ida_lines import WORK
    p = argparse.ArgumentParser(description=__doc__)
    m = p.add_mutually_exclusive_group(required=True)
    m.add_argument('--inspect', action='store_true')
    m.add_argument('--selftest', action='store_true')
    a = p.parse_args()
    if a.selftest:
        return int(not OWNERS or not cfg.FM27_SCHEMA_INDEX.is_file())
    def load(p):
        return json.loads(p.read_bytes())
    for line in diagnostic(load(WORK/'replay.json'),load(WORK/'reader_lines.json'),
                           load(EXT2/'fourcc_mem_map.json'),load(cfg.FM27_SCHEMA_INDEX)):
        print(line)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
