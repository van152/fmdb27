#!/usr/bin/env python3
"""Read-only editor_atlas.sqlite RTTI/vtable/call-graph audit for summary types."""
import json,sqlite3,sys,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/'scripts'))
import fm27_config as cfg
DB=ROOT/'scratch/w9_marathon/m8_editor_exe_full_re/out/editor_atlas.sqlite'
OUT=Path(__file__).resolve().parent/'atlas_summary_audit.json'
BASE=0x140000000

def main():
 con=sqlite3.connect(f'file:{DB.as_posix()}?mode=ro',uri=True);con.row_factory=sqlite3.Row
 typ=[dict(r) for r in con.execute("select type_descriptor_rva,name from types where upper(name) like '%SUMMARY%' or upper(name) like '%DATABASE_SUMMARY%' or upper(name) like '%SIMPLE_VARS%' or upper(name) like '%EXTRA%' order by name")]
 classes=[]
 for r in con.execute("select vftable_rva,type_name,object_offset,slot_count,all_slots_exception_valid from vftables where upper(type_name) like '%SUMMARY%' or upper(type_name) like '%DATABASE_SUMMARY%' or upper(type_name) like '%SIMPLE_VARS%' or upper(type_name) like '%EXTRA%' order by type_name,vftable_rva"):
  c=dict(r);c['vftable_va']=hex(c['vftable_rva']+BASE);c['slots']=[]
  for s in con.execute('select slot,function_rva,exception_directory_hit from virtual_slots where vftable_rva=? order by slot',(c['vftable_rva'],)):
   q=dict(s);q['function_va']=hex(q['function_rva']+BASE);c['slots'].append(q)
  classes.append(c)
 def direct_calls(va):
  return [dict(insn_va=hex(r['insn_rva']+BASE),target_va=hex(r['target_rva']+BASE),target_function_va=(hex(r['target_function_rva']+BASE) if r['target_function_rva'] else None),kind=r['kind']) for r in con.execute('select insn_rva,target_rva,target_function_rva,kind from calls where function_rva=? order by insn_rva',(va-BASE,))]
 def callers(va):
  return [dict(caller_va=hex(r['function_rva']+BASE),callsite_va=hex(r['insn_rva']+BASE),target_va=hex(r['target_rva']+BASE)) for r in con.execute('select insn_rva,function_rva,target_rva from calls where target_function_rva=? order by function_rva,insn_rva',(va-BASE,))]
 root=0x1401DBC80; target=0x140C82870
 edges=collections.defaultdict(list)
 for a,b in con.execute('select function_rva,target_function_rva from calls where target_function_rva is not null'):edges[a].append(b)
 q=collections.deque([(root-BASE,[root-BASE])]);seen={root-BASE};path=None
 while q:
  u,p=q.popleft()
  if u==target-BASE:path=p;break
  for v in edges[u]:
   if v not in seen:seen.add(v);q.append((v,p+[v]))
 result={'binary':'editor.exe','imagebase':hex(BASE),'atlas':str(DB),'queries':{'rtti_pattern':'SUMMARY|DATABASE_SUMMARY|SIMPLE_VARS|EXTRA'},'matching_rtti_types':typ,'matching_vftables':classes,
  'database_summary':{'vftable_va':'0x141d25918','slots':1,'slot0_function_va':'0x140c86880','slot0_interpretation':'RTTI confirms one virtual slot; Hex-Rays output is task-local. The actual file parser is separate non-virtual 0x140C82870.'},
  'simple_vars_rtti_match_count':sum('SIMPLE_VARS' in x['name'].upper() for x in typ),'load_database':{'va':hex(root),'direct_callees':direct_calls(root),'direct_callers':callers(root),'direct_callgraph_reachable_to_summary_loader':bool(path),'path_to_summary_loader':(['0x%x'%(x+BASE) for x in path] if path else None),'graph_nodes_visited':len(seen)},
  'summary_loader':{'va':hex(target),'direct_callers':callers(target),'direct_callees':direct_calls(target)},
  'summary_vslot0_callers':callers(0x140C86880),'interpretation':'The atlas call graph records direct calls only. A negative direct-call reachability result is not proof of no indirect/runtime relationship.'}
 OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({'rtti':len(typ),'vftables':len(classes),'summary_vtables':sum('DATABASE_SUMMARY' in x['type_name'] for x in classes),'simple_vars_rtti':result['simple_vars_rtti_match_count'],'db_load_reaches_summary':bool(path),'output':str(OUT)}))
if __name__=='__main__':main()
