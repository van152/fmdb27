import pefile, struct, bisect, collections, re, json
import numpy as np
import capstone as cs
from pathlib import Path
ROOT=Path(os.environ.get("FM_DYNAMIC_ROOT", ".")); OUT=Path(__file__).resolve().parent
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

# 6560 contexts
print("=== FM24 6560 contexts around 7000 cmps ===")
asm24_6560=(OUT/'static_explore'/'21AACA0_6560.asm').read_text().splitlines()
for i,l in enumerate(asm24_6560):
    if '0x1b58' in l or '0x1b57' in l:
        print(f"-- line {i+1}: {l}")
        for x in asm24_6560[max(0,i-6):i+7]: print('   ',x)

print("\n=== FM24 81D0 suffix lines 95-199 ===")
lines=(OUT/'static_explore'/'21ACB10_81D0.asm').read_text().splitlines()
for l in lines[94:]:
    print(l)

print("\n=== FM24 8520 entry gates + factor segment (first 130 lines) ===")
lines=(OUT/'static_explore'/'21ACE00_8520.asm').read_text().splitlines()
for l in lines[:130]:
    print(l)

print("\n=== FM24 main contexts: call4460@2196103, call8520@219649B, S5@21965EF, lease@219620F ===")
mlines=(OUT/'static_explore'/'21953E0_main.asm').read_text().splitlines()
for i,l in enumerate(mlines):
    if any(a in l for a in ['02196103','0219649b','021965ef','0219620f','021967bd']):
        print(f"\n-- around line {i+1}: {l}")
        for x in mlines[max(0,i-14):i+15]: print(x)

print("\n=== FM24 funcs 2192680 / 21A0BD0 identity ===")
for rva in [0x2192680,0x21A0BD0,0x2198040]:
    e=funcs24.get(rva)
    print(hex(rva),'size',hex(e-rva) if e else None)
    if e:
        ins=dis(pe24,rva,e)
        calls=collections.Counter()
        for insn in ins:
            if insn.mnemonic=='call':
                m=re.match(r'0x([0-9a-f]+)',insn.op_str.strip())
                if m: calls[int(m.group(1),16)]+=1
        print(' calls sample',{hex(k):v for k,v in calls.most_common(8)},'total insns',len(ins))

print("\n=== FM24 -1 candidate funcs contain main call? ===")
starts24=sorted(funcs24)
for f in [0x3623630,0x324C560,0x3700780,0x627890,0x4D990F0]:
    e=funcs24.get(f)
    ins=dis(pe24,f,e) if e else []
    sites=[hex(x.address) for x in ins if x.mnemonic=='call' and x.op_str.strip()=='0x21953e0']
    print(hex(f),'size',hex(e-f) if e else None,'main call sites in func:',sites[:10],'count',len(sites))

print("\n=== FM24 pool1 t1 alignment probe ===")
capdir=ROOT/r'captures\wave4_fm24'
meta=json.loads((capdir/'fm24_pool1_t1.json').read_text())
blob=(capdir/'fm24_pool1_t1.bin').read_bytes()
# for first record raw1024, scan qwords at offsets 0..64 step8 for plausible vt (base+ RVA in .idata 0x557F000..0x6264000?) or desc ptr pattern (image ptr with low32 in 0x5A4xxxx)
raw=blob[0:1024]
for off in range(0,64,8):
    q=struct.unpack_from('<Q',raw,off)[0]
    print(f" off {off:#x} qword {hex(q)} rva_if_base {hex(q-0x140000000) if q>=0x140000000 else ''}")
# check all records: any offset 0..32 where qword-base is in image data range for many records?
# t1 vt counts at off0 already garbage; check CA at +0x200 distribution in t1 (if alignment ok, CA plausible)
cas=[]; vals=[]
meta0=json.loads((capdir/'fm24_pool1_t0.json').read_text())
for r in meta['records'][:1000]:
    rw=blob[r['bin_offset']:r['bin_offset']+1024]
    if len(rw)>=0x202:
        cas.append(struct.unpack_from('<h',rw,0x200)[0]); vals.append(struct.unpack_from('<i',rw,0x1D0)[0])
print('t1 CA+0x200:',collections.Counter([int(np.clip(c,0,300)) for c in cas]).most_common(3),'min',min(cas),'max',max(cas))
print('t1 val+0x1D0 sample',[v for v in vals[:10]])

print("\n=== byte265 correlation FM24 pool1 ===")
blob0=(capdir/'fm24_pool1_t0.bin').read_bytes()
rows=[]
for r in meta0['records']:
    rw=blob0[r['bin_offset']:r['bin_offset']+1024]
    if len(rw)<0x266: continue
    rows.append((rw[0x265],struct.unpack_from('<h',rw,0x200)[0],struct.unpack_from('<h',rw,0x202)[0],struct.unpack_from('<i',rw,0x1D0)[0]))
arr=np.array(rows)
print('corr b265 vs CA',np.corrcoef(arr[:,0],arr[:,1])[0,1],'vs PA',np.corrcoef(arr[:,0],arr[:,2])[0,1])
print('b265==CA count',int((arr[:,0]==arr[:,1]).sum()),'b265==PA',int((arr[:,0]==arr[:,2]).sum()),'b265==PA-CA',int((arr[:,0]==arr[:,2]-arr[:,1]).sum()))

