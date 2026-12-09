exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(path,tid):
    e=E[path]; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
lids=[2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]
for lid in lids:
    rows=get(f'lang_db/{lid}_9.dat',9)
    d_=dict(rows)
    # print a few nation names: keys around 765..796 (FM24 England=765?) use generic: first 6 rows and specific keys
    print(lid, 'n=',len(rows), '|', [v[0] for k,v in rows[:4]], '|', [d_.get(k,['?'])[0] for k in (765,796,771,769,776,1651)])
