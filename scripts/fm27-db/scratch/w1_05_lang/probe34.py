import struct, zstandard as zstd
from pathlib import Path
from collections import Counter
U64=struct.Struct('<Q'); U32=struct.Struct('<I')
class Rd:
    def __init__(s,b): s.b=b; s.p=0; s.files=[]; s.res=Counter()
    def u32(s):
        v=U32.unpack_from(s.b,s.p)[0]; s.p+=4; return v
    def st(s):
        n=s.u32(); v=s.b[s.p:s.p+n]; s.p+=n; return v.decode()
    def walk(s,parent='',depth=0):
        f=s.st(); cur=parent+f+'/'
        nf=s.u32()
        for i in range(nf):
            nm=s.st(); ext=s.st()
            off,pk,sz,t1,t2=struct.unpack_from('<5Q',s.b,s.p); s.p+=40
            s.files.append((cur+nm+ext,off,pk,sz)); s.res[(t1,t2)]+=1
        ns=s.u32()
        for i in range(ns): s.walk(cur,depth+1)
for name in ['lang_db.dat','lang_db_general.dat']:
    d=Path('<game-root>/Football Manager 27 v27.0.1/shared/data/database/db/2700/2700_fm/'+name).read_bytes()
    toc=21+U64.unpack_from(d,21)[0]
    o=zstd.ZstdDecompressor().decompressobj(); blob=o.decompress(d[toc+9:])
    r=Rd(blob); r.walk()
    print('==',name,'files',len(r.files),'dir end',r.p,len(blob),'reserved',r.res.most_common(2))
    print('  pad byte at 37:', d[37:38].hex(), 'base 38 magic', d[38:42].hex())
    print('  first member off',r.files[0][1],'== 0?', r.files[0][1]==0)
