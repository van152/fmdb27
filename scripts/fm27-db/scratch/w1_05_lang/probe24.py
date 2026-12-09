exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
dg,bg,eg=load('lang_db_general.dat'); Eg={e['path']:e for e in eg}
def gget(lid,tid):
    e=Eg[f'lang_db_general/{lid}_{tid}.dat']; s=bg+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(dg[s:s+e['packed_size']])
    return parse(raw,tid)[0]
for lid in (2,8,1000002):
    g=gget(lid,3)
    print('== general lid',lid,len(g))
    for k,v in g[:5]: print('  ',k,v)
    print('  B',Counter(v[10] for k,v in g),'H',Counter('ffff' if v[11]==0xffff else 'v' for k,v in g),'S12',Counter('empty' if v[12]=='' else 'text' for k,v in g))
