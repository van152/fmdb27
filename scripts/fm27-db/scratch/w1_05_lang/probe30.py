exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
d,base,ents=load('lang_db_general.dat'); E={e['path']:e for e in ents}
import hashlib
for nm in ['lang_db_general/2_3.dat','lang_db_general/8_9.dat']:
    e=E[nm]; s=base+e['offset']; orig=d[s:s+e['packed_size']]
    raw=zstd.ZstdDecompressor().decompressobj().decompress(orig)
    print(nm,'orig',len(orig),'raw',len(raw), orig[:8].hex())
    for lvl in range(1,20):
        for cs in (False,True):
            f=zstd.ZstdCompressor(level=lvl,write_checksum=True,write_content_size=cs).compress(raw)
            if f==orig: print('  MATCH level',lvl,'content_size',cs)
    # also default
    f=zstd.ZstdCompressor(level=3,write_checksum=True,write_content_size=False).compress(raw)
    print('  lvl3 len',len(f),'orig len',len(orig))
