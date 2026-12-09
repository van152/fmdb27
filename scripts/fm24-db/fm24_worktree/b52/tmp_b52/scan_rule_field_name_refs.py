from __future__ import annotations
import json
import struct
from pathlib import Path
import capstone
from capstone import x86_const
import pefile

ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'input'/'editor.exe'
raw=path.read_bytes();pe=pefile.PE(str(path),fast_load=True);base=pe.OPTIONAL_HEADER.ImageBase
names=['number_teams','count_teams_from_stage_1','count_teams_from_stage_2','count_teams_from_stage_3','count_teams_from_stage_4','count_teams_from_stage_5','count_teams_from_stage_6','main_stage_name','sub_stage_name','ranking_level_info','competition','requirements','level']
targets=[]
for name in names:
 needle=name.encode();off=raw.find(needle);rva=pe.get_rva_from_offset(off);va=base+rva
 targets.append({'name':name,'file_offset':hex(off),'rva':hex(rva),'va':hex(va),'end_va':hex(va+len(needle)+1)})
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);md.detail=True;md.skipdata=True
hits=[]
for sec in pe.sections:
 if not sec.Characteristics&0x20000000:continue
 va=base+sec.VirtualAddress;buf=raw[sec.PointerToRawData:sec.PointerToRawData+sec.SizeOfRawData];secname=sec.Name.rstrip(b'\x00').decode(errors='replace')
 for insn in md.disasm(buf,va):
  if not insn.id:continue
  for op in insn.operands:
   if op.type!=x86_const.X86_OP_MEM or op.mem.base!=x86_const.X86_REG_RIP:continue
   target=insn.address+insn.size+op.mem.disp
   for row in targets:
    if int(row['va'],16)<=target<int(row['end_va'],16):
     hits.append({'name':row['name'],'target_va':hex(target),'source_va':hex(insn.address),'source_section':secname,'instruction':insn.mnemonic+' '+insn.op_str})
# Search literal addresses and string bytes as qwords/offsets.
qword_hits=[]
for row in targets:
 for label,val in [('va',int(row['va'],16)),('rva',int(row['rva'],16)),('file_offset',int(row['file_offset'],16))]:
  needle=struct.pack('<Q',val);pos=0;found=[]
  while True:
   pos=raw.find(needle,pos)
   if pos<0:break
   found.append(hex(pos));pos+=1
  qword_hits.append({'name':row['name'],'value_kind':label,'value':hex(val),'count':len(found),'file_hits':found[:20]})
out={'pe_sha256':__import__('hashlib').sha256(raw).hexdigest(),'strings':targets,'rip_relative_refs':hits,'rip_hit_count':len(hits),'literal_qword_hits':qword_hits}
(ROOT/'tmp_b52'/'rule_field_name_refs.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'strings':targets,'rip_hit_count':len(hits),'rip_relative_refs':hits,'literal_qword_hits':[x for x in qword_hits if x['count']]},indent=2))
