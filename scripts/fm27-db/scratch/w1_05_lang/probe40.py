import struct, zstandard as zstd
from pathlib import Path
exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
d,base,ents=load('lang_db_general.dat'); E={e['path']:e for e in ents}
e=E['lang_db_general/2_3.dat']; s=base+e['offset']; orig=d[s:s+e['packed_size']]
raw=zstd.ZstdDecompressor().decompressobj().decompress(orig)
print('orig',len(orig),'raw',len(raw))
hits=[]
for lvl in range(1,20):
    for wl in (22,):
        for ck in (True,):
            try:
                cp=zstd.ZstdCompressionParameters.from_level(lvl, window_log=wl, write_checksum=ck, write_content_size=False)
                f=zstd.ZstdCompressor(compression_params=cp).compress(raw)
            except Exception as ex:
                print('err',lvl,ex); continue
            if f==orig: hits.append((lvl,wl,ck))
            if len(f)==len(orig): print('same len',lvl,len(f),f[:8].hex(),orig[:8].hex())
print('hits',hits)
print('trailer check')
toc=21+struct.unpack_from('<Q',d,21)[0]
o=zstd.ZstdDecompressor().decompressobj(); blob=o.decompress(d[toc+9:])
print('toc',toc,'9+dircomp',len(d)-(toc+9),'dirblob',len(blob))
