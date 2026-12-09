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

def rip_target(pe,insn):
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
        rva=starts[i]; end=funcs[rva]
    data=pe.get_data(rva,end-rva)
    ins=list(md.disasm(data,rva))
    calls=collections.Counter()
    jmps=collections.Counter()
    floats=[]
    lea=[]
    imms=collections.Counter()
    offs=collections.Counter()
    for insn in ins:
        if insn.mnemonic=='call':
            m=re.match(r'0x([0-9a-f]+)',insn.op_str.strip())
            if m: calls[int(m.group(1),16)]+=1
        if insn.mnemonic=='jmp':
            m=re.match(r'0x([0-9a-f]+)',insn.op_str.strip())
            if m: jmps[int(m.group(1),16)]+=1
        if insn.mnemonic in ('mulss','mulsd','divss','divsd','movss','movsd','addss','subss','addsd','subsd','maxss','minss','maxsd','minsd') and 'rip' in insn.op_str:
            t=rip_target(pe,insn)
            try:
                v=struct.unpack('<d',pe.get_data(t,8))[0] if ('sd' in insn.mnemonic and 'ss' not in insn.mnemonic) else struct.unpack('<f',pe.get_data(t,4))[0]
            except Exception: v=None
            floats.append((insn.address,insn.mnemonic,t,v))
        if insn.mnemonic=='lea' and 'rip' in insn.op_str:
            t=rip_target(pe,insn)
            lea.append((insn.address,t,insn.op_str))
        for mm in re.finditer(r'0x([0-9a-f]+)',insn.op_str):
            val=int(mm.group(1),16)
            if val in (300000000,120000000,90000000,60000000,65000000,1825,500,450,600,300,1000,999,0x59b,0x1fbc1,0x77378f8f,0x1f800,0x780,0x6c,0x10,0x3002778ef38):
                imms[val]+=1
        for mm in re.finditer(r'\+\s*(0x[0-9a-f]+)\]',insn.op_str):
            offs[int(mm.group(1),16)]+=1
    print(f"\n### {label} {hex(rva)}..{hex(end)} size={hex(end-rva)} insns={len(ins)}")
    print(' calls:', {hex(k):v for k,v in calls.most_common()})
    ext_jmps={hex(k):v for k,v in jmps.items() if k< rva or k>=end}
    if ext_jmps: print(' tail/external jmps:',ext_jmps)
    print(' floats:', [(hex(a),m,hex(t) if t else t,v) for a,m,t,v in floats])
    print(' float uniq sorted:', sorted(set(v for _,_,_,v in floats if v is not None)))
    if lea: print(' lea rip:', [(hex(a),hex(t) if t else t) for a,t,_ in lea])
    if imms: print(' key imms:', {hex(k):v for k,v in sorted(imms.items())})
    print(' top mem offs:', [(hex(k),v) for k,v in offs.most_common(18)])
    return ins

pe24,funcs24=load(r'bin\fm24\fm.exe')
pe27,funcs27=load(r'bin\game_plugin.dll')

print("===== FM24 candidates =====")
cands24=[0x21953E0,0x2197620,0x21AA640,0x21AA9D0,0x21AACA0,0x21AB120,0x21AB420,0x21AB620,0x21AB7E0,0x21ABB60,0x21ABBE0,0x21AC5F0,0x21AC860,0x21ACA20,0x21ACB10,0x21ACE00,0x21AD2D0,0x21AD890,0x21ADBC0,0x21ADDF0 if 0x21ADDF0 in funcs24 else 0x21ADD50,0x21BC650,0x19C9D00,0x212FD60,0x21C9D40,0x21AB5B0]
for c in cands24:
    if c: summarize(pe24,funcs24,c,'FM24')

print("\n\n===== FM27 reference =====")
for c,label in [(0x1686290,'6290'),(0x1686560,'6560'),(0x1687620,'7620'),(0x16881D0,'81D0'),(0x1688520,'8520'),(0x16A4460,'4460'),(0x16AA690,'A690'),(0x110720,'posmask'),(0x1688A00,'88A00'),(0x16880C0,'80C0raw')]:
    if c in funcs27:
        summarize(pe27,funcs27,c,'FM27 '+label)
    else:
        print(f"\n### FM27 {label} {hex(c)} not pdata start")
        # disasm raw 0x110 bytes
        data=pe27.get_data(c,0x110)
        ins=list(md.disasm(data,c))
        print(' insns',len(ins),'floats',[i.mnemonic+' '+i.op_str for i in ins if 'rip' in i.op_str and i.mnemonic in ('mulss','movss','divss','addss')])
