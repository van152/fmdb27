import pefile, struct, re, collections
import capstone as cs
md=cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)

def load(path):
    pe=pefile.PE(path, fast_load=True)
    exc=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    exc_data=pe.get_data(exc.VirtualAddress, exc.Size)
    funcs={}
    for a,b,u in struct.iter_unpack('<III', exc_data): funcs[a]=b
    return pe,funcs

def diag_scan(pe,lo,hi,slot):
    ins=list(md.disasm(pe.get_data(lo,hi-lo),lo))
    codes=[]
    for i in ins:
        m=re.search(rf'\[rsp \+ {slot}\],\s*(0x[0-9a-f]+|\d+)', i.op_str)
        if i.mnemonic=='mov' and m and 'dword ptr' in i.op_str:
            v=int(m.group(1),0)
            if 0<=v<=63:
                codes.append((i.address,v,'imm'))
        if i.mnemonic=='movabs':
            m2=re.search(r'0x([0-9a-f]{16})', i.op_str)
            if m2:
                v=int(m2.group(1),16)
                if (v>>32)==0x11E1A300 and (v&0xFFFFFFFF)<=63:
                    codes.append((i.address,v&0xFFFFFFFF,'packed'))
    sink=sum(1 for i in ins if i.mnemonic=='call')
    return codes,ins

pe24,f24=load(r'bin\fm24\fm.exe')
pe27,f27=load(r'bin\game_plugin.dll')
c24,ins24=diag_scan(pe24,0x21953E0,0x219761A,'0x88')
c27,ins27=diag_scan(pe27,0x166E970,0x16721ED,'0x11c')
print('FM24 codes',len(c24),sorted(set(v for _,v,_ in c24)))
print('FM24 list',[(hex(a),v,t) for a,v,t in c24])
print('FM27 codes',len(c27),sorted(set(v for _,v,_ in c27)))
print('FM27 list',[(hex(a),v,t) for a,v,t in c27])
print('set equal?',set(v for _,v,_ in c24)==set(v for _,v,_ in c27))
print('FM24-FM27',sorted(set(v for _,v,_ in c24)-set(v for _,v,_ in c27)))
print('FM27-FM24',sorted(set(v for _,v,_ in c27)-set(v for _,v,_ in c24)))
print('multiset diff FM24',{k:collections.Counter(v for _,v,_ in c24)[k]-collections.Counter(v for _,v,_ in c27)[k] for k in set(v for _,v,_ in c24)|set(v for _,v,_ in c27) if collections.Counter(v for _,v,_ in c24)[k]!=collections.Counter(v for _,v,_ in c27)[k]})
# sink counts
def sinkcount(ins,target):
    return sum(1 for i in ins if i.mnemonic=='call' and i.op_str.strip()==hex(target))
print('FM24 sink 26e0ab0 calls',sinkcount(ins24,0x26E0AB0))
print('FM27 sink 3494330 calls',sinkcount(ins27,0x3494330))
# FM27 6560 70M imm search
ins6560=list(md.disasm(pe27.get_data(0x1686560,0x1686A4D-0x1686560),0x1686560))
hits=[(hex(i.address),i.mnemonic,i.op_str) for i in ins6560 if '42c1d80' in i.op_str]
print('FM27 6560 70M hits',hits)
# FM24 main 300M imm insn count
h300=[i for i in ins24 if '11e1a300' in i.op_str]
print('FM24 main 300M insns',len(h300),[(hex(i.address),i.mnemonic,i.op_str) for i in h300])
h300_27=[i for i in ins27 if '11e1a300' in i.op_str]
print('FM27 main 300M insns',len(h300_27))
