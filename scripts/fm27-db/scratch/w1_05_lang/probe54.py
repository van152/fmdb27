import struct, zstandard as zstd, hashlib
from pathlib import Path
U64=struct.Struct('<Q'); U32=struct.Struct('<I')
DB=Path('<game-root>/Football Manager 27 v27.0.1/shared/data/database/db/2700/2700_fm')
class Rd:
    def __init__(s,b): s.b=b; s.p=0; s.files=[]; s.folders=[]
    def u32(s):
        v=U32.unpack_from(s.b,s.p)[0]; s.p+=4; return v
    def st(s):
        n=s.u32(); v=s.b[s.p:s.p+n]; s.p+=n; return v
    def walk(s,parent=b'',depth=0):
        f=s.st(); cur=parent+f+b'/'
        nf=s.u32(); s.folders.append((depth,cur,f,nf))
        for i in range(nf):
            nm=s.st(); ext=s.st()
            off,pk,sz,t1,t2=struct.unpack_from('<5Q',s.b,s.p); s.p+=40
            s.files.append(dict(path=cur+nm+ext,offset=off,packed_size=pk,size=sz,t1=t1,t2=t2))
        ns=s.u32()
        for i in range(ns): s.walk(cur,depth+1)
def frame(raw,lvl,ck=True,cs=True):
    c=zstd.ZstdCompressor(level=lvl,write_checksum=ck,write_content_size=cs)
    co=c.compressobj(); return co.compress(raw)+co.flush()
def u32b(v): return struct.pack('<I',v)
def u64b(v): return struct.pack('<Q',v)
def stb(b): return u32b(len(b))+b
def rebuild(nm):
    d=(DB/nm).read_bytes()
    assert d[:12]==bytes.fromhex('03017461642ea00fa90e0900'), d[:12].hex()
    toc=21+U64.unpack_from(d,21)[0]; base=38
    assert d[12:21]==bytes.fromhex('0201666d662e080000')
    o=zstd.ZstdDecompressor().decompressobj(); blob=o.decompress(d[toc+9:])
    r=Rd(blob); r.walk()
    assert r.p==len(blob)
    # decompress members
    members=[]
    for e in r.files:
        s=base+e['offset']; orig=d[s:s+e['packed_size']]
        raw=zstd.ZstdDecompressor().decompressobj().decompress(orig)
        assert len(raw)==e['size']
        members.append((e,raw))
    # rebuild dir blob from scratch
    out=bytearray()
    depth0,cur,folder,nf=r.folders[0]
    out+=stb(folder); out+=u32b(nf)
    off=0
    for e,raw in members:
        nm,ext=e['path'].rsplit(b'/',1)[1].rsplit(b'.',1)
        out+=stb(nm); out+=stb(b'.'+ext)
        out+=u64b(off)+u64b(e['packed_size'])+u64b(len(raw))+u64b(e['t1'])+u64b(e['t2'])
        off+=e['packed_size']
    out+=u32b(0)
    dirc=frame(bytes(out),2)
    hdr=bytearray(d[:21])
    # data region
    data=bytearray()
    for e,raw in members:
        f=frame(raw,16)
        assert f==d[base+e['offset']:base+e['offset']+e['packed_size']], e['path']
        data+=f
    newbase=38
    newtoc=newbase+len(data)
    hdr+=u64b(newtoc-21)+u64b(newbase-21)
    assert bytes(hdr)==d[:37], (hdr.hex(),d[:37].hex())
    full=bytes(hdr)+d[37:38]+bytes(data)+bytes.fromhex('0201666d662e080000')+dirc
    return d,full
for nm in ['lang_db.dat','lang_db_general.dat']:
    d,f=rebuild(nm)
    print(nm,len(d),len(f),'IDENTICAL' if d==f else 'DIFF', hashlib.sha256(d).hexdigest()[:16], hashlib.sha256(f).hexdigest()[:16])
    if d!=f:
        for i in range(min(len(d),len(f))):
            if d[i]!=f[i]: print(' first diff at',i,hex(i)); break
