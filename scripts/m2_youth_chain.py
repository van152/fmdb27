#!/usr/bin/env python3
"""Round 2: expand youth_rating/recruitment static call/ref data from O4 atlas."""
from __future__ import annotations
import argparse,json,sqlite3,struct,hashlib
from pathlib import Path
import fm27_config as cfg
import pefile
TASK=cfg.SCRATCH_DIR/'w9_marathon'/'m2_regen_transfer_deep_re'; OUT=TASK/'out'
ATLAS=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'
ROOTS={'youth_rating':(0x13AB7D0,0x13AF0BC),'youth_recruitment':(0x10CACD0,0x10D069D)}
BASE=0x180000000

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--selftest',action='store_true');p.add_argument('--output-dir',type=Path,default=OUT);a=p.parse_args()
 if a.selftest:
  assert ATLAS.is_file() and cfg.GAME_PLUGIN_DLL.is_file();print('selftest ok');return 0
 dll=cfg.GAME_PLUGIN_DLL;raw=dll.read_bytes();pe=pefile.PE(str(dll),fast_load=False)
 con=sqlite3.connect(f'file:{ATLAS.as_posix()}?mode=ro',uri=True);con.row_factory=sqlite3.Row
 bounds={x[0]:x[1] for x in con.execute('select begin_rva,end_rva from functions')}
 def off(r):return pe.get_offset_from_rva(r)
 def region(r):
  for s in pe.sections:
   start=s.VirtualAddress; end=start+max(s.Misc_VirtualSize,s.SizeOfRawData)
   if start<=r<end:return s.Name.rstrip(b'\0').decode('ascii','replace')
  return 'unmapped'
 def sample(r,n=32):
  try:return raw[off(r):off(r)+n]
  except Exception:return b''
 def text_at(r):
  b=sample(r,128).split(b'\0',1)[0]
  if b and all(32<=x<127 or x in (9,10,13) for x in b):return b.decode('ascii','replace')
  return None
 result={'format':'m2-youth-callchain-v1','binary_sha256':hashlib.sha256(raw).hexdigest(),'image_base':hex(BASE),'roots':{},'callers':{},'callee_graph':{},'rip_refs':[],'scalar_constants':[],'limits':[]}
 allref={};
 for name,(start,end) in ROOTS.items():
  calls=list(con.execute('select insn_rva,target_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(start,)))
  refs=list(con.execute('select insn_rva,target_rva,kind,target_text from refs where fn_rva=? order by insn_rva',(start,)))
  result['roots'][name]={'start_rva':hex(start),'end_rva':hex(end),'size':end-start,'calls':[{'site':hex(x[0]),'target':hex(x[1]),'target_function':hex(x[2]) if x[2] is not None else None} for x in calls], 'refs':[{'site':hex(x[0]),'target':hex(x[1]),'kind':x[2],'text':x[3]} for x in refs]}
  # callers only exact roots (O4 captures direct calls)
  result['callers'][name]=[{'site':hex(x[0]),'caller':hex(x[1]),'caller_end':hex(bounds[x[1]]) if x[1] in bounds else None} for x in con.execute('select insn_rva,fn_rva from calls where target_rva=? order by fn_rva,insn_rva',(start,))]
  direct=sorted({x[1] for x in calls if x[2] is not None})
  graph=[]
  for target in direct:
   end2=bounds.get(target)
   if end2 is None:continue
   cc=[{'site':hex(x[0]),'target':hex(x[1]),'target_function':hex(x[2]) if x[2] is not None else None} for x in con.execute('select insn_rva,target_rva,target_fn from calls where fn_rva=? order by insn_rva',(target,))]
   rr=[{'site':hex(x[0]),'target':hex(x[1]),'kind':x[2],'text':x[3]} for x in con.execute('select insn_rva,target_rva,kind,target_text from refs where fn_rva=? order by insn_rva',(target,))]
   graph.append({'rva':hex(target),'end_rva':hex(end2),'size':end2-target,'calls':cc,'refs':rr})
  result['callee_graph'][name]={'direct_callee_count':len({x[1] for x in calls}),'exact_functions_expanded':len(graph),'functions':graph}
  for x in refs:allref[x[1]]=(x[0],name,x[2],x[3])
  for g in graph:
   for x in g['refs']:allref.setdefault(int(x['target'],16),(int(x['site'],16),name+':callee:'+g['rva'],x['kind'],x['text']))
 for target,(site,origin,kind,txt) in sorted(allref.items()):
  b=sample(target,32)
  result['rip_refs'].append({'rva':hex(target),'origin':origin,'site':hex(site),'kind':kind,'section':region(target),'text':txt or text_at(target),'bytes':b.hex(' '),'u32':list(struct.unpack('<4I',b[:16])) if len(b)>=16 else None,'f32':list(struct.unpack('<4f',b[:16])) if len(b)>=16 else None,'u64':list(struct.unpack('<4Q',b[:32])) if len(b)>=32 else None})
  # scalar candidates only when exact disasm op could be associated later; retain values but not label as float absent use evidence
 # Add float constants from RIP-relative scalar instructions via the O8 disassembly data.
 prev=json.loads((OUT/'regen_disassembly.json').read_text(encoding='utf-8'))
 for name in ROOTS:
  for ins in prev['roots'][name]['disassembly']:
   if ins['mnemonic'] in ('movss','addss','subss','mulss','divss','minss','maxss','movsd','addsd','subsd','mulsd','divsd') and '[rip' in ins['op_str']:
    result['scalar_constants'].append({'root':name,'site':ins['rva'],'instruction':ins['mnemonic']+' '+ins['op_str'],'status':'literal_operand_not_found_in_O8_subset; inspect RIP ref'})
 result['limits']=['The SQLite atlas has direct-call and RIP-reference evidence, not CFG/data-flow semantics.','Callgraph expansion is one direct-callee level only; indirect calls are not resolved.','Referenced data blobs include strings, pointers and globals; only a RIP operand explicitly used as a scalar FP load qualifies as a proven FP constant.','No semantic names are assigned to fields without independent schema or disassembly evidence.']
 a.output_dir.mkdir(parents=True,exist_ok=True);(a.output_dir/'youth_chain.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
 print(f"wrote youth_chain.json, refs={len(result['rip_refs'])}, youth rating direct calls={len(result['roots']['youth_rating']['calls'])}, recruitment direct calls={len(result['roots']['youth_recruitment']['calls'])}")
 return 0
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception as e:print('fatal:',e);raise SystemExit(2)
