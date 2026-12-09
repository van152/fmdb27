import sys, struct
from pathlib import Path
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path: sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")

def entries(archive):
    data, layout = dbdat._read_archive(archive)
    return {e["path"].rsplit("/",1)[-1]: dbdat._decompress_entry(data, layout["data_base"], e) for e in layout["entries"]}
cli = entries(SRC/"client_db.dat")

def fixed(raw):
    c=int.from_bytes(raw[8:12],"little"); body=raw[14:len(raw)-8]
    return c, len(body)//c, body

cc,cs,cb = fixed(cli["table_2.dat"])
city=[]
for i in range(cc):
    r=cb[i*cs:(i+1)*cs]
    city.append((struct.unpack_from("<f",r,1)[0], struct.unpack_from("<f",r,5)[0]))

sc,ss,sb = fixed(cli["table_21.dat"])
N=min(sc, 5000)
def score_u32(off, width=4):
    ok=0; tot=0; near=0
    for i in range(N):
        r=sb[i*ss:(i+1)*ss]
        v=int.from_bytes(r[off:off+width],"little")
        if v==0xffffffff or v>=cc: continue
        lat=struct.unpack_from("<f",r,17)[0]; lon=struct.unpack_from("<f",r,21)[0]
        clat,clon=city[v]
        if not (-90<=clat<=90 and -180<=clon<=180): continue
        tot+=1
        d=abs(clat-lat)+abs(clon-lon)
        if d<0.5: near+=1
        ok+=1
    return tot, near, (near/tot if tot else 0)

print("candidate offset: valid_refs, within0.5deg, ratio   (N=%d stadiums, %d cities)" % (N, cc))
for off in (0,1,2,3,4,7,8,11,12,13,15,16):
    tot,near,r = score_u32(off)
    print(f"  off={off:2d} valid={tot:5d} near={near:5d} ratio={r:.3f}")
print()
print("sample check off=3 (Scti):")
n=0
for i in range(0,N,400):
    r=sb[i*ss:(i+1)*ss]
    v=int.from_bytes(r[3:7],"little")
    lat=struct.unpack_from("<f",r,17)[0]; lon=struct.unpack_from("<f",r,21)[0]
    if v<cc:
        clat,clon=city[v]
        print(f"  row{i:5d} city_idx={v:6d} stadium=({lat:.3f},{lon:.3f}) city=({clat:.3f},{clon:.3f})")
        n+=1
    if n>=10: break
