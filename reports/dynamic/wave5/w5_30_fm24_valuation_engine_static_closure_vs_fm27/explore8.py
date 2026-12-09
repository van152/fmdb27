import pefile, struct, bisect, collections, re, capstone as cs
from pathlib import Path
OUT=Path(__file__).resolve().parent

def load(path):
    pe=pefile.PE(path, fast_load=True)
    exc=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    exc_data=pe.get_data(exc.VirtualAddress, exc.Size)
    funcs={}
    for a,b,u in struct.iter_unpack('<III', exc_data):
        funcs[a]=b
    return pe,funcs

md=cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)

def dump(pe,funcs,rva,end_override,label,dirpath):
    end=funcs.get(rva,end_override)
    if end is None: end=end_override
    ins=list(md.disasm(pe.get_data(rva,end-rva),rva))
    dirpath.mkdir(parents=True,exist_ok=True)
    with open(dirpath/f"{label}.asm","w",encoding="utf-8") as f:
        f.write(f"; {label} {rva:#x}..{end:#x} exclusive\n")
        for i in ins:
            f.write(f"{i.address:08x}  {i.bytes.hex():<24} {i.mnemonic:<8} {i.op_str}\n")
    return ins,end

pe24,funcs24=load(r'bin\fm24\fm.exe')
pe27,funcs27=load(r'bin\game_plugin.dll')

cands=[
 (0x21953E0,None,'21953E0_main'),
 (0x2197620,None,'2197620_base'),
 (0x21AA640,None,'21AA640_repquote'),
 (0x21AA9D0,None,'21AA9D0_6290'),
 (0x21AACA0,None,'21AACA0_6560'),
 (0x21ABBE0,None,'21ABBE0_7620'),
 (0x21ACB10,None,'21ACB10_81D0'),
 (0x21ACE00,None,'21ACE00_8520'),
 (0x21C53E0,None,'21C53E0_4460'),
 (0x21BC650,None,'21BC650_A690'),
 (0x19C9D00,0x19C9F30,'19C9D00_posmask_raw'),
 (0x21AB120,None,'21AB120_AUSgate'),
 (0x21AD2D0,None,'21AD2D0_88A00'),
]
sdir=OUT/'static_explore'
allins={}
for rva,endov,label in cands:
    ins,end=dump(pe24,funcs24,rva,endov,label,sdir)
    for i in ins: allins[i.address]=i
    print(label,hex(rva),hex(end),len(ins))

# diag extraction FM24 main
def diag_codes(ins_list, sink, code_off):
    out=[]
    for idx,insn in enumerate(ins_list):
        if insn.mnemonic=='call' and insn.op_str.strip()==hex(sink):
            # search back 8 insns for mov dword ptr [rsp + code_off], imm
            code=None
            for j in range(idx-1,max(-1,idx-9),-1):
                m=re.search(rf'\[rsp \+ {code_off}\],\s*(0x[0-9a-f]+|\d+)',ins_list[j].op_str)
                if m and ins_list[j].mnemonic=='mov':
                    code=int(m.group(1),0); break
                # packed movabs [rsp+..], imm64 containing code in high/low?
                m2=re.search(r'\[rsp \+ '+code_off+r'\],\s*0x([0-9a-f]+)',ins_list[j].op_str)
                if m2:
                    v=int(m2.group(1),16)
                    code=v & 0xFFFFFFFF
                    break
            out.append((insn.address,code))
    return out

main24=[allins[a] for a in sorted(allins) if 0x21953E0<=a<0x2197620]
print("\nFM24 main diag (sink 26E0AB0, code [rsp+0x88]):")
for addr,code in diag_codes(main24,0x26E0AB0,'0x88'):
    print(hex(addr),code)

# FM27 main diag
ins27,_=dump(pe27,funcs27,0x166E970,None,'x','static_explore') if False else (None,None)
data=pe27.get_data(0x166E970,0x16721ED-0x166E970)
ins27=list(md.disasm(data,0x166E970))
print("\nFM27 main diag (sink 3494330, code [rsp+0x11c]):")
for addr,code in diag_codes(ins27,0x3494330,'0x11c'):
    print(hex(addr),code)

# imm census cmp/test in FM24 main vs FM27 main (values >=10)
def imm_census(ins_list,label):
    c=collections.Counter()
    for insn in ins_list:
        if insn.mnemonic in ('cmp','test','sub','add'):
            for mm in re.finditer(r'0x([0-9a-f]+)',insn.op_str):
                v=int(mm.group(1),16)
                if 9<=v<=0x7fffffff:
                    c[v]+=1
    print(f"\n{label} cmp/test imm census (v>=9):")
    for v,n in sorted(c.items()):
        if n>=2 or v in (9500,8000,7000,5000,1825,1000,999,600,599,450,449,410,200,91,30000,15000,500):
            print(f" {v} ({hex(v)}) x{n}")

imm_census(main24,'FM24 main')
imm_census(ins27,'FM27 main')

# position mask bits table FM24
# lea r8 at 0x19C9D44 target
ins_mask=[allins[a] for a in sorted(allins) if 0x19C9D00<=a<0x19C9F30]
for insn in ins_mask:
    if insn.mnemonic=='lea' and 'rip' in insn.op_str:
        m=re.search(r'rip \+ (0x[0-9a-f]+)',insn.op_str)
        t=insn.address+insn.size+int(m.group(1),16)
        print("\nFM24 posmask lea at",hex(insn.address),"->",hex(t))
        print(' int32 table[0..16]:',struct.unpack('<17i',pe24.get_data(t,68)))
        print(' hex:',pe24.get_data(t,68).hex())

# FM24 posmask end: last ret before 0x19C9F30
rets=[i.address for i in ins_mask if i.mnemonic=='ret']
print('FM24 posmask rets in range:',[hex(x) for x in rets])
print('last insns:')
for i in ins_mask[-15:]:
    print(hex(i.address),i.mnemonic,i.op_str)

# white: FM24 A690 disasm print
print("\n--- FM24 A690 21BC650 full ---")
a690=[allins[a] for a in sorted(allins) if 0x21BC650<=a<0x21BC81D]
for insn in a690:
    print(f"{insn.address:#x} {insn.mnemonic:<8} {insn.op_str}")
