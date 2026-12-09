import pefile, struct, json
from capstone import *
from capstone.x86 import *
DLL=os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "game_plugin.dll"; IB=0x180000000
pe=pefile.PE(DLL,fast_load=True)
secs=[]
for s in pe.sections:
    n=s.Name.decode('utf-8','replace').rstrip('\x00')
    if n in ('.xtext','.text'): secs.append((n,s.VirtualAddress,s.Misc_VirtualSize,s.PointerToRawData,s.SizeOfRawData))
targets={0x586BEE8:'training_manager_global',0x4E8C678:'training_manager_vtable'}
md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=True
hits=[]
for name,va,vs,pr,rs in secs:
    data=pe.__data__[pr:pr+rs]
    for t,name2 in targets.items():
        # find rip-relative lea/mov whose target == IB+t: displacement bytes = (IB+t)-(ins_end)
        # brute force: scan all positions, compute candidate ins using capstone windows
        pat=struct.pack('<Q',IB+t)
        idx=0
        while True:
            idx=data.find(pat,idx)
            if idx<0: break
            # this is an absolute pointer occurrence; record context only
            hits.append({'kind':'abs_ptr','rva':hex(va+idx),'target':name2})
            idx+=1
        # rip-rel: scan for 4-byte disp d such that (start+len+d)==target; approximate by checking each byte pos
        for off in range(len(data)-4):
            d=struct.unpack_from('<i',data,off)[0]
            if d==0: continue
            # instruction start within 8 bytes before off, length typically off-start
            for st in range(max(0,off-8),off):
                try: ins=next(md.disasm(data[st:st+16],IB+va+st))
                except StopIteration: continue
                if ins.address+ins.size==IB+va+off and ins.operands and ins.operands[0].type==X86_OP_MEM and ins.operands[0].mem.base==X86_REG_RIP:
                    if ins.address+ins.size+d==IB+t:
                        hits.append({'kind':'rip','rva':hex(va+st),'target':name2,'ins':f'{ins.mnemonic} {ins.op_str}'})
                    break
print('hits',len(hits))
from collections import Counter
import os
print(Counter((h['kind'],h['target']) for h in hits))
for h in hits[:60]: print(h)
