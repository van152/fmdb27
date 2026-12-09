import sys, struct, math
from pathlib import Path
from collections import Counter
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
    if c==0 or len(b)%c: return None,None
    s=len(b)//c; n=c if limit is None else min(c,limit)
    return [b[i*s:(i+1)*s] for i in range(n)], s

# t21 server prefix: capacity ladder at 0,4,8,12?
rs,s = rows(srv,21,8000)
for o in (0,4,8,12,16,20,24,28):
    vals=[int.from_bytes(r[o:o+4],'little') for r in rs]
    nz=[v for v in vals if v!=0xffffffff]
    print(f"t21s off={o:3d} null={vals.count(0xffffffff)/len(vals):.2f} max={max(nz) if nz else None} distinct={len(set(nz))} <=200000={sum(1 for v in nz if v<=200000)/max(1,len(nz)):.2f}")

print("\n# ref-to-club @16 (club rows=84259)")
vals=[int.from_bytes(r[16:20],'little') for r in rs]
print(" null",vals.count(0xffffffff)/len(vals)," max",max(v for v in vals if v!=0xffffffff)," lt84259",sum(1 for v in vals if v!=0xffffffff and v<84259)/len(vals))
print("# ref-to-city @146")
vals=[int.from_bytes(r[146:150],'little') for r in rs]
print(" null",vals.count(0xffffffff)/len(vals)," max",max(v for v in vals if v!=0xffffffff)," lt56293",sum(1 for v in vals if v!=0xffffffff and v<56293)/len(vals))

# suffix law quantified for all fixed pairs
print("\n# client suffix law")
for tid in (21,22,0,2,5,6,19,23,35,56):
    if tid==5: pass
    c,s2 = rows(cli,tid); c2,s3 = rows(srv,tid)
    if not c or not c2: continue
    cs,ss=len(c[0]),len(c2[0])
    if cs>ss: print(f" t{tid}: client {cs} > server {ss} (client longer)"); continue
    n=min(len(c),len(c2))
    eq=sum(1 for i in range(n) if c2[i][ss-cs:]==c[i])
    print(f" t{tid}: c={cs} s={ss} suffix_eq={eq}/{n}")

# t25 detectors
rs,s = rows(cli,25,3000); B=s-13
print("\n# t25 business", B)
for o in range(B-3):
    vals=[int.from_bytes(r[o:o+4],'little') for r in rs]
    nz=[v for v in vals if v!=0xffffffff]
    if not nz: continue
    if max(nz)<=7 and len(set(nz))<=8:
        print(f"  enum4 @{o} distinct={len(set(nz))} max={max(nz)}")
    if max(nz)<251 and len(set(nz))>=5 and vals.count(0xffffffff)/len(vals)>0.02:
        print(f"  ref251 @{o} distinct={len(set(nz))} max={max(nz)} null={vals.count(0xffffffff)/len(vals):.2f}")
    if max(nz)<7047 and len(set(nz))>=20 and vals.count(0xffffffff)/len(vals)>0.3:
        print(f"  ref7047 @{o} distinct={len(set(nz))} max={max(nz)} null={vals.count(0xffffffff)/len(vals):.2f}")
