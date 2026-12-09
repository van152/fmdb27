import struct, zstandard as zstd
from collections import Counter
exec(open('scratch/w1_05_lang/probe2.py',encoding='utf-8').read().split('LAYOUTS=')[0])
LAYOUTS={0:'SBSBV',2:'SBV',3:'SBSBSSSBSVBIH',5:'SBSSSBSBV',6:'SBSBV',7:'SB',9:'SBSBSSV',18:'SSSSBBBBV',19:'SV',21:'SSBBV',23:'SBSBSBV',25:'SBSBSV',35:'BBV',47:'SBSBV',56:'SBSBB'}
def dec(raw,tid):
    p=C(raw,8)
    if tid is None:
        end=len(raw)-4; n=0
        while raw[p.p:p.p+4]!=b'\0'*4:
            s=(p.string(),p.string(),p.string(),p.string()); p.unpack(PERSON_TAIL); n+=1
        return n,p.p-end
    lay=LAYOUTS[tid]; (decl,)=p.unpack(U32)
    rd={'S':p.string,'B':p.byte,'H':lambda:p.unpack(U16)[0],'I':lambda:p.unpack(U32)[0],'V':p.variants}
    fns=[rd[t] for t in lay]
    for i in range(decl):
        p.unpack(U32)
        for f in fns: f()
    return decl,p.p-len(raw)
for nm in ['lang_db.dat','lang_db_general.dat']:
    d,base,ents=load(nm); ok=0; bad=Counter()
    for e in ents:
        m=e['path'].rsplit('/',1)[1]
        tid=None if m.endswith('person_names.dat') else int(m.split('_')[1].split('.')[0])
        s=base+e['offset']
        raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
        try:
            n,diff=dec(raw,tid)
            if diff==0: ok+=1
            else: bad[(tid,'diff %d'%diff)]+=1
        except Exception as ex: bad[(tid,str(ex)[:50])]+=1
    print(nm,ok,'/',len(ents),dict(bad))
