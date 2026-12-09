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
def rows(store,tid,limit=5000):
    c,s,b=fixed(store[f"table_{tid}.dat"]); n=min(c,limit)
    return [b[i*s:(i+1)*s] for i in range(n)], s, c

# DATE hypothesis: u32 = {u16 day(1..366), u16 year(1900..2100)}
print("### date-shaped u32 windows ({day<=366, 1900<=year<=2100}) or reversed")
for tid,store in ((0,cli),(25,cli),(21,cli),(2,cli),(3,srv),(9,srv),(19,cli)):
    try: rs,s,c = rows(store,tid,3000)
    except KeyError: continue
    hits=[]
    for o in range(s-13-3):
        fwd=sum(1 for r in rs if 1<=int.from_bytes(r[o:o+2],'little')<=366 and 1900<=int.from_bytes(r[o+2:o+4],'little')<=2100)
        rev=sum(1 for r in rs if 1900<=int.from_bytes(r[o:o+2],'little')<=2100 and 1<=int.from_bytes(r[o+2:o+4],'little')<=366)
        if fwd/len(rs)>0.8: hits.append((o,'day,year',round(fwd/len(rs),3)))
        if rev/len(rs)>0.8: hits.append((o,'year,day',round(rev/len(rs),3)))
    print(f" t{tid}: {hits}")

# COLOUR: 3B windows, high distinct, low byte entropy at pos2?, or 4B ARGB
print("\n### colour-shaped windows (distinct>50, all bytes used, no 00-heavy)")
for tid,store in ((0,cli),(25,cli),(3,srv)):
    try: rs,s,c = rows(store,tid,3000)
    except KeyError: continue
    out=[]
    for o in range(s-13-2):
        trip=[r[o:o+3] for r in rs]
        d=len(set(trip))
        if d>len(rs)*0.3:
            z=sum(1 for t in trip if t[0]==t[1]==t[2]==0)/len(rs)
            if z<0.5: out.append((o,d,round(z,3)))
    print(f" t{tid} 3B: {out[:10]}")

# t2 minimal-width ladder test
print("\n### t2: does a per-column minimal-width ladder explain 30B?")
rs,s,c = rows(cli,2,20000)
pay=s-13
print(" bytes->max non-ff:")
for o in range(pay):
    col=[r[o] for r in rs]
    print(f"   {o:2d} distinct={len(set(col)):3d} max={max(col):3d} ff={col.count(255)/len(col):.2f} zero={col.count(0)/len(col):.2f}")

# t21: is 1900@15 constant across full table?
rs,s,c = rows(cli,21,48413)
print("\nt21 u16@13/15 distinct:", len(set(r[13:15] for r in rs)), len(set(r[15:17] for r in rs)),
      "value@13..17:", Counter(r[13:17] for r in rs).most_common(3))
print("t21 u16@11 distinct:", len(set(r[11:13] for r in rs)), "top:", Counter(int.from_bytes(r[11:13],'little') for r in rs).most_common(5))
print("t21 byte@0:", Counter(r[0] for r in rs).most_common(6))
print("t21 byte@1:", Counter(r[1] for r in rs).most_common(3), " byte@2:", Counter(r[2] for r in rs).most_common(3))
