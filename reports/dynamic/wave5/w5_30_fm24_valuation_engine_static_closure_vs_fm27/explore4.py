import pefile, struct, bisect, collections, re, capstone as cs

def load(path):
    pe=pefile.PE(path, fast_load=True)
    secs={}
    for s in pe.sections:
        secs[s.Name.rstrip(b'\x00').decode()]=(s.VirtualAddress, s.PointerToRawData, s.SizeOfRawData)
    exc=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    exc_data=pe.get_data(exc.VirtualAddress, exc.Size)
    funcs={}
    for a,b,u in struct.iter_unpack('<III', exc_data):
        funcs[a]=b
    return pe,secs,funcs

def get_bytes(pe,secs,rva,n):
    return pe.get_data(rva,n)

md=cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)
md.detail=False

def analyze(label,path,func_rva,funcs=None):
    pe,secs,funcs_all=load(path)
    if funcs is None: funcs=funcs_all
    end=funcs.get(func_rva)
    if end is None:
        # find containing
        starts=sorted(funcs)
        i=bisect.bisect_right(starts,func_rva)-1
        print(label,hex(func_rva),'not start, containing',hex(starts[i]),hex(funcs[starts[i]]))
        func_rva=starts[i]; end=funcs[func_rva]
    data=pe.get_data(func_rva,end-func_rva)
    ins=list(md.disasm(data,func_rva))
    print(f"\n=== {label} func {hex(func_rva)}..{hex(end)} size {hex(end-func_rva)} insns {len(ins)} last at {hex(ins[-1].address) if ins else ''} {ins[-1].mnemonic} {ins[-1].op_str if ins else ''}")
    # neighbors
    starts=sorted(funcs)
    idx=starts.index(func_rva)
    print(' neighbors prev/next starts:', [hex(x) for x in starts[max(0,idx-3):idx]], '||', [hex(x) for x in starts[idx+1:idx+4]])
    # calls
    calls=[]
    for insn in ins:
        if insn.mnemonic=='call':
            m=re.match(r'0x([0-9a-f]+)',insn.op_str.strip())
            if m: calls.append((insn.address,int(m.group(1),16)))
    cnt=collections.Counter(t for _,t in calls)
    print(' direct calls distinct',len(cnt),'total',len(calls))
    for t,c in cnt.most_common(40):
        sz=funcs.get(t)
        print(f'  call {hex(t)} x{c} size={hex(sz-t) if sz else "?"}')
    # float rip ops
    def rip_target(insn):
        m=re.search(r'rip \+ (0x[0-9a-f]+)',insn.op_str)
        if m: return insn.address+insn.size+int(m.group(1),16)
        m=re.search(r'rip - (0x[0-9a-f]+)',insn.op_str)
        if m: return insn.address+insn.size-int(m.group(1),16)
        return None
    floats=[]
    for insn in ins:
        if insn.mnemonic in ('mulss','mulsd','divss','divsd','movss','movsd','addss','subss','addsd','subsd','maxss','minss','maxsd','minsd','comiss','ucomiss','cvtsi2ss','cvtsi2sd','cvttss2si','cvttsd2si') and 'rip' in insn.op_str:
            t=rip_target(insn)
            try:
                if 'sd' in insn.mnemonic and 'ss' not in insn.mnemonic:
                    v=struct.unpack('<d',pe.get_data(t,8))[0]
                else:
                    v=struct.unpack('<f',pe.get_data(t,4))[0]
            except Exception:
                v=None
            floats.append((insn.address,insn.mnemonic,t,v,insn.op_str))
    print(f' float rip ops {len(floats)} unique vals {sorted(set(v for *_,v,_ in [(a,b,c,d,e) for a,b,c,d,e in floats]))}')
    for a,m,t,v,op in floats:
        print(f'   FLOAT {hex(a)} {m} -> {hex(t) if t else t} = {v!r}  {op}')
    # immediates interest
    imms=[]
    for insn in ins:
        if '0x11e1a300' in insn.op_str or '300000000' in insn.op_str:
            imms.append((insn.address,insn.mnemonic+' '+insn.op_str))
    print(' 300M imm insns',len(imms), [(hex(a),s) for a,s in imms[:25]])
    # player-ish offsets: search op_str for +0x1d0 etc and FM27 offsets
    offs=collections.Counter()
    examples={}
    for insn in ins:
        for off in ['0x1d0','0x1fa','0x1fc','0x1fe','0x200','0x202','0x208','0x234','0x260','0x264','0x266','0x150']:
            if f'+ {off}]' in insn.op_str or f' {off}]' in insn.op_str:
                offs[off]+=1
                examples.setdefault(off,[]).append((hex(insn.address),insn.mnemonic+' '+insn.op_str))
    print(' offset mentions',dict(offs))
    for k,v in examples.items():
        print('  off',k,v[:6])
    return ins,funcs,pe,secs,floats,calls

# FM24 candidates
analyze('FM24 main?','bin/fm24/fm.exe',0x21953E0)
analyze('FM24 base?','bin/fm24/fm.exe',0x2197620)
analyze('FM24 repquote?','bin/fm24/fm.exe',0x21AA640)
# FM27 for comparison (compact call lists will print)
analyze('FM27 main','bin/game_plugin.dll',0x166E970)
analyze('FM27 base','bin/game_plugin.dll',0x16721F0)
analyze('FM27 repquote','bin/game_plugin.dll',0x1685FB0)
