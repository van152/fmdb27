import struct, zstandard as zstd
from pathlib import Path
exec(open('scratch/w1_05_lang/probe2.py',encoding='utf-8').read().split('for nm in')[0])
d,base,ents=load('lang_db_general.dat')
E={e['path']:e for e in ents}
e=E['lang_db_general/2_3.dat']; s=base+e['offset']
o=zstd.ZstdDecompressor().decompressobj(); raw=o.decompress(d[s:s+e['packed_size']])
print(len(raw),'decl',U32.unpack_from(raw,8)[0])
print(raw[8:300].hex(' '))
print()
print(raw[8:300])
