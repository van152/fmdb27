#!/usr/bin/env python3
"""mmap scan executable PE sections for decoded x64 memory operands at player offsets."""
import json, mmap, struct
from pathlib import Path
import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
OFFSETS = [0x18B, 0x18E, *range(0x2F8, 0x300)]
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True
hits = {}
with DLL.open('rb') as f:
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    pe = struct.unpack_from('<I', mm, 0x3c)[0]
    nsec = struct.unpack_from('<H', mm, pe+6)[0]
    optsz = struct.unpack_from('<H', mm, pe+20)[0]
    image_base = struct.unpack_from('<Q', mm, pe+24+24)[0]
    sec0 = pe+24+optsz
    sections=[]
    for i in range(nsec):
        o=sec0+i*40
        name=mm[o:o+8].rstrip(b'\0').decode('ascii','replace')
        vsz,va,rsz,rp=struct.unpack_from('<IIII',mm,o+8)
        chars=struct.unpack_from('<I',mm,o+36)[0]
        if chars & 0x20000000 and name == '.xtext':
            sections.append((name,va,rp,rsz))
    for name,va,rp,rsz in sections:
        data=mm[rp:rp+rsz]
        for disp in OFFSETS:
            pat=struct.pack('<i',disp)
            pos=0
            while True:
                pos=data.find(pat,pos)
                if pos<0: break
                # Decode candidate instruction starts whose bytes include this disp.
                lo=max(0,pos-15)
                for start in range(lo,pos+1):
                    insns=list(md.disasm(data[start:min(pos+4,start+15)], image_base+va+start, count=1))
                    if not insns: continue
                    ins=insns[0]
                    if ins.address+ins.size != image_base+va+pos+4: continue
                    for op in ins.operands:
                        if op.type == capstone.x86.X86_OP_MEM and op.mem.disp == disp:
                            # Exclude RIP-relative constants; retain base/index access.
                            if op.mem.base in (capstone.x86.X86_REG_RIP, capstone.x86.X86_REG_EIP): continue
                            rva=va+start
                            rec={'rva':hex(rva),'section':name,'offset':hex(disp),
                                 'mnemonic':ins.mnemonic,'operands':ins.op_str,
                                 'bytes':ins.bytes.hex()}
                            hits.setdefault((rva,disp),rec)
                            break
                pos+=1
    mm.close()
result={'dll':str(DLL),'sections':[{'name':n,'rva':hex(v),'raw_size':s} for n,v,r,s in sections],
        'counts':{hex(o):sum(1 for _,d in hits if d==o) for o in OFFSETS},
        'hits':sorted(hits.values(),key=lambda x:(int(x['offset'],16),int(x['rva'],16)))}
out=Path(__file__).resolve().parent/'offset_access_hits.json'
out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'sections':result['sections'],'counts':result['counts'],'total':len(hits),'output':str(out)},indent=2))
