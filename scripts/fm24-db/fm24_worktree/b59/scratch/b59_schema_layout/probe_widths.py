import sys, struct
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
def fixed(raw):
    c=int.from_bytes(raw[8:12],"little"); b=raw[14:len(raw)-8]
    return c,(len(b)//c if c and len(b)%c==0 else None),b
def rows(store,tid,limit=4000):
    c,s,b=fixed(store[f"table_{tid}.dat"]); n=min(c,limit)
    return [b[i*s:(i+1)*s] for i in range(n)], s, c

print("### t25 client: pitch-like u8 columns (55..80 or 95..115)")
rs,s,c = rows(cli,25,3000); pay=s-13
for o in range(pay):
    col=[r[o] for r in rs]
    inrange=sum(1 for v in col if 55<=v<=80 or 95<=v<=115)
    if inrange/len(col)>0.7:
        print(f"   off={o} ratio={inrange/len(col):.2f} distinct={len(set(col))} top={Counter(col).most_common(3)}")

print("\n### t21 client: pitch-like u8 columns")
rs,s,c = rows(cli,21,4000); pay=s-13
for o in range(pay):
    col=[r[o] for r in rs]
    inrange=sum(1 for v in col if 55<=v<=80 or 95<=v<=115)
    if inrange/len(col)>0.7:
        print(f"   off={o} ratio={inrange/len(col):.2f} distinct={len(set(col))} top={Counter(col).most_common(3)}")

print("\n### t25 client colour candidates (3B triples, high cardinality, low const)")
for o in range(pay-2):
    trip=[r[o:o+3] for r in rs]
    d=len(set(trip))
    if d>len(rs)*0.5:
        print(f"   off={o} distinct={d}/{len(rs)} sample={[t.hex() for t in trip[:4]]}")

print("\n### server t3 club: cash-like 5B/8B windows (high byte small, magnitude 1e5..1e11)")
rs,s,c = rows(srv,3,2000); pay=s-13
print("   stride", s, "biz", pay)
for w in (5,8):
    out=[]
    for o in range(pay-w+1):
        vals=[int.from_bytes(r[o:o+w],'little') for r in rs]
        big=[v for v in vals if 1_000_00<=v<=200_000_000_000]
        if len(big)/len(vals)>0.5:
            out.append((o,len(big)/len(vals)))
    print(f"   w={w}: {out[:10]}")

print("\n### t3 server: columns with distinct<=8 and max<16 (enum/bool ladder)")
for o in range(pay):
    col=[r[o] for r in rs]
    d=len(set(col)); mx=max(col)
    if d<=8 and mx<16:
        print(f"   off={o} distinct={d} max={mx} top={Counter(col).most_common(3)}")
