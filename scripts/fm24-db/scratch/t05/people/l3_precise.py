"""Precise BASIC_PERSON getter 4CC -> object-offset extraction (L3).

Pattern in editor.exe:
    cmp edx, imm32(4CC)          ; 81 FA <4CC little-endian>
    je/jne <handler>
    <fall-through handler>      ; for jne the *fall-through* is the handler
The handler block's first `[rdi+disp]` operand gives object offset, width
(byte/word/dword/qword) and signedness (movzx vs movsx). We scan BOTH the
fall-through and the branch target and keep whichever yields a member read,
then validate all 15 codes already closed by t02/pw.
"""
import json, struct, collections
import capstone, pefile

EXE = r'<work-root>/fm24/input/editor.exe'
raw = open(EXE,'rb').read()
pe = pefile.PE(EXE, fast_load=True)
secs=[(s.Name.rstrip(b'\x00').decode('latin1'), s.VirtualAddress, s.PointerToRawData,
       s.Misc_VirtualSize, s.SizeOfRawData) for s in pe.sections]
BASE = pe.OPTIONAL_HEADER.ImageBase
def off2va(o):
    for n,va,pr,vs,rs in secs:
        if pr<=o<pr+rs: return BASE+va+(o-pr)
def va2off(v):
    rva=v-BASE
    for n,va,pr,vs,rs in secs:
        if va<=rva<va+rs: return pr+(rva-va)
    return None

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); md.detail=True
REG={capstone.x86.X86_REG_RDI:'rdi',capstone.x86.X86_REG_RBX:'rbx',
     capstone.x86.X86_REG_RSI:'rsi',capstone.x86.X86_REG_RCX:'rcx'}
SZ={1:'u8',2:'u16',4:'u32',8:'u64'}

def scan_handler(off, follow=1):
    chain=[]
    for _step in range(12):
        d=list(md.disasm(raw[off:off+16], off2va(off) or 0, count=1))
        if not d: break
        q=d[0]
        if q.mnemonic in ('cmp','test','ret'): break
        chain.append(f'{q.mnemonic} {q.op_str}')
        if q.mnemonic=='ret': break
        if q.mnemonic=='jmp' and q.operands and q.operands[0].type==capstone.x86.X86_OP_IMM and follow>0:
            t=va2off(q.operands[0].imm)
            if t is None: break
            off=t; follow-=1; continue
        for op in q.operands:
            if op.type==capstone.x86.X86_OP_MEM and op.mem.base in REG and op.mem.disp:
                return {'reg':REG[op.mem.base],'disp':op.mem.disp,'size':op.size,
                        'mnem':q.mnemonic}, chain
        off+=q.size
    return None, chain

LO,HI = 0xe4f000, 0xe52100
rows=[]
i=LO
while True:
    i = raw.find(b'\x81\xfa', i)
    if i<0 or i>HI: break
    imm = struct.unpack_from('<I', raw, i+2)[0]
    code = struct.pack('>I', imm).decode('latin1','replace')
    if not all(32<=ord(c)<127 for c in code): i+=1; continue
    nxt=list(md.disasm(raw[i+6:i+22], off2va(i+6) or 0, count=1))
    if not nxt or nxt[0].mnemonic not in ('je','jne'): i+=1; continue
    b=nxt[0]
    tgt = b.operands[0].imm if b.operands and b.operands[0].type==capstone.x86.X86_OP_IMM else None
    cands=[]
    m,ch = scan_handler(i+6+b.size)                     # fall-through
    if m: cands.append(('fallthrough', m, ch))
    if tgt is not None:
        t=va2off(tgt)
        if t is not None:
            m2,ch2 = scan_handler(t)
            if m2: cands.append(('target', m2, ch2))
    best = cands[0] if cands else None
    rows.append({'off':hex(i),'va':hex(off2va(i)),'code':code,'branch':b.mnemonic,
                 'target':hex(tgt) if tgt else None,
                 'via':(best[0] if best else None),
                 'member':(f"{best[1]['reg']}+{hex(best[1]['disp'])}" if best else None),
                 'width':(SZ.get(best[1]['size']) if best else None),
                 'signed':(best[1]['mnem'] if best else None),
                 'chain':(best[2] if best else []),
                 'alt':[(v, f"{m['reg']}+{hex(m['disp'])}", SZ.get(m['size']), m['mnem'])
                        for v,m,_ in cands[1:]]})
    i+=1

print('4CC branches:',len(rows))
json.dump(rows, open('l3_precise.json','w'), indent=1)

GT={'Ptyp':(0x65,1),'Pnti':(0x30,8),'Pcti':(0x20,8),'Pnai':(0x28,8),'Pdob':(0x5a,2),
    'PCJO':(0x5e,2),'PSJO':(0x60,2),'PNJO':(0x62,2),'Piap':(0x64,1),'duni':(0x0c,4),
    'PWRP':(0x50,2),'PCRP':(0x52,2),'PHRP':(0x54,2),'PCAB':(0x56,2),'PPAB':(0x58,2)}
byc=collections.defaultdict(list)
for r in rows:
    if r['member']: byc[r['code']].append(r)
ok=0; miss=[]
for c,(disp,w) in GT.items():
    hits=byc.get(c,[])
    good=[h for h in hits if h['member']==f'rdi+{hex(disp)}']
    print(('OK  ' if good else 'MISS'), c, hex(disp), w,
          [(h['member'],h['width'],h['signed']) for h in hits[:3]])
    ok+=bool(good)
    if not good: miss.append(c)
print(f'validation {ok}/{len(GT)}  miss={miss}')
disp=collections.defaultdict(set)
for r in rows:
    if r['member'] and r['member'].startswith('rdi+'): disp[r['member']].add(r['code'])
print('\n--- rdi member -> codes')
for d in sorted(disp, key=lambda x:int(x.split('+')[1],16)):
    print(f'  {d:>9s} {" ".join(sorted(disp[d]))}')
