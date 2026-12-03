#!/usr/bin/env python3
"""Deep static trace of position FourCC consumers and nearby player/ability candidates."""
from __future__ import annotations
import argparse,json,sqlite3,sys
from pathlib import Path
import fm27_config as cfg
BASE=0x140000000
ATLAS=cfg.SCRATCH_DIR/'w9_marathon/m8_editor_exe_full_re/out/editor_atlas.sqlite'
OUT=cfg.SCRATCH_DIR/'w10_overnight_autonomy/a3_editor_rca_unicorn_oracle/out'
CODES=['WeGK','WeDL','WeDR','WeDC','WWBL','WWBR','WDMC','WeML','WeMR','WeMC','WAML','WAMR','WAMC','WeST']
SEEDS=[0x1415CEEF0,0x1415D0290,0x1415D2820,0x140D92820,0x1404CB280,0x1409612E0,0x140FD9B90,0x140FD78E0]

def main(out=OUT):
 c=sqlite3.connect(f'file:{ATLAS.as_posix()}?mode=ro',uri=True);c.row_factory=sqlite3.Row
 def body(va):
  rva=va-BASE; fn=c.execute('select * from functions where begin_rva=?',(rva,)).fetchone()
  if not fn:return {'va':hex(va),'indexed':False}
  ins=[{'va':hex(BASE+r['insn_rva']),'mnemonic':r['mnemonic'],'operands':r['op_str'],'bytes':bytes(r['bytes']).hex(),'size':r['size']} for r in c.execute('select * from instructions where function_rva=? order by insn_rva',(rva,))]
  refs=[{'instruction_va':hex(BASE+r['insn_rva']),'target_va':hex(BASE+r['target_rva']),'kind':r['kind'],'text':r['target_text']} for r in c.execute('select * from refs where function_rva=? order by insn_rva',(rva,))]
  calls=[{'instruction_va':hex(BASE+r['insn_rva']),'target_va':hex(BASE+r['target_rva']),'target_function_va':hex(BASE+r['target_function_rva']) if r['target_function_rva'] is not None else None} for r in c.execute('select * from calls where function_rva=? order by insn_rva',(rva,))]
  callers=[{'instruction_va':hex(BASE+r['insn_rva']),'caller_function_va':hex(BASE+r['function_rva'])} for r in c.execute('select * from calls where target_function_rva=? order by function_rva,insn_rva',(rva,))]
  return {'va':hex(va),'end_va':hex(BASE+fn['end_rva']),'size':fn['size'],'instructions':ins,'rip_refs':refs,'direct_calls':calls,'direct_callers':callers}
 hits=[]
 for code in CODES:
  val=int.from_bytes(code.encode(),'big')
  for r in c.execute('select insn_rva,function_rva,mnemonic,op_str from instructions where op_str like ?',(f'%{val:#x}%',)):
   hits.append({'fourcc':code,'value':hex(val),'instruction_va':hex(BASE+r['insn_rva']),'function_va':hex(BASE+r['function_rva']),'mnemonic':r['mnemonic'],'operands':r['op_str']})
 funcs=[body(v) for v in SEEDS]
 # Call edges one hop from confirmed position-code routines and their direct caller.
 extra=set()
 for f in funcs[:4]:
  if f.get('indexed') is False:continue
  extra.update(int(x['target_function_va'],16) for x in f['direct_calls'] if x['target_function_va'])
  extra.update(int(x['caller_function_va'],16) for x in f['direct_callers'])
 extra=[body(x) for x in sorted(extra) if x not in SEEDS]
 c.close();out.mkdir(parents=True,exist_ok=True)
 result={'binary':str(cfg.EDITOR_EXE),'image_base':hex(BASE),'atlas':str(ATLAS),'position_fourcc_exact_immediate_hits':hits,'seed_functions':funcs,'one_hop_functions':extra,'interpretation':{'position_code_fns':'Exact comparisons and constants establish position-code handling, but do not by themselves establish numeric position-score consumption or RCA weighting.','indirect_dispatch':'Atlas call edges include direct calls only; indirect calls/vtable dispatch and computed table indexing require separate CFG/data-flow analysis.','foot_fields':'The left_foot/right_foot string references in 0x1404CB280 are serialized/config-name references; no proof of a native object load/store or RCA coefficient follows from names alone.','verdict':'No proven native RCA/weight consumer or callable Unicorn target identified; do not inject synthetic or real records into a speculative function.'}}
 (out/'a3_round3_position_deep_trace.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 lines=['# A3 Round 3 — position FourCC and caller/callee trace','','Static-only; source PE and atlas opened read-only.','', '## Exact FourCC immediate hits','']
 for h in hits:lines.append(f"- `{h['fourcc']}` (`{h['value']}`) at `{h['instruction_va']}` in `{h['function_va']}`: `{h['mnemonic']} {h['operands']}`.")
 lines += ['', '## Seed function map','']
 for f in funcs:lines.append(f"- `{f['va']}`: indexed={f.get('indexed',True)}, size={f.get('size')}, instructions={len(f.get('instructions',[]))}, direct callees={len(f.get('direct_calls',[]))}, direct callers={len(f.get('direct_callers',[]))}.")
 lines += ['', 'Full Capstone bodies, byte sequences, callsites, callers and RIP references are in `a3_round3_position_deep_trace.json`. The one-hop set records direct call graph neighbors only.','','## Evidence conclusion','']
 lines += ['- '+v for v in result['interpretation'].values()]
 lines += ['', 'The candidate at `0x1404CB280` references `left_foot`/`right_foot` in a serialized-name context; that is not proof of foot-weight arithmetic. Position switch hits at `0x1415CEEF0`, `0x1415D0290`, and `0x1415D2820` establish code handling/dispatch of position identifiers, not RCA scoring. The direct caller chain does not establish a scoring routine. No Unicorn oracle was run because no target with validated ABI, native-player field offsets, and complete dependency model was found.','']
 (out/'A3_ROUND3_TRACE.md').write_text('\n'.join(lines),encoding='utf-8')
 print(json.dumps({'hits':len(hits),'functions':len(funcs),'one_hop':len(extra),'out':str(out)}));return result

def cli():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--selftest',action='store_true');a=p.parse_args()
 try:
  if a.selftest:assert len(CODES)==14 and len(SEEDS)==8;print('selftest: OK');return 0
  main();return 0
 except Exception as e:print(f'ERROR: {type(e).__name__}: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(cli())
