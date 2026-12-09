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
        if e>len(s.raw): raise ValueError('overrun')
        t=s.raw[s.p:e].decode('utf-8'); s.p=e; return t
    def variants(s): return tuple((s.string(),*s.unpack(VARIANT)) for _ in range(s.byte()))
LAYOUTS={0:'SBSBV',2:'SBV',3:'SBSBSSSBSVH',5:'SBSSSBSBV',6:'SBSBV',7:'SB',9:'SBSBSSV',18:'SSSSBBBBV',19:'SV',21:'SSBBV',23:'SBSBSBV',25:'SBSBSV',35:'BBV',47:'SBSBV',56:'SBSBB'}
def dec(raw,tid):
    p=C(raw,8)
    if tid is None:
        end=len(raw)-4
        n=0
        while raw[p.p:p.p+4]!=b'\0'*4:
            s=(p.string(),p.string(),p.string(),p.string()); p.unpack(PERSON_TAIL); n+=1
        return n,p.p-end
    lay=LAYOUTS[tid]; (decl,)=p.unpack(U32)
    rd={'S':p.string,'B':p.byte,'H':lambda:p.unpack(U16)[0],'V':p.variants}
    fns=[rd[t] for t in lay]
    for i in range(decl):
        p.unpack(U32)
        for f in fns: f()
    return decl,p.p-len(raw)
for nm in ['lang_db.dat','lang_db_general.dat']:
    d,base,ents=load(nm)
    bad=Counter(); ok=0
    for e in ents:
        s=base+e['offset']
        o=zstd.ZstdDecompressor().decompressobj(); raw=o.decompress(d[s:s+e['packed_size']])
        m=e['path'].rsplit('/',1)[1]
        tid=None if m.endswith('person_names.dat') else int(m.split('_')[1].split('.')[0])
        try: n,diff=dec(raw,tid)
        except Exception as ex: diff=f'ERR {ex}'; n=-1
        if diff==0: ok+=1
        else: bad[(tid,str(diff)[:40])]+=1
    print(nm,ok,'/',len(ents))
    for k,v in bad.most_common(): print('  ',k,v)

print('=== tid3 inspection')
d,base,ents=load('lang_db.dat')
for e in ents:
    if e['path'].endswith('_3.dat'):
        s=base+e['offset']
        o=zstd.ZstdDecompressor().decompressobj(); raw=o.decompress(d[s:s+e['packed_size']])
        print(e['path'],len(raw),raw[:64].hex(' '))
        break
d2,base2,ents2=load('lang_db_general.dat')
for e in ents2:
    if e['path'].endswith('_3.dat'):
        s=base2+e['offset']
        o=zstd.ZstdDecompressor().decompressobj(); raw=o.decompress(d[s:s+e['packed_size']])
        print(e['path'],len(raw),raw[:96].hex(' '))
        break
