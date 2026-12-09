import struct, zstandard as zstd
from pathlib import Path
U64=struct.Struct('<Q'); U32=struct.Struct('<I'); U16=struct.Struct('<H')
class R:
    def __init__(s,d): s.d=d; s.p=0; s.e=[]
    def take(s,n):
        v=s.d[s.p:s.p+n]; s.p+=n; return v
    def u32(s): return U32.unpack(s.take(4))[0]
    def st(s):
        n=s.u32(); return s.take(n).decode()
    def dir(s,parent=''):
        f=s.st(); cur=parent+f+'/'
        for _ in range(s.u32()):
            name=s.st(); ext=s.st(); off,pk,sz,_a,_b=struct.unpack('<5Q',s.take(40))
            s.e.append(dict(path=cur+name+ext,offset=off,packed_size=pk,size=sz))
        for _ in range(s.u32()): s.dir(cur)
def load(p):
    d=Path(p).read_bytes(); toc=21+U64.unpack_from(d,21)[0]
    o=zstd.ZstdDecompressor().decompressobj(); blob=o.decompress(d[toc+9:])
    r=R(blob); r.dir(); return d,38,{e['path']:e for e in r.e}
d,base,E=load('<game-root>/Football Manager 27 v27.0.1/shared/data/database/db/2700/2700_fm/client_db.dat')
print(sorted(E)[:8], len(E))
e=E.get('client_db/table_8.dat')
print(e)
s=base+e['offset']
raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
print(len(raw), raw[:16].hex(' '))
print('count', U32.unpack_from(raw,8)[0])
print(raw[12:300])
