#!/usr/bin/env python3
"""Round 3 transfer-manager vtables, filter rules and static call/reference evidence."""
from __future__ import annotations
import argparse,json,sqlite3,struct,hashlib,re
from pathlib import Path
import fm27_config as cfg
import pefile
from capstone import Cs,CS_ARCH_X86,CS_MODE_64
from capstone.x86 import X86_OP_IMM,X86_OP_MEM,X86_REG_RIP
TASK=cfg.SCRATCH_DIR/'w9_marathon'/'m2_regen_transfer_deep_re';OUT=TASK/'out'
ATLAS=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'
O8=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o8_transfer_ai_finance_regen'/'out'/'disasm_closure.json'
BASE=0x180000000

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--selftest',action='store_true');ap.add_argument('--output-dir',type=Path,default=OUT);a=ap.parse_args()
 if a.selftest:
  assert ATLAS.is_file() and O8.is_file() and cfg.GAME_PLUGIN_DLL.is_file(); print('selftest ok'); return 0
 raw=cfg.GAME_PLUGIN_DLL.read_bytes(); pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL)); sha=hashlib.sha256(raw).hexdigest()
 md=Cs(CS_ARCH_X86,CS_MODE_64);md.detail=True
 db=sqlite3.connect(f'file:{ATLAS.as_posix()}?mode=ro',uri=True);db.row_factory=sqlite3.Row
 fun={x[0]:x[1] for x in db.execute('select begin_rva,end_rva from functions')}
 o8=json.loads(O8.read_text(encoding='utf8'))
 vtabs=[]
 for v in o8['vftables']:
  if v.get('type') in ('.?AVTRANSFER_MANAGER@@','.?AVPERSON_VALUE_FILTER_RULE@@','.?AVPERSON_WAGE_FILTER_RULE@@'):
   vtabs.append(v)
 targets=[]
 for v in vtabs:
  for x in v['virtual_functions']:
   r=int(x['entry_rva'],16);targets.append({'type':v['type'],'vtable_rva':v['vftable_rva'],'object_offset':v['object_offset'],'slot':x['slot'],'rva':r,'end_rva':int(x['end_rva'],16)})
 # The transfer_fee_value anchored handler and functions that directly call it are added as contextual candidates.
 contextual=[0xB16F80,0xC2B80,0x4940EB0,0xB0F540,0xEF4980,0x1599C90]
 for f in contextual:
  if f in fun:targets.append({'type':'anchor_context','vtable_rva':None,'object_offset':None,'slot':None,'rva':f,'end_rva':fun[f]})
 def off(r):return pe.get_offset_from_rva(r)
 def sec(r):
  for s in pe.sections:
   if s.VirtualAddress<=r<s.VirtualAddress+max(s.Misc_VirtualSize,s.SizeOfRawData):return s.Name.rstrip(b'\0').decode('ascii','replace')
  return 'unmapped'
 def bytes_at(r,n):
  try:return raw[off(r):off(r)+n]
  except:return b''
 def str_at(r):
  b=bytes_at(r,128).split(b'\0',1)[0]
  return b.decode('ascii','replace') if b and all(32<=x<127 for x in b) else None
 out={'format':'m3-transfer-vtable-static-v1','binary':str(cfg.GAME_PLUGIN_DLL),'sha256':sha,'image_base':hex(BASE),'vftables':vtabs,'functions':[],'string_anchors':[],'float_constants':[],'limits':[]}
 seen_float=set(); seen_func=set()
 for f in targets:
  r=f['rva'];end=f['end_rva']
  if r in seen_func:continue
  seen_func.add(r)
  try:ins=list(md.disasm(raw[off(r):off(end)],BASE+r))
  except Exception:ins=[]
  calls=[];refs=[]
  for i in ins:
   for op in i.operands:
    if op.type==X86_OP_IMM and i.mnemonic=='call':
     t=op.imm-BASE;calls.append({'site':hex(i.address-BASE),'target':hex(t),'exact_function':t in fun})
    if op.type==X86_OP_MEM and op.mem.base==X86_REG_RIP:
     t=i.address+i.size+op.mem.disp-BASE
     refs.append({'site':hex(i.address-BASE),'target':hex(t),'section':sec(t),'text':str_at(t),'instruction':i.mnemonic+' '+i.op_str,'bytes':bytes_at(t,16).hex(' ')})
     if i.mnemonic in ('movss','addss','subss','mulss','divss','minss','maxss','sqrtss','movsd','addsd','subsd','mulsd','divsd','minsd','maxsd','sqrtsd'):
      n=4 if i.mnemonic.endswith('ss') else 8; bb=bytes_at(t,n)
      if len(bb)==n and t not in seen_float:
       seen_float.add(t);out['float_constants'].append({'rva':hex(t),'instruction_site':hex(i.address-BASE),'instruction':i.mnemonic+' '+i.op_str,'width':n,'raw':bb.hex(),'value':struct.unpack('<f' if n==4 else '<d',bb)[0],'section':sec(t)})
  callers=[{'site':hex(x[0]),'caller':hex(x[1])} for x in db.execute('select insn_rva,fn_rva from calls where target_rva=? order by fn_rva,insn_rva',(r,))]
  out['functions'].append({**{k:(hex(v) if isinstance(v,int) else v) for k,v in f.items()},'size':end-r,'instruction_count':len(ins),'calls':calls,'callers':callers,'rip_refs':refs,'disassembly':[{'rva':hex(i.address-BASE),'bytes':i.bytes.hex(' '),'mnemonic':i.mnemonic,'op_str':i.op_str} for i in ins]})
 # Include call/caller neighborhood for the transfer_fee_value anchor function.
 for r,t,subs in db.execute("select rva,text,subsystems from strings where text in ('transfer_fee_value','PERSON_VALUE_FILTER_RULE','PERSON_WAGE_FILTER_RULE')"):
  xrefs=[{'site':hex(x[0]),'fn':hex(x[1])} for x in db.execute('select insn_rva,fn_rva from refs where target_rva=?',(r,))]
  out['string_anchors'].append({'rva':hex(r),'text':t,'subsystems':subs,'xrefs':xrefs})
 out['limits']=['Vtable membership comes from O8 strict COL + exact function-start pointer matching; virtual dispatch callers are not represented as direct calls.','O4 unwind ranges are conservative function boundaries, not guaranteed source-level functions.','Only scalar FP instructions with RIP-relative memory operands were promoted to floating constants; embedded pointers/strings are not numbers.','The transfer_fee_value string xref identifies a field/API anchor but does not alone prove a valuation formula.','Filter-rule function interpretation remains at static wrapper/callee level unless backed by independently recovered schema semantics.']
 a.output_dir.mkdir(parents=True,exist_ok=True);(a.output_dir/'transfer_vtables.json').write_text(json.dumps(out,indent=2),encoding='utf8')
 print('wrote transfer_vtables.json; funcs=',len(out['functions']),'float literals=',len(out['float_constants']),'vtables=',len(vtabs))
 return 0
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception as e:print('fatal:',e);raise SystemExit(2)
