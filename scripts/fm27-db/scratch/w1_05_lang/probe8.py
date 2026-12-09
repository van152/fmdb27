import struct, zstandard as zstd
exec(open('scratch/w1_05_lang/probe6.py',encoding='utf-8').read().split('for nm in')[0])
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
for nm,stop in [('lang_db/8_3.dat',5626),('lang_db/24_3.dat',45056)]:
    e=E[nm]; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    print('==',nm,len(raw))
    p=C(raw,8); decl=p.unpack(U32)[0]
    lay='SBSBSSSBSVBIH'
    rd={'S':p.string,'B':p.byte,'H':lambda:p.unpack(U16)[0],'I':lambda:p.unpack(U32)[0],'V':p.variants}
    fns=[rd[t] for t in lay]
    rows=[]
    for i in range(decl):
        st=p.p
        key=p.unpack(U32)[0]
        try:
            vals=[]
            for t,f in zip(lay,fns):
                vals.append(f())
        except Exception as ex:
            print(' fail row',i,'key',key,'start',st,'now',p.p,ex)
            print(' prev rows:')
            for r in rows[-3:]: print('   ',r[0],r[1])
            print(' hex from start-40:'); print(raw[max(0,st-40):st+120].hex(' '))
            break
        rows.append((key,vals,st))
