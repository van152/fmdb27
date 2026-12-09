import capstone,pefile
from capstone import x86_const
pe=pefile.PE('input/editor.exe',fast_load=False);raw=pe.__data__;base=pe.OPTIONAL_HEADER.ImageBase
thunks={0x141758bc0:'_initterm thunk',0x141758bd0:'_initterm_e thunk'};iats={0x1419488d0:'_initterm IAT',0x1419488d8:'_initterm_e IAT'}
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);md.detail=True;md.skipdata=True
owners=[(base+e.struct.BeginAddress,base+e.struct.EndAddress) for e in pe.DIRECTORY_ENTRY_EXCEPTION]
rows=[]
for s in pe.sections:
 if not (s.Characteristics & 0x20000000):continue
 start=base+s.VirtualAddress;data=raw[s.PointerToRawData:s.PointerToRawData+s.SizeOfRawData]
 name=s.Name.rstrip(b'\0').decode('ascii','replace')
 for insn in md.disasm(data,start):
  if insn.id==0:continue
  found=[]
  for op in insn.operands:
   if op.type==x86_const.X86_OP_IMM and op.imm in thunks:found.append(thunks[op.imm])
   if op.type==x86_const.X86_OP_MEM and op.mem.base==x86_const.X86_REG_RIP:
    target=insn.address+insn.size+op.mem.disp
    if target in iats:found.append(iats[target])
  if found:
   owner=next(((hex(a),hex(b)) for a,b in owners if a<=insn.address<b),None)
   rows.append((hex(insn.address),name,insn.mnemonic,insn.op_str,found,owner))
for r in rows:print(r)
print('count',len(rows))
