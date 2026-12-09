"""Enumerate every 4CC dispatch case in the BASIC_PERSON getter family of editor.exe."""
import json, struct, sys, collections
import capstone, pefile

EXE = r'<work-root>/fm24/input/editor.exe'
raw = open(EXE,'rb').read()
pe = pefile.PE(EXE, fast_load=True)
secs=[]
for s in pe.sections:
    name=s.Name.rstrip(b'\x00').decode('latin1')
    secs.append((name, s.VirtualAddress, s.PointerToRawData, s.Misc_VirtualSize, s.SizeOfRawData))
IMAGE_BASE = pe.OPTIONAL_HEADER.ImageBase
def off2va(o):
    for n,va,pr,vs,rs in secs:
        if pr<=o<pr+rs: return IMAGE_BASE+va+(o-pr)
    return None
def va2off(v):
    for n,va,pr,vs,rs in secs:
        rva=v-IMAGE_BASE
        if va<=rva<va+rs: return pr+(rva-va)
    return None
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail=False

def disasm_range(start_off, length):
    va = off2va(start_off)
    out=[]
    for ins in md.disasm(raw[start_off:start_off+length], va):
        out.append((off2va.__self__ if False else va2off(ins.address), ins))
    return out

# locate 4CC immediates: cmp edx, imm32  == 81 fa xx xx xx xx
code2off = {(0x65):'Ptyp'}
found = collections.defaultdict(list)
pat = b'\x81\xfa'
i=0
hits=[]
while True:
    i = raw.find(pat, i)
    if i<0: break
    if i>=8: hits.append(i)
    i+=1
print('cmp edx,imm32 sites:', len(hits))
# resolve each: check next instruction is jcc short/near, then find member access
res=[]
for h in hits:
    ins = list(md.disasm(raw[h:h+16], IMAGE_BASE+0x0+0))
    imm = struct.unpack_from('<I', raw, h+2)[0]
    code = struct.pack('<I', imm).decode('latin1')
    if not all(32<=ord(c)<127 for c in code): continue
    # next instruction
    insns = list(md.disasm(raw[h+6:h+6+16], 0, count=2))
    if not insns: continue
    nxt = insns[0]
    if nxt.mnemonic not in ('je','jne','jae','jb','ja','jbe','jg','jl','jge','jle'): continue
    res.append((h, code, nxt.mnemonic))
print('candidate 4CC dispatch sites:', len(res))
codes = collections.Counter(c for _,c,_ in res)
print('distinct codes:', len(codes))
json.dump([{'file_offset':hex(h),'code':c,'branch':m} for h,c,m in res], open('l3_dispatch_raw.json','w'), indent=0)
print(json.dumps(sorted(codes.items(), key=lambda kv:-kv[1])[:40], indent=0))
