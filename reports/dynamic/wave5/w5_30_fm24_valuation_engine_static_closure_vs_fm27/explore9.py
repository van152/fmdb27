import pefile, struct, bisect, collections, re, json
import numpy as np
from pathlib import Path

ROOT=Path(os.environ.get("FM_DYNAMIC_ROOT", "."))

def load(path):
    pe=pefile.PE(path, fast_load=True)
    secs={}
    for s in pe.sections:
        secs[s.Name.rstrip(b'\x00').decode()]=(s.VirtualAddress,s.PointerToRawData,s.SizeOfRawData)
    exc=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    exc_data=pe.get_data(exc.VirtualAddress, exc.Size)
    funcs={}
    for a,b,u in struct.iter_unpack('<III', exc_data):
        funcs[a]=b
    return pe,secs,funcs

pe24,secs24,funcs24=load(ROOT/r'bin\fm24\fm.exe')
pe27,secs27,funcs27=load(ROOT/r'bin\game_plugin.dll')

def containing(funcs,rva):
    starts=sorted(funcs); i=bisect.bisect_right(starts,rva)-1
    if i>=0 and funcs[starts[i]]>rva:
        return starts[i]
    return None

def sec_of_rva(secs,rva):
    for n,(va,raw,sz) in secs.items():
        if va<=rva<va+sz:
            return n
    return None

data24=open(ROOT/r'bin\fm24\fm.exe','rb').read()
# code section bytes .sdata
code_va,code_raw,code_sz=secs24['.sdata']
code=data24[code_raw:code_raw+code_sz]
def find_in_code(pat_bytes,label):
    hits=[]; s=0
    while True:
        j=code.find(pat_bytes,s)
        if j<0: break
        rva=code_va+j
        hits.append(rva); s=j+1
    print(f"\n{label} raw hits in .sdata: {len(hits)}")
    for r in hits[:30]:
        f=containing(funcs24,r)
        print(f"  fileRVA {hex(r)} func {hex(f) if f else None} sec={sec_of_rva(secs24,r)}")
    return hits

# movabs masks
for name,val in [('clause_mask_0x3002778EF38',0x3002778EF38),('league_mask_2400000000001',0x2400000000001),('league_mask_4044000001',0x4044000001),('league_S9_40000010A1',0x40000010A1),('mask_10014_as_u32',0x10014),('mask_800E',0x800E)]:
    if val>0xFFFFFFFF:
        find_in_code(struct.pack('<Q',val),name)
    else:
        find_in_code(struct.pack('<I',val),name+' u32 (many)')

# FM27 same masks for reference counts (in .xtext)
data27=open(ROOT/r'bin\game_plugin.dll','rb').read()
code27_va,code27_raw,code27_sz=secs27['.xtext']
code27=data27[code27_raw:code27_raw+code27_sz]
for name,val in [('FM27 clause_mask',0x3002778EF38),('FM27 S9_40000010A1',0x40000010A1)]:
    pat=struct.pack('<Q',val)
    hits=[]; s=0
    while True:
        j=code27.find(pat,s)
        if j<0: break
        hits.append(code27_va+j); s=j+1
    print(f"\n{name}: {len(hits)} {[hex(x) for x in hits[:15]]} funcs {[hex(containing(funcs27,x)) if containing(funcs27,x) else None for x in hits[:15]]}")

# Descriptor values FM24 from pool vtables
print("\n--- FM24 descriptors ---")
for vt in [0x5C7E798,0x5A4E958]:
    desc=vt-0x1C
    vals=struct.unpack_from('<iii',pe24.get_data(desc,16),0)
    print(f"vt {hex(vt)} desc {hex(desc)} sec={sec_of_rva(secs24,desc)} qwords/int32s @desc..+16: {vals} hex {pe24.get_data(desc,16).hex()}")
    print("  dword+4,+8 =",struct.unpack_from('<ii',pe24.get_data(desc,16),4))
