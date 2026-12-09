import struct, zstandard as zstd
exec(open('scratch/w1_05_lang/probe2.py',encoding='utf-8').read().split('for nm in')[0])
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
e=E['lang_db/8_3.dat']; s=base+e['offset']
o=zstd.ZstdDecompressor().decompressobj(); raw=o.decompress(d[s:s+e['packed_size']])
p=C(raw,8)
print('decl',p.unpack(U32)[0])
print('bytes 12..140:'); print(raw[12:140].hex(' '))
