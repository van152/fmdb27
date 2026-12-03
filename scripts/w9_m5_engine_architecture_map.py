#!/usr/bin/env python3
"""Generate a data-driven native engine subsystem architecture map from the M5 atlas."""
from __future__ import annotations
import argparse,json,re,sqlite3,sys
from pathlib import Path
import fm27_config as cfg
OUT=cfg.SCRATCH_DIR/'w9_marathon'/'m5_full_rtti_vtable_atlas'/'out'; DB=OUT/'v2701_rtti_vtables.sqlite'
RULES=[('simatch',r'simatch|match_engine|matchday|match_'),('db',r'(^|@)db@|database|record|table|entity|serialization|savegame'),('managers',r'manager|_mgr|_manager'),('training',r'train|coach|coaching|session'),('transfer',r'transfer|contract|loan|wage'),('scout',r'scout|recruit|knowledge|analyst'),('finance',r'finance|financial|budget|salary|wage|ffp|account'),('tactics',r'tactic|formation|instruction|strategy|mental'),('regen',r'regen|newgen|youth_intake'),('ui_bridge',r'ui|screen|view|widget|panel|window|bridge|frontend|interface')]
def module_for(name):
    s=name.lower(); hits=[k for k,p in RULES if re.search(p,s)]
    return hits or ['other']
