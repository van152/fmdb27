import struct, zstandard as zstd
from collections import Counter
exec(open('scratch/w1_05_lang/probe2.py',encoding='utf-8').read().split('LAYOUTS=')[0])
LAY={'SBSBV':None}
L3='SBSBSSSBSVBHS'
def rows(raw,tid,lay):
    p=C(raw,8); (decl,)=p.unpack(U32)
    rd={'S':p.string,'B':p.byte,'H':lambda:p.unpack(U16)[0],'V':p.variants}
    fns=[rd[t] for t in lay]
    for i in range(decl):
        key=p.unpack(U32)[0]
        yield key,[f() for f in fns]
    return
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
e=E['lang_db/1000002_3.dat']; s=base+e['offset']
raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
cnt=Counter(); diff=0; samples=[]
for key,v in rows(raw,3,L3):
    cnt[('B10',v[10])]+=1
    cnt[('H11',v[11] if v[11]!=0xffff else 'ffff')]+=1
    if v[12] and v[12]!=v[0]:
        diff+=1
        if len(samples)<12: samples.append((key,v[0],v[12]))
    cnt[('S12_empty',v[12]=='')]+=1
    cnt[('S12_null',v[12] is None)]+=1
print('B/H/S stats:',sorted((k,v) for k,v in cnt.items() if k[0]!='H11')[:10])
print('H11 top:',cnt.most_common(0) or sorted(((k[1],v) for k,v in cnt.items() if k[0]=='H11'),key=lambda x:-x[1])[:8])
print('rows where trailing S != primary:',diff)
for s_ in samples: print('  ',s_)
