#!/usr/bin/env python3
"""Fast fuzzy CLI for the FM27 v27.0.1 RTTI/vftable atlas."""
from __future__ import annotations
import argparse, json, sqlite3, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
import fm27_config as cfg
DB=HERE/'v2701_rtti_vtables.sqlite'
O4=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'

def connect():
    c=sqlite3.connect(f'file:{DB.as_posix()}?mode=ro',uri=True); c.row_factory=sqlite3.Row; return c

def matches(c,query,limit):
    # Escaped LIKE substring search; indexed exact lookup is used for full decorated names.
    exact=c.execute('select type_descriptor_rva,name from types where name=?',(query,)).fetchone()
    if exact: return [exact]
    pat='%'+query.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
    return c.execute("select type_descriptor_rva,name from types where name like ? escape '\\' collate nocase order by name limit ?",(pat,limit)).fetchall()

_O4_CONN=None
def get_class(c,td,name):
    locs=c.execute('select * from locators where type_descriptor_rva=? order by col_rva',(td,)).fetchall()
    tree=[]
    for loc in locs:
        bs=c.execute('select ordinal,type_name,type_descriptor_rva,bcd_rva,contained_bases,mdisp,pdisp,vdisp,attributes from bases where col_rva=? order by ordinal',(loc['col_rva'],)).fetchall()
        tree.append({'col_rva':hex(loc['col_rva']),'chd_rva':hex(loc['chd_rva']),'bases':[dict(x) for x in bs]})
    vts=c.execute('select * from vftables where type_descriptor_rva=? order by vftable_rva',(td,)).fetchall(); vout=[]
    for vt in vts:
        slots=[]
        for s in c.execute('select slot,function_rva,exception_directory_hit from virtual_slots where vftable_rva=? order by slot',(vt['vftable_rva'],)):
            fn=s['function_rva']
            link=c.execute('select strings_json,calls_json from virtual_function_links where vftable_rva=? and slot=?',(vt['vftable_rva'],s['slot'])).fetchone()
            callers=[]
            if O4.exists():
                global _O4_CONN
                if _O4_CONN is None:
                    _O4_CONN=sqlite3.connect(f'file:{O4.as_posix()}?mode=ro',uri=True)
                callers=[{'caller_rva':hex(r[0]),'callsite_rva':hex(r[1]),'kind':r[2]} for r in _O4_CONN.execute('select fn_rva,insn_rva,kind from calls where target_fn=? order by fn_rva,insn_rva limit 100',(fn,))]
            slots.append({'slot':s['slot'],'function_rva':hex(fn),'exception_directory_hit':bool(s['exception_directory_hit']),'strings':json.loads(link['strings_json']) if link else [],'external_calls':json.loads(link['calls_json']) if link else [],'callers':callers})
        vout.append({'vftable_rva':hex(vt['vftable_rva']),'col_rva':hex(vt['col_rva']),'object_offset':vt['object_offset'],'slots':slots})
    ctors=[{'constructor_rva':hex(r['constructor_rva']),'vftable_rva':hex(r['vftable_rva']),'lea_instruction_rva':hex(r['lea_instruction_rva']),'object_offset':r['object_offset'],'evidence':r['evidence']} for r in c.execute('select * from class_constructors where type_descriptor_rva=? order by constructor_rva,vftable_rva',(td,))]
    sizes=[{'constructor_rva':hex(r['constructor_rva']),'allocation_call_rva':hex(r['allocation_call_rva']),'size_bytes':r['size_bytes'],'argument_register':r['argument_register'],'confidence':r['confidence'],'evidence':r['evidence']} for r in c.execute('select * from constructor_size_candidates where type_descriptor_rva=? order by constructor_rva',(td,))]
    return {'type_descriptor_rva':hex(td),'name':name,'inheritance':tree,'vftables':vout,'constructors':ctors,'allocation_size_candidates':sizes}

