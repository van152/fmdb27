#!/usr/bin/env python3
"""Targeted RVA scan for +0x348 displacements and PPM-related RTTI/vtables.
Scans immediate bytes only, then Capstone-decodes candidate pdata functions (not whole .text).
"""
from __future__ import annotations
import json, re, struct, sys
from pathlib import Path
import capstone
ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[2]
sys.path.insert(0,str(PROJECT/'scripts'))
from t25_re_toolkit import PluginToolkit, DLL, RTTI_CACHE

NAMES=['.?AVOWN_PLAYER_LEARN_PPM@@','.?AVOWN_PLAYER_UNLEARN_PPM@@',
       '.?AVPLAYER_PREFERRED_MOVE_FILTER_RULE@@','.?AVPLAYER_TRAINING_PREFERRED_MOVE_ACTION@@',
       '.?AVIS_PLAYER_DOING_PPM_TRAINING@@','.?AVMATCHES_PPM_FEEDBACK_REASON_RULE@@']

def main():
 t=PluginToolkit(DLL)
 try:
  sec=next(s for s in t.secs if s['name']=='.xtext')
  buf=t.mm[sec['rp']:sec['rp']+sec['rsz']]
  needle=struct.pack('<I',0x348); p=0; funcs={}
  while True:
   p=buf.find(needle,p)
   if p<0: break
   for back in range(1,8):
    fn=t.find_func(sec['va']+p-back)
    if fn: funcs[fn[0]]=fn[1]
   p+=1
  md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64); md.detail=True
  sites=[]; decoded=0
  for begin,end in sorted(funcs.items()):
   code=t.read_rva(begin,min(end-begin,0x20000))
   for ins in md.disasm(code,t.image_base+begin):
    decoded+=1
    for op in ins.operands:
     if op.type != capstone.x86.X86_OP_MEM or op.mem.disp != 0x348: continue
     base=ins.reg_name(op.mem.base) if op.mem.base else None
     if base in ('rsp','rbp'): continue
     sites.append({'function_rva':hex(begin),'function_end_rva':hex(end),'site_rva':hex(ins.address-t.image_base),'mnemonic':ins.mnemonic,'operands':ins.op_str,'base':base,'mem_width':op.size})
  raw=t.read_rva(0x4f1bd50,0x1000); pairs=[]
  for off in range(0,len(raw)-15,16):
   a,b=struct.unpack_from('<QQ',raw,off)
   if b==0: break
   pairs.append({'rva':hex(0x4f1bd50+off),'mask_a':hex(a),'mask_b':hex(b),'bit_a':a.bit_length()-1 if a and not(a&(a-1)) else None,'bit_b':b.bit_length()-1 if b and not(b&(b-1)) else None})
  rtti=RTTI_CACHE.read_text(encoding='utf-8').splitlines()
  matched=[x for x in rtti if re.search(r'PREFERRED_MOVE|PLAYER_TRAIT|PPM',x,re.I)]
  vtables={}
  for name in NAMES:
   td,vts=t.resolve_vtable(name,24)
   vtables[name]={'type_descriptor_rva':td,'vtables':vts}
  result={'build':{'dll':str(DLL),'image_size':hex(t.size_of_image)},
          'scan_method':'find immediate disp32 bytes 48 03 00 00 in .xtext; pdata-bound function decode; exclude stack-frame bases; no full .text disassembly',
          'candidate_functions':len(funcs),'decoded_instructions':decoded,
          'direct_nonstack_disp_0x348_sites':sites,
          'rtti_cache':str(RTTI_CACHE),'rtti_matches':matched,'vtable_results':vtables,
          'rva_0x4f1bd50_table':{'record_stride':16,'terminator':'second qword == 0','records':pairs,'count':len(pairs)},
          'identified_training_code':{'learn_filter_rva':'0x3e2c270','unlearn_filter_rva':'0x3e2c390','learn_action_vtable_rva':'0x4e74d48','unlearn_action_vtable_rva':'0x4e74e18','shared_rule_table_rva':'0x4f1bd50'}}
  (ROOT/'ppm_static_evidence.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
  print(json.dumps({'functions':len(funcs),'decoded':decoded,'direct_sites':len(sites),'table_records':len(pairs),'rtti_matches':matched},indent=2))
 finally:t.close()
if __name__=='__main__':main()
