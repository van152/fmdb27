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
    return c,(len(b)//c if c and len(b)%c==0 else None),b
def rows(store,tid,limit=6000):
    c,s,b=fixed(store[f"table_{tid}.dat"]); n=min(c,limit)
    return [b[i*s:(i+1)*s] for i in range(n)], s, c

# 1) t2 nation-ref scan: values < 251 or null
rs,s,c = rows(cli,2,20000)
print("### t2 ref-to-nation scan (payload=%d)" % (s-13))
for o in range(s-13-3):
    vals=[int.from_bytes(r[o:o+4],'little') for r in rs]
    nz=[v for v in vals if v!=0xffffffff]
    if not nz: continue
    if max(nz)<251 and len(set(nz))>=5:
        print(f"   off={o} distinct={len(set(nz))} max={max(nz)} null={vals.count(0xffffffff)/len(vals):.3f}")

# 2) t21 joint geo ranking
c2,cs2,cb2=fixed(cli["table_2.dat"])
city=[(struct.unpack_from('<f',cb2[i*cs2:(i+1)*cs2],1)[0],struct.unpack_from('<f',cb2[i*cs2:(i+1)*cs2],5)[0]) for i in range(c2)]
rs,s,c = rows(cli,21,4000)
pay=s-13
geo=[]
for o in range(pay-7):
    good=0; nz=0; distinct=set()
    for r in rs:
        la=struct.unpack_from('<f',r,o)[0]; lo=struct.unpack_from('<f',r,o+4)[0]
        if math.isfinite(la) and math.isfinite(lo) and abs(la)<=90 and abs(lo)<=180:
            good+=1
            if la!=0 or lo!=0: nz+=1
            distinct.add(r[o:o+8])
    if good==len(rs) and nz/len(rs)>0.05 and len(distinct)>100:
        geo.append((o,len(distinct),nz/len(rs)))
print("### t21 geo-pair candidates:", geo)
best=[]
for refo in range(pay-3):
    for go,gdist,grat in geo:
        if abs(refo-go)<4: continue
        near=0; tot=0
        for r in rs:
            v=int.from_bytes(r[refo:refo+4],'little')
            if v==0xffffffff or v>=c2: continue
            la=struct.unpack_from('<f',r,go)[0]; lo=struct.unpack_from('<f',r,go+4)[0]
            if la==0 and lo==0: continue
            cl,co=city[v]; tot+=1
            if abs(cl-la)+abs(co-lo)<0.5: near+=1
        if tot>len(rs)*0.8:
            best.append((near/tot, refo, go, tot))
best.sort(reverse=True)
print("### t21 joint (ratio, ref_off, geo_off, n) top6:", [(round(r,3),o,g,n) for r,o,g,n in best[:6]])

# 3) t0 date-ish scan
rs,s,c = rows(cli,0,3000); pay=s-13
print("### t0 4B windows with year-like high word or day-range 30000..60000")
for o in range(pay-3):
    vals=[int.from_bytes(r[o:o+4],'little') for r in rs]
    hi=sum(1 for v in vals if 1900<=(v>>16)<=2100)
    day=sum(1 for v in vals if 30000<=v<=60000)
    if hi/len(vals)>0.5 or day/len(vals)>0.5:
        print(f"   off={o} yearlike={hi/len(vals):.2f} daylike={day/len(vals):.2f} distinct={len(set(vals))}")

# 4) t0 small-domain windows
print("### t0 1B windows distinct<=12 (enum/bool candidates)")
for o in range(pay):
    vals=[int.from_bytes(r[o:o+1],'little') for r in rs]
    d=len(set(vals))
    if d<=12: print(f"   off={o} distinct={d} vals={sorted(set(vals))[:12]}")
