exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
en=dict(get(8,3)); zh=dict(get(1000002,3)); ja=dict(get(16,3))
b1=[k for k,v in en.items() if v[10]==1]
print('B1 count',len(b1))
print('B1 key buckets', Counter('hk' if 23500000<k<23600000 else 'gen' if k>2_000_000_000 else 'other' for k in b1))
print('H11 for B1', Counter(en[k][11] for k in b1).most_common(6))
print('H11 for B0', Counter(v[11] for k,v in en.items() if v[10]==0).most_common(6))
for k in b1[:5]:
    print(k, 'EN',en[k][0],'|ZH',zh[k][0] if k in zh else None,'|JA',ja[k][0] if k in ja else None)
# S12 non-empty stats per language
for lid in (8,17,24,1000002,1000003,16):
    rows=get(lid,3); ne=[(k,v) for k,v in rows if v[12]]
    eq0=sum(1 for k,v in ne if v[12]==v[0]); eq2=sum(1 for k,v in ne if v[12]==v[2]); eq4=sum(1 for k,v in ne if v[12]==v[4])
    print('lid',lid,'S12 nonempty',len(ne),'==S0',eq0,'==S2',eq2,'==S4',eq4, 'keyrange', (min(k for k,_ in ne),max(k for k,_ in ne)) if ne else None)
