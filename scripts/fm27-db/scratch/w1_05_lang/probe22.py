exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
lids=[2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]
print('per-lang t3: rows, B10==1, S12 nonempty')
for lid in lids:
    rows=get(lid,3)
    print(lid, len(rows), sum(1 for k,v in rows if v[10]==1), sum(1 for k,v in rows if v[12]))
rows=get(8,3); byk=dict(rows)
print('--- known clubs in en t3')
for k in (170,679,680,1736,602,915,676,630):
    v=byk.get(k)
    print(k, v[0] if v else None, '| B',v[10] if v else '', 'H',v[11] if v else '', '| S12',repr(v[12])[:30] if v else '')
print('--- B=1 samples')
c=0
for k,v in rows:
    if v[10]==1:
        print(k,v[0],'|',v[2],'|H',v[11],'|S12',repr(v[12])[:30]); c+=1
        if c>=10: break
print('--- H counter top / grouped by first letters')
print(Counter(v[11] for k,v in rows).most_common(10))
