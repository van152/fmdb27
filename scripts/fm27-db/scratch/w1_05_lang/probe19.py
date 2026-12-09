exec(open('scratch/w1_05_lang/probe17.py',encoding='utf-8').read().split("d,base,E=load")[0])
def table8(p):
    d,base,E=load(p)
    key=[k for k in E if k.endswith('table_8.dat')][0]
    e=E[key]; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    n=U32.unpack_from(raw,8)[0]; q=13; out=[]
    for i in range(n):
        q+=1; ln=U32.unpack_from(raw,q)[0]; q+=4
        name=raw[q:q+ln].decode(); q+=ln+3+6+8
        ident=struct.unpack_from('<3I',raw,q); q+=12
        out.append((ident[1],name))
    return out
f27=table8('<game-root>/Football Manager 27 v27.0.1/shared/data/database/db/2700/2700_fm/client_db.dat')
import glob
p24=glob.glob('<fm24-db>/scratch/data/client_db.dat')
print(p24)
if p24:
    f24=table8(p24[0])
    print('fm24 rows',len(f24),'fm27 rows',len(f27))
    a=dict(f24); b=dict(f27)
    for u in sorted(set(a)|set(b)):
        if a.get(u)!=b.get(u): print('diff uid',u,a.get(u),'->',b.get(u))
