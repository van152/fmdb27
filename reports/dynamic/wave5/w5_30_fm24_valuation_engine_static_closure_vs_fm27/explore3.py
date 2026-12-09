import pefile, struct, bisect, collections, re
from pathlib import Path

def load(path, code_name, data_name):
    pe=pefile.PE(path, fast_load=True)
    secs={}
    for s in pe.sections:
        n=s.Name.rstrip(b'\x00').decode()
        secs[n]=(s.VirtualAddress, s.PointerToRawData, s.SizeOfRawData, s.Misc_VirtualSize)
    # exception dir
    exc=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    exc_data=pe.get_data(exc.VirtualAddress, exc.Size)
    funcs={}
    for a,b,u in struct.iter_unpack('<III', exc_data):
        funcs[a]=(a,b)
    return pe,secs,funcs

def rva_of(secs, foff):
    for n,(va,raw,rawsz,vsz) in secs.items():
        if raw <= foff < raw+rawsz:
            return va+(foff-raw), n
    return None,None

for label,path,code in [('FM24',r'bin\fm24\fm.exe','.sdata'),('FM27',r'bin\game_plugin.dll','.xtext')]:
    pe,secs,funcs=load(path,code,None)
    data=open(path,'rb').read()
    starts=sorted(funcs)
    def containing(rva):
        i=bisect.bisect_right(starts,rva)-1
        if i>=0 and funcs[starts[i]][0]<=rva<funcs[starts[i]][1]:
            return starts[i]
        return None
    def func_of_rva(rva):
        return containing(rva)
    print('\n==',label,'pdata entries',len(funcs),'code sec',secs.get(code))
    # cap immediates cluster by function (only code section file offsets)
    code_va,code_raw,code_rawsz,_=secs[code]
    code_bytes=data[code_raw:code_raw+code_rawsz]
    caps={'300M':300_000_000,'120M':120_000_000,'90M':90_000_000,'60M':60_000_000,'65M':65_000_000}
    cluster=collections.defaultdict(list)  # func -> list (rva,capname)
    bycap={}
    for cname,imm in caps.items():
        b=struct.pack('<I',imm)
        hits=[]
        s=0
        while True:
            j=code_bytes.find(b,s)
            if j<0: break
            rva=code_va+j
            hits.append(rva)
            f=containing(rva)
            if f is not None:
                cluster[f].append((rva,cname))
            s=j+1
        bycap[cname]=hits
        print(cname,'in code count',len(hits))
    print('-- functions with >=3 cap hits or >=2 distinct caps --')
    for f,lst in sorted(cluster.items()):
        distinct=set(x[1] for x in lst)
        if len(lst)>=3 or len(distinct)>=2:
            print(hex(f), 'size',hex(funcs[f][1]-f), 'hits',len(lst),'distinct',distinct, [(hex(r),c) for r,c in lst[:20]])
    # REP table lea refs
    rep=[10,100,1000,5000,10000,30000,50000,100000,200000,300000,400000,500000,1000000,5000000,15000000,30000000,50000000,70000000,85000000,95000000,100000000]
    pat=b''.join(struct.pack('<i',x) for x in rep)
    j=data.find(pat)
    rep_rva,rep_sec=rva_of(secs,j)
    print('rep table',hex(rep_rva),rep_sec)
    # lea regex scan in code
    lea_hits=[]
    for m in re.finditer(rb'[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]',code_bytes):
        i=m.start(); r=code_va+i
        t=r+7+struct.unpack_from('<i',code_bytes,i+3)[0]
        if t==rep_rva:
            lea_hits.append(r)
    print('lea refs to rep', [hex(x) for x in lea_hits], 'funcs', [hex(containing(x)) if containing(x) else None for x in lea_hits])
    # generic rip disp last-field scan using numpy? do python loop over lea only done.
    # also mov reg, [rip+disp] pattern? 48 8b 05 etc
    for patname,regex in [('mov_r64_rip',rb'[\x48\x4c]\x8b[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]'),
                          ('mov_r32_rip',rb'\x8b[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]'),
                          ('movss_xmm_rip',rb'[\\xf3\\xf2](?:\\x0f\\x10|\\x0f\\x11|\\x0f\\x28|\\x0f\\x29)[\\x05\\x0d\\x15\\x1d\\x25\\x2d\\x35\\x3d]')]:
        # last is bytes regex tricky skip complex
        pass
