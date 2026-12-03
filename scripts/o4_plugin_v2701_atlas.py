#!/usr/bin/env python3
"""Offline static atlas for FM27 v27.0.1 game_plugin.dll."""
from __future__ import annotations
import argparse, hashlib, json, re, sqlite3, struct, sys, time
from pathlib import Path
import fm27_config as cfg
cfg.ensure_vendor()
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86_const import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

OUT = cfg.ROOT / 'scratch' / 'w8_deep_overnight' / 'o4_plugin_v2701_rva_atlas' / 'out'
DB = OUT / 'v2701_plugin_atlas.sqlite'
STR_RE = re.compile(rb'[\x20-\x7e]{4,}')
ANCHORS = {
 'attribute_name_to_id': (0x035E12C0, '48 89 54 24 10 55 41 57 41 56 41 55 41 54 56 57'),
 'training_session_name_to_id': (0x016F25A0, None),
 'training_manager_vtable_first_col': (0x04E8C678, None),
 'ca_pa_initializer_candidate': (0x04C2C810, None),
}
KEYWORDS = {
 'Training': re.compile(r'train|coach|session|tactical|recovery', re.I),
 'Attributes_CA_PA': re.compile(r'attribute|current_ability|potential|ability_score|player_attribute', re.I),
 'Match_Engine_xG_Ratings': re.compile(r'match|rating|expected.?goal|\bxg\b|simatch|shot', re.I),
 'Transfers_Finance': re.compile(r'transfer|finance|wage|salary|budget|contract', re.I),
 'Regen_Scouting': re.compile(r'regen|scout|knowledge|potential', re.I),
 'Database_Save_IO': re.compile(r'database|save|serialize|deserial|\.fmf|\.jsb', re.I),
 'Tactics': re.compile(r'tactic|formation|mentalit|instruction|role', re.I),
}

