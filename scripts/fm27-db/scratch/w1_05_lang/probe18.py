exec(open('scratch/w1_05_lang/probe17.py',encoding='utf-8').read().split("d,base,E=load")[0])
d,base,E=load('<game-root>/Football Manager 27 v27.0.1/shared/data/database/db/2700/2700_fm/client_db.dat')
e=E['client_db/table_8.dat']; s=base+e['offset']
raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
p=13; n=U32.unpack_from(raw,8)[0]; rows=[]
for i in range(n):
    flag=raw[p]; p+=1
    ln=U32.unpack_from(raw,p)[0]; p+=4
    name=raw[p:p+ln].decode(); p+=ln
    b=raw[p:p+3]; p+=3
    h=struct.unpack_from('<3H',raw,p); p+=6
    ii=struct.unpack_from('<2I',raw,p); p+=8
    ident=struct.unpack_from('<3I',raw,p); p+=12
    rows.append((flag,name,b.hex(),h,ii,ident))
print('end',p,'len',len(raw),'diff',p-len(raw))
for r in rows[:30]: print(r)

print('--- all 126')
for r in rows: print(r[5][0], r[1])
