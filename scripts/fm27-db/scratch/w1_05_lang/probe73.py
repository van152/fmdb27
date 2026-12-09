import time, struct, zstandard as zstd
exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
t=time.time(); n=0
for e in ents:
    s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    m=e['path'].rsplit('/',1)[1]
    tid=None if m.endswith('person_names.dat') else int(m.split('_')[1].split('.')[0])
    rows,diff=parse(raw,tid)
    n+=len(rows)
print('decompress+parse all',round(time.time()-t,2),'rows',n)