def generate():
    if not DB.exists(): raise FileNotFoundError(DB)
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
    types={r['type_descriptor_rva']:r['name'] for r in c.execute('select * from types')}
    bases={}
    for r in c.execute('select col_rva,ordinal,type_name,contained_bases,mdisp,pdisp,vdisp,attributes from bases order by col_rva,ordinal'):
        bases.setdefault(r['col_rva'],[]).append(dict(r))
    slots={}
    for r in c.execute('select v.type_descriptor_rva,v.type_name,v.vftable_rva,v.object_offset,s.slot,s.function_rva,s.exception_directory_hit from vftables v join virtual_slots s using(vftable_rva) order by v.type_descriptor_rva,v.vftable_rva,s.slot'):
        slots.setdefault(r['type_descriptor_rva'],[]).append({'vftable_rva':hex(r['vftable_rva']),'object_offset':r['object_offset'],'slot':r['slot'],'function_rva':hex(r['function_rva']),'exception_directory_hit':bool(r['exception_directory_hit'])})
    ctors={}
    for r in c.execute('select type_descriptor_rva,type_name,vftable_rva,constructor_rva,lea_instruction_rva,object_offset,evidence from class_constructors order by type_descriptor_rva,constructor_rva'):
        ctors.setdefault(r['type_descriptor_rva'],[]).append({'constructor_rva':hex(r['constructor_rva']),'vftable_rva':hex(r['vftable_rva']),'lea_instruction_rva':hex(r['lea_instruction_rva']),'object_offset':r['object_offset'],'evidence':r['evidence']})
    class_rows=[]
    for td,name in sorted(types.items()):
        # retain every type in JSON, but details are linked when class has a valid COL/vtable
        colrows=c.execute('select col_rva from locators where type_descriptor_rva=?',(td,)).fetchall()
        class_bases=[]
        for rr in colrows: class_bases += bases.get(rr['col_rva'],[])
        class_rows.append({'type_descriptor_rva':hex(td),'name':name,'modules':module_for(name),'col_count':len(colrows),'base_descriptors':class_bases,'vftables_and_virtual_slots':slots.get(td,[]),'constructors':ctors.get(td,[])})
    modules={}
    for row in class_rows:
        for m in row['modules']:
            z=modules.setdefault(m,{'type_descriptor_count':0,'col_count':0,'vftable_count':0,'slot_count':0,'constructor_sites':0,'classes':[]})
            z['type_descriptor_count']+=1; z['col_count']+=row['col_count']; z['vftable_count']+=len({x['vftable_rva'] for x in row['vftables_and_virtual_slots']}); z['slot_count']+=len(row['vftables_and_virtual_slots']); z['constructor_sites']+=len(row['constructors']); z['classes'].append(row['name'])
    manager_rows=[]
    for row in class_rows:
        if re.search(r'manager',row['name'],re.I):
            manager_rows.append({'name':row['name'],'type_descriptor_rva':row['type_descriptor_rva'],'modules':row['modules'],'bases':row['base_descriptors'],'vftables':sorted({x['vftable_rva'] for x in row['vftables_and_virtual_slots']}),'virtual_functions':row['vftables_and_virtual_slots'],'constructors':row['constructors']})
    metadata={r['key']:json.loads(r['value']) for r in c.execute('select key,value from metadata')}
    cross={r['key']:json.loads(r['value']) for r in c.execute('select key,value from cross_analysis_metadata')}
    payload={'format':'fm27-native-engine-architecture-map-v1','binary':metadata.get('binary'),'sha256':metadata.get('sha256'),'evidence':'Static RTTI/COL/CHD/BCD plus RUNTIME_FUNCTION; constructor sites require a decoded RIP-relative LEA to an exact vftable RVA.','classification':'Keyword-based, overlapping subsystem labels; not source project/module boundaries.','modules':modules,'manager_classes':manager_rows,'all_types':class_rows,'limitations':['Virtual slot lists include only vftables and slots recognized in the M5 atlas and exact RUNTIME_FUNCTION starts; not guaranteed complete for every ABI table.','Constructor RVA is a function containing an exact LEA to the class vftable; it can be a constructor or another vtable-installing routine and is not semantically proven as constructor.','Subsystem labels are heuristic name matches and intentionally overlap.','Allocation-size candidates remain low-confidence; no class sizes asserted.'],'source_counts':{'type_descriptors':len(types),'manager_classes':len(manager_rows),'modules':{k:{x:v[x] for x in ('type_descriptor_count','col_count','vftable_count','slot_count','constructor_sites')} for k,v in modules.items()},'cross_analysis':cross}}
    (OUT/'engine_architecture.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['# FM27 v27.0.1 原生 C++ 引擎子系统架构总览','',f"- Binary: `{metadata.get('binary')}`",f"- SHA-256: `{metadata.get('sha256')}`",f"- TypeDescriptors: {len(types)}；manager 命名类: {len(manager_rows)}",'- 分类按装饰名关键词匹配，可重叠；不代表源码工程边界。','', '## 模块统计','', '| 模块 | TypeDescriptor | COL | vftable | slots | 构造函数候选站点 |','|---|---:|---:|---:|---:|---:|']
    for k,v in sorted(modules.items()): lines.append(f"| {k} | {v['type_descriptor_count']} | {v['col_count']} | {v['vftable_count']} | {v['slot_count']} | {v['constructor_sites']} |")
    lines += ['', '## Manager 类虚函数清单与构造函数候选','', '虚函数按 vftable RVA 与 slot 排列；函数以 Exception Directory BeginAddress RVA 表示。构造函数候选为含精确 vftable LEA 的函数。']
    for m in manager_rows:
        lines += ['',f"### `{m['name']}` — TD {m['type_descriptor_rva']}",f"- 模块: {', '.join(m['modules'])}",f"- vftable: {', '.join(m['vftables']) or '无'}",'- 虚函数槽:']
        if m['virtual_functions']:
            for v in m['virtual_functions']: lines.append(f"  - vtable `{v['vftable_rva']}` slot {v['slot']}: `{v['function_rva']}` (exception hit={v['exception_directory_hit']})")
        else: lines.append('  - 无识别槽位')
        lines.append('- 构造函数候选:')
        if m['constructors']:
            for q in m['constructors']: lines.append(f"  - `{q['constructor_rva']}` installs `{q['vftable_rva']}` at LEA `{q['lea_instruction_rva']}` (object offset {q['object_offset']})")
        else: lines.append('  - 无识别候选')
    lines += ['', '## 证据边界','',*['- '+x for x in payload['limitations']],'']
    (OUT/'engine_architecture.md').write_text('\n'.join(lines),encoding='utf-8'); c.close()
    print(f"types={len(types)} managers={len(manager_rows)} modules={len(modules)} JSON={OUT/'engine_architecture.json'} MD={OUT/'engine_architecture.md'}")
    return 0
def cli():
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(); g.add_argument('--build',action='store_true'); g.add_argument('--selftest',action='store_true'); a=p.parse_args()
    if a.selftest:
        j=OUT/'engine_architecture.json'; m=OUT/'engine_architecture.md'; ok=j.exists() and m.exists() and json.loads(j.read_text(encoding='utf-8'))['all_types']; print('PASS' if ok else 'FAIL'); return 0 if ok else 1
    return generate()
if __name__=='__main__':
    try: sys.exit(cli())
    except Exception as e: print(f'ERROR: {e}',file=sys.stderr); sys.exit(2)
