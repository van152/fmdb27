import struct, zstandard as zstd
exec(open('scratch/w1_05_lang/probe6.py',encoding='utf-8').read().split('for nm in')[0])
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
e=E['lang_db/8_3.dat']; s=base+e['offset']
raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
p=C(raw,8); decl=p.unpack(U32)[0]
lay='SBSBSSSBSVBIH'
rd={'S':p.string,'B':p.byte,'H':lambda:p.unpack(U16)[0],'I':lambda:p.unpack(U32)[0],'V':p.variants}
fns=[rd[t] for t in lay]
rows=[]
for i in range(decl):
    st=p.p
    key=p.unpack(U32)[0]
    try:
        vals=[f() for f in fns]
    except Exception as ex:
        print('FAIL row',i,'key',key,'start',st,'now',p.p,ex); break
    rows.append((i,key,st,p.p,vals))
for r in rows[55:]:
    print(r[0],r[1],hex(r[2]),hex(r[3]),r[4])
