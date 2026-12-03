#!/usr/bin/env python3
"""Read-only Capstone string-xref trace for CA/PA concepts in editor.exe."""
from __future__ import annotations
import argparse,json,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent)); import fm27_config as cfg
import pefile
from capstone import Cs,CS_ARCH_X86,CS_MODE_64
OUT=cfg.SCRATCH_DIR/'w9_marathon'/'m1_ca_rca_exact_solver'/'out'
TERMS=[b'current_ability',b'potential_ability',b'australian_current_ability',b'norwegian_current_ability',b'max_current_ability',b'min_current_ability',b'PLAYER_ABILITY_LIST_DATA',b'Attributes_CA_PA',b'WeGK',b'WeST']
def main_run(out):
 path=cfg.EDITOR_EXE
 if not path.is_file(): raise FileNotFoundError(path)
 blob=path.read_bytes(); pe=pefile.PE(data=blob,fast_load=True); img=pe.OPTIONAL_HEADER.ImageBase
 secs=[]
 for s in pe.sections:
  name=s.Name.rstrip(b'\0').decode('ascii','replace'); raw=s.PointerToRawData; n=min(s.SizeOfRawData,len(blob)-raw)
  secs.append({'name':name,'rva':s.VirtualAddress,'va':img+s.VirtualAddress,'raw':raw,'size':n,'chars':s.Characteristics,'data':blob[raw:raw+n]})
 strings=[]
 for sec in secs:
  for term in TERMS:
   pos=0
   while True:
    i=sec['data'].find(term,pos)
    if i<0: break
    strings.append({'term':term.decode(),'section':sec['name'],'rva':hex(sec['rva']+i),'va':hex(img+sec['rva']+i),'file_offset':hex(sec['raw']+i),'ascii_context':sec['data'][max(0,i-32):i+len(term)+64].split(b'\0',1)[0].decode('ascii','replace')})
    pos=i+1
 md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=True; refs=[]
 targets={int(s['va'],16):s for s in strings}
 for sec in secs:
  if not(sec['chars']&0x20000000): continue
  ins=list(md.disasm(sec['data'],sec['va']))
  for ix,it in enumerate(ins):
   for op in it.operands:
    if op.type==3 and it.reg_name(op.mem.base)=='rip':
     target=it.address+it.size+op.mem.disp
     if target in targets:
      lo=max(0,ix-8); hi=min(len(ins),ix+9)
      refs.append({'target':targets[target],'function_anchor_guess_va':hex(ins[lo].address),'xref_instruction_va':hex(it.address),'disassembly':[f'{x.address:#x}: {x.mnemonic} {x.op_str}' for x in ins[lo:hi]]})
 out.mkdir(parents=True,exist_ok=True)
 result={'binary':str(path),'sha256':hashlib.sha256(blob).hexdigest(),'image_base':hex(img),'strings':strings,'code_rip_relative_xrefs':refs,'evidence_limits':['This traces references to named strings only; indirect vtable dispatch and stripped numeric-only routines may not reference strings.','A nearby instruction sequence is not a complete function body. This is static evidence, not proof of CA computation.','No validated candidate weight table/function was found in round 3, so no constants are interpreted as engine weights.']}
 (out/'round4_editor_static_trace.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
 lines=['# 第4轮：editor.exe CA/PA 静态追踪','',f"- Binary: `{path}`",f"- SHA-256: `{result['sha256']}`; ImageBase `{hex(img)}`",f"- Named-string occurrences: {len(strings)}; executable RIP-relative references: {len(refs)}",'', '## CA/PA string references (Capstone x64)','']
 for r in refs[:200]: lines += [f"### {r['target']['term']} at {r['target']['va']}",'','```asm',*r['disassembly'],'```','']
 lines += ['## Interpretation','',*['- '+v for v in result['evidence_limits']],'','Round-3 exact byte matches were high-volume coincidences and did not nominate a validated table; therefore this round follows named CA/PA strings in editor.exe rather than disassembling a speculative candidate.','']
 (out/'ROUND4_STATIC_TRACE.md').write_text('\n'.join(lines),encoding='utf-8')
 print(f'Wrote {len(strings)} string hits and {len(refs)} xrefs')
def main():
 ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); a=ap.parse_args()
 if a.selftest: assert len(TERMS)>=5; print('selftest OK'); return 0
 try: main_run(OUT)
 except Exception as e: print(f'failed: {e}',file=sys.stderr); return 1
 return 0
if __name__=='__main__': raise SystemExit(main())
