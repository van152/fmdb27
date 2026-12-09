"""Extract 4CC -> object member offset from the BASIC_PERSON getter chain."""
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

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True

LO, HI = 0xe50000, 0xe52600          # BASIC_PERSON getter family window
hits=[]
i=LO
while True:
    i = raw.find(b'\x81\xfa', i)
    if i<0 or i>HI: break
    imm = struct.unpack_from('<I', raw, i+2)[0]
    code = struct.pack('<I', imm)[::-1].decode('latin1')   # LE dword -> 4CC text
    if not all(32<=ord(c)<127 for c in code):
        i+=1; continue
    # the instruction after the cmp must be a conditional jump
    insns=list(md.disasm(raw[i+6:i+22], off2va(i+6) or 0, count=1))
    if not insns or insns[0].mnemonic not in ('je','jne'):
        i+=1; continue
    nxt=insns[0]
    # fall-through handlers: first deref of rdi/rbx/rcx with disp within 5 insns
    cur = i+6+nxt.size
    member=None; chain=[]
    for k in range(6):
        d=list(md.disasm(raw[cur:cur+16], off2va(cur) or 0, count=1))
        if not d: break
        ins=d[0]; chain.append(f'{ins.mnemonic} {ins.op_str}')
        if ins.mnemonic in ('movsx','mov','movzx','movsxd','lea'):
            for op in ins.operands:
                if op.type==capstone.x86.X86_OP_MEM and op.mem.base in (
                        capstone.x86.X86_REG_RDI, capstone.x86.X86_REG_RBX, capstone.x86.X86_REG_RCX) and op.mem.disp:
                    member = (op.mem.base, op.mem.disp)
                    break
        if member: break
        cur += ins.size
    if member is None: cur2=None
    hits.append({'file_offset':hex(i),'va':hex(off2va(i)),'code':code,
                 'branch':nxt.mnemonic,'branch_target':(hex(nxt.operands[0].imm) if nxt.operands and nxt.operands[0].type==capstone.x86.X86_OP_IMM else None),
                 'member_reg':{capstone.x86.X86_REG_RDI:'rdi',capstone.x86.X86_REG_RBX:'rbx',capstone.x86.X86_REG_RCX:'rcx'}.get(member[0]) if member else None,
                 'member_disp':hex(member[1]) if member else None,
                 'chain':chain})
    i+=1

print('4CC branches in getter window:', len(hits))
by_disp=collections.defaultdict(list)
for h in hits:
    if h['member_disp']: by_disp[h['member_disp']].append(h['code'])
print('distinct member displacements:', len(by_disp))
for d in sorted(by_disp, key=lambda x:int(x,16)):
    print(f'  {d:>6s} : {" ".join(sorted(set(by_disp[d])))}')
json.dump(hits, open('l3_getter.json','w'), indent=1)
