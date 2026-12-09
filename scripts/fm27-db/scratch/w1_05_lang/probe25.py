exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
dg,bg,eg=load('lang_db_general.dat'); Eg={e['path']:e for e in eg}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
def gget(lid,tid):
    e=Eg[f'lang_db_general/{lid}_{tid}.dat']; s=bg+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(dg[s:s+e['packed_size']])
    return parse(raw,tid)[0]
en=dict(get(8,3)); zh=dict(get(1000002,3))
gen=dict(gget(8,3)); genz=dict(gget(1000002,3))
print('general keys subset of lang_db?', set(gen)<=set(en), len(gen), len(set(gen)&set(en)))
# B flag key ranges
bk=[k for k,v in en.items() if v[10]==1]
print('B=1 count',len(bk),'min',min(bk),'max',max(bk))
print('B=1 in general keys?', len([k for k in bk if k in gen]))
gb=[k for k,v in gen.items() if v[10]==1]
print('general B=1 count',len(gb),'min',min(gb),'max',max(gb))
print('B=1 & S12 nonempty', sum(1 for k,v in en.items() if v[10]==1 and v[12]))
print('B=0 & S12 nonempty', sum(1 for k,v in en.items() if v[10]==0 and v[12]))
# For general rows, does lang_db English have same primary?
same=0;diff=0;ex=[]
for k,v in gen.items():
    a=en.get(k)
    if a is None: continue
    if a[0]==v[0]: same+=1
    else:
        diff+=1
        if len(ex)<10: ex.append((k,v[0],a[0],v[10],a[10]))
print('general vs lang_db primary same',same,'diff',diff, ex)
# B=1 rows in general: primary vs lang_db
ex=[]
for k in gb[:400]:
    v=gen[k]; a=en.get(k)
    if a and len(ex)<10: ex.append((k,v[0],a[0]))
print('general B=1 sample', ex)
