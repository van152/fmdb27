import struct, zstandard as zstd
from pathlib import Path
exec(open('scratch/w1_05_lang/probe2.py',encoding='utf-8').read().split('for nm in')[0])
d,base,ents=load('lang_db.dat')
E={e['path']:e for e in ents}
e=E['lang_db/8_3.dat']; s=base+e['offset']
o=zstd.ZstdDecompressor().decompressobj(); raw=o.decompress(d[s:s+e['packed_size']])
print(len(raw), 'decl', U32.unpack_from(raw,8)[0])
# parse row0 with layout SBSBSSSBSVH
p=C(raw,12)
key=p.unpack(U32)[0]; print('key',key)
vals=[]
for t in 'SBSBSSSBSVH':
    if t=='S': vals.append(p.string())
    elif t=='B': vals.append(p.byte())
    elif t=='H': vals.append(p.unpack(U16)[0])
print(vals)
print('next 48 bytes:',raw[p.p:p.p+48].hex(' '))
print('at p', hex(p.p))
