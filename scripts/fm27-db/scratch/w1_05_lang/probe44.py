exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    key=f'lang_db/{lid}_{tid}.dat' if tid is not None else f'lang_db/{lid}person_names.dat'
    e=E[key]; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
print('--- t19 nonzero langs')
for lid in [2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]:
    rows=get(lid,19)
    if rows: print(lid,len(rows),rows[:3])
print('--- person_names nonzero')
for lid in [2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]:
    rows=get(lid,None)
    if rows: print(lid,len(rows),rows[:3])
