exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
en=dict(get(8,3)); zh=dict(get(1000002,3))
for k in (37087227,37087235,23502101):
    print(k,'EN',en[k]); print('   ZH',zh.get(k))
print('--- B=1 HK rows count in en', sum(1 for k,v in en.items() if v[10]==1 and 23500000<k<23600000))
print('--- total HK rows', sum(1 for k in en if 23500000<k<23600000))
print('--- B=1 at 2e9 keys: sample 5 with zh')
c=0
for k,v in en.items():
    if v[10]==1 and k>=2_000_000_000:
        print(k,'EN',v[0],'|',v[2],'|',v[8]); c+=1
        if c>=6: break
print('--- S12 nonempty with B=1', sum(1 for k,v in en.items() if v[10]==1 and v[12]))
print('--- S12 nonempty B=0 sample')
c=0
for k,v in en.items():
    if v[10]==0 and v[12]:
        print(k,v[0],'|',v[2],'|S12',v[12]); c+=1
        if c>=8: break
