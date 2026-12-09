import struct, zstandard as zstd
exec(open('scratch/w1_05_lang/probe6.py',encoding='utf-8').read().split('for nm in')[0])
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
e=E['lang_db/8_3.dat']; s=base+e['offset']
raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
p=C(raw,8); decl=p.unpack(U32)[0]
lay='SBSBSSSBSVBIH'
rd={'S':p.string,'B':p.byte,'H':lambda:p.unpack(U16)[0],'I':lambda:p.unpack(U32)[0],'V':p.variants}
fns=[rd[t] for t in lay]
for i in range(61):
    st=p.p; key=p.unpack(U32)[0]
    vals=[f() for f in fns]
    if i>=56:
        print(i,key,hex(st),hex(p.p),raw[st:p.p].hex(' '))
