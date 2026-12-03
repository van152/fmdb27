#!/usr/bin/env python3
"""Expand SCOUT_MANAGER and FFP manager direct-call closures to depth three."""
from __future__ import annotations
import argparse,json,sqlite3,struct,hashlib
from pathlib import Path
import fm27_config as cfg
import pefile
from capstone import Cs,CS_ARCH_X86,CS_MODE_64
from capstone.x86 import X86_OP_IMM,X86_OP_MEM,X86_REG_RIP
TASK=cfg.SCRATCH_DIR/'w9_marathon'/'m2_regen_transfer_deep_re';OUT=TASK/'out'
ATLAS=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'
O8=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o8_transfer_ai_finance_regen'/'out'/'disasm_closure.json'
BASE=0x180000000; TYPES={'.?AVSCOUT_MANAGER@@','.?AVFINANCIAL_FAIR_PLAY_MANAGER@@'}
FP={'movss':4,'addss':4,'subss':4,'mulss':4,'divss':4,'minss':4,'maxss':4,'sqrtss':4,'movsd':8,'addsd':8,'subsd':8,'mulsd':8,'divsd':8,'minsd':8,'maxsd':8,'sqrtsd':8}

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--selftest',action='store_true');ap.add_argument('--depth',type=int,default=3,choices=(1,2,3));ap.add_argument('--output-dir',type=Path,default=OUT);a=ap.parse_args()
 if a.selftest:
  assert ATLAS.is_file() and O8.is_file() and cfg.GAME_PLUGIN_DLL.is_file();print('selftest ok');return 0
 raw=cfg.GAME_PLUGIN_DLL.read_bytes();pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL));sha=hashlib.sha256(raw).hexdigest();md=Cs(CS_ARCH_X86,CS_MODE_64);md.detail=True
 db=sqlite3.connect(f'file:{ATLAS.as_posix()}?mode=ro',uri=True);db.row_factory=sqlite3.Row
 bounds={x[0]:x[1] for x in db.execute('select begin_rva,end_rva from functions')}; o8=json.loads(O8.read_text(encoding='utf8'))
 roots=[];vtabs=[]
 for v in o8['vftables']:
  if v.get('type') in TYPES:
   vtabs.append(v)
   for x in v['virtual_functions']:roots.append({'type':v['type'],'vtable_rva':v['vftable_rva'],'object_offset':v['object_offset'],'slot':x['slot'],'rva':int(x['entry_rva'],16),'end_rva':int(x['end_rva'],16)})
 root_rvas={x['rva'] for x in roots}
 def off(r):return pe.get_offset_from_rva(r)
 def sec(r):
  for s in pe.sections:
   if s.VirtualAddress<=r<s.VirtualAddress+max(s.Misc_VirtualSize,s.SizeOfRawData):return s.Name.rstrip(b'\0').decode('ascii','replace')
  return 'unmapped'
 def blob(r,n):
  try:return raw[off(r):off(r)+n]
  except:return b''
 def text(r):
  b=blob(r,192).split(b'\0',1)[0]
  return b.decode('ascii','replace') if b and all(32<=z<127 or z in (9,10,13) for z in b) else None
 # direct-call BFS; retain root provenance and shallow depth for each exact function node
 depths={r:0 for r in root_rvas}; parent={}; frontier=set(root_rvas)
 for dep in range(1,a.depth+1):
  nxt=set()
  for fn in frontier:
   for t, in db.execute('select distinct target_fn from calls where fn_rva=? and target_fn is not null',(fn,)):
    if t not in depths:
     depths[t]=dep; parent[t]=fn;nxt.add(t)
  frontier=nxt
 nodes=[]; float_consts={}; allcalls={}; unbounded=set()
 for r,dep in sorted(depths.items(),key=lambda z:(z[1],z[0])):
  end=bounds.get(r)
  if end is None:unbounded.add(r);continue
  try:ins=list(md.disasm(raw[off(r):off(end)],BASE+r))
  except Exception:ins=[]
  calls=[];refs=[]; immed=[]
  for i in ins:
   if i.mnemonic=='call' and i.operands and i.operands[0].type==X86_OP_IMM:
    t=i.operands[0].imm-BASE;calls.append({'site':hex(i.address-BASE),'target':hex(t),'exact_function':t in bounds,'target_depth':depths.get(t)})
   for op in i.operands:
    if op.type==X86_OP_IMM and i.mnemonic not in ('call','jmp'):
     val=op.imm
     if val<0:val &= (1<<64)-1
     if val<=0x10000:immed.append({'site':hex(i.address-BASE),'instruction':i.mnemonic+' '+i.op_str,'value':hex(val)})
    if op.type==X86_OP_MEM and op.mem.base==X86_REG_RIP:
     t=i.address+i.size+op.mem.disp-BASE;bb=blob(t,16)
     refs.append({'site':hex(i.address-BASE),'target':hex(t),'section':sec(t),'text':text(t),'instruction':i.mnemonic+' '+i.op_str,'bytes':bb.hex(' ')})
     if i.mnemonic in FP:
      n=FP[i.mnemonic];v=blob(t,n)
      if len(v)==n:
       float_consts.setdefault(t,{'rva':hex(t),'width':n,'raw':v.hex(),'value':struct.unpack('<f' if n==4 else '<d',v)[0],'section':sec(t),'uses':[]})
       float_consts[t]['uses'].append({'function':hex(r),'site':hex(i.address-BASE),'instruction':i.mnemonic+' '+i.op_str})
  callers=[{'site':hex(x[0]),'caller':hex(x[1]),'caller_in_closure':x[1] in depths} for x in db.execute('select insn_rva,fn_rva from calls where target_rva=? order by fn_rva,insn_rva limit 100',(r,))]
  # string refs only exact start as indexed; full RIP list retained above
  nodes.append({'rva':hex(r),'end_rva':hex(end),'size':end-r,'depth':dep,'parent':hex(parent[r]) if r in parent else None,'root_types':[x['type'] for x in roots if x['rva']==r],'root_slots':[{'vtable':x['vtable_rva'],'slot':x['slot'],'object_offset':x['object_offset']} for x in roots if x['rva']==r],'instruction_count':len(ins),'calls':calls,'callers':callers,'rip_refs':refs,'small_immediates':immed,'disassembly':[{'rva':hex(i.address-BASE),'bytes':i.bytes.hex(' '),'mnemonic':i.mnemonic,'op_str':i.op_str} for i in ins]})
 # RTTI/name/string anchors related to scout and FFP, plus exact xrefs inside closure.
 anchor_rows=[]
 for s,t,subs in db.execute("select rva,text,subsystems from strings where lower(text) like '%scout%' or lower(text) like '%knowledge%' or lower(text) like '%fair_play%' or lower(text) like '%ffp%' or lower(text) like '%sanction%'"):
  xr=[{'site':hex(z[0]),'function':hex(z[1]),'in_closure':z[1] in depths} for z in db.execute('select insn_rva,fn_rva from refs where target_rva=?',(s,))]
  if xr:anchor_rows.append({'rva':hex(s),'text':t,'subsystems':subs,'xrefs':xr})
 result={'format':'m4-scout-ffp-callclosure-v1','binary':str(cfg.GAME_PLUGIN_DLL),'sha256':sha,'image_base':hex(BASE),'requested_depth':a.depth,'vftables':vtabs,'roots':[{**{k:(hex(v) if isinstance(v,int) else v) for k,v in x.items()},'size':x['end_rva']-x['rva']} for x in roots],'node_count':len(nodes),'nodes':nodes,'unbounded_targets':[hex(x) for x in sorted(unbounded)],'float_constants':list(float_consts.values()),'string_anchors_with_xrefs':anchor_rows,'limits':['Call graph follows O4 direct relative call targets only; indirect/virtual edges are not recovered.','The 2-3 level call closure is a static reachability set, not proof all reachable runtime paths execute.','Exception-directory boundaries may not match source functions.','Small immediates include flags/enums/lengths/IDs and are not automatically semantic constants.','A function/RTTI/string label alone does not establish scouting formula or FFP business meaning.']}
 a.output_dir.mkdir(parents=True,exist_ok=True);(a.output_dir/'scout_ffp_callclosure.json').write_text(json.dumps(result,indent=2),encoding='utf8')
 print(f"wrote scout_ffp_callclosure.json; roots={len(roots)} nodes={len(nodes)} depth={a.depth} float_literals={len(float_consts)} unbounded={len(unbounded)}")
 return 0
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception as e:print('fatal:',e);raise SystemExit(2)