for vt in [0x4E893D8]:
    desc=vt-0x1C
    print(f"FM27 vt {hex(vt)} desc {hex(desc)} dword+4,+8 =",struct.unpack_from('<ii',pe27.get_data(desc,16),4))

# Cat table FM24 true
print("\nFM24 cat table @0x5A508C8 bytes:",list(pe24.get_data(0x5A508C8,24)))
# 6290 jump table FM24 lea target 0x5A50858
print("FM24 6290 jump table @0x5A50858 int32[8]:",struct.unpack('<8i',pe24.get_data(0x5A50858,32)))
print("FM27 6290 jump table @0x4E8B6AC int32[8]:",struct.unpack('<8i',pe27.get_data(0x4E8B6AC,32)))
# FM24 7620 jump table rel offsets @0x21AC5A8
print("\nFM24 7620 jump table @0x21AC5A8 int32[16]:",struct.unpack('<16i',pe24.get_data(0x21AC5A8,64)))
print(" targets (base+off):",[hex(0x21AC5A8+x) for x in struct.unpack('<16i',pe24.get_data(0x21AC5A8,64))])
# FM27 7620 jump table @0x4E8BD20
print("FM27 7620 jump table @0x4E8BD20 int32[16]:",struct.unpack('<16i',pe27.get_data(0x4E8BD20,64)))
# FM24 4460 jump table @0x21C6000
print("\nFM24 4460 jump table @0x21C6000 int32[24]:",struct.unpack('<24i',pe24.get_data(0x21C6000,96)))
print("FM27 4460 jump table @0x4E8BE44 int32[24]:",struct.unpack('<24i',pe27.get_data(0x4E8BE44,96)))
# FM24 rate table? FM27 @0x4E8B660 float[7]
print("\nFM27 rate table @0x4E8B660:",struct.unpack('<7f',pe27.get_data(0x4E8B660,28)))
# search FM24 for that float pattern in data (.idata)
pat=pe27.get_data(0x4E8B660,28)
idx=[]; s=0
while True:
    j=data24.find(pat,s)
    if j<0: break
    idx.append(j); s=j+1
print("FM24 rate table pattern hits fileoff:",[hex(x) for x in idx])
# FM27 cat factor table @0x4DFF080
print("FM27 cat factor @0x4DFF080:",struct.unpack('<6f',pe27.get_data(0x4DFF080,24)))
pat=pe27.get_data(0x4DFF080,24)
idx=[]; s=0
while True:
    j=data24.find(pat,s)
    if j<0: break
    idx.append(j); s=j+1
print("FM24 cat-factor pattern hits:",[hex(x) for x in idx])

# ---- FM24 pool1 stats ----
print("\n--- FM24 pool1_t0 stats ---")
capdir=ROOT/r'captures\wave4_fm24'
meta=json.loads((capdir/'fm24_pool1_t0.json').read_text())
blob=(capdir/'fm24_pool1_t0.bin').read_bytes()
print('meta count_total',meta['count_total'],'dumped',meta['dumped'],'obj_size',meta['obj_size'],'bin len',len(blob))
recs=[]
base24=0x140000000
for r in meta['records']:
    raw=blob[r['bin_offset']:r['bin_offset']+1024]
    if len(raw)<1024: continue
    def U(off,fmt): return struct.unpack_from('<'+fmt,raw,off)[0]
    recs.append(dict(
        ptr=r['ptr'], vt=U(0,'Q')-base24,
        val=U(0x1D0,'i'), ca=U(0x200,'h'), pa=U(0x202,'h'),
        rep1=U(0x1FA,'h'), home=U(0x1FC,'h'), world=U(0x1FE,'h'),
        f1e0=U(0x1E0,'i'), d1ec=U(0x1EC,'I'), b265=U(0x265,'B'),
        pos15=list(struct.unpack_from('<15b',raw,0x208)),
        q130=U(0x130,'Q'), q1c8=U(0x1C8,'Q') if False else 0,
        dword_at_328=U(0x328,'I'), dword_at_330=U(0x330,'I'),
    ))
