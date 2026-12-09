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
def fixed(raw):
    c=int.from_bytes(raw[8:12],"little"); b=raw[14:len(raw)-8]
    return c, (len(b)//c if c and len(b)%c==0 else None), b
def rows_of(store,tid,limit=6000):
    c,s,b=fixed(store[f"table_{tid}.dat"]); n=min(c,limit)
    return [b[i*s:(i+1)*s] for i in range(n)], s, c

# (a) geo float pair search over payload (excluding 13B skeleton)
print("### geo-pair search")
for tid in (2,21):
    rs,s,c = rows_of(cli,tid)
    pay = s-13
    print(f" t{tid} stride={s} payload={pay}")
    cand=[]
    for o in range(pay-7):
        ok=0; n=0; mx=0.0
        for r in rs:
            la=struct.unpack_from("<f",r,o)[0]; lo=struct.unpack_from("<f",r,o+4)[0]
            if not (math.isfinite(la) and math.isfinite(lo)): continue
            n+=1
            if abs(la)<=90 and abs(lo)<=180: ok+=1
            mx=max(mx,abs(la))
        if n and ok/n>0.999 and o%1==0:
            distinct=len({r[o:o+4] for r in rs})
            cand.append((o, ok/n, distinct))
    print("  candidates(offset, ratio, distinct):", cand[:12])

# (b) nation box test for t2
print("\n### t2 nation-box test (1-byte and 4-byte windows)")
rs,s,c = rows_of(cli,2,20000)
boxes={"England":(50.0,55.6,-5.2,1.9,139),"Spain":(35.9,43.9,-9.4,3.4,170),"Germany":(47.2,55.1,5.8,15.1,145)}
pay=s-13
for w in (1,4):
    print(f" width={w}")
    for o in range(pay-w+1):
        scores=[]
        for name,(la0,la1,lo0,lo1,want) in boxes.items():
            sel=[r for r in rs if la0<=struct.unpack_from("<f",r,1)[0]<=la1 and lo0<=struct.unpack_from("<f",r,5)[0]<=lo1]
            if len(sel)<50: scores=None; break
            hit=sum(1 for r in sel if int.from_bytes(r[o:o+w],"little")==want)
            scores.append((name,len(sel),hit/len(sel)))
        if scores and all(x[2]>0.85 for x in scores):
            print(f"  off={o} {[(n,cnt,round(rt,3)) for n,cnt,rt in scores]}")

# (c) continent signature
print("\n### continent-like windows (distinct<=8, max<=7, -1 allowed)")
for tid in (0,25,5):
    store = cli if f"table_{tid}.dat" in cli else srv
    rs,s,c = rows_of(store,tid,4000 if tid==0 else 2000)
    pay=s-13
    for w in (1,4):
        out=[]
        for o in range(pay-w+1):
            vals=[int.from_bytes(r[o:o+w],"little") for r in rs]
            nz=[v for v in vals if v!=0xffffffff and not (w==1 and v==255)]
            if not nz: continue
            d=len(set(nz)); mx=max(nz)
            if d<=8 and mx<=7 and len(nz)/len(vals)>0.5:
                out.append((o,d,mx,len(nz)/len(vals)))
        print(f" t{tid} w={w}: {out[:8]}")

# (d) t0 windows: ref-ish (heavy -1, distinct small)
print("\n### t0 client payload heavy-null windows")
rs,s,c = rows_of(cli,0,4000); pay=s-13
for o in range(pay-3):
    vals=[int.from_bytes(r[o:o+4],"little") for r in rs]
    ff=vals.count(0xffffffff)/len(vals)
    nz=[v for v in vals if v!=0xffffffff]
    if ff>0.2 and nz and max(nz)<200000:
        print(f"  off={o} ff={ff:.3f} distinct={len(set(nz))} max={max(nz)}")
