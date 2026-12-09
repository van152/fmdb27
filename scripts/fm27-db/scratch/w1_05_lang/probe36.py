import struct, zstandard as zstd, itertools
from collections import Counter
exec(open('scratch/w1_05_lang/probe2.py',encoding='utf-8').read().split('LAYOUTS=')[0])
def parse_lay(raw,tid,lay):
    p=C(raw,8); (decl,)=p.unpack(U32)
    rd={'S':p.string,'B':p.byte,'H':lambda:p.unpack(U16)[0],'V':p.variants}
    fns=[rd[t] for t in lay]
    rows=[]
    for i in range(decl):
        k=p.unpack(U32)[0]; rows.append((k,[f() for f in fns]))
    return rows,p.p-len(raw)
archives={}
for nm in ['lang_db.dat','lang_db_general.dat']:
    d,base,ents=load(nm); archives[nm]=(d,base,ents)
base_lay='SBSBSSSBSV'
results={}
for perm in itertools.permutations('BHS'):
    lay=base_lay+''.join(perm)
    ok=0; bad=0; herr=0
    for nm,(d,base,ents) in archives.items():
        for e in ents:
            m=e['path'].rsplit('/',1)[1]
            tid=None if m.endswith('person_names.dat') else int(m.split('_')[1].split('.')[0])
            if tid!=3: continue
            s=base+e['offset']
            raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
            try:
                rows,diff=parse_lay(raw,3,lay)
                if diff==0:
                    ok+=1
                    hi=lay.index('H')
                    if any(v[hi]>300 and v[hi]!=0xffff for k,v in rows[:2000]): herr+=1
                else: bad+=1
            except Exception: bad+=1
    print(perm,'ok',ok,'bad',bad,'H-out-of-range members',herr)
