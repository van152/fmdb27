import time, zstandard as zstd
from concurrent.futures import ThreadPoolExecutor
exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
d,base,ents=load('lang_db.dat')
raws=[zstd.ZstdDecompressor().decompressobj().decompress(d[base+e['offset']:base+e['offset']+e['packed_size']]) for e in ents]
print('total',sum(map(len,raws)))
def comp(raw):
    c=zstd.ZstdCompressor(level=16,write_checksum=True,write_content_size=True)
    co=c.compressobj(); return co.compress(raw)+co.flush()
t=time.time()
for r in raws[:40]: comp(r)
serial=(time.time()-t)/40*len(raws)
print('serial est',round(serial,1))
for n in (4,8,16):
    t=time.time()
    with ThreadPoolExecutor(n) as ex: list(ex.map(comp,raws))
    print('threads',n,round(time.time()-t,1))