def selftest():
    checks=[]
    if not DB.exists(): return [('RTTI database exists',False)]
    try:
        c=connect()
        counts={t:c.execute(f'select count(*) from {t}').fetchone()[0] for t in ('types','locators','hierarchies','bases','vftables','virtual_slots','class_constructors','virtual_function_links','function_string_refs','function_external_calls')}
        checks += [('all required tables populated',all(counts[k]>0 for k in ('types','locators','hierarchies','bases','vftables','virtual_slots','class_constructors','virtual_function_links'))),('all virtual slots hit Exception Directory',c.execute('select count(*) from virtual_slots where exception_directory_hit<>1').fetchone()[0]==0),('slot/link cardinality agrees',counts['virtual_slots']==counts['virtual_function_links']),('every vftable links to COL',c.execute('select count(*) from vftables v left join locators l on v.col_rva=l.col_rva where l.col_rva is null').fetchone()[0]==0),('indexes exist',c.execute("select count(*) from sqlite_master where type='index' and name in ('bases_type','locators_type','vftables_type','slots_function','cc_type','cc_ctor')").fetchone()[0]==6)]
        sample=c.execute('select name from types where name like ? limit 1',('%manager%',)).fetchone()
        checks.append(('fuzzy Manager query returns result',sample is not None))
        if sample:
            rows=matches(c,sample['name'],20); checks.append(('exact class lookup works',bool(rows)))
        c.close()
        checks += [('O4 database available',O4.exists()),('architecture JSON exists',(HERE/'engine_architecture.json').exists()),('architecture Markdown exists',(HERE/'engine_architecture.md').exists())]
        if O4.exists():
            o=sqlite3.connect(f'file:{O4.as_posix()}?mode=ro',uri=True)
            got={x:o.execute(f'select count(*) from {x}').fetchone()[0] for x in ('functions','refs','calls')}; o.close()
            checks += [('O4 expected full census',got=={'functions':144550,'refs':907362,'calls':1032759})]
    except Exception as e: checks.append((f'query/selftest exception: {e}',False))
    for text,ok in checks: print(('PASS' if ok else 'FAIL')+' '+text)
    print(f'{sum(ok for _,ok in checks)}/{len(checks)} checks passed')
    return 0 if checks and all(ok for _,ok in checks) else 1

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--class',dest='query',help='fuzzy decorated or partial class name'); p.add_argument('--limit',type=int,default=20); p.add_argument('--selftest',action='store_true'); p.add_argument('--json',action='store_true',help='emit compact JSON'); a=p.parse_args()
    if a.selftest: return selftest()
    if not a.query: p.error('provide --class QUERY or --selftest')
    if a.limit<1 or a.limit>500: p.error('--limit must be 1..500')
    c=connect(); found=matches(c,a.query,a.limit)
    if not found: print(f'No class match: {a.query}',file=sys.stderr); c.close(); return 1
    results=[get_class(c,r['type_descriptor_rva'],r['name']) for r in found]; c.close()
    if a.json: print(json.dumps(results,ensure_ascii=False,indent=2)); return 0
    for x in results:
        print(f"\n{x['name']}  TD={x['type_descriptor_rva']}")
        for tree in x['inheritance']:
            print(f"  COL {tree['col_rva']} CHD {tree['chd_rva']}")
            for b in tree['bases']: print(f"    base[{b['ordinal']}] {b['type_name']} BCD={hex(b['bcd_rva'])} mdisp={b['mdisp']} contained={b['contained_bases']}")
        for vt in x['vftables']:
            print(f"  vftable {vt['vftable_rva']} object_offset={vt['object_offset']}")
            for s in vt['slots']:
                print(f"    [{s['slot']}] {s['function_rva']} strings={len(s['strings'])} external_calls={len(s['external_calls'])} callers={len(s['callers'])}")
                for q in s['strings'][:5]: print(f"      string {hex(q['rva'])}: {q['text']}")
                for q in s['external_calls'][:5]: print(f"      external call {hex(q['target_rva'])}")
                for q in s['callers'][:5]: print(f"      caller {q['caller_rva']} at {q['callsite_rva']}")
        print(f"  constructor candidates: {len(x['constructors'])}")
        for q in x['constructors'][:30]: print(f"    {q['constructor_rva']} vtable={q['vftable_rva']} LEA={q['lea_instruction_rva']}")
        for q in x['allocation_size_candidates']: print(f"  size candidate {q['size_bytes']} bytes ({q['confidence']}) ctor={q['constructor_rva']}")
    return 0
if __name__=='__main__':
    try: sys.exit(main())
    except Exception as e: print(f'ERROR: {e}',file=sys.stderr); sys.exit(2)
