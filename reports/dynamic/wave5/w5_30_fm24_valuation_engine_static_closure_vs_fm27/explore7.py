import pefile, struct, bisect, collections, re, capstone as cs

def load(path):
    pe=pefile.PE(path, fast_load=True)
    exc=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    exc_data=pe.get_data(exc.VirtualAddress, exc.Size)
    funcs={}
    for a,b,u in struct.iter_unpack('<III', exc_data):
        funcs[a]=b
    return pe,funcs

md=cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)

def rip_target(insn):
    m=re.search(r'rip \+ (0x[0-9a-f]+)',insn.op_str)
    if m: return insn.address+insn.size+int(m.group(1),16)
    m=re.search(r'rip - (0x[0-9a-f]+)',insn.op_str)
    if m: return insn.address+insn.size-int(m.group(1),16)
    return None

def summarize(pe,funcs,rva,label=''):
    end=funcs.get(rva)
    if end is None:
        starts=sorted(funcs); i=bisect.bisect_right(starts,rva)-1
        print(f"\n### {label} {hex(rva)} NOT START containing {hex(starts[i])}..{hex(funcs[starts[i]])}")
        # raw disasm from rva for 0x300
        ins=list(md.disasm(pe.get_data(rva,0x400),rva))
        for insn in ins[:80]:
            print(f"{insn.address:#x} {insn.mnemonic:<8} {insn.op_str}")
        return
    data=pe.get_data(rva,end-rva)
    ins=list(md.disasm(data,rva))
    calls=collections.Counter()
    floats=[]
    lea=[]
    for insn in ins:
        if insn.mnemonic=='call':
            m=re.match(r'0x([0-9a-f]+)',insn.op_str.strip())
            if m: calls[int(m.group(1),16)]+=1
        if insn.mnemonic in ('mulss','mulsd','divss','divsd','movss','movsd','addss','subss','addsd','subsd','maxss','minss') and 'rip' in insn.op_str:
            t=rip_target(insn)
            try: v=struct.unpack('<d',pe.get_data(t,8))[0] if ('sd' in insn.mnemonic and 'ss' not in insn.mnemonic) else struct.unpack('<f',pe.get_data(t,4))[0]
            except Exception: v=None
            floats.append((hex(insn.address),insn.mnemonic,hex(t) if t else t,v))
        if insn.mnemonic=='lea' and 'rip' in insn.op_str:
            lea.append((hex(insn.address),hex(rip_target(insn))))
    print(f"\n### {label} {hex(rva)}..{hex(end)} size={hex(end-rva)} insns={len(ins)}")
    print(' calls',{hex(k):v for k,v in calls.most_common()})
    print(' floats',floats)
    print(' lea',lea)

pe24,funcs24=load(r'bin\fm24\fm.exe')
pe27,funcs27=load(r'bin\game_plugin.dll')

for rva in [0x21C53E0,0x21CABD0,0x19C9CE0]:
    summarize(pe24,funcs24,rva,'FM24')
summarize(pe24,funcs24,0x19C9D00,'FM24 posmask? raw')
summarize(pe24,funcs24,0x21AB5B0,'FM24 raw21AB5B0')
summarize(pe24,funcs24,0x21AC5F0,'FM24')
# pdata starts near 19C9C00
print('\nFM24 starts 0x19C9A00..0x19CA100')
for s in sorted(funcs24):
    if 0x19C9A00<=s<0x19CA100:
        print(hex(s),hex(funcs24[s]-s))
print('\nFM24 starts 0x21C5000..0x21C5300 etc')
for s in sorted(funcs24):
    if 0x21C4000<=s<0x21CD000:
        print(hex(s),hex(funcs24[s]-s))

# cat table at FM24 candidate
for addr in [0x5A508C8,0x5A511A0]:
    print('FM24 bytes at',hex(addr), list(pe24.get_data(addr,32)))
    print(' as int32', struct.unpack('<8i',pe24.get_data(addr,32)))

# lookup descriptor FM24
for addr in [0x5A4C04C]:
    print('FM24 lookup desc at',hex(addr), hex(struct.unpack('<I',pe24.get_data(addr,4))[0]), pe24.get_data(addr,16).hex())

# FM24 7620 jump/add tables: lea targets inside code
for addr in [0x21AC5A8,0x21AC5CC]:
    print('7620 internal lea target',hex(addr), pe24.get_data(addr,64).hex())
    print(' int32', struct.unpack('<16i',pe24.get_data(addr,64)))
    print(' float', struct.unpack('<16f',pe24.get_data(addr,64)))
# read also around 21AC5A8 disasm? these are data in code section tail of function? function ends 21AC5EC, so 21AC5A8 is last 0x44 bytes of function - maybe jump table after ret? Check disasm tail of 21ABBE0
print('\n--- 21ABBE0 tail disasm from 0x21AC580 ---')
for insn in md.disasm(pe24.get_data(0x21AC580,0x70),0x21AC580):
    print(hex(insn.address),insn.mnemonic,insn.op_str)

# FM24 8520 table candidates: read data at addresses found in explore1 for A,B,C
for name,addr in [('A? 5B08310',0x5B08310),('B? 5A536E0',0x5A536E0),('C? 5AA09E8',0x5AA09E8)]:
    print(name, struct.unpack('<4f',pe24.get_data(addr,16)))
# FM27 tables for reference
for name,addr in [('FM27 A',0x4DFF158),('FM27 B',0x4E52268),('FM27 C',0x4E89288),('FM27 D',0x4E89278)]:
    print(name, struct.unpack('<4f',pe27.get_data(addr,16)))

# Search FM24 data section (.idata VA 0x557F000 raw...) for float pairs D [1.05,1.25] using exact f32 bytes of FM27 values read from PE
def fbytes(vals):
    return b''.join(struct.pack('<f',x) for x in vals)
data24=open(r'bin\fm24\fm.exe','rb').read()
for name,vals in [('A',[1.0,1.2]),('B',[0.9,1.1]),('C',[1.1,1.3]),('D',[1.05,1.25])]:
    # get exact FM27 bytes
    addr={'A':0x4DFF158,'B':0x4E52268,'C':0x4E89288,'D':0x4E89278}[name]
    pat=pe27.get_data(addr,8)
    print(name,'FM27 pat bytes',pat.hex(),'vals',struct.unpack('<2f',pat))
    idx=[]; s=0
    while True:
        j=data24.find(pat,s)
        if j<0: break
        idx.append(hex(j)); s=j+1
        if len(idx)>10: break
    print(' FM24 hits fileoff',idx)
