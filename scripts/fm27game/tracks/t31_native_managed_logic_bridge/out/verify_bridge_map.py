#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only verifier for the FM27 native/IL2CPP bridge inventory.

Reads PE exports and IL2CPP metadata only; never launches, debugs, or writes to the game.
"""
import hashlib, json, mmap, os, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
NATIVE = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
GA = Path(r"<game-root>/Football Manager 27/GameAssembly.dll")
META = Path(r"<game-root>/Football Manager 27/fm_Data/il2cpp_data/Metadata/global-metadata.dat")
EXPORT_CACHE = ROOT / "tracks/t16_game_plugin_pe/out/game_plugin_exports.json"
MAP_CACHE = ROOT / "tracks/t16_game_plugin_pe/out/export_to_managed_map.json"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def pe_exports(path):
    with open(path, "rb") as f:
        mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        pe = struct.unpack_from('<I', mm, 0x3c)[0]
        if mm[pe:pe+4] != b'PE\0\0': raise ValueError('bad PE signature')
        nsec = struct.unpack_from('<H', mm, pe+6)[0]
        optsz = struct.unpack_from('<H', mm, pe+20)[0]
        opt = pe+24
        magic = struct.unpack_from('<H', mm, opt)[0]
        if magic != 0x20b: raise ValueError('expected PE32+')
        image_base = struct.unpack_from('<Q', mm, opt+24)[0]
        size_image = struct.unpack_from('<I', mm, opt+56)[0]
        dirs = [struct.unpack_from('<II', mm, opt+112+i*8) for i in range(16)]
        sh = opt+optsz; secs=[]
        for i in range(nsec):
            o=sh+i*40; name=mm[o:o+8].split(b'\0')[0].decode('ascii','replace')
            vs,va,rs,rp=struct.unpack_from('<IIII',mm,o+8); secs.append((name,va,max(vs,rs),rp,rs))
        def r2o(rva):
            for nm,va,vsz,rp,rs in secs:
                if va <= rva < va+rs: return rp+rva-va
            return None
        doff=r2o(dirs[0][0]); _,_,_,_,_,base,nfunc,nname,af,an,ao=struct.unpack_from('<IIHHIIIIIII',mm,doff)
        foff,noff,ooff=map(r2o,(af,an,ao)); rows=[]
        for i in range(nname):
            nr=struct.unpack_from('<I',mm,noff+4*i)[0]; no=r2o(nr)
            end=mm.find(b'\0',no); name=mm[no:end].decode('ascii','replace')
            ordidx=struct.unpack_from('<H',mm,ooff+2*i)[0]
            rva=struct.unpack_from('<I',mm,foff+4*ordidx)[0]
            rows.append({'name':name,'ordinal':base+ordidx,'entry_rva':rva,'forwarded':bool(dirs[0][0] <= rva < dirs[0][0]+dirs[0][1])})
        mm.close()
    return {'size':path.stat().st_size,'image_base':image_base,'size_of_image':size_image,'exports':rows}


def domain(name):
    n=name.lower()
    keys=[('比赛/回放',('simatch','match','ball','referee','offside','goal','stadium')),
          ('动画/角色',('sianim','character','bone','animation')),
          ('日期/事件/核心调度',('game_plugin','sicore','event','tick','date','channel')),
          ('社交/互动',('social','media','press','team_talk','interaction')),
          ('训练',('training','train','coach')),
          ('转会/合同',('transfer','contract','agent','loan')),
          ('球探',('scout','scouting','knowledge')),
          ('财务',('finance','budget','sponsor','ffp')),
          ('战术',('tactic','tactical','squad','team_selection'))]
    for d, terms in keys:
        if any(x in n for x in terms): return d
    return '通用/其他（仅按符号词面分类）'

checks=[]
def check(name,ok,detail): checks.append({'name':name,'passed':bool(ok),'detail':detail})

try:
    exp=pe_exports(NATIVE)
    check('native_pe_readable',True,{'path':str(NATIVE),'bytes':exp['size'],'image_base':hex(exp['image_base']),'size_of_image':hex(exp['size_of_image']),'sha256':sha(NATIVE)})
except Exception as e:
    exp={'exports':[]}; check('native_pe_readable',False,str(e))
try:
    ga_size=GA.stat().st_size; meta_data=META.read_bytes()
    sanity,version=struct.unpack_from('<II',meta_data)
    check('il2cpp_inputs_present',ga_size>0 and sanity==0xFAB11BAF and version==39,{'GameAssembly_bytes':ga_size,'metadata_bytes':len(meta_data),'metadata_magic':hex(sanity),'metadata_version':version,'GameAssembly_sha256':sha(GA),'metadata_sha256':sha(META)})
except Exception as e:
    check('il2cpp_inputs_present',False,str(e)); ga_size=0; meta_data=b''

cache_exports=[]; cachemap={}
try: cache_exports=json.loads(EXPORT_CACHE.read_text(encoding='utf-8'))['exports']
except Exception: pass
try: cachemap={x['name']:x for x in json.loads(MAP_CACHE.read_text(encoding='utf-8'))['rows']}
except Exception: pass
actual_names={x['name'] for x in exp['exports']}; old_names={x['name'] for x in cache_exports}
check('cached_export_inventory_is_target_subset',old_names <= actual_names,{'actual_count':len(actual_names),'cached_count':len(old_names),'new_target_exports_not_in_legacy_crosswalk':sorted(actual_names-old_names),'stale_cache_entries':sorted(old_names-actual_names)[:30]})

# Metadata structure table counts are independently validated directly from v39 header.
if meta_data:
    table_counts=[]
    for i in range(31):
        off,size,count=struct.unpack_from('<iii',meta_data,8+i*12)
        table_counts.append({'index':i,'offset':off,'bytes':size,'count':count})
    check('metadata_v39_header_sane',sum(t['count'] for t in table_counts)>0 and all(t['offset']>=0 and t['offset']+t['bytes']<=len(meta_data) for t in table_counts),{'type_definitions':table_counts[19]['count'],'method_definitions':table_counts[5]['count'],'fields':table_counts[11]['count'],'table_count':len(table_counts)})
else: table_counts=[]

catalog_rows=[]
for e in exp['exports']:
    m=cachemap.get(e['name'],{})
    catalog_rows.append({**e,'category':m.get('category','unclassified'),'business_domain':domain(e['name']),'domain_evidence':'export identifier lexical heuristic; not proof of business ownership','managed_match':{'level':m.get('level','UNMAPPED'),'type':m.get('managed_type'),'namespace':m.get('managed_ns'),'method':m.get('managed_method')},'rva_status':'verified from target PE export table','parameter_abi':'UNRESOLVED unless evidenced by existing ABI signature/interface analysis','callback_convention':'UNRESOLVED; callback_setter indicates registration surface only'})

# Include the independent, bounded T19 instruction-slice audit when available.
DEEP_AUDIT = OUT / 'deep_audit_result.json'
if DEEP_AUDIT.exists():
    try:
        da=json.loads(DEEP_AUDIT.read_text(encoding='utf-8'))
        check('bounded_t19_static_audit_passed',da.get('all_pass') is True,da.get('summary',{}))
    except Exception as e:
        check('bounded_t19_static_audit_passed',False,str(e))
else:
    check('bounded_t19_static_audit_passed',False,'deep_audit_result.json not generated')

live_pid=29412
# PID presence check is observational only; no process memory access is attempted here.
try:
    import subprocess
    ps=subprocess.run(['tasklist','/FO','CSV','/NH'],capture_output=True,text=True,encoding='mbcs',errors='replace',timeout=10)
    import csv
    alive=any(len(row)>1 and row[1].strip()==str(live_pid) for row in csv.reader(ps.stdout.splitlines()))
except Exception: alive=False
check('requested_live_process_present',alive,{'pid':live_pid,'read_only_memory_validation_performed':False,'reason':None if alive else 'PID not observed in tasklist output; no live memory access attempted'})

passed=sum(c['passed'] for c in checks); failed=len(checks)-passed
result={'all_pass':failed==0,'checks':checks,'summary':{'total':len(checks),'passed':passed,'failed':failed},'scope':'offline static verification; no debugger or process memory writes','live_validation':'not performed' if not alive else 'process detected but no memory read performed'}
(OUT/'native_managed_bridge_catalog.json').write_text(json.dumps({'target_build':'Steam 26797085 (as supplied; PE identity checked from local target)','modules':{'game_plugin.dll':{'path':str(NATIVE),'bytes':exp.get('size'),'sha256':sha(NATIVE) if NATIVE.exists() else None,'image_base':hex(exp.get('image_base',0)),'size_of_image':hex(exp.get('size_of_image',0))},'GameAssembly.dll':{'path':str(GA),'bytes':ga_size,'sha256':sha(GA) if GA.exists() else None},'global-metadata.dat':{'path':str(META),'bytes':len(meta_data),'sha256':sha(META) if META.exists() else None,'magic':'0xFAB11BAF' if meta_data[:4]==b'\xaf\x1b\xb1\xfa' else None,'version':struct.unpack_from('<I',meta_data,4)[0] if len(meta_data)>=8 else None}},'export_count':len(catalog_rows),'exports':catalog_rows,'metadata_table_counts':table_counts,'bridge_interpretation':{'managed_name_matches':'name-based metadata cross-reference from T16 cache; not a confirmed DllImport/native call edge','PInvoke_and_resolve_icall':'not exhaustively resolved by the available metadata-to-RVA crosswalk','function_pointer_registry':'exported *_set_func_ptr is a callback registration surface; exact delegates and call direction remain unconfirmed','parameters_and_callbacks':'must remain unresolved without per-method signature/ABI decoding'}} ,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'verify_result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
sys.exit(0 if result['all_pass'] else 1)
