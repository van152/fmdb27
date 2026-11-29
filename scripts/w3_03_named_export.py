"""Evidence-graded wire-column inventory and streaming named FM27 export."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import sys

import fm27_config as cfg
import w2_01_fm27_reader as w
from w3_01_fk_graph import programs
from w3_03_language import FmfArchive, english, name_pool_audit
from w3_03_summary_l3 import decode_summary
from w3_03_summary_links import crosscheck

OUT = cfg.SCRATCH_DIR / 'w3_03_summary_named' / 'out'
MASTER = cfg.REPORTS_DIR / 'ext2_master_l3_schema.json'
FK = cfg.SCRATCH_DIR / 'w3_01_roundtrip' / 'out' / 'fk_graph_79tables.json'

# Direct compact-read -> pointer member -> property paths.  The getter and
# reader inspect the same destination, not merely equal sample values.
SUPPLEMENTS = {
    (3,'0/0'): ('Cnti','0xd8','0x1408c9f78 → 0x1408ed8b0 (Cnti/Cnat both write this+216)'),
    (3,'0/4'): ('Ccty','0xf8','0x1408ca070 → 0x1408ed8b0; W3-01 city ordinal'),
    (3,'0/6'): ('Cnam','0xc0','0x1408ca0fa → 0x1408ed8b0 (Cnam → TCln)'),
    (3,'0/7'): ('Csnm','0xc8','0x1408ca13a → 0x1408ed8b0 (Csnm → TCsn)'),
    (24,'10/3'): ('Tdvi','0x50','0x140a99a80 → 0x140aaf3f0'),
    (24,'10/4'): ('Tldi','0x60','0x140a99ab1 → 0x140aaf3f0'),
    (24,'10/5'): ('Tndi','0x58','0x140a99ae2 → 0x140aaf3f0'),
    (24,'10/6'): ('Tsti','0x78','0x140a99b13 → 0x140aaf3f0'),
    (25,'0/11'): ('cnti','0x60','0x1407ee200 → 0x14080b800 (cnti writes this+96)'),
}

SHOW_CLUB = (602, 680, 915, 1708, 2000104296, 2000104574, 2000167899)
SHOW_NATION = (765, 769, 771, 776, 796)
SHOW_LEAGUE = (11, 16, 22, 32, 67)
SHOW_STADIUM = (680, 1040, 102969, 5114336, 8700726)
EXPECTED_HOME = dict(zip(SHOW_CLUB,(5114336,680,8700726,1040,5114336,29010962,31041532)))

class ValidationError(ValueError):
    pass


def require(ok, detail):
    if not ok:
        raise ValidationError(detail)


def load(path):
    return json.loads(path.read_bytes())


def write(name, doc):
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / name
    temp = target.with_suffix('.tmp')
    temp.write_text(json.dumps(doc, ensure_ascii=True, indent=2)+'\n', encoding='utf-8')
    temp.replace(target)


def grammar(arch, tid):
    mode, spec, flags, _, _ = w._profiles()[arch, tid]
    if mode == 'fixed':
        return {flags[0]: spec}
    if mode == 'variable':
        return programs(arch, tid)
    require(mode == 'empty', f'{arch}/{tid}: missing grammar')
    return {}


def op_parts(op):
    if isinstance(op, int):
        return 'scalar', op, ()
    if op == 's':
        return 'string', 4, ()
    if op[0] == 'held':
        return 'held', 0, ()
    return op


def pathstr(parts):
    return '/'.join(map(str, parts))


def describe(ops, path):
    for i, op in enumerate(ops):
        key = (*path, i)
        kind, width, body = op_parts(op)
        yield pathstr(key), dict(wire_kind=kind, width=abs(width), signed_control=width<0)
        if kind == 'v':
            yield from describe(body, (*key, '*'))
        elif kind in ('if', 'tag', 'switch'):
            for j, (_, sub) in enumerate(body):
                yield from describe(sub, (*key, j))


def read_columns(ops, flag, b, row):
    """Yield canonical grammar path, occurrence path, member offset, width, value."""
    p = row['offset'] + 1
    end = row['end_offset'] - 12

    def take(n):
        nonlocal p
        start = p
        p += n
        require(p <= end, f'column cursor overrun at {start}')
        return b[start:p]

    def scan(block, path, occurrence):
        for j, op in enumerate(block):
            key = (*path, j)
            atkey = (*occurrence, j)
            at = p
            kind, width, subs = op_parts(op)
            require(kind != 'held', f'held branch {op}')
            raw = take(abs(width))
            if kind == 'scalar':
                value = int.from_bytes(raw, 'little') if width in w.UINT else raw.hex()
            else:
                value = int.from_bytes(raw, 'little', signed=width<0)
            if kind == 'string':
                value = take(value).decode('utf8', 'surrogateescape')
            yield pathstr(key), pathstr(atkey), at, p-at, value
            if kind == 'v':
                for k in range(value):
                    yield from scan(subs, (*key, '*'), (*atkey, k))
            elif kind in ('tag', 'if', 'switch'):
                for k, (test, block2) in enumerate(subs):
                    if kind == 'switch':
                        active = value == test
                    else:
                        cmp, literal = test.split()
                        n = int(literal)
                        active = {'==':value==n, '!=':value!=n, '>=':value>=n, '<':value<n}[cmp]
                    if active:
                        yield from scan(block2, (*key, k), (*atkey, k))

    yield from scan(ops, (flag,), (flag,))
    require(p == end, f'column cursor did not close: {p} != {end}')


def inventory(archives):
    master = {(t['archive'],t['table_id']):t for t in load(MASTER)['tables']}
    traces = {(t['archive'],t['table_id']):t for t in load(w.TRACE)['tables']}
    graph = load(FK)
    xml = load(cfg.FM27_SCHEMA_INDEX)
    fks = defaultdict(list)
    for edge in graph['edges']:
        fks[edge['source'],edge['column'].split(':')[0]].append(edge)
    tables = {}
    expected = {(a, tid) for a,obj in archives.items() for tid in obj.entries}
    require(len(expected) == 79 and master.keys() == traces.keys() == expected, 'table namespace mismatch')
    for a, tid in sorted(expected):
        ident = f'{a}/{tid}'
        arc = archives[a]
        ops = grammar(a,tid)
        columns = {p:d for flag, block in ops.items() for p,d in describe(block, (flag,))}
        t = master[a,tid]
        trace = traces[a,tid]
        samples = {r['row']:r for r in trace['wire_traces']}
        by_read = defaultdict(list)
        for field in t['fields']:
            by_read[field['wire_pos'],field['wire_len'],field.get('caller')].append(field)
        b = arc.payload(tid)
        require(hashlib.sha256(b).hexdigest() == trace['payload_sha256'], f'{ident}: trace payload mismatch')
        observed = defaultdict(set)
        candidates = defaultdict(dict)
        state = {}
        for row in w._walk(arc,tid,b,state,False,True):
            sample = samples.get(row['ordinal'])
            if sample is None:
                continue
            require((sample['flag'],sample['row_start'],sample['row_len']) ==
                    (row['flag'],row['offset'],row['end_offset']-row['offset']-1), f'{ident}: trace row mismatch')
            reads = defaultdict(list)
            for rd in sample['reads']:
                reads[rd['wire_pos'],rd['n']].append(rd)
            for path, _, pos, size, _ in read_columns(ops[row['flag']],row['flag'],b,row):
                observed[path].add(row['ordinal'])
                c = columns[path]
                if row['ordinal'] == 0:
                    c.setdefault('row0_offsets', []).append(pos-row['offset'])
                n = c['width'] if c['wire_kind']=='string' else size
                for rd in reads[pos,n]:
                    for m in by_read[pos,n,rd['caller']]:
                        if m.get('obj_off') != rd.get('obj_off') or not m.get('fourcc'):
                            continue
                        k = (m['fourcc'],m.get('getter_cite'),rd['caller'],m.get('mem_off'))
                        candidates[path][k] = {f:m.get(f) for f in ('fourcc','fourcc_all','getter_cite','caller','mem_off','c_type','match_via','access_kind','bitmask','matched_class')}
        require(state.get('footer_closed'), f'{ident}: footer not closed')
        for path,c in columns.items():
            c['sample_rows'] = len(observed[path])
            ev = list(candidates[path].values())
            c['master_candidates'] = ev
            edges = fks[ident,path]
            if edges:
                c['foreign_keys'] = edges
            # Interior/array-region matches and many-code getters are not one-to-one.
            exact = {e['fourcc'] for e in ev if e['match_via'] in ('primary','mem_offset')
                     and e['access_kind'] == 'direct_field' and not e['bitmask']
                     and set(e['fourcc_all']) == {e['fourcc']}}
            codes = {e['evidence'] for e in edges if e['confidence']=='corroborated' and e['evidence'] in ('Cnat','Ccty')}
            if codes:
                c['supplement_cite'] = 'editor.exe 0x1408c9f00; W3-01 compact CLUB read and ordinal-domain check'
            accepted = codes or exact
            spath = path
            if tid == 3 and path in ('12/1','12/5','12/7','12/8'):
                spath = f'0/{int(path.split("/")[1])-1}'
            if (a == 'server' or tid == 3) and (tid,spath) in SUPPLEMENTS:
                code, mem, cites = SUPPLEMENTS[tid,spath]
                accepted = {code}
                if spath != path:
                    cites = '0x140f8b760 (leading u32, calls shared reader); '+cites
                c['supplement_cite'] = {'binary':'editor.exe','mem_off':mem,'chain':cites}
            code = next(iter(accepted)) if len(accepted)==1 else None
            x = xml['fields'].get(code) if code else None
            if code:
                c['fourcc'] = code
            if code == 'Cnti' and tid == 3:
                c['aliases'] = ['Cnat']
            if x and x.get('name'):
                c['name'] = x['name']
                c['xml'] = x
                enums = [f'{f}::{x["name"]}' for f in x['files'] if f'{f}::{x["name"]}' in xml['enums']]
                if enums:
                    c['enums'] = {e:xml['enums'][e] for e in enums}
            if code in ('Tdvi','Tldi','Tndi','Tsti') and a == 'server' and tid == 24 and path.startswith('10/'):
                c.setdefault('foreign_keys', []).append(dict(
                    target='server/21' if code=='Tsti' else 'server/25', target_key='ordinal',
                    confidence='L3', evidence=c['supplement_cite']))
            c['status'] = 'named' if c.get('name') else 'ambiguous' if len(accepted)>1 or ev else 'held'
        named = sum(c['status']=='named' for c in columns.values())
        tables[ident] = dict(classes=t['factory_variants'], rows=state['rows_decoded'],
                             reader_vas=state['reader_vas'], reader_slot=state['reader_slot'],
                             coverage=dict(named=named, total=len(columns), ratio=named/len(columns) if columns else None),
                             columns=columns)
    attached = sum('column' in edge for t in tables.values() for c in t['columns'].values()
                   for edge in c.get('foreign_keys',[]))
    require(attached == len(graph['edges']), 'orphaned FK graph edge')
    return dict(binary='editor.exe', db_version=cfg.DB_VERSION, table_count=len(tables),
                foreign_key_edges=attached, tables=tables, L4=0)


def iter_named_rows(arch, tid, inventory_doc, archive=None):
    """Stream rows with evidence-backed names; never replace an unknown with a guess."""
    arc = archive if archive is not None else w.FM27Archive(arch)
    table = inventory_doc['tables'][f'{arch}/{tid}']
    ops = grammar(arch,tid)
    b = arc.payload(tid)
    for row in w._walk(arc,tid,b,{},False,True):
        row['columns'] = [dict(path=path, occurrence=occurrence, row_off=pos-row['offset'], value=value,
                               **({k:table['columns'][path][k] for k in ('name','fourcc') if k in table['columns'][path]}))
                          for path,occurrence,pos,_,value in read_columns(ops[row['flag']],row['flag'],b,row)]
        yield row


def cards(arc):
    """Independent joins on physical member ordinals and English UID keys."""
    lang = FmfArchive('lang')
    texts = {tid:english(lang,tid) for tid in (2,3,9,21,25)}

    def select(tid, uids=(), ordinals=(), all_rows=False, paths=()):
        data = arc.payload(tid)
        ops = grammar('server',tid)
        result = []
        for r in w._walk(arc,tid,data,{},False,True):
            if all_rows or r['uid'] in uids or r['ordinal'] in ordinals:
                cells = ({p:v for p,_,_,_,v in read_columns(ops[r['flag']],r['flag'],data,r) if p in paths}
                         if paths else {})
                result.append(dict(uid=r['uid'],ordinal=r['ordinal'],flag=r['flag'],cells=cells))
        return result

    def reference(tid,row):
        uid = row['uid']
        return dict(uid=uid,ordinal=row['ordinal'],name=texts[tid][uid][0])

    def scalar(r,j):
        return r['cells'][f'{r["flag"]}/{j}']

    clubs = select(3, SHOW_CLUB, paths=('0/0','0/4','0/6','0/7','0/17'))
    teams = {r['uid']:r for r in select(24,SHOW_CLUB,paths=('10/3','10/6','10/27'))}
    nations = {r['ordinal']:r for r in select(10,SHOW_NATION)}
    ntcs = defaultdict(list)
    for r in select(9,all_rows=True,paths=('0/61',)):
        ntcs[scalar(r,61)].append(r)
    league_ord = {scalar(r,3) for r in teams.values()}
    leagues = {r['ordinal']:r for r in select(25,SHOW_LEAGUE,league_ord,paths=('0/11',))}
    stadium_ord = {scalar(r,6) for r in teams.values()} | {scalar(r,17) for r in clubs}
    stadia = {r['ordinal']:r for r in select(21,SHOW_STADIUM,stadium_ord,paths=('0/72',))}
    city_ord = {scalar(r,72) for r in stadia.values()} | {scalar(r,4) for r in clubs}
    cities = {r['ordinal']:r for r in select(2,ordinals=city_ord)}
    nation_cards = []
    for n in nations.values():
        pair = ntcs[n['ordinal']]
        require(len(pair)==2 and sum(r['uid']==n['uid'] for r in pair)==1, 'NTC pair mismatch')
        nation_cards.append(dict(**reference(9,n),
            ntc_containers=[dict(uid=r['uid'], ordinal=r['ordinal'],
                                 category='men' if r['uid']==n['uid'] else 'women') for r in pair]))
    named_nations = {n['ordinal']:n for n in nation_cards}
    def place(r):
        city = cities.get(scalar(r,72))
        return dict(**reference(21,r),city=reference(2,city) if city is not None else None)
    club_cards = []
    for r in clubs:
        t = teams[r['uid']]
        n = named_nations[scalar(r,0)]
        lang_rec = texts[3][r['uid']]
        require(scalar(t,27)==r['ordinal'], 'team–club mismatch')
        require(scalar(r,6)==lang_rec[0] and scalar(r,7)==lang_rec[2] and scalar(r,0)==lang_rec[11],
                'numbered and English CLUB names/nation disagree')
        div = leagues[scalar(t,3)]
        require(scalar(div,11)==n['ordinal'], 'club nation differs from division nation')
        home = stadia[scalar(t,6)]
        training = stadia[scalar(r,17)]
        require(home['uid']==EXPECTED_HOME[r['uid']], f'{r["uid"]}: home stadium UID differs from fixture')
        club_cards.append(dict(**reference(3,r),short_name=lang_rec[2],
            category={0:'men',1:'women'}[lang_rec[10]], nation=n['name'],
            city=reference(2,cities[scalar(r,4)]), home_stadium=place(home),
            club_stadium_reference=place(training), club_stadium_reference_status='role held; distinct from TEAM home in these rows',
            division=reference(25,div), team_uid=t['uid'], team_ordinal=t['ordinal'],
            year_founded=None, year_founded_status='held: Cyfn subobject identified, archive wire field not verified'))
    league_cards = [dict(**reference(25,r),nation=named_nations[scalar(r,11)]['name'])
                    for r in leagues.values() if r['uid'] in SHOW_LEAGUE]
    stadium_cards = [place(r) for r in stadia.values() if r['uid'] in SHOW_STADIUM]
    require(tuple(map(len,(club_cards,nation_cards,league_cards,stadium_cards)))==(7,5,5,5), 'showcase incomplete')
    require({r['category'] for r in club_cards}=={'men','women'}, 'showcase gender mix')
    pools = name_pool_audit(FmfArchive('server'))
    require(all(p['closure']['ok'] for p in pools), 'name pool did not close')
    summary_audit = crosscheck(decode_summary(cfg.dat_path('summary.dat').read_bytes()), select)
    require(summary_audit['nation_links']==summary_audit['ntc_pair_links']==251,
            'summary ordinal and NTC references disagree')
    require(all(x['present']==x['total'] for x in summary_audit['record_uid_lists'].values()),
            'summary record UID lists disagree')
    return dict(clubs=club_cards,nations=nation_cards,leagues=league_cards,stadiums=stadium_cards,
                person_name_pools=pools, name_source='lang_db.dat English language ID 8; UID lookup',
                verification='CLUB name, short name and nation checked against English member; TEAM parent and division nation checked by ordinal; home stadium confirmed against expected UIDs'), summary_audit


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build', action='store_true')
    mode.add_argument('--selftest', action='store_true')
    mode.add_argument('--table', metavar='ARCH/ID', help='stream JSONL using the built inventory')
    parser.add_argument('--limit', type=int, help='optional row limit for --table')
    args = parser.parse_args(argv)
    if args.limit is not None and (not args.table or args.limit < 0):
        parser.error('--limit expects a nonnegative row limit with --table')
    try:
        if args.table:
            from itertools import islice
            table_doc = load(OUT/'fm27_named_columns_79of79.json')
            if args.table not in table_doc['tables']:
                parser.error(f'unknown table: {args.table}')
            arch, tid = args.table.split('/')
            rows = iter_named_rows(arch,int(tid),table_doc)
            for row in rows if args.limit is None else islice(rows,args.limit):
                print(json.dumps(row,ensure_ascii=True))
            return 0
        archives = {a:w.FM27Archive(a) for a in ('server','client')}
        result = inventory(archives)
        showcase, audit = cards(archives['server'])
        if args.build:
            write('fm27_named_columns_79of79.json', result)
            write('showcase_entities.json', showcase)
            write('summary_crosscheck.json', audit)
        require(result['table_count']==79, 'missing tables')
        require(result['foreign_key_edges']==44, 'missing FK evidence')
        n = sum(t['coverage']['named'] for t in result['tables'].values())
        total = sum(t['coverage']['total'] for t in result['tables'].values())
        print(f'79 tables / 44 FK edges; {n}/{total} named grammar columns')
    except (ValidationError, w.WireError) as ex:
        print(f'Validation failed: {ex}', file=sys.stderr)
        return 1
    except Exception as ex:
        print(f'Fatal: {ex}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
