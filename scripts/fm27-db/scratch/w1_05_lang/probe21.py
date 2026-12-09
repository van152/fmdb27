exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
for tid in list(LAYOUTS)+[None]:
    rows=get(8,tid)
    name='person_names' if tid is None else tid
    prim=[ (k,v[0]) for k,v in rows[:3] ]
    print(tid, len(rows), prim)
