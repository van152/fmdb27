import struct, zstandard as zstd
from pathlib import Path
U64=struct.Struct('<Q'); U32=struct.Struct('<I')
class Rd:
    def __init__(s,b): s.b=b; s.p=0; s.files={}
    def u32(s):
        v=U32.unpack_from(s.b,s.p)[0]; s.p+=4; return v
    def st(s):
        n=s.u32(); v=s.b[s.p:s.p+n]; s.p+=n; return v
    def walk(s,parent=b''):
        f=s.st(); cur=parent+f+b'/'
        for i in range(s.u32()):
            nm=s.st(); ext=s.st()
            off,pk,sz,t1,t2=struct.unpack_from('<5Q',s.b,s.p); s.p+=40
            s.files[cur+nm+ext]=(off,pk,sz)
        for i in range(s.u32()): s.walk(cur)
d=Path('<game-root>/Football Manager 27 v27.0.1/shared/data/database/db/2700/2700_fm/client_db.dat').read_bytes()
toc=21+U64.unpack_from(d,21)[0]
o=zstd.ZstdDecompressor().decompressobj(); blob=o.decompress(d[toc+9:])
r=Rd(blob); r.walk()
off,pk,sz=r.files[b'client_db/table_8.dat']
raw=zstd.ZstdDecompressor().decompressobj().decompress(d[38+off:38+off+pk])
print('len',len(raw),'count',U32.unpack_from(raw,8)[0])
for i in range(12,60):
    print(i, f'{raw[i]:02x}', repr(chr(raw[i])) if 32<=raw[i]<127 else '')
