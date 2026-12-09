exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
en=dict(get(8,3)); zh=dict(get(1000002,3))
c=Counter()
for k,v in en.items():
    z=zh.get(k)
    women = bool(z and '女' in (z[0] or ''))
    c[(v[10], women)]+=1
print('B10 vs zh-name-contains-女:',c)
# sample B=1 with no 女 in zh
n=0
for k,v in en.items():
    if v[10]==1:
        z=zh.get(k)
        if not z or '女' not in (z[0] or ''):
            print('B1 no-women',k,v[0],'|',v[8],'|zh',z[0] if z else None); n+=1
            if n>=12: break
# 女 in zh but B=0
n=0
for k,z in zh.items():
    if '女' in (z[0] or ''):
        v=en.get(k)
        if v and v[10]==0:
            print('women-but-B0',k,z[0],'|en',v[0]); n+=1
            if n>=8: break
