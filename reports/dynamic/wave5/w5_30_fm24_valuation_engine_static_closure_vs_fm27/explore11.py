import pefile, struct, bisect, collections, re, json
import numpy as np
import capstone as cs
from pathlib import Path
import os
ROOT=Path(os.environ.get("FM_DYNAMIC_ROOT", "."))
md=cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)

def load(path):
    pe=pefile.PE(path, fast_load=True)
    secs={}
    for s in pe.sections: secs[s.Name.rstrip(b'\x00').decode()]=(s.VirtualAddress,s.PointerToRawData,s.SizeOfRawData)
    exc=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    exc_data=pe.get_data(exc.VirtualAddress, exc.Size)
    funcs={}
    for a,b,u in struct.iter_unpack('<III', exc_data): funcs[a]=b
    return pe,secs,funcs

pe24,secs24,funcs24=load(ROOT/r'bin\fm24\fm.exe')
pe27,secs27,funcs27=load(ROOT/r'bin\game_plugin.dll')

def dis(pe,rva,end): return list(md.disasm(pe.get_data(rva,end-rva),rva))
def rip_t(pe,insn):
    m=re.search(r'rip \+ (0x[0-9a-f]+)',insn.op_str)
    if m: return insn.address+insn.size+int(m.group(1),16)
    m=re.search(r'rip - (0x[0-9a-f]+)',insn.op_str)
    if m: return insn.address+insn.size-int(m.group(1),16)
    return None

print("=== FM27 16880C0 raw full (0x110) ===")
for insn in dis(pe27,0x16880C0,0x16881D0):
    t=rip_t(pe27,insn)
    extra=''
    if t and 'rip' in insn.op_str and insn.mnemonic in ('mulss','movss','divss','addss'):
        try: extra=f" ;->{hex(t)}={struct.unpack('<f',pe27.get_data(t,4))[0]!r}"
        except Exception: pass
    print(f"{insn.address:#x} {insn.mnemonic:<8} {insn.op_str}{extra}")

print("\n=== FM24 6560 search 1b59 ===")
ins=dis(pe24,0x21AACA0,0x21AB0B7)
for i in ins:
    if '0x1b59' in i.op_str or '7001' in i.op_str:
        print(hex(i.address),i.mnemonic,i.op_str)

print("\n=== FM24 4460 offsets 1e0/200/202/244 ===")
ins=dis(pe24,0x21C53E0,0x21C60B0)
for i in ins:
    if any(s in i.op_str for s in ['+ 0x1e0]','+ 0x200]','0x200]','0x202]']):
        print(hex(i.address),i.mnemonic,i.op_str)

print("\n=== FM24 81D0 first 90 insns ===")
ins=dis(pe24,0x21ACB10,0x21ACDF1)
for i in ins[:95]:
    print(f"{i.address:#x} {i.mnemonic:<8} {i.op_str}")

print("\n=== FM27 desc int32s ===")
print(struct.unpack('<6i',pe27.get_data(0x4E893BC,24)))

# valuation region scan FM24 functions 0x2190000..0x21E0000
print("\n=== FM24 region scan 2190000-21E0000 for absent constants ===")
targets_float={3.0,2.25,2.0,1.350000023841858,0.6499999761581421,1.5}
found=collections.defaultdict(list)
starts=[s for s in sorted(funcs24) if 0x2190000<=s<0x21E0000]
print('n funcs in region',len(starts))
for s in starts:
    e=funcs24[s]
    if e-s>0x8000: continue
    for insn in md.disasm(pe24.get_data(s,e-s),s):
        if insn.mnemonic in ('mulss','mulsd','movss','movsd','divss','addss') and 'rip' in insn.op_str:
            t=rip_t(pe24,insn)
            try: v=struct.unpack('<d',pe24.get_data(t,8))[0] if ('sd' in insn.mnemonic and 'ss' not in insn.mnemonic) else struct.unpack('<f',pe24.get_data(t,4))[0]
            except Exception: continue
            if v in targets_float:
                found[v].append((hex(s),hex(insn.address)))
        if insn.mnemonic=='cmp' and ('0x251c' in insn.op_str or '0x1f40' in insn.op_str):
            found[('cmp',insn.op_str)].append((hex(s),hex(insn.address)))
