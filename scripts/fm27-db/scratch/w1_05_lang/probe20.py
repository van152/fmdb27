exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
n9=get(8,9)
print('t9 rows',len(n9))
byk=dict(n9)
for k in (126,131,150,129,765,796):
    print('key',k,'->',byk.get(k))
# nation keys sorted
ks=sorted(byk)
print('min',ks[0],'max',ks[-1])
# t3 H values range
rows=get(8,3)
import collections
hs=[v[11] for k,v in rows]
print('H max',max(h for h in hs if h!=0xffff),'count>max_key',sum(1 for h in hs if h!=0xffff and h>ks[-1]))
print('H distinct',len(set(hs)))
# check H is a t9 key
missing=set(h for h in hs if h!=0xffff)-set(byk)
print('H not a t9 key count',len(missing), list(missing)[:10])
