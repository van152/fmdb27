import struct, zstandard as zstd
from pathlib import Path
from collections import Counter
U64=struct.Struct('<Q'); U32=struct.Struct('<I')
for name in ['lang_db.dat','lang_db_general.dat']:
    d=Path('<game-root>/Football Manager 27 v27.0.1/shared/data/database/db/2700/2700_fm/'+name).read_bytes()
    print('==',name,'bytes',len(d))
    print(' d[33:40]',d[33:40].hex(' '))
    toc=21+U64.unpack_from(d,21)[0]; base=38
    o=zstd.ZstdDecompressor().decompressobj(); blob=o.decompress(d[toc+9:])
    p=0
    def u32():
        global p
        v=U32.unpack_from(blob,p)[0]; p+=4; return v
    def st():
        global p
        n=u32(); v=blob[p:p+n]; p+=n; return v.decode()
    def walk(parent='',depth=0):
        f=st(); cur=parent+f+'/'
        nf=u32()
        res=[]
        for i in range(nf):
            nm=st(); ext=st(); off,pk,sz,t1,t2=struct.unpack_from('<5Q',blob,p); p+=40
            res.append((t1,t2))
        ns=u32()
        print('  '*depth,'dir',cur,'files',nf,'subdirs',ns)
        for i in range(ns): walk(cur,depth+1)
        return res
    allres=walk()
    print(' reserved distinct',Counter(allres).most_common(3))
    print(' dir end',p,'of',len(blob))
