exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
for lid in (8,1000002,17,24):
    rows=get(lid,3)
    ne=[(k,v) for k,v in rows if v[12]]
    print('== lid',lid,'S12 rows',len(ne))
    print('  key hist buckets', Counter(k//1000*1000 for k,_ in ne).most_common(8))
    diff=[(k,v) for k,v in ne if v[12] not in (v[0],v[2],v[4])]
    print('  S12 distinct from S0,S2,S4:',len(diff))
    for k,v in diff[:6]: print('   ',k,'|S0',v[0],'|S2',v[2],'|S4',v[4],'|S12',v[12])
    # B=1 rows with S12
    print('  B=1 & S12', sum(1 for k,v in ne if v[10]==1))
