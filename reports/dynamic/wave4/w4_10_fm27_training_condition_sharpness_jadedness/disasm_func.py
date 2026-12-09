#!/usr/bin/env python3
"""Dump full disassembly of given RVAs from game_plugin.dll (.pdata bounds), with float constants."""
import pefile, sys, struct
from capstone import *
from capstone.x86 import *
DLL=os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "game_plugin.dll"
pe=pefile.PE(DLL,fast_load=True); IB=pe.OPTIONAL_HEADER.ImageBase
secs=[]
for s in pe.sections:
    n=s.Name.decode('utf-8','replace').rstrip('\x00')
    if n in ('.xtext','.text','.text1','.xcode'):
        secs.append((s.VirtualAddress,s.Misc_VirtualSize,s.PointerToRawData,s.SizeOfRawData))
pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXCEPTION']])
funcs=[]
for e in pe.DIRECTORY_ENTRY_EXCEPTION:
    b=e.struct.BeginAddress; en=e.struct.EndAddress
    if en>b and en-b<0x20000: funcs.append((b,en))
funcs.sort()
import bisect
import os
fs=[x[0] for x in funcs]
def bounds(rva):
    i=bisect.bisect_right(fs,rva)-1
    if i>=0 and rva<funcs[i][1]: return funcs[i]
    return (rva,rva+0x800)
def data_at(va,n):
    rva=va-IB
    for v,vs,p,rs in secs:
        if v<=rva<v+vs:
            o=p+(rva-v)
            if o+n<=p+rs: return pe.__data__[o:o+n]
    return b''
md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=True
def dump(rva, maxins=2000):
    b,en=bounds(rva)
    data=data_at(IB+b,en-b)
    if data is None: return
    print(f"\n===== FUNC rva {b:#x}..{en:#x} ({en-b} bytes) requested {rva:#x} =====")
    for ins in md.disasm(data, IB+b):
        note=''
        # annotate rip-relative float/int constants
        for op in ins.operands:
            if op.type==X86_OP_MEM and op.mem.base==X86_REG_RIP:
                t=ins.address+ins.size+op.mem.disp
                raw=data_at(t,8)
                if raw and len(raw)>=4:
                    f=struct.unpack('<f',raw[:4])[0]
                    i=struct.unpack('<i',raw[:4])[0]
                    note=f' ; [rip] VA={t-IB:#x} f32={f:.6g} i32={i}'
        print(f"{ins.address-IB:8x}  {ins.bytes.hex():<26s} {ins.mnemonic:<8s} {ins.op_str}{note}")
        maxins-=1
        if maxins<=0: print('... TRUNCATED'); break
if __name__=='__main__':
    for a in sys.argv[1:]:
        dump(int(a,16))
