"""Scan relative displacements, then validate instruction boundaries with unwind records."""
import json
import mmap
import sys
from pathlib import Path
import numpy as np
import capstone
from focus_disasm import pe,base,owner

ROOT=Path(__file__).resolve().parents[1]
targets=[int(a,16) for a in sys.argv[1:]] or [0x146435283]
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
md.detail=True
found={}
with (ROOT/'input/fm.exe').open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as buf:
    for s in pe.sections:
        if not s.Characteristics & 0x20000000:continue
        low=s.PointerToRawData
        high=low+s.SizeOfRawData
        for chunk in range(low,high,8*1024*1024):
            end=min(chunk+8*1024*1024,high)
            for alignment in range(4):
                count=(end-chunk-alignment)//4
                if count<=0:continue
                values=np.frombuffer(buf,dtype='<i4',count=count,offset=chunk+alignment)
                positions=np.arange(count,dtype=np.int64)*4+chunk+alignment
                resolved=values.astype(np.int64)+positions+base+s.VirtualAddress-low+4
                mask=np.zeros(count,dtype=bool)
                for t in targets:
                    for trailing in [0,1,2,4,8]: mask |= resolved==t-trailing
                indices=np.flatnonzero(mask)
                for idx in indices:
                    disp_off=int(positions[idx])
                    disp_va=base+s.VirtualAddress+disp_off-low
                    rec=owner(disp_va)
                    if rec:
                        begin,finish=rec[:2]
                        data=pe.get_data(begin,finish-begin)
                        instructions=md.disasm(data,base+begin)
                    else:
                        begin_va=disp_va-12
                        data=pe.get_data(begin_va-base,28)
                        instructions=(i for k in range(13) for i in list(md.disasm(data[k:],begin_va+k,count=1)))
                    for insn in instructions:
                        if insn.address>disp_va:break
                        if insn.address+insn.size<=disp_va:continue
                        for op in insn.operands:
                            target=None
                            if op.type==capstone.CS_OP_MEM and op.mem.base==capstone.x86_const.X86_REG_RIP:
                                target=insn.address+insn.size+op.mem.disp
                            elif op.type==capstone.CS_OP_IMM:target=op.imm
                            if target in targets:
                                found[(insn.address,target)]={'va':hex(insn.address),'target':hex(target),
                                    'function':hex(base+rec[0]) if rec else None,
                                    'instruction':f'{insn.mnemonic} {insn.op_str}','bytes':insn.bytes.hex()}
                del values,positions,resolved,mask
        print('Scanned',s.Name.rstrip(b'\0').decode(),'refs',len(found),flush=True)
result=list(found.values())
(ROOT/'reports'/('refs_'+('_'.join(f'{t:x}' for t in targets))+'.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
for r in result:print(r)
