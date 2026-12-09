import sys, struct, math
from pathlib import Path
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path: sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")
def entries(a):
    d,l=dbdat._read_archive(a); return {e["path"].rsplit("/",1)[-1]:dbdat._decompress_entry(d,l["data_base"],e) for e in l["entries"]}
cli=entries(SRC/"client_db.dat"); srv=entries(SRC/"server_db.dat")
def rows(store,tid,limit=None):
    raw=store[f"table_{tid}.dat"]; c=int.from_bytes(raw[8:12],"little"); b=raw[14:len(raw)-8]
    s=len(b)//c; n=c if limit is None else min(c,limit)
    return [b[i*s:(i+1)*s] for i in range(n)], s
def coords(tid,store=None):
    rs,s=rows(store or cli,tid)
    # t2 coords at 1/5
    return {i:(struct.unpack_from('<f',r,1)[0],struct.unpack_from('<f',r,5)[0]) for i,r in enumerate(rs)}
def coords21(tid,store,off_lat):
    rs,s=rows(store,tid)
    return {i:(struct.unpack_from('<f',r,off_lat)[0],struct.unpack_from('<f',r,off_lat+4)[0]) for i,r in enumerate(rs)}

city = coords(2); stad = coords21(21,cli,17)
rs,s = rows(cli,21,4000)
print("t21 client: cross-resolution test (which target table makes the ref geographic?)")
for o in (3,7):
    for name,tbl,lat in (("city",city,17),("stadium",stad,17)):
        near=0; tot=0
        for r in rs:
            v=int.from_bytes(r[o:o+4],'little')
            if v==0xffffffff or v>=len(tbl): continue
            la=struct.unpack_from('<f',r,lat)[0]; lo=struct.unpack_from('<f',r,lat+4)[0]
            if la==0 and lo==0: continue
            cl,co=tbl[v]; tot+=1
            if abs(cl-la)+abs(co-lo)<0.3: near+=1
        print(f"  off={o} target={name:8s} near={near}/{tot} = {near/max(1,tot):.3f}")

print("\nt21 server: ref resolution")
rss,ss = rows(srv,21,4000)
stad_s = {i:(struct.unpack_from('<f',r,160)[0],struct.unpack_from('<f',r,164)[0]) for i,r in enumerate(rows(srv,21)[0])}
club_rows = 84259
for o in (16,146,20,24,28,32,36,40,44,48,52,56,60):
    vals=[int.from_bytes(r[o:o+4],'little') for r in rss]
    nz=[v for v in vals if v!=0xffffffff]
    print(f"  off={o:3d} null={vals.count(0xffffffff)/len(vals):.2f} max={max(nz) if nz else None} "
          f"<84259={sum(1 for v in nz if v<club_rows)/max(1,len(nz)):.2f} <56293={sum(1 for v in nz if v<56293)/max(1,len(nz)):.2f}")
# geo for 146
near=0; tot=0
for r in rss:
    v=int.from_bytes(r[146:150],'little')
    if v>=len(city): continue
    la=struct.unpack_from('<f',r,160)[0]; lo=struct.unpack_from('<f',r,164)[0]
    if la==0 and lo==0: continue
    cl,co=city[v]; tot+=1
    if abs(cl-la)+abs(co-lo)<0.3: near+=1
print(f"  off=146 target=city near={near}/{tot} = {near/max(1,tot):.3f}")
# 16 as club ref -> can't geo test; test as row ordinal vs club count
