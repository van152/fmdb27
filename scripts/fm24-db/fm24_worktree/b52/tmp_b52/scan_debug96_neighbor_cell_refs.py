from pathlib import Path
import struct
import capstone,pefile
root=Path(__file__).resolve().parents[1];pepath=root/'input/editor.exe';raw=pepath.read_bytes();pe=pefile.PE(data=raw,fast_load=True);base=pe.OPTIONAL_HEADER.ImageBase
begin,end=0x1417D70D0,0x1417D7160
cells=list(range(begin,end,8))
sections=[]
for s in pe.sections:sections.append((s.PointerToRawData,s.PointerToRawData+s.SizeOfRawData,s.Name.rstrip(b'\0').decode('ascii','replace')))
def section_at(off):return next((n for a,b,n in sections if a<=off<b),'overlay')
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);md.detail=True;md.skipdata=True
rip={va:[] for va in cells}
for s in pe.sections:
 if not s.Characteristics&0x20000000:continue
 data=raw[s.PointerToRawData:s.PointerToRawData+s.SizeOfRawData];start=base+s.VirtualAddress;name=s.Name.rstrip(b'\0').decode('ascii','replace')
 for i in md.disasm(data,start):
  if i.id==0:continue
  for op in i.operands:
   if op.type==capstone.x86_const.X86_OP_MEM and op.mem.base==capstone.x86_const.X86_REG_RIP:
    target=i.address+i.size+op.mem.disp
    if target in rip:rip[target].append({'source_va':hex(i.address),'instruction':i.mnemonic+' '+i.op_str,'section':name})
for va in cells:
 q=struct.pack('<Q',va);r=struct.pack('<I',va-base)
 qhits=[];pos=0
 while (pos:=raw.find(q,pos))>=0:qhits.append(pos);pos+=1
 rhits=[];pos=0
 while (pos:=raw.find(r,pos))>=0:rhits.append(pos);pos+=1
 off=pe.get_offset_from_rva(va-base);value=struct.unpack_from('<Q',raw,off)[0]
 print(hex(va),'value',hex(value),'qword_address_hits',[(hex(x),section_at(x)) for x in qhits[:8]],'rva_dword_hits',[(hex(x),section_at(x)) for x in rhits[:8]],'rip_refs',rip[va])
