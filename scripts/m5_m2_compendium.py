#!/usr/bin/env python3
"""Build/verify the four-round M2 static reverse-engineering compendium."""
from __future__ import annotations
import argparse, hashlib, json, math, struct
from pathlib import Path
import fm27_config as cfg
import pefile

TASK=cfg.SCRATCH_DIR/'w9_marathon'/'m2_regen_transfer_deep_re'
OUT=TASK/'out'
BASE=0x180000000
INPUTS=['regen_disassembly.json','youth_chain.json','youth_switch_tables.json','transfer_vtables.json','scout_ffp_callclosure.json','scout_ffp_anchors.json']
REPORTS=['REPORT.md','ROUND2_REPORT.md','ROUND3_REPORT.md','ROUND4_REPORT.md']

def sha256(path:Path)->str:
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def h(value):return hashlib.sha256(value.encode()).hexdigest()
def load(out,name):return json.loads((out/name).read_text(encoding='utf8'))
def safe_num(x):
 if isinstance(x,float) and not math.isfinite(x):return 'NaN' if math.isnan(x) else ('Infinity' if x>0 else '-Infinity')
 return x
def sanitize(value):
 if isinstance(value,float):return safe_num(value)
 if isinstance(value,dict):return {k:sanitize(v) for k,v in value.items()}
 if isinstance(value,list):return [sanitize(v) for v in value]
 return value

