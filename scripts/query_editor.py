#!/usr/bin/env python3
"""Fast, read-only queries against the M8 editor.exe static atlas."""
from __future__ import annotations
import argparse, json, sqlite3, sys
from pathlib import Path
import fm27_config as cfg

ATLAS = cfg.ROOT / 'scratch' / 'w9_marathon' / 'm8_editor_exe_full_re' / 'out' / 'editor_atlas.sqlite'
IMAGE_BASE = 0x140000000
DEFAULT_LIMIT = 50
MAX_LIMIT = 2000

def va(value: str) -> int:
    return int(value, 0)

def rva(value: str) -> int:
    n = va(value)
    return n - IMAGE_BASE if n >= IMAGE_BASE else n

def open_db() -> sqlite3.Connection:
    if not ATLAS.is_file():
        raise FileNotFoundError(f'editor atlas not found: {ATLAS}')
    db = sqlite3.connect(f'file:{ATLAS.as_posix()}?mode=ro', uri=True, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA query_only=ON')
    db.execute('PRAGMA cache_size=-32768')
    return db

def rows(db, sql, params=()):
    return [dict(x) for x in db.execute(sql, params)]

def limit_value(n: int) -> int:
    if not 1 <= n <= MAX_LIMIT:
        raise ValueError(f'--limit must be between 1 and {MAX_LIMIT}')
    return n

def summary(db):
    tables = ['functions','instructions','refs','calls','strings','types','locators','bases','vftables','virtual_slots']
    counts = {t: db.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in tables}
    meta = {x['key']: x['value'] for x in rows(db, 'SELECT key,value FROM metadata')}
    return {'atlas':str(ATLAS),'image_base':hex(IMAGE_BASE),'metadata':meta,'row_counts':counts}

def query_types(db, pattern, n):
    pat = f'%{pattern}%'
    return rows(db, 'SELECT type_descriptor_rva,name FROM types WHERE name LIKE ? ORDER BY name,type_descriptor_rva LIMIT ?', (pat,limit_value(n)))

def query_strings(db, text, n):
    return rows(db, 'SELECT rva,text FROM strings WHERE instr(lower(text),lower(?))>0 ORDER BY rva LIMIT ?', (text,limit_value(n)))

def query_function(db, address, with_instructions=False, n=300):
    a = rva(address)
    f = db.execute('SELECT begin_rva,end_rva,unwind_rva,size FROM functions WHERE begin_rva<=? AND end_rva>? ORDER BY begin_rva LIMIT 1',(a,a)).fetchone()
    if not f: return {'found':False,'query':address}
    d = dict(f); d['found']=True; d['entry_va']=hex(IMAGE_BASE+d['begin_rva']); d['end_va']=hex(IMAGE_BASE+d['end_rva'])
    d['direct_calls_out'] = rows(db,'SELECT insn_rva,target_rva,target_function_rva,kind FROM calls WHERE function_rva=? ORDER BY insn_rva LIMIT 500',(d['begin_rva'],))
    d['direct_calls_in'] = rows(db,'SELECT insn_rva,function_rva,kind FROM calls WHERE target_function_rva=? ORDER BY function_rva,insn_rva LIMIT 500',(d['begin_rva'],))
    d['refs_out'] = rows(db,'SELECT insn_rva,target_rva,kind,target_text FROM refs WHERE function_rva=? ORDER BY insn_rva LIMIT 500',(d['begin_rva'],))
    if with_instructions:
        d['instructions'] = rows(db,'SELECT insn_rva,size,mnemonic,op_str,hex(bytes) AS bytes FROM instructions WHERE function_rva=? ORDER BY insn_rva LIMIT ?',(d['begin_rva'],limit_value(n)))
    return d

def query_vtables(db, text, n):
    if text.lower().startswith('0x') or text.isdigit():
        addr = rva(text)
        sql='SELECT vftable_rva,col_rva,type_descriptor_rva,type_name,object_offset,slot_count,all_slots_exception_valid FROM vftables WHERE vftable_rva=? OR col_rva=? ORDER BY vftable_rva LIMIT ?'
        data=rows(db,sql,(addr,addr,limit_value(n)))
    else:
        data=rows(db,'SELECT vftable_rva,col_rva,type_descriptor_rva,type_name,object_offset,slot_count,all_slots_exception_valid FROM vftables WHERE type_name LIKE ? ORDER BY type_name,vftable_rva LIMIT ?',(f'%{text}%',limit_value(n)))
    for d in data:
        d['vftable_va']=hex(IMAGE_BASE+d['vftable_rva']); d['col_va']=hex(IMAGE_BASE+d['col_rva'])
        d['slots']=rows(db,'SELECT slot,function_rva,exception_directory_hit FROM virtual_slots WHERE vftable_rva=? ORDER BY slot',(d['vftable_rva'],))
        for s in d['slots']: s['function_va']=hex(IMAGE_BASE+s['function_rva'])
    return data

def query_edges(db, addr, direction, kind, n):
    target=rva(addr); lim=limit_value(n)
    if kind=='refs':
        if direction=='incoming':
            return rows(db,'SELECT insn_rva,function_rva,target_rva,kind,target_text FROM refs WHERE target_rva=? ORDER BY function_rva,insn_rva LIMIT ?',(target,lim))
        return rows(db,'SELECT insn_rva,function_rva,target_rva,kind,target_text FROM refs WHERE function_rva=? ORDER BY insn_rva LIMIT ?',(target,lim))
    if direction=='incoming':
        return rows(db,'SELECT insn_rva,function_rva,target_rva,target_function_rva,kind FROM calls WHERE target_function_rva=? ORDER BY function_rva,insn_rva LIMIT ?',(target,lim))
    return rows(db,'SELECT insn_rva,function_rva,target_rva,target_function_rva,kind FROM calls WHERE function_rva=? ORDER BY insn_rva LIMIT ?',(target,lim))

def query_hierarchy(db, name, n):
    lim=limit_value(n)
    locs=rows(db,'SELECT l.col_rva,l.type_descriptor_rva,l.object_offset,l.cd_offset,l.chd_rva FROM locators l JOIN types t ON t.type_descriptor_rva=l.type_descriptor_rva WHERE t.name LIKE ? ORDER BY l.col_rva LIMIT ?',(f'%{name}%',lim))
    for x in locs:
        x['col_va']=hex(IMAGE_BASE+x['col_rva'])
        x['bases']=rows(db,'SELECT ordinal,type_name,contained_bases,mdisp,pdisp,vdisp,attributes FROM bases WHERE col_rva=? ORDER BY ordinal',(x['col_rva'],))
    return locs

def selftest():
    db=open_db()
    assert db.execute('SELECT count(*) FROM functions').fetchone()[0] == 69401
    assert db.execute('SELECT count(*) FROM vftables').fetchone()[0] == 2733
    assert db.execute('SELECT count(*) FROM virtual_slots').fetchone()[0] == 5339
    assert db.execute('SELECT count(*) FROM functions WHERE begin_rva=?',(0x0fd9b90,)).fetchone()[0] == 1
    assert db.execute("SELECT count(*) FROM types WHERE name LIKE '%ACTUAL_PLAYER@db@@'").fetchone()[0] >= 1
    assert query_function(db,'0x140fd9b90')['found']
    assert query_strings(db,'fm_db_summary',10)
    db.close()

def build_parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--selftest',action='store_true',help='run atlas integrity/query checks (exit 0 on success)')
    p.add_argument('--atlas',type=Path,help='override atlas path (read-only)')
    p.add_argument('--limit',type=int,default=DEFAULT_LIMIT,help=f'result cap, 1..{MAX_LIMIT} (default {DEFAULT_LIMIT})')
    p.add_argument('--instructions',action='store_true',help='include function instruction listing')
    p.add_argument('--instruction-limit',type=int,default=300)
    sub=p.add_subparsers(dest='command')
    sub.add_parser('stats',help='atlas metadata and row counts')
    q=sub.add_parser('types',help='search RTTI type names'); q.add_argument('query')
    q=sub.add_parser('strings',help='search candidate ASCII strings'); q.add_argument('query')
    q=sub.add_parser('function',help='inspect function at VA or RVA'); q.add_argument('address')
    q=sub.add_parser('vtable',help='search vftable by RTTI substring or address'); q.add_argument('query')
    q=sub.add_parser('hierarchy',help='show COL/base descriptors for class-name substring'); q.add_argument('query')
    q=sub.add_parser('refs',help='RIP-relative reference rows'); q.add_argument('address'); q.add_argument('--direction',choices=['incoming','outgoing'],default='incoming')
    q=sub.add_parser('calls',help='direct call rows'); q.add_argument('address'); q.add_argument('--direction',choices=['incoming','outgoing'],default='incoming')
    return p

def main(argv=None):
    args=build_parser().parse_args(argv)
    try:
        if args.selftest:
            selftest(); print('selftest: OK'); return 0
        if not args.command: build_parser().print_help(); return 2
        global ATLAS
        if args.atlas: ATLAS=args.atlas.resolve()
        db=open_db(); n=limit_value(args.limit)
        if args.command=='stats': result=summary(db)
        elif args.command=='types': result=query_types(db,args.query,n)
        elif args.command=='strings': result=query_strings(db,args.query,n)
        elif args.command=='function': result=query_function(db,args.address,args.instructions,args.instruction_limit)
        elif args.command=='vtable': result=query_vtables(db,args.query,n)
        elif args.command=='hierarchy': result=query_hierarchy(db,args.query,n)
        elif args.command in ('refs','calls'): result=query_edges(db,args.address,args.direction,args.command,n)
        else: raise ValueError(f'unknown command: {args.command}')
        db.close()
        print(json.dumps(result,ensure_ascii=False,indent=2,default=str)); return 0
    except (ValueError,sqlite3.Error,OSError) as e:
        print(f'query_editor: {type(e).__name__}: {e}',file=sys.stderr); return 2

if __name__=='__main__': raise SystemExit(main())
