import struct, zstandard as zstd
from pathlib import Path
U64=struct.Struct('<Q'); U32=struct.Struct('<I')
class Rd:
    def __init__(s,b): s.b=b; s.p=0
    def u32(s):
        v=U32.unpack_from(s.b,s.p)[0]; s.p+=4; return v
    def st(s):
        n=s.u32(); v=s.b[s.p:s.p+n]; s.p+=n; return v.decode()
    def walk(s,parent='',depth=0):
        f=s.st(); cur=parent+f+'/'
        nf=s.u32(); print('  '*depth+f'dir {cur!r} files={nf}')
        for i in range(nf):
            nm=s.st(); ext=s.st()
            off,pk,sz,t1,t2=struct.unpack_from('<5Q',s.b,s.p); s.p+=40
        ns=s.u32(); print('  '*depth+f'  subdirs={ns}')
        for i in range(ns): s.walk(cur,depth+1)
for name in ['lang_db.dat','lang_db_general.dat']:
    d=Path('<game-root>/Football Manager 27 v27.0.1/shared/data/database/db/2700/2700_fm/'+name).read_bytes()
    toc=21+U64.unpack_from(d,21)[0]
    o=zstd.ZstdDecompressor().decompressobj(); blob=o.decompress(d[toc+9:])
    r=Rd(blob); r.walk(); print(name,'end',r.p,len(blob))
    print('  blob tail',blob[-40:].hex(' '))
