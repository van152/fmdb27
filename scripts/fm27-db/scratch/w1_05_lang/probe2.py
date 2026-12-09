import struct, zstandard as zstd
from pathlib import Path
from collections import Counter
U64=struct.Struct('<Q'); U32=struct.Struct('<I'); U16=struct.Struct('<H')
VARIANT=struct.Struct('<HB'); PERSON_TAIL=struct.Struct('<IHB')
DB=Path('<game-root>/Football Manager 27 v27.0.1/shared/data/database/db/2700/2700_fm')
class R:
    def __init__(s,d): s.d=d; s.p=0; s.e=[]
    def take(s,n):
        v=s.d[s.p:s.p+n]; s.p+=n; return v
    def u32(s): return U32.unpack(s.take(4))[0]
    def s(s):
        n=s.u32(); return s.take(n).decode()
    def dir(s,parent=''):
        f=s.s(); cur=parent+f+'/'
        for _ in range(s.u32()):
            name=s.s(); ext=s.s(); off,pk,sz,_a,_b=struct.unpack('<5Q',s.take(40))
            s.e.append(dict(path=cur+name+ext,offset=off,packed_size=pk,size=sz))
        for _ in range(s.u32()): s.dir(cur)
def load(name):
    d=(DB/name).read_bytes()
    toc=21+U64.unpack_from(d,21)[0]; base=38
    o=zstd.ZstdDecompressor().decompressobj(); blob=o.decompress(d[toc+9:])
    r=R(blob); r.dir()
    return d,base,r.e
class C:
    def __init__(s,raw,p): s.raw=raw; s.p=p
    def unpack(s,f):
        v=f.unpack_from(s.raw,s.p); s.p+=f.size; return v
    def byte(s):
        v=s.raw[s.p]; s.p+=1; return v
    def string(s):
        (n,)=s.unpack(U32)
        if n==0xffffffff: return None
        e=s.p+n
        if e>len(s.raw): raise ValueError(f'overrun n={n} at {s.p-4}')
        t=s.raw[s.p:e].decode('utf-8'); s.p=e; return t
    def variants(s): return tuple((s.string(),*s.unpack(VARIANT)) for _ in range(s.byte()))
LAYOUTS={0:'SBSBV',2:'SBV',3:'SBSBSSSBSVH',5:'SBSSSBSBV',6:'SBSBV',7:'SB',9:'SBSBSSV',18:'SSSSBBBBV',19:'SV',21:'SSBBV',23:'SBSBSBV',25:'SBSBSV',35:'BBV',47:'SBSBV',56:'SBSBB'}
def dec(raw,tid,verbose=False):
    p=C(raw,8)
    if tid is None:
        end=len(raw)-4; n=0
        while raw[p.p:p.p+4]!=b'\0'*4:
            s=(p.string(),p.string(),p.string(),p.string()); p.unpack(PERSON_TAIL); n+=1
        return n,p.p-end
    lay=LAYOUTS[tid]; (decl,)=p.unpack(U32)
    rd={'S':p.string,'B':p.byte,'H':lambda:p.unpack(U16)[0],'V':p.variants}
    fns=[rd[t] for t in lay]
    for i in range(decl):
        key=p.unpack(U32)[0]
        try:
            for f in fns: f()
        except Exception as ex:
            raise ValueError(f'row {i} key={key} at {p.p:#x} len={len(raw)}: {ex}') from None
    return decl,p.p-len(raw)
for nm in ['lang_db.dat','lang_db_general.dat']:
    d,base,ents=load(nm)
    print('==',nm)
    for e in ents:
        m=e['path'].rsplit('/',1)[1]
        tid=None if m.endswith('person_names.dat') else int(m.split('_')[1].split('.')[0])
        if tid!=3: continue
        s=base+e['offset']
        o=zstd.ZstdDecompressor().decompressobj(); raw=o.decompress(d[s:s+e['packed_size']])
        try: print(' ',e['path'],len(raw),'OK',dec(raw,tid))
        except Exception as ex: print(' ',e['path'],len(raw),'FAIL',ex)
