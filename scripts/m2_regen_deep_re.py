#!/usr/bin/env python3
"""Static disassembly and direct-callee closure for M2 regen analysis."""
from __future__ import annotations
import argparse, json, sqlite3, struct, hashlib
from pathlib import Path
import fm27_config as cfg
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

TASK=cfg.SCRATCH_DIR/'w9_marathon'/'m2_regen_transfer_deep_re'
OUT=TASK/'out'
ATLAS=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'
CLOSURE=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o8_transfer_ai_finance_regen'/'out'/'disasm_closure.json'
ROOTS={'create_newgens_for_club':(0x30B5920,0x30B6CFA),'youth_rating':(0x13AB7D0,0x13AF0BC),'youth_recruitment':(0x10CACD0,0x10D069D)}
BASE=0x180000000

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--selftest',action='store_true'); ap.add_argument('--output-dir',type=Path,default=OUT)
 args=ap.parse_args()
 if args.selftest:
  assert len(ROOTS)==3 and all(a<b for a,b in ROOTS.values())
  assert ATLAS.is_file() and CLOSURE.is_file()
  print('selftest ok'); return 0
 dll=cfg.GAME_PLUGIN_DLL
 pe=pefile.PE(str(dll),fast_load=False)
 data=dll.read_bytes(); sha=hashlib.sha256(data).hexdigest()
 md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=True
 def rvaoff(rva):
  return pe.get_offset_from_rva(rva)
 def decode(rva,end):
  off=rvaoff(rva); chunk=data[off:off+(end-rva)]
  return list(md.disasm(chunk,BASE+rva))
 db=sqlite3.connect(f'file:{ATLAS.as_posix()}?mode=ro',uri=True)
 db.row_factory=sqlite3.Row
 allfunc={int(s,16): (int(e,16)) for s,e in []}
 funcs={r[0]:r[1] for r in db.execute('select begin_rva,end_rva from functions')}
 closure=json.loads(CLOSURE.read_text(encoding='utf-8'))
 report={'format':'m2-regen-static-disasm-v1','binary':str(dll),'sha256':sha,'image_base':hex(BASE),'roots':{},'direct_callees':{},'rip_constants':[]}
 root_calls=set()
 for name,(start,end) in ROOTS.items():
  # The named roots use O8's exact verified range, irrespective of unwind boundaries.
  ins=decode(start,end); calls=[]; refs=[]
  for i in ins:
   if i.mnemonic=='call' and i.operands and i.operands[0].type==2:
    target=i.operands[0].imm-BASE; calls.append({'site_rva':hex(i.address-BASE),'target_rva':hex(target),'atlas_function':hex(target) if target in funcs else None}); root_calls.add(target)
   for op in i.operands:
    if op.type==3 and op.mem.base==41: # RIP
     target=i.address+i.size+op.mem.disp-BASE
     refs.append({'site_rva':hex(i.address-BASE),'target_rva':hex(target),'instruction':i.mnemonic+' '+i.op_str})
  report['roots'][name]={'start_rva':hex(start),'end_rva':hex(end),'instruction_count':len(ins),'calls':calls,'rip_refs':refs,'disassembly':[{'rva':hex(i.address-BASE),'bytes':i.bytes.hex(' '),'mnemonic':i.mnemonic,'op_str':i.op_str} for i in ins]}
 # all direct calls from create_newgens_for_club only, as requested. Decode every target with known unwind extent.
 start,end=ROOTS['create_newgens_for_club']; direct=[]
 for row in db.execute('select distinct target_rva from calls where fn_rva=? order by target_rva',(start,)):
  target=row[0]; fend=funcs.get(target)
  if fend is None: direct.append({'target_rva':hex(target),'status':'no_exact_unwind_start'}); continue
  ins=decode(target,fend); calls=[]; refs=[]
  for i in ins:
   if i.mnemonic=='call' and i.operands and i.operands[0].type==2:
    t=i.operands[0].imm-BASE; calls.append(hex(t))
   for op in i.operands:
    if op.type==3 and op.mem.base==41:
     t=i.address+i.size+op.mem.disp-BASE; refs.append({'site_rva':hex(i.address-BASE),'target_rva':hex(t),'instruction':i.mnemonic+' '+i.op_str})
  direct.append({'target_rva':hex(target),'end_rva':hex(fend),'size':fend-target,'instruction_count':len(ins),'calls':calls,'rip_refs':refs,'disassembly':[{'rva':hex(i.address-BASE),'bytes':i.bytes.hex(' '),'mnemonic':i.mnemonic,'op_str':i.op_str} for i in ins]})
 report['direct_callees']={'source':'create_newgens_for_club','count':len(direct),'functions':direct}
 # Resolve referenced data bytes and scalar interpretations only when mapped within file.
 seen=set()
 for group in list(report['roots'].values())+[x for x in direct if 'rip_refs' in x]:
  for r in group.get('rip_refs',[]):
   target=int(r['target_rva'],16)
   if target in seen: continue
   seen.add(target)
   try:
    off=rvaoff(target); blob=data[off:off+16]
    if len(blob)<8: continue
    report['rip_constants'].append({'rva':hex(target),'bytes':blob.hex(' '),'u32':list(struct.unpack('<4I',blob[:16])) if len(blob)>=16 else None,'f32':list(struct.unpack('<4f',blob[:16])) if len(blob)>=16 else None,'f64':list(struct.unpack('<2d',blob[:16])) if len(blob)>=16 else None})
   except Exception: pass
 args.output_dir.mkdir(parents=True,exist_ok=True)
 (args.output_dir/'regen_disassembly.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(f"wrote {args.output_dir/'regen_disassembly.json'}; callees={len(direct)} constants={len(report['rip_constants'])} sha256={sha}")
 return 0
if __name__=='__main__':
 try: raise SystemExit(main())
 except Exception as e: print(f'fatal: {e}'); raise SystemExit(2)
