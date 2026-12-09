#!/usr/bin/env python3
"""Audit known GameAssembly IL2CPP method labels against PE bytes and T19 xrefs.

This is a reproducible static-byte audit, not a claim of complete IL2CPP or live validation.
Uses only the supplied T19 callgraph plus the exact local GameAssembly.dll image.
"""
import hashlib, json, struct, sys
from pathlib import Path
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
DLL=Path(r'<game-root>/Football Manager 27/GameAssembly.dll')
GRAPH=ROOT/'tracks/t19_gameassembly_disasm/out/match_tactics_callgraph.json'
EXPECTED='8b5707a924a6c8cb493cd67bc620be25a456ae5dc6b6f313f3f1d4f70fdeb552'

def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''): h.update(b)
 return h.hexdigest()

def classify(labels):
 s=' '.join(labels).lower()
 if any(x in s for x in ('fm.match','si.match','matchplayback','match3d','matchevent')): return '比赛事件/回放（混合应用与呈现；逐方法需判定）'
 if any(x in s for x in ('tactic','roleoption','teamselection','instruction')): return '战术命令/交互协议'
 if any(x in s for x in ('transfer','contract','training','scout','finance','morale','playerprogress')): return '候选游戏业务规则'
 return '其他/依赖上下文'

raw=DLL.read_bytes(); actual=hashlib.sha256(raw).hexdigest()
g=json.loads(GRAPH.read_text(encoding='utf-8')); nodes=g['static_callgraph']['nodes']; md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=True
rows=[]; bad=[]
for n in nodes:
 start=int(n['function_start_rva'],16); end=int(n['function_end_rva'],16); off=int(n['file_offset'],16)
 code=raw[off:off+end-start]
 if len(code)!=end-start or hashlib.sha256(code).hexdigest()!=n['code_sha256']:
  bad.append({'node':n['id'],'reason':'slice length/hash mismatch'}); continue
 decoded=list(md.disasm(code,start))
 calls=[]
 for ins in decoded:
  if ins.mnemonic in ('call','jmp') and ins.operands and ins.operands[0].type==2:
   target=ins.operands[0].imm
   calls.append({'rva':hex(ins.address),'mnemonic':ins.mnemonic,'target_rva':hex(target),'bytes':ins.bytes.hex()})
 expected=[x for x in n.get('direct_calls_and_jumps',[]) if x.get('kind') in ('call','jmp')]
 norm={(x['rva'].lower(),x['mnemonic'],x['target_rva'].lower(),x['bytes']) for x in calls}
 exp={(x['instruction_rva'].lower(),x['kind'],x['target_rva'].lower(),x['instruction_bytes'].lower()) for x in expected}
 if norm!=exp: bad.append({'node':n['id'],'reason':'direct call/jmp cross-check mismatch','decoded':len(norm),'recorded':len(exp)})
 rows.append({'function_start_rva':n['function_start_rva'],'function_end_rva':n['function_end_rva'],'labels':n.get('method_labels',[]),'domain':classify(n.get('method_labels',[])),'instruction_count':len(decoded),'sha256':n['code_sha256'],'direct_call_count':len(calls),'direct_calls':calls})

# Preserve every visible method label from the 351 previously selected, PDATA-bounded code slices.
result={'scope':'T19 selected callgraph only; not exhaustive across 143,695 IL2CPP MethodDefinitions','input_sha256':actual,'expected_sha256':EXPECTED,'input_hash_match':actual==EXPECTED,'callgraph_node_count':len(nodes),'verified_slice_count':len(rows),'method_label_count':sum(len(r['labels']) for r in rows),'slice_failures':bad,'methods':rows,'limitations':['USYM labels can alias multiple MethodDefinitions to one native body (IL2CPP sharing/inlining).','The selected graph contains 351 functions, not all managed methods.','Direct edges only; indirect virtual/delegate calls and unresolved external/runtime helpers are not closed.','A code address is not proof that a method contains game rules; labels include UI/application/rendering methods.','No live memory validation or native plugin call-edge proof is performed.']}
(OUT/'deep_static_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
checks=[{'name':'gameassembly_hash_match','passed':actual==EXPECTED,'detail':{'actual':actual,'expected':EXPECTED}},{'name':'all_selected_function_slices_match_hash','passed':len(rows)==len(nodes) and not bad,'detail':{'nodes':len(nodes),'verified':len(rows),'failures':len(bad)}},{'name':'all_recorded_direct_edges_redecode','passed':not bad,'detail':{'edge_verification_errors':len(bad)}}]
p=sum(c['passed'] for c in checks); audit={'all_pass':p==len(checks),'checks':checks,'summary':{'total':len(checks),'passed':p,'failed':len(checks)-p},'note':'all_pass means this bounded static byte audit passed, not exhaustive coverage or live verification'}
(OUT/'deep_audit_result.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(audit,ensure_ascii=False,indent=2)); sys.exit(0 if audit['all_pass'] else 1)
