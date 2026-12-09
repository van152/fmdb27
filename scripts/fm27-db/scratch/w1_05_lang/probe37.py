exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
for lid in (8,1000002,2):
    rows=get(lid,3)
    big=[(k,v[10]) for k,v in rows if k>=2_000_000_000]
    print('lid',lid,'keys>=2e9',len(big),'B counter',Counter(b for k,b in big))
    hk=[(k,v[10]) for k,v in rows if 23_000_000<k<24_000_000]
    print('   keys 23-24M',len(hk),Counter(b for k,b in hk))
    rest=[(k,v[10]) for k,v in rows if k<2_000_000_000 and not (23_000_000<k<24_000_000) and v[10]==1]
    print('   other B=1',len(rest),rest[:12])
