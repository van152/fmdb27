import sys, struct
from pathlib import Path
from collections import Counter
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path: sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")

def entries(archive):
    data, layout = dbdat._read_archive(archive)
    return {e["path"].rsplit("/",1)[-1]: dbdat._decompress_entry(data, layout["data_base"], e) for e in layout["entries"]}
cli=entries(SRC/"client_db.dat"); srv=entries(SRC/"server_db.dat")

def fixed(raw):
    c=int.from_bytes(raw[8:12],"little"); body=raw[14:len(raw)-8]
    return (c, len(body)//c, body) if c and len(body)%c==0 else (c, None, body)

print("### client-as-contiguous-subspan-of-server")
for tid in (0,2,5,6,19,21,22,23,25,34,35,37,56):
    n=f"table_{tid}.dat"
    if n not in cli or n not in srv: continue
    cc,cs,cb=fixed(cli[n]); sc,ss,sb=fixed(srv[n])
    if not cs or not ss: continue
    k=min(cc,sc,2000); hits=Counter(); tot=0
    for i in range(k):
        cr=cb[i*cs:(i+1)*cs]; sr=sb[i*ss:(i+1)*ss]
        p=sr.find(cr)
        while p>=0:
            hits[p]+=1; tot+=1; p=sr.find(cr,p+1)
    best = hits.most_common(3)
    print(f"t{tid}: c={cs} s={ss} delta={ss-cs} top_window_starts={[(o,n_) for o,n_ in best]}")

print("\n### t21 Snbs@7 geographic test (nearby stadium?)")
c2,cs2,cb2=fixed(cli["table_2.dat"]); city=[(struct.unpack_from('<f',cb2[i*cs2:(i+1)*cs2],1)[0],struct.unpack_from('<f',cb2[i*cs2:(i+1)*cs2],5)[0]) for i in range(c2)]
c,cs,cb=fixed(cli["table_21.dat"]); N=c
stadium=[(struct.unpack_from('<f',cb[i*cs:(i+1)*cs],17)[0],struct.unpack_from('<f',cb[i*cs:(i+1)*cs],21)[0]) for i in range(N)]
for off,label in ((7,'Snbs?'),(11,'u16@11')):
    near=0; far=0; valid=0
    for i in range(N):
        r=cb[i*cs:(i+1)*cs]
        if off==7: v=int.from_bytes(r[7:11],'little')
        else: v=int.from_bytes(r[11:13],'little')
        if v==0xffffffff or not (0<=v<N): continue
        valid+=1
        la,lo=stadium[v]
        if la==0 and lo==0: continue
        d=abs(la-stadium[i][0])+abs(lo-stadium[i][1])
        if d<0.3: near+=1
        else: far+=1
    print(f"  {label}@{off}: valid={valid} near<0.3deg={near} far={far} ratio={near/max(1,near+far):.3f}")

print("\n### t2 full-table column scan (all 56293)")
c,cs,cb=fixed(cli["table_2.dat"])
for o in range(cs-13):
    col=cb[o::cs]
    cc2=Counter(col)
    top,tn=cc2.most_common(1)[0]
    print(f"  off={o:2d} distinct={len(cc2):4d} top={top}({tn/c:.3f}) zero={col.count(0)/c:.3f} max={max(col)}")
