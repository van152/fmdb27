exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    key=f'lang_db/{lid}_{tid}.dat'
    e=E[key]; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return dict(parse(raw,tid)[0])
lids=[2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]
T={lid:get(lid,3) for lid in lids}
# S12 equality across languages for keys where en has S12
same=Counter(); ex=[]
for k in (170,174,935,1147,2201,485706,527927):
    vals={lid:T[lid][k][12] for lid in lids if k in T[lid]}
    uniq=set(v for v in vals.values() if v)
    print(k,'distinct S12:',len(uniq), list(uniq)[:6])
# for all en S12 keys: how many languages have identical value
for k,v in T[8].items():
    if not v[12]: continue
    vals=[T[lid][k][12] for lid in lids if k in T[lid] and T[lid][k][12]]
    if len(set(vals))==1: same['identical']+=1
    else: same['differ']+=1
print(same)
