import sys, struct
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
cli=entries(SRC/"client_db.dat")
def fixed(raw):
    c=int.from_bytes(raw[8:12],"little"); b=raw[14:len(raw)-8]
    return c,(len(b)//c if c and len(b)%c==0 else None),b
c,s,b=fixed(cli["table_2.dat"])
rows=[b[i*s:(i+1)*s] for i in range(c)]
def ll(r): return struct.unpack_from('<f',r,1)[0], struct.unpack_from('<f',r,5)[0]
boxes={"England":(49.8,55.8,-6.0,2.1),"Spain":(35.8,44.0,-9.6,3.5),"Germany":(47.1,55.2,5.5,15.3),"France":(41.2,51.3,-5.4,9.7),"Italy":(36.5,47.2,6.5,18.6)}
for name,(la0,la1,lo0,lo1) in boxes.items():
    sel=[r for r in rows if la0<=ll(r)[0]<=la1 and lo0<=ll(r)[1]<=lo1]
    print(f"{name}: n={len(sel)}")
    for off in (9,10,11,14,18,19,20,21,22,26):
        vals=Counter(r[off] for r in sel)
        print(f"   off={off:2d} top3={vals.most_common(3)}")
# how many cities per byte@21 value
v=Counter(r[21] for r in rows)
print("\nbyte@21: distinct", len(v), "top", v.most_common(6), "null(255)", v.get(255,0))
v=Counter(r[10] for r in rows)
print("byte@10: distinct", len(v), "top", v.most_common(6), "null(255)", v.get(255,0))