def build(out:Path)->dict:
 source={n:load(out,n) for n in INPUTS}
 dll=cfg.GAME_PLUGIN_DLL
 binaries={j.get('sha256') or j.get('binary_sha256') for j in source.values()}
 if len(binaries)!=1 or None in binaries:raise ValueError(f'inconsistent source binary digests: {binaries}')
 sample_hash=next(iter(binaries))
 functions={}; edges={}
 def rec(rva):return functions.setdefault(rva,{'rva':rva,'sources':[],'ranges':[],'disassembly_variants':[],'refs':[],'call_sites':[],'callers':[],'tags':[]})
 def add_func(rva,artifact,role,entry,depth=None):
  if not isinstance(rva,str):rva=hex(rva)
  f=rec(rva);src={'artifact':artifact,'role':role}
  if depth is not None:src['depth']=depth
  f['sources'].append(src)
  start=int(rva,16);end=entry.get('end_rva')
  if isinstance(end,str):end_i=int(end,16)
  elif isinstance(end,int):end_i=end
  else:end_i=None
  if end_i is None and entry.get('start_rva'):
   endv=entry['end_rva'];end_i=int(endv,16) if isinstance(endv,str) else endv
  if end_i is not None:
   f['ranges'].append({'start_rva':rva,'end_rva':hex(end_i),'size':end_i-start,'artifact':artifact})
  ins=entry.get('disassembly')
  if isinstance(ins,list) and ins:
   # Disassembly is retained complete and verbatim at the instruction level.
   variant={'artifact':artifact,'range':{'start_rva':rva,'end_rva':hex(end_i) if end_i is not None else None},'instruction_count':len(ins),'instructions':ins}
   f['disassembly_variants'].append(variant)
   for i in ins:
    if i.get('mnemonic')=='call':
     site=i.get('rva');op=i.get('op_str','');target=None
     import re
     m=re.search(r'0x([0-9a-fA-F]+)',op)
     if m:
      va=int(m.group(1),16);target=hex(va-BASE if va>=BASE else va)
     if target is not None and site is not None:
      ek=(rva,site,target);edges[ek]={'caller_rva':rva,'site_rva':site,'target_rva':target,'evidence':artifact}
  for c in entry.get('calls',[]) if isinstance(entry.get('calls'),list) else []:
   if isinstance(c,dict):
    site=c.get('site') or c.get('site_rva');target=c.get('target') or c.get('target_rva')
   else:
    site=None;target=c
   if target is not None:
    if not str(target).startswith('0x'):target=hex(int(target))
    f['call_sites'].append({'site_rva':site,'target_rva':target,'evidence':artifact,'detail':c})
  for k in ('rip_refs','refs'):
   for ref in entry.get(k,[]) if isinstance(entry.get(k),list) else []:
    f['refs'].append({'evidence':artifact,**ref})
  for c in entry.get('callers',[]):f['callers'].append({'evidence':artifact,**c})
  for tag in entry.get('root_types',[]):
   if tag not in f['tags']:f['tags'].append(tag)
  return f
 # O8 exact regeneration/youth roots and exact-boundary direct regen callees.
 regen=source['regen_disassembly.json']
 for name,x in regen['roots'].items():
  rva=x['start_rva'];add_func(rva,'regen_disassembly.json','O8 exact root: '+name,{'end_rva':x['end_rva'],'disassembly':x['disassembly'],'calls':x['calls'],'rip_refs':x['rip_refs']})
 for x in regen['direct_callees']['functions']:
  if x.get('disassembly'):
   add_func(x['target_rva'],'regen_disassembly.json','create_newgens direct callee',x)
 # O4 youth graph has complete edge/ref listings for root plus one callee level.
 youth=source['youth_chain.json']
 for name,x in youth['roots'].items():
  add_func(x['start_rva'],'youth_chain.json','youth accessor root: '+name,{'end_rva':x['end_rva'],'calls':x['calls'],'rip_refs':x['refs']})
  for g in youth['callee_graph'][name]['functions']:
   add_func(g['rva'],'youth_chain.json','one-level direct callee metadata: '+name,g|{'refs':g.get('refs',[]),'calls':g.get('calls',[])})
 # Transfer vtable slots and named contextual functions; full disassembly.
 transfer=source['transfer_vtables.json']
 for x in transfer['functions']:
  add_func(x['rva'],'transfer_vtables.json','transfer/filter/context function',x)
 # Manager direct-call closure and separately anchored semantic context closure.
 for x in source['scout_ffp_callclosure.json']['nodes']:
  add_func(x['rva'],'scout_ffp_callclosure.json','manager direct-call closure',x,x.get('depth'))
 for x in source['scout_ffp_anchors.json']['nodes']:
  add_func(x['rva'],'scout_ffp_anchors.json','independent string/field anchored closure',x,x.get('depth'))
 # Normalize exact duplicate occurrences while preserving disassembly variants/range ambiguity.
 for f in functions.values():
  for key in ('sources','ranges','refs','call_sites','callers','tags'):
   seen=set();uniq=[]
   for x in f[key]:
    k=json.dumps(x,sort_keys=True,ensure_ascii=False,default=safe_num)
    if k not in seen:seen.add(k);uniq.append(x)
   f[key]=uniq
  # Keep exact variants if distinct; source artifacts may intentionally provide overlapping ranges.
  vv=[];seen=set()
  for x in f['disassembly_variants']:
   k=h(json.dumps(x['instructions'],sort_keys=True))
   if k not in seen:seen.add(k);vv.append(x)
  f['disassembly_variants']=vv
 tables=[]
 for t in source['youth_switch_tables.json']['tables']:
  tables.append({'kind':'signed_relative_jump_table','evidence':'table_rva + sign_extend(entry_i32)','function':t['function'],'table_rva':t['table_rva'],'index_range':t['index_range'],'entries':t['entries'],'interpretation':'dispatch targets only; not a probability distribution'})
 float_literals=[]
 for item in transfer.get('float_constants',[]):float_literals.append({'source':'transfer_vtables.json','status':'scalar RIP-relative FP instruction literal as extracted','rva':item.get('rva'),'width_bytes':item.get('width'),'raw':item.get('raw'),'value':safe_num(item.get('value')),'section':item.get('section'),'instruction_site':item.get('instruction_site'),'instruction':item.get('instruction')})
 # The regen report establishes the one confirmed 1.05f data-flow use; preserve it separately from blind byte-window interpretations.
 float_literals.append({'source':'REPORT.md / regen_disassembly.json','status':'confirmed_scalar_fp_literal','rva':'0x4d8e68c','width_bytes':4,'raw':'6666863f','value':1.05,'uses':[{'function_rva':'0x30b5920','instruction':'0x30b5988 movss; later mulss in the +0x264 candidate-value branch'}],'semantic_limit':'not established as a PA distribution or money valuation factor'})
 for item in source['scout_ffp_callclosure.json'].get('float_constants',[]):
  float_literals.append({'source':'scout_ffp_callclosure.json','status':'scalar-read candidate / sentinel; not a business coefficient','rva':item.get('rva'),'width_bytes':item.get('width'),'raw':item.get('raw'),'value':safe_num(item.get('value')),'section':item.get('section'),'uses':item.get('uses')})
 raw_windows=[]
 for name in ('regen_disassembly.json','youth_chain.json'):
  j=source[name];rows=j.get('rip_constants',[]) if name.startswith('regen') else j.get('rip_refs',[])
  raw_windows.append({'source':name,'classification':'untyped RIP target bytes; not promoted to numeric constants','items':rows})
 # Explicit pseudocode is a compact, evidence-bounded transcription of the reports, not decompiler output.
 pseudocode=[
  {'id':'regen-create-newgens-observed-skeleton','function_rva':'0x30b5920','evidence':'L3 disassembly; report round 1','pseudo':'for each pointer in [rsi+0x20] array: obj = virtual_get(pointer, vtable+0x680); if null: continue; read fields at +0x264/+0x266/+0x275 and gate special branch using +0x1ee/+0x1d6/+0x1d4; special branch combines virtual results into 31/32 gate and computes a quarter-scaled value clamped to [0,200]; emit diagnostics/statistics.','semantic_status':'field meanings CA/PA are candidates, not schema-confirmed; not the complete regen algorithm'},
  {'id':'youth-rating-dispatch','function_rva':'0x13ab7d0','evidence':'L3 disassembly + O4 xrefs; report round 2','pseudo':'code = 4-byte dispatch key; range-check and signed-relative jump-table dispatch; selected branch calls accessors and writes object slots including offsets +0x883/+0x886/+0x868.','semantic_status':'field accessor/writer; no proven national rating to regen causal formula'},
  {'id':'youth-recruitment-dispatch','function_rva':'0x10cacd0','evidence':'L3 disassembly + O4 xrefs; report round 2','pseudo':'code = dispatch key; choose sparse relative jump-table branch; branch reads/writes object data and references youth_recruitment, youth_coaching, youth_facilities, club_morale, training.','semantic_status':'field dispatch evidence; no proven PA/attribute probability effect'},
  {'id':'transfer-value-filter-local-scaling','function_rva':'0x00b0f540','evidence':'L3 scalar load/mul/cvt data flow; report round 3','pseudo':'candidate value field at +0x264 -> float32 multiply by 1.05 -> truncate/compare against +0x266, inside value/filter context.','semantic_status':'1.05 is local filter/score scaling; not proved as player market valuation'},
  {'id':'scout-manager-tagged-record-skeleton','function_rva':'0x02740a20','evidence':'L3 disassembly + strict vtable; report round 4','pseudo':'tag = dword [rdi+0x20]; if tag <= 6, dispatch through relative jump table; branches perform object/serialization operations including indirect virtual calls.','semantic_status':'no scout rating/knowledge calculation confirmed'},
  {'id':'ffp-yearly-increase-validation','function_rva':'0x01901e20','evidence':'L3 code/string xref; report round 4','pseudo':'if a rule has yearly threshold increase but no start year, report that escalation cannot apply without one.','semantic_status':'configuration validation only; not club-level FFP threshold or sanction computation'},
 ]
 # Record all exact rooted call graph evidence, including raw O4 roots and manager/anchor closures.
 call_graphs=[
  {'id':'regen-root-and-callees','source':'regen_disassembly.json','roots':{k:v['start_rva'] for k,v in regen['roots'].items()},'exact_direct_callees':regen['direct_callees']['functions']},
  {'id':'youth-one-level-o4','source':'youth_chain.json','roots':{k:v['start_rva'] for k,v in youth['roots'].items()},'graphs':youth['callee_graph'],'callers':youth['callers']},
  {'id':'transfer-vtable-and-context','source':'transfer_vtables.json','vftables':transfer['vftables'],'functions':[{k:x.get(k) for k in ('type','vtable_rva','object_offset','slot','rva','end_rva','calls','callers')} for x in transfer['functions']]},
  {'id':'scout-ffp-manager-direct-closure','source':'scout_ffp_callclosure.json','roots':source['scout_ffp_callclosure.json']['roots'],'requested_depth':source['scout_ffp_callclosure.json']['requested_depth'],'node_count':source['scout_ffp_callclosure.json']['node_count'],'direct_edges':[{'caller_rva':n['rva'],'depth':n['depth'],'site_rva':c['site'],'target_rva':c['target'],'exact_function':c['exact_function']} for n in source['scout_ffp_callclosure.json']['nodes'] for c in n['calls']]},
  {'id':'scout-ffp-independent-anchor-closure','source':'scout_ffp_anchors.json','anchor_evidence':source['scout_ffp_anchors.json']['anchor_evidence'],'node_count':source['scout_ffp_anchors.json']['node_count'],'direct_edges':[{'caller_rva':n['rva'],'depth':n['depth'],'site_rva':c['site'],'target_rva':c['target']} for n in source['scout_ffp_anchors.json']['nodes'] for c in n['calls']]},
 ]
 instruction_count=sum(len(v['instructions']) for f in functions.values() for v in f['disassembly_variants'])
 with_disasm=sum(bool(f['disassembly_variants']) for f in functions.values())
 output={
  'format':'fm27-m2-four-round-static-compendium-v1',
  'generated_by':'scripts/m5_m2_compendium.py',
  'sample':{'path':str(dll),'sha256':sample_hash,'image_base':hex(BASE),'analysis_mode':'offline static only; no process launch/attach; no L4'},
  'source_artifacts':[{'path':n,'sha256':sha256(out/n),'format':source[n].get('format')} for n in INPUTS],
  'round_reports':[{'path':n,'sha256':sha256(out/n)} for n in REPORTS if (out/n).exists()],
  'summary':{
   'unique_function_rvas':len(functions),
   'functions_with_disassembly':with_disasm,
   'instruction_records_across_variants':instruction_count,
   'normalized_direct_call_edges_from_decoded_instructions':len(edges),
   'youth_relative_switch_tables':len(tables),
   'transfer_scalar_fp_literals':len(transfer['float_constants']),
   'manager_closure_nodes':source['scout_ffp_callclosure.json']['node_count'],
   'anchor_closure_nodes':source['scout_ffp_anchors.json']['node_count']},
  'functions':sorted(functions.values(),key=lambda f:int(f['rva'],16)),
  'direct_call_edges_from_decoded_instructions':sorted(edges.values(),key=lambda e:(int(e['caller_rva'],16),int(e['site_rva'],16))),
  'call_graph_evidence':call_graphs,
  'constant_tables':{'youth_switch_tables':tables,'scalar_fp_literals':float_literals,'untyped_rip_data_windows':raw_windows},
  'evidence_bounded_pseudocode':pseudocode,
  'interpretation_limits':[
   'Disassembly comes from O8 exact root ranges or O4 exception-directory ranges; latter may not be source-level function boundaries.',
   'Direct call graphs omit indirect and virtual edges unless separately described; absence of a direct caller does not establish unreachable code.',
   'RIP target byte windows are retained separately and must not be mistaken for constants.',
   'Pseudocode entries are evidence-bounded summaries, not compiler-reconstructed source or full algorithms.',
   'Function/member semantic labels (CA/PA/value/knowledge/FFP) remain hypotheses unless explicitly supported and cross-validated.',
   'L3 is static disassembly only; there is no dynamic L4 evidence.']}
 return output