import collections as C
import os
print('n recs',len(recs))
vals=np.array([r['val'] for r in recs])
print('value: min',vals.min(),'max',vals.max(),'median',np.median(vals))
print(' value counts: -1:',int((vals==-1).sum()),'0:',int((vals==0).sum()),'300M:',int((vals==300000000).sum()),'ordinary(0<v<300M):',int(((vals>0)&(vals<300000000)).sum()),'other neg:',int((vals<-1).sum()),'>300M:',int((vals>300000000).sum()))
print(' ordin quantiles',np.percentile(vals[(vals>0)&(vals<300000000)],[0,25,50,75,90,99,100]) if ((vals>0)&(vals<300000000)).any() else None)
for k in ['ca','pa','rep1','home','world']:
    a=np.array([r[k] for r in recs])
    print(k,'min',a.min(),'max',a.max(),'median',np.median(a),'q90',np.percentile(a,90))
print('ca>pa count',int((np.array([r['ca'] for r in recs])>np.array([r['pa'] for r in recs])).sum()))
print('vt distribution top:',C.Counter(hex(r['vt']) for r in recs).most_common(5))
pos=np.array([r['pos15'] for r in recs])
print('pos15 col mins',pos.min(0).tolist())
print('pos15 col maxs',pos.max(0).tolist())
print('pos15 col medians',np.median(pos,0).tolist())
f1e0=np.array([r['f1e0'] for r in recs])
print('f1e0(+0x1E0): -1 count',int((f1e0==-1).sum()),'0 count',int((f1e0==0).sum()),'median',np.median(f1e0),'max',f1e0.max())
d1ec=np.array([r['d1ec'] for r in recs],dtype=np.uint64)
print('d1ec sentinel 0x076C0001 count',int((d1ec==0x076C0001).sum()))
# -1 valued players profile
neg=[r for r in recs if r['val']==-1]
print(f"-1 players n={len(neg)}")
if neg:
    print(' neg f1e0==-1:',sum(1 for r in neg if r['f1e0']==-1),'d1ec sentinel:',sum(1 for r in neg if r['d1ec']==0x076C0001))
    print(' neg ca/pa/home medians:',np.median([r['ca'] for r in neg]),np.median([r['pa'] for r in neg]),np.median([r['home'] for r in neg]))
    print(' neg dword328 sample:',[hex(r['dword_at_328']) for r in neg[:10]])
z=[r for r in recs if r['val']==0]
print(f"0 players n={len(z)} f1e0==-1 among them {sum(1 for r in z if r['f1e0']==-1)}")
m300=[r for r in recs if r['val']==300000000]
print(f"300M players n={len(m300)} ca median {np.median([r['ca'] for r in m300]) if m300 else None} home median {np.median([r['home'] for r in m300]) if m300 else None} pos0>=20 count {sum(1 for r in m300 if r['pos15'][0]>=20)} pos0>=15 {sum(1 for r in m300 if r['pos15'][0]>=15)}")
# t1 comparison by ptr
meta1=json.loads((capdir/'fm24_pool1_t1.json').read_text())
blob1=(capdir/'fm24_pool1_t1.bin').read_bytes()
def val_at(meta_,blob_,off):
    rec=meta_['records'][off]
    raw=blob_[rec['bin_offset']:rec['bin_offset']+1024]
    return struct.unpack_from('<i',raw,0x1D0)[0], rec['ptr']
same_ptr=sum(1 for a,b in zip(meta['records'],meta1['records']) if a['ptr']==b['ptr'])
print('t0/t1 records same ptr by index:',same_ptr,'/',len(meta['records']))
v1=np.array([val_at(meta1,blob1,i)[0] for i in range(len(meta['records']))])
print('t1 value: -1',int((v1==-1).sum()),'0',int((v1==0).sum()),'300M',int((v1==300000000).sum()),'changed vs t0',int((v1!=vals).sum()))
