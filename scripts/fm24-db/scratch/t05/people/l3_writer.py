"""Enumerate the BASIC_PERSON serializer: (destination member offset, width) pairs
in program order. This yields the authoritative ordered wire layout, including
fields that have no 4CC getter."""
import struct, json
import capstone, pefile
EXE=r'<work-root>/fm24/input/editor.exe'
raw=open(EXE,'rb').read()
pe=pefile.PE(EXE,fast_load=True)
secs=[(s.Name.rstrip(b'\x00').decode('latin1'),s.VirtualAddress,s.PointerToRawData,s.SizeOfRawData) for s in pe.sections]
BASE=pe.OPTIONAL_HEADER.ImageBase
def off2va(o):
    for n,va,pr,rs in secs:
        if pr<=o<pr+rs: return BASE+va+(o-pr)
def va2off(v):
    rva=v-BASE
    for n,va,pr,rs in secs:
        if va<=rva<va+rs: return pr+(rva-va)
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64); md.detail=True

LO,HI=0xe4f000,0xe50600
insns=[]
off=LO
while off<HI:
    d=list(md.disasm(raw[off:off+16],off2va(off) or 0,count=1))
    if not d: off+=1; continue
    q=d[0]
    insns.append((off,q))
    off+=q.size
print('instructions:',len(insns))
# find lea dst,[reg+disp] where reg is object base, then next few insns set r8d=width
cands=[]
for k,(o,q) in enumerate(insns):
    if q.mnemonic!='lea': continue
    ops=q.operands
    if len(ops)<2: continue
    if ops[1].type!=capstone.x86.X86_OP_MEM: continue
    m=ops[1].mem
    if m.base==0 or m.index!=0: continue
    disp=m.disp
    # look ahead up to 6 insns for mov r8d, imm  (width)
    width=None; woff=None
    for j in range(k+1,min(k+7,len(insns))):
        o2,q2=insns[j]
        if q2.mnemonic=='mov' and q2.op_str.startswith('r8d, '):
            try: width=int(q2.op_str.split(', ')[1],0)
            except Exception: pass
            woff=o2; break
        if q2.mnemonic=='call': break
    cands.append({'lea_off':hex(o),'dst':q.op_str,'disp':disp,'width':width,'width_off':hex(woff) if woff else None})
print('lea candidates:',len(cands))
for c in cands:
    print(f"  {c['lea_off']:>10s} {c['dst']:<26s} disp={c['disp']:#x} w={c['width']} @{c['width_off']}")
json.dump(cands,open('l3_writer.json','w'),indent=1)
