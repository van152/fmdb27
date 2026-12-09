import sys, struct, math
from pathlib import Path
from collections import Counter
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path: sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")
def entries(a):
    d,l = dbdat._read_archive(a)
    return {e["path"].rsplit("/",1)[-1]: dbdat._decompress_entry(d,l["data_base"],e) for e in l["entries"]}
cli=entries(SRC/"client_db.dat"); srv=entries(SRC/"server_db.dat")
def rows(store,tid,limit=None):
    raw=store[f"table_{tid}.dat"]; c=int.from_bytes(raw[8:12],"little"); b=raw[14:len(raw)-8]
    assert len(b)%c==0
    s=len(b)//c; n=c if limit is None else min(c,limit)
    return [b[i*s:(i+1)*s] for i in range(n)], s
def biz(rs): return len(rs[0])-13

def geo_pair(rs):
    n=len(rs); B=biz(rs); out=[]
    for o in range(B-7):
        ok=0; nz=0; pairs=set()
        for r in rs:
            la=struct.unpack_from('<f',r,o)[0]; lo=struct.unpack_from('<f',r,o+4)[0]
            if not (math.isfinite(la) and math.isfinite(lo)): continue
            if abs(la)>90 or abs(lo)>180: continue
            if la==0 and lo==0: ok+=1; continue
            if abs(la)<1e-3 and abs(lo)<1e-3: continue
            ok+=1; nz+=1; pairs.add(r[o:o+8])
        if ok/n>=0.90 and nz/n>=0.15 and len(pairs)>=40:
            out.append((o, round(ok/n,3), round(nz/n,3), len(pairs)))
    return out

print("t21 client geo:", geo_pair(rows(cli,21,6000)[0]))
print("t21 server geo:", geo_pair(rows(srv,21,6000)[0]))
print("t2  client geo:", geo_pair(rows(cli,2,6000)[0]))
print("t0  client geo:", geo_pair(rows(cli,0,3000)[0]))
print("t5  client geo:", geo_pair(rows(cli,5,7)[0]))
print("t6  client geo:", geo_pair(rows(cli,6,115)[0]))
print("t19 client geo:", geo_pair(rows(cli,19,28)[0]))
print("t25 client geo:", geo_pair(rows(cli,25,3000)[0]))

def packed_date(rs):
    n=len(rs); B=biz(rs); out=[]
    for o in range(B-3):
        f=sum(1 for r in rs if 1<=int.from_bytes(r[o:o+2],'little')<=366 and 1900<=int.from_bytes(r[o+2:o+4],'little')<=2100)
        z=sum(1 for r in rs if int.from_bytes(r[o:o+4],'little') in (0,0xffffffff))
        if (f+z)/n>=0.95: out.append((o,round(f/n,3),round(z/n,3)))
    return out
print("\nt21 client dates:", packed_date(rows(cli,21,6000)[0]))
print("t2  client dates:", packed_date(rows(cli,2,6000)[0]))
print("t0  client dates:", packed_date(rows(cli,0,3000)[0]))
print("t25 client dates:", packed_date(rows(cli,25,3000)[0]))
print("t5 dates:", packed_date(rows(cli,5,7)[0]))
