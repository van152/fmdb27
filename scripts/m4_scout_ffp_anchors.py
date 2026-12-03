#!/usr/bin/env python3
"""Static expansion of string-anchored scout knowledge and FFP routines."""
from __future__ import annotations
import argparse,json,sqlite3,hashlib
from pathlib import Path
import fm27_config as cfg
import pefile
from capstone import Cs,CS_ARCH_X86,CS_MODE_64
TASK=cfg.SCRATCH_DIR/'w9_marathon'/'m2_regen_transfer_deep_re';OUT=TASK/'out'
ATLAS=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'
# Anchors are independently supported by O4 string xrefs, not inferred from the manager vtable.
ANCHORS={
 'FFP_manager_save_diagnostics':0x1365ff70,
 'FFP_yearly_threshold_validation':0x1901e20,
 'FFP_sanction_narrative':0x2c69c20,
 'FFP_starting_amount_rules_parser':0x26c51d0,
 'scout_report_SCOUTED_PERSON':0x238d690,
 'scout_report_secondary_SCOUTED_PERSON':0x2390a20,
 'knowledge_array_accessor_large':0x10d4250,
 'knowledge_array_serialization':0x180d030,
 'knowledge_array_person_data':0x1811d30,
 'knowledge_array_access_small_1':0x28e2f0,
 'knowledge_array_access_small_2':0x28e3b0,
 'knowledge_field_accessor':0x28e470,
}
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--selftest',action='store_true');ap.add_argument('--depth',type=int,default=2,choices=(1,2,3));a=ap.parse_args()
 if a.selftest:
  assert ATLAS.is_file() and cfg.GAME_PLUGIN_DLL.is_file();print('selftest ok');return 0
 raw=cfg.GAME_PLUGIN_DLL.read_bytes();pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL));sha=hashlib.sha256(raw).hexdigest();md=Cs(CS_ARCH_X86,CS_MODE_64)
 md.detail=True
 db=sqlite3.connect(f'file:{ATLAS.as_posix()}?mode=ro',uri=True);db.row_factory=sqlite3.Row
 bounds={x[0]:x[1] for x in db.execute('select begin_rva,end_rva from functions')}; depths={r:0 for r in ANCHORS.values()};parents={};front=set(depths)
 for d in range(1,a.depth+1):
  nxt=set()
  for f in front:
   for (t,) in db.execute('select distinct target_fn from calls where fn_rva=? and target_fn is not null',(f,)):
    if t not in depths:depths[t]=d;parents[t]=f;nxt.add(t)
  front=nxt
 def off(r):return pe.get_offset_from_rva(r)
 nodes=[]
 for r,d in sorted(depths.items(),key=lambda x:(x[1],x[0])):
  end=bounds.get(r)
  if end is None:continue
  ins=list(md.disasm(raw[off(r):off(end)],0x180000000+r))
  calls=[{'site':hex(i.address-0x180000000),'target':hex(i.operands[0].imm-0x180000000)} for i in ins if i.mnemonic=='call' and i.operands and i.operands[0].type==2]
  refs=[]
  for i in ins:
   for op in i.operands:
    if op.type==3 and op.mem.base==41:
     t=i.address+i.size+op.mem.disp-0x180000000
     b=raw[off(t):off(t)+128].split(b'\0',1)[0]
     s=b.decode('ascii','replace') if b and all(32<=z<127 for z in b) else None
     refs.append({'site':hex(i.address-0x180000000),'target':hex(t),'text':s,'instruction':i.mnemonic+' '+i.op_str})
  nodes.append({'rva':hex(r),'end_rva':hex(end),'size':end-r,'depth':d,'parent':hex(parents[r]) if r in parents else None,'anchor_names':[k for k,v in ANCHORS.items() if v==r],'instruction_count':len(ins),'calls':calls,'rip_refs':refs,'disassembly':[{'rva':hex(i.address-0x180000000),'bytes':i.bytes.hex(' '),'mnemonic':i.mnemonic,'op_str':i.op_str} for i in ins]})
 # String xrefs support the role of each anchor; other labels and values remain contextual only.
 xrefs={}
 for name,r in ANCHORS.items():
  xrefs[name]={'rva':hex(r),'size':bounds.get(r,0)-r,'direct_callers':[{'site':hex(a),'function':hex(b)} for a,b in db.execute('select insn_rva,fn_rva from calls where target_rva=?',(r,))], 'string_refs':[{'rva':hex(a),'text':t} for a,t in db.execute('select target_rva,target_text from refs where fn_rva=? and target_text is not null',(r,))]}
 out={'format':'m4-scout-ffp-anchored-callclosure-v1','binary':str(cfg.GAME_PLUGIN_DLL),'sha256':sha,'depth':a.depth,'anchor_evidence':xrefs,'node_count':len(nodes),'nodes':nodes,'limits':['Anchor functions selected by O4 string xrefs or KNOWLEDGE_ARRAY/SCOUTED_PERSON references; their labels do not prove they are called from the SCOUT_MANAGER vtable path.','Direct-call expansion omits virtual/indirect edges.','No dynamic execution; immediate values/field offsets are not assigned business semantics without independent proof.']}
 OUT.mkdir(parents=True,exist_ok=True);(OUT/'scout_ffp_anchors.json').write_text(json.dumps(out,indent=2,allow_nan=False),encoding='utf8');print(f'wrote scout_ffp_anchors.json nodes={len(nodes)} depth={a.depth}')
 return 0
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception as e:print('fatal:',e);raise SystemExit(2)
