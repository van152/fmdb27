import sys, struct, math
from pathlib import Path
from collections import Counter, defaultdict
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path: sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")
def entries(a):
    d,l = dbdat._read_archive(a)
    return {e["path"].rsplit("/",1)[-1]: dbdat._decompress_entry(d,l["data_base"],e) for e in l["entries"]}
cli=entries(SRC/"client_db.dat"); srv=entries(SRC/"server_db.dat")
def fixed(raw):
    c=int.from_bytes(raw[8:12],"little"); b=raw[14:len(raw)-8]
    return c,(len(b)//c if c and len(b)%c==0 else None),b
def rows(store,tid,limit=8000):
    c,s,b=fixed(store[f"table_{tid}.dat"]); n=min(c,limit)
    return [b[i*s:(i+1)*s] for i in range(n)], s, c

def geo_pair(rs):
    out=[]
    for o in range(len(rs[0])-7):
        ok=0; nz=0; ds=set()
        for r in rs:
            la=struct.unpack_from('<f',r,o)[0]; lo=struct.unpack_from('<f',r,o+4)[0]
            if not (math.isfinite(la) and math.isfinite(lo)): break
            if not (abs(la)<=90 and abs(lo)<=180): break
            # reject denormals / absurd tiny
            if la!=0 and abs(la)<1e-3: break
            if lo!=0 and abs(lo)<1e-3: break
            ok+=1
            if la!=0 or lo!=0: nz+=1
            ds.add(r[o:o+8])
        else:
            if ok==len(rs) and nz/len(rs)>0.10 and len(ds)>max(50,len(rs)//10):
                out.append((o,len(ds),round(nz/len(rs),3)))
    return out

print("t21 client geo:", geo_pair(rows(cli,21)[0]))
print("t2  client geo:", geo_pair(rows(cli,2)[0]))
print("t21 server geo:", geo_pair(rows(srv,21)[0]))

def selfref_geo(rs, stride, n_target, target_geo, null=0xffffffff, w=4):
    out=[]
    for o in range(stride-13-w+1):
        valid=0; near=0; far=0; nulls=0; dense=0
        for r in rs:
            v=int.from_bytes(r[o:o+w],'little')
            if v==null: nulls+=1; continue
            if v>=n_target: break
            valid+=1
            la=struct.unpack_from('<f',r,o+8 if o+8<=stride-9 else 0)[0] if False else None
            dense+=1
        else:
            if valid and (nulls/len(rs)>0.05 or valid/len(rs)>0.9):
                out.append((o,valid,nulls,round(nulls/len(rs),3)))
    return out
print("t21 client self-ref windows (valid<48413 or -1):", selfref_geo(rows(cli,21)[0],38,48413,None)[:10])

# nation-cluster detector on t2 for 1-byte windows
rs,s,c = rows(cli,2,20000)
print("\nt2 1-byte cluster detector (same value => tight geo cluster):")
for o in range(s-13):
    vals=[r[o] for r in rs]
    d=len(set(vals))
    if d>60 or d<3: continue
    groups=defaultdict(list)
    for r,v in zip(rs,vals):
        la=struct.unpack_from('<f',r,1)[0]; lo=struct.unpack_from('<f',r,5)[0]
        if la==0 and lo==0: continue
        groups[v].append((la,lo))
    spreads=[]
    for v,g in groups.items():
        if len(g)<30: continue
        las=[x[0] for x in g]; los=[x[1] for x in g]
        spreads.append((max(las)-min(las))+(max(los)-min(los)))
    if spreads:
        print(f"  off={o} distinct={d} groups>=30: median_spread={sorted(spreads)[len(spreads)//2]:.2f} max_spread={max(spreads):.2f}")

# t21 Snbs self-ref geo
c21,s21,cnt = rows(cli,21,4000)
for o in (7,):
    valid=0; near=0; far=0
    for r in c21:
        v=int.from_bytes(r[o:o+4],'little')
        if v==0xffffffff or v>=48413: continue
        la=struct.unpack_from('<f',r,17)[0]; lo=struct.unpack_from('<f',r,21)[0]
        if la==0 and lo==0: continue
        # need target coords: approximate by sampling stadium list
        valid+=1
    print(f"t21 self-ref @{o}: resolvable {valid}/{len(c21)}")
