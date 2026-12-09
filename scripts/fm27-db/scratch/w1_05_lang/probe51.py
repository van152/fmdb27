import struct, zstandard as zstd
from pathlib import Path
from collections import Counter
U64=struct.Struct('<Q'); U32=struct.Struct('<I')
exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
def frame(raw):
    c=zstd.ZstdCompressor(level=16,write_checksum=True,write_content_size=True)
    co=c.compressobj(); return co.compress(raw)+co.flush()
for nm in ['lang_db.dat','lang_db_general.dat']:
    d,base,ents=load(nm); E={e['path']:e for e in ents}
    ok=0; bad=[]
    for key,e in E.items():
        s=base+e['offset']; orig=d[s:s+e['packed_size']]
        raw=zstd.ZstdDecompressor().decompressobj().decompress(orig)
        f=frame(raw)
        if f==orig: ok+=1
        else: bad.append((key,len(orig),len(f)))
    toc=21+U64.unpack_from(d,21)[0]
    o=zstd.ZstdDecompressor().decompressobj(); blob=o.decompress(d[toc+9:])
    df=frame(blob)
    print(nm,'members match',ok,'/',len(E),'dirframe match',df==d[toc+9:], 'bad',bad[:3])