def u16(d,o): return struct.unpack_from('<H',d,o)[0]
def u32(d,o): return struct.unpack_from('<I',d,o)[0]
def main(build=True):
    OUT.mkdir(parents=True, exist_ok=True)
    path=cfg.GAME_PLUGIN_DLL
    pe=pefile.PE(str(path), fast_load=False)
    data=path.read_bytes(); base=pe.OPTIONAL_HEADER.ImageBase; size=pe.OPTIONAL_HEADER.SizeOfImage
    sec=[]
    for s in pe.sections:
        sec.append({'name':s.Name.rstrip(b'\0').decode('ascii','replace'),'va':hex(s.VirtualAddress),'vsize':s.Misc_VirtualSize,'rawsize':s.SizeOfRawData,'rawptr':hex(s.PointerToRawData),'chars':hex(s.Characteristics)})
    def rvaoff(rva):
        try: return pe.get_offset_from_rva(int(rva))
        except Exception: return None
    dirs=[]
    for i,d in enumerate(pe.OPTIONAL_HEADER.DATA_DIRECTORY): dirs.append({'index':i,'rva':hex(d.VirtualAddress),'size':d.Size})
    # exception table and conservative string map
    ex=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]; eo=rvaoff(ex.VirtualAddress); funcs=[]
    if eo is not None:
        for off in range(eo,eo+ex.Size-11,12):
            b,e,u=struct.unpack_from('<III',data,off)
            if 0<b<e<=size: funcs.append((b,e,u))
    funcs.sort()
    strings=[]
    for m in STR_RE.finditer(data):
        r=None
        try: r=pe.get_rva_from_offset(m.start())
        except Exception: pass
        if r is not None: strings.append((int(r),m.group().decode('latin1')))
    string_rva={r:s for r,s in strings}
    # Export/imports from pefile; RTTI names and COL/vftable candidate scans
    exports=[]
    if hasattr(pe,'DIRECTORY_ENTRY_EXPORT'):
        exports=[{'ordinal':e.ordinal,'rva':hex(e.address),'name':e.name.decode('latin1','replace') if e.name else None} for e in pe.DIRECTORY_ENTRY_EXPORT.symbols]
    imports=[]
    for dll in getattr(pe,'DIRECTORY_ENTRY_IMPORT',[]):
        for ent in dll.imports: imports.append({'dll':dll.dll.decode('latin1','replace'),'name':ent.name.decode('latin1','replace') if ent.name else None,'ordinal':ent.ordinal,'iat_rva':hex(ent.address-base)})
    rtti=[(r,s) for r,s in strings if '??_7' in s or '.?AV' in s or '.?AU' in s]
    # Build tables
    if DB.exists(): DB.unlink()
    con=sqlite3.connect(DB); cur=con.cursor(); cur.executescript('''
    PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA temp_store=MEMORY;
    CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE functions(begin_rva INTEGER PRIMARY KEY,end_rva INTEGER,unwind_rva INTEGER,size INTEGER);
    CREATE TABLE strings(rva INTEGER PRIMARY KEY,text TEXT,subsystems TEXT);
    CREATE TABLE refs(insn_rva INTEGER,target_rva INTEGER,fn_rva INTEGER,kind TEXT,target_text TEXT);
    CREATE TABLE calls(insn_rva INTEGER,target_rva INTEGER,fn_rva INTEGER,target_fn INTEGER,kind TEXT);
    CREATE TABLE anchors(name TEXT PRIMARY KEY,old_rva INTEGER,new_rva INTEGER,confidence TEXT,detail TEXT);
    CREATE TABLE exports(name TEXT,ordinal INTEGER,rva TEXT);
    CREATE TABLE imports(dll TEXT,name TEXT,ordinal INTEGER,iat_rva TEXT);
    CREATE TABLE rtti_names(rva INTEGER,text TEXT);
    CREATE INDEX refs_target ON refs(target_rva); CREATE INDEX refs_fn ON refs(fn_rva);
    CREATE INDEX calls_target ON calls(target_fn); CREATE INDEX calls_fn ON calls(fn_rva);
    CREATE INDEX strings_text ON strings(text);
    ''')
    meta={'dll':str(path),'size_bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'image_base':hex(base),'size_of_image':hex(size),'timestamp':pe.FILE_HEADER.TimeDateStamp,'machine':hex(pe.FILE_HEADER.Machine),'sections':sec,'directories':dirs,'exception_entries':len(funcs),'string_candidates':len(strings),'rtti_name_candidates':len(rtti),'evidence_note':'RUNTIME_FUNCTION entries are unwind-described ranges, not guaranteed source functions; printable ASCII is heuristic.'}
    cur.executemany('INSERT INTO metadata VALUES (?,?)',[(k,json.dumps(v,ensure_ascii=False)) for k,v in meta.items()])
    cur.executemany('INSERT INTO functions VALUES (?,?,?,?)',[(b,e,u,e-b) for b,e,u in funcs])
    for r,s in strings:
        subs=','.join(k for k,p in KEYWORDS.items() if p.search(s))
        cur.execute('INSERT INTO strings VALUES (?,?,?)',(r,s,subs))
    cur.executemany('INSERT INTO exports VALUES (?,?,?)',[(x['name'],x['ordinal'],x['rva']) for x in exports])
    cur.executemany('INSERT INTO imports VALUES (?,?,?,?)',[(x['dll'],x['name'],x['ordinal'],x['iat_rva']) for x in imports])
    cur.executemany('INSERT INTO rtti_names VALUES (?,?)',rtti)
    # Vtable-bearing COL candidates: absolute preferred VA pointer preceding a COL, with signature=1 and pSelf check.
    col_candidates=[]
    for r,s in strings:
        if not ('.?AV' in s or '.?AU' in s): continue
        td_off=rvaoff(r)
        if td_off is None: continue
        # TypeDescriptor may be pointed to by COL + 0x0c RVA. Check nearby raw bytes via file mapping.
        target_rva=r
        for crva in range(max(0,target_rva-0x1000),target_rva,4):
            co=rvaoff(crva)
            if co is None or co+24>len(data): continue
            sig,off,cd,td,cld,selfr=struct.unpack_from('<IIIIII',data,co)
            if sig==1 and td==target_rva and selfr==crva:
                # Search for VA(COL) references; each preceding entry is vtable locator.
                va=base+crva
                needle=struct.pack('<Q',va)
                start=0
                while True:
                    q=data.find(needle,start)
                    if q<0: break
                    try: vr=pe.get_rva_from_offset(q)
                    except Exception: vr=None
                    if vr is not None: col_candidates.append((int(vr)+8,target_rva,crva,off,s))
                    start=q+1
    # all function refs/calls
    md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=True
    batchref=[]; batchcall=[]; scanned=0; inscount=0
    starts=[x[0] for x in funcs]
    import bisect
    for ix,(b,e,u) in enumerate(funcs):
        off=rvaoff(b)
        if off is None or e-b>0x40000: continue
        code=data[off:off+(e-b)]
        for ins in md.disasm(code,base+b):
            inscount+=1; ipr=ins.address-base
            fi=b
            for op in ins.operands:
                if op.type==X86_OP_MEM and op.mem.base==X86_REG_RIP:
                    t=ins.address+ins.size+op.mem.disp-base
                    batchref.append((ipr,t,fi,'rip',string_rva.get(t)))
                if op.type==X86_OP_IMM and ins.mnemonic=='call':
                    t=int(op.imm)-base
                    j=bisect.bisect_right(starts,t)-1
                    tf=funcs[j][0] if j>=0 and funcs[j][0]<=t<funcs[j][1] else None
                    batchcall.append((ipr,t,fi,tf,'call'))
        scanned+=1
        if len(batchref)>30000:
            cur.executemany('INSERT INTO refs VALUES (?,?,?,?,?)',batchref); batchref=[]
        if len(batchcall)>30000:
            cur.executemany('INSERT INTO calls VALUES (?,?,?,?,?)',batchcall); batchcall=[]
        if scanned%20000==0: print(f'[scan] {scanned}/{len(funcs)} functions; {inscount} instructions')
    cur.executemany('INSERT INTO refs VALUES (?,?,?,?,?)',batchref); cur.executemany('INSERT INTO calls VALUES (?,?,?,?,?)',batchcall)
    # anchors validate direct-byte fingerprint or old string evidence; retain old RVA as candidate if no exact proof
    for name,(old,fp) in ANCHORS.items():
        of=rvaoff(old); actual=data[of:of+len(bytes.fromhex(fp))].hex(' ') if of is not None and fp else None
        confidence='same_rva_byte_fingerprint' if fp and actual.lower()==fp.lower() else ('same_rva_in_range_only' if of is not None else 'unverified')
        cur.execute('INSERT INTO anchors VALUES (?,?,?,?,?)',(name,old,old,confidence,json.dumps({'fingerprint_expected':fp,'bytes_at_rva':actual,'note':'T21 old build anchor; no cross-build identity claim without matching fingerprint/semantic evidence.'})))
    cur.executemany('INSERT INTO anchors VALUES (?,?,?,?,?)',[(f'vtable_candidate_{i}',None,v,'RTTI_COL_structural_candidate',json.dumps({'type_descriptor_rva':hex(td),'col_rva':hex(col),'constructor_displacement':off,'type_name':s})) for i,(v,td,col,off,s) in enumerate(col_candidates)])
    con.commit(); con.close()
    # report/query artifacts
    profile={**meta,'functions_scanned':scanned,'decoded_instructions':inscount,'rip_reference_rows':None,'direct_call_rows':None,'exports_count':len(exports),'imports_count':len(imports),'rtti_type_name_candidates':len(rtti),'col_candidates':len(col_candidates),'anchor_checks':[]}
    con=sqlite3.connect(DB)
    profile['rip_reference_rows']=con.execute('select count(*) from refs').fetchone()[0]; profile['direct_call_rows']=con.execute('select count(*) from calls').fetchone()[0]
    profile['strings_by_subsystem']={k:con.execute('select count(*) from strings where subsystems like ?',('%'+k+'%',)).fetchone()[0] for k in KEYWORDS}
    profile['anchor_checks']=[dict(name=a[0],rva=hex(a[1]),confidence=a[2],detail=json.loads(a[3])) for a in con.execute('select name,old_rva,confidence,detail from anchors where old_rva is not null')]
    con.close()
    (OUT/'atlas_profile.json').write_text(json.dumps(profile,ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'query_atlas.py').write_text("""import sqlite3,sys\nfrom pathlib import Path\np=Path(__file__).with_name('v2701_plugin_atlas.sqlite')\nc=sqlite3.connect(p)\nq=' '.join(sys.argv[1:])\nfor r in c.execute(\"select printf('0x%X',rva),text,subsystems from strings where text like ? limit 100\",(f'%{q}%',)): print(*r,sep='\\t')\n""",encoding='utf-8')
    print(f'[done] funcs={len(funcs)} scanned={scanned} ins={inscount} strings={len(strings)} refs={profile["rip_reference_rows"]} calls={profile["direct_call_rows"]} db={DB}')
    return profile

def cli():
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(); g.add_argument('--build',action='store_true'); g.add_argument('--selftest',action='store_true'); a=p.parse_args()
    if a.selftest:
        checks=[]
        try:
            prof=json.loads((OUT/'atlas_profile.json').read_text(encoding='utf-8'))
            con=sqlite3.connect(DB)
            checks=[('source file hash/size recorded',len(prof['sha256'])==64 and prof['size_bytes']>300_000_000),('function table populated',con.execute('select count(*) from functions').fetchone()[0]==prof['exception_entries']),('RIP references indexed',con.execute('select count(*) from refs').fetchone()[0]==prof['rip_reference_rows']>0),('direct calls indexed',con.execute('select count(*) from calls').fetchone()[0]==prof['direct_call_rows']>0),('expected attribute fingerprint confirmed',any(x['name']=='attribute_name_to_id' and x['confidence']=='same_rva_byte_fingerprint' for x in prof['anchor_checks'])),('exports/imports represented',con.execute('select count(*) from exports').fetchone()[0]==prof['exports_count'] and con.execute('select count(*) from imports').fetchone()[0]==prof['imports_count'])]
            con.close()
        except Exception as e: print(f'FAIL {e}'); return 1
        for n,ok in checks: print(('PASS ' if ok else 'FAIL ')+n)
        print(f'{sum(ok for _,ok in checks)}/{len(checks)} checks')
        return 0 if all(ok for _,ok in checks) else 1
    profile=main(); return 0 if profile['functions_scanned']>0 and profile['rip_reference_rows']>0 else 1
if __name__=='__main__': sys.exit(cli())
