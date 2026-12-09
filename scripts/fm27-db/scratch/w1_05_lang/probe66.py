exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
def gget(lid,tid):
    e=Eg[f'lang_db_general/{lid}_{tid}.dat']; s=bg+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(dg[s:s+e['packed_size']])
    return parse(raw,tid)[0]
g=gget(1000002,25)
print('general zh t25 rows',len(g))
for k,v in g[:8]: print(k,v)
print('--- general zh t21')
g21=gget(1000002,21)
print(len(g21)); 
for k,v in g21[:5]: print(k,v)
print('--- general zh t0')
print(len(gget(1000002,0)), gget(1000002,0)[:3])
print('--- general zh t3 has key 680?', 680 in dict(gget(1000002,3)))