def validate(out:Path,comp:dict,verify_bytes=True):
 errors=[];expected='f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196'
 if comp.get('sample',{}).get('sha256')!=expected:errors.append('sample digest differs from expected M2 evidence baseline')
 for n in INPUTS:
  p=out/n
  if not p.is_file():errors.append(f'missing source artifact {p}');continue
  j=load(out,n);d=j.get('sha256') or j.get('binary_sha256')
  if d!=expected:errors.append(f'{n}: sample digest mismatch')
 artifact_manifest={x['path']:x.get('sha256') for x in comp.get('source_artifacts',[])}
 for n in INPUTS:
  if (out/n).is_file() and artifact_manifest.get(n)!=sha256(out/n):errors.append(f'{n}: source artifact hash differs from compendium manifest')
 report_manifest={x['path']:x.get('sha256') for x in comp.get('round_reports',[])}
 for n in REPORTS:
  if not (out/n).is_file():errors.append(f'missing report {out/n}')
  elif report_manifest.get(n)!=sha256(out/n):errors.append(f'{n}: report hash differs from compendium manifest; rebuild required')
 if comp.get('summary',{}).get('unique_function_rvas')!=len(comp.get('functions',[])):errors.append('function count mismatch')
 if verify_bytes:
  if not cfg.GAME_PLUGIN_DLL.is_file():errors.append(f'missing binary {cfg.GAME_PLUGIN_DLL}')
  else:
   actual=sha256(cfg.GAME_PLUGIN_DLL)
   if actual!=expected:errors.append(f'current binary sha256 mismatch: {actual}')
   pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL),fast_load=True)
   # A single sequential handle avoids reopening the large DLL per decoded instruction.
   with cfg.GAME_PLUGIN_DLL.open('rb') as bf:
    for f in comp.get('functions',[]):
     for v in f.get('disassembly_variants',[]):
      for ins in v.get('instructions',[]):
       try:
        r=int(ins['rva'],16);want=bytes.fromhex(ins['bytes'].replace(' ',''));off=pe.get_offset_from_rva(r);bf.seek(off);got=bf.read(len(want))
        if got!=want:errors.append(f"instruction bytes mismatch at {ins['rva']} from {v['artifact']}")
       except Exception as e:errors.append(f"RVA verification failed {ins.get('rva')}: {e}")
 if errors:raise ValueError('\n'.join(errors[:40]))
 return True

def main():
 ap=argparse.ArgumentParser(description=__doc__);g=ap.add_mutually_exclusive_group();g.add_argument('--build',action='store_true',help='rebuild m2_compendium.json from round artifacts');g.add_argument('--selftest',action='store_true',help='validate input digests, reports, schema and every retained instruction byte');ap.add_argument('--output-dir',type=Path,default=OUT);ap.add_argument('--no-byte-check',action='store_true',help='with --selftest, skip PE instruction-byte verification');a=ap.parse_args()
 try:
  if a.build:
   result=sanitize(build(a.output_dir));a.output_dir.mkdir(parents=True,exist_ok=True);dest=a.output_dir/'m2_compendium.json';dest.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8');print(f'wrote {dest}: {result["summary"]}');return 0
  if a.selftest:
   comp=load(a.output_dir,'m2_compendium.json');validate(a.output_dir,comp,not a.no_byte_check);print(f"selftest ok: {comp['summary']}");return 0
  ap.print_help();return 0
 except Exception as e:print('fatal:',e);return 2
if __name__=='__main__':raise SystemExit(main())