for k,v in sorted(found.items(),key=lambda x:str(x[0])):
    print(k, v[:12], 'count',len(v))

# pool1 t1 meta
print("\n=== FM24 pool1 t1 meta ===")
capdir=ROOT/r'captures\wave4_fm24'
for name in ['fm24_pool1_t0','fm24_pool1_t1']:
    meta=json.loads((capdir/f'{name}.json').read_text())
    print(name,'count_total',meta.get('count_total'),'dumped',meta.get('dumped'),'obj_size',meta.get('obj_size'),'global',meta.get('global_rva'),'first offsets',[r['bin_offset'] for r in meta['records'][:5]],'first ptrs',[r['ptr'] for r in meta['records'][:3]])
    blob=(capdir/f'{name}.bin').read_bytes()
    print(' bin len',len(blob))
    vts=collections.Counter()
    for r in meta['records'][:500]:
        raw=blob[r['bin_offset']:r['bin_offset']+1024]
        if len(raw)>=8:
            vts[struct.unpack_from('<Q',raw,0)[0]-0x140000000]+=1
    print(' vt top500:',[(hex(k),v) for k,v in vts.most_common(4)])

# -1 writer ctor adjacency +0x130
print("\n=== FM24 -1 writer candidates context (+0x130 nearby?) ===")
data24=open(ROOT/r'bin\fm24\fm.exe','rb').read()
code_va,code_raw,code_sz=secs24['.sdata']
code=data24[code_raw:code_raw+code_sz]
pat=struct.pack('<I',0x1D0)+b'\xff\xff\xff\xff'
hits=[]; s=0
while True:
    j=code.find(pat,s)
    if j<0: break
    hits.append(code_va+j); s=j+1
starts24=sorted(funcs24)
for r in hits:
    ii=bisect.bisect_right(starts24,r)-1
    if ii<0: continue
    f=starts24[ii]; e=funcs24[f]
    ins=dis(pe24,f,e)
    for idx,insn in enumerate(ins):
        if insn.address<=r<insn.address+insn.size and '[rsp' not in insn.op_str:
            ctx=[(hex(x.address),x.mnemonic+' '+x.op_str) for x in ins[max(0,idx-3):idx+4]]
            has130=any('0x130]' in c[1] for c in ctx)
            print(f"disp@{hex(r)} func {hex(f)} size {hex(e-f)} has130near={has130}")
            for c in ctx: print('   ',c)
            break

# direct callers census of FM24 main 21953E0 in .sdata
print("\n=== FM24 main 21953E0 caller census ===")
arr=np.frombuffer(code,dtype=np.uint8)
cand=np.where(arr[:-5]==0xE8)[0]
callers=[]
for off in cand.tolist():
    rel=struct.unpack_from('<i',code,off+1)[0]
    if code_va+off+5+rel==0x21953E0:
        callers.append(code_va+off)
print('direct callers in .sdata:',len(callers),[hex(x) for x in callers[:20]])
r8neg=0
for c in callers:
    ii=bisect.bisect_right(starts24,c)-1
    f=starts24[ii] if ii>=0 else c
    ins=dis(pe24,f,funcs24.get(f,f+0x500))
    idx=next((k for k,x in enumerate(ins) if x.address==c),0)
    win=' '.join(x.mnemonic+' '+x.op_str for x in ins[max(0,idx-16):idx])
    if 'r8d, 0xffffffff' in win or 'r8, 0xffffffffffffffff' in win:
        r8neg+=1
print('r8=-1 in prior16:',r8neg)

# b265 pool distribution
print("\n=== FM24 pool1 byte+0x265 distribution ===")
meta=json.loads((capdir/'fm24_pool1_t0.json').read_text())
blob=(capdir/'fm24_pool1_t0.bin').read_bytes()
b265=[]
for r in meta['records']:
    raw=blob[r['bin_offset']:r['bin_offset']+1024]
    if len(raw)>=0x266: b265.append(raw[0x265])
b265=np.array(b265)
print('min',b265.min(),'max',b265.max(),'median',np.median(b265),'unique top',collections.Counter(b265.tolist()).most_common(10))
