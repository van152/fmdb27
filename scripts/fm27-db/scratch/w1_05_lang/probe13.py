import struct, zstandard as zstd
from collections import Counter
exec(open('scratch/w1_05_lang/probe2.py',encoding='utf-8').read().split('LAYOUTS=')[0])
LAYOUTS={0:'SBSBV',2:'SBV',3:'SBSBSSSBSVBHS',5:'SBSSSBSBV',6:'SBSBV',7:'SB',9:'SBSBSSV',18:'SSSSBBBBV',19:'SV',21:'SSBBV',23:'SBSBSBV',25:'SBSBSV',35:'BBV',47:'SBSBV',56:'SBSBB'}
def parse(raw,tid,lay=None):
    p=C(raw,8); out=[]
    if tid is None:
        end=len(raw)-4
        while raw[p.p:p.p+4]!=b'\0'*4:
            s=(p.string(),p.string(),p.string(),p.string()); t=p.unpack(PERSON_TAIL); out.append((None,(*s,*t)))
        return out,p.p-end
    lay=lay or LAYOUTS[tid]; (decl,)=p.unpack(U32)
    rd={'S':p.string,'B':p.byte,'H':lambda:p.unpack(U16)[0],'V':p.variants}
    fns=[rd[t] for t in lay]
    for i in range(decl):
        k=p.unpack(U32)[0]; out.append((k,[f() for f in fns]))
    assert len(out)==decl
    return out,p.p-len(raw)
tot=0; okc=0; stats=Counter(); keys_ok=True
for nm in ['lang_db.dat','lang_db_general.dat']:
    d,base,ents=load(nm)
    for e in ents:
        m=e['path'].rsplit('/',1)[1]
        tid=None if m.endswith('person_names.dat') else int(m.split('_')[1].split('.')[0])
        s=base+e['offset']
        raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
        rows,diff=parse(raw,tid); tot+=1
        if diff==0: okc+=1
        else: print('DIFF',e['path'],diff)
        if tid==3:
            ks=[k for k,_ in rows]
            if ks!=sorted(set(ks)): keys_ok=False; print('KEYORDER',e['path'])
            for k,v in rows:
                stats[('B10',v[10])]+=1
                stats[('H11', 'ffff' if v[11]==0xffff else 'val')]+=1
                stats[('S12','empty' if v[12]=='' else 'null' if v[12] is None else 'text')]+=1
print('closed',okc,'/',tot,'keys_ordered',keys_ok)
print({k:v for k,v in stats.items()})