print("\n=== FM27 snap_t_d243 minimal stats + b275 corr ===")
cap27=ROOT/r'captures\wave4_fm27\snap_t_d243'
meta27=json.loads((cap27/'meta.json').read_text())
rows27=json.loads((cap27/'players_sample.json').read_text())
data27b=(cap27/'players_sample.bin').read_bytes()
print('meta players_sampled',meta27.get('players_sampled'),'n rows',len(rows27))
rec27=[]
for row in rows27:
    raw=data27b[row['bin_offset']:row['bin_offset']+row['bin_size']]
    def U(off,fmt): return struct.unpack_from('<'+fmt,raw,off)[0]
    rec27.append(dict(val=U(0x234,'i'),ca=U(0x264,'h'),pa=U(0x266,'h'),home=U(0x260,'h'),b275=U(0x275,'B'),pos0=U(0x150,'b')))
v27=np.array([r['val'] for r in rec27])
print('FM27 val -1',int((v27==-1).sum()),'0',int((v27==0).sum()),'300M',int((v27==300000000).sum()),'ordinary',int(((v27>0)&(v27<300000000)).sum()))
b=np.array([r['b275'] for r in rec27]); ca=np.array([r['ca'] for r in rec27]); pa=np.array([r['pa'] for r in rec27])
print('FM27 b275 min/max/med',b.min(),b.max(),np.median(b),'corr vs CA',np.corrcoef(b,ca)[0,1],'vs PA',np.corrcoef(b,pa)[0,1],'==CA',int((b==ca).sum()),'==PA-CA',int((b==pa-ca).sum()))
# FM24 pool1 stats recap for quote fit
print("\n=== quote fits (quick) ===")
import sys
sys.path.insert(0,str(ROOT/'wave5'/'w5_18_fm27_valuation_0x166e970_static_and_3snap_closure'))
sys.path.insert(0,str(ROOT/'wave5'/'w5_25_fm27_valuation_helpers_deep_closure'))
import reimpl_valuation_0x166e970 as R27
import os
# FM24 quote: same but 0x6C multiplier 0.85 - implement via monkey copy: replicate position_adjust with 0.85
def pos_adj_fm24(B,mask):
    import numpy as _np
    def tfm(a,b): return int(_np.float32(_np.float32(a)*_np.float32(b)))
    B=int(B)
    if mask & 0x1F800: A=min(B,120_000_000)
    elif mask & 0x780: A=min(tfm(B,0.95),90_000_000)
    elif mask & 0x6C: A=min(tfm(B,0.85),60_000_000)
    elif mask & 0x10: A=min(tfm(B,0.90),65_000_000)
    else: A=min(tfm(B,0.75),60_000_000)
    d=B-A
    if d==0: return B
    if float(d)<=float(B)*0.5: return B-d
    return B-tfm(B,0.5)
def quote(home,mask,adj):
    # use R27 tier logic but custom adj: replicate reputation_quote with adj param
    mult=1; ax=(home & 0xFFFF); r8=R27.sx16(ax); tier=R27._tier_1685fb0(ax,r8)
    rem=ax-500*(ax//500) if r8>=0 else 0
    if R27.sx16(rem)<=0: rem=0
    frac=R27.f32(rem)/R27.f32(500.0)
    B=R27.REP_TABLE[tier]+int(R27.f32(R27.REP_TABLE[tier+1]-R27.REP_TABLE[tier])*frac)
    B=max(500,B)
    return adj(B,mask)
def metrics(y,p):
    y=np.asarray(y,float); p=np.asarray(p,float); e=np.abs(p-y); ss=np.square(y-y.mean()).sum(); nz=y!=0
    return dict(n=int(len(y)),r2=float(1-np.square(p-y).sum()/ss),mae=float(e.mean()),mdape=float(np.median(e[nz]/np.abs(y[nz]))),exact=float((e==0).mean()))
# FM24 pool
rec24=[]
for r in meta0['records']:
    rw=blob0[r['bin_offset']:r['bin_offset']+1024]
    if len(rw)<0x210: continue
    rec24.append(dict(val=struct.unpack_from('<i',rw,0x1D0)[0],ca=struct.unpack_from('<h',rw,0x200)[0],pa=struct.unpack_from('<h',rw,0x202)[0],home=struct.unpack_from('<h',rw,0x1FC)[0],pos15=list(struct.unpack_from('<15b',rw,0x208))))
for label,recs,homekey in [('FM24pool1',rec24,'home'),('FM27d243',rec27,'home')]:
    # pos15 for FM27 rec27 missing - reload pos15
    pass
# reload FM27 pos15
for row,rec in zip(rows27,rec27):
    raw=data27b[row['bin_offset']:row['bin_offset']+row['bin_size']]
    rec['pos15']=list(struct.unpack_from('<15b',raw,0x150))
for label,recs in [('FM24pool1',rec24),('FM27d243',rec27)]:
    y=np.array([r['val'] for r in recs]); ordm=(y>0)&(y<300000000)
    masks=[R27.position_mask(r['pos15'],0) for r in recs]
    p27=np.array([quote(r['home'] if 'home' in r else r['home'],m,R27.position_adjust) for r,m in zip(recs,masks)])
    # FM24 pos_adj differs only 0x6C branch - for FM27 recs home key present; for FM24 recs home present
    p24=np.array([quote(r['home'],m,pos_adj_fm24) for r,m in zip(recs,masks)])
    print(label,'ordinary n=',int(ordm.sum()))
    print(' FM27quote metrics',metrics(y[ordm],p27[ordm]))
    print(' FM24quote metrics',metrics(y[ordm],p24[ordm]))
    print(' diff preds count (0x6C-affected ordinary)',int((p27[ordm]!=p24[ordm]).sum()))
