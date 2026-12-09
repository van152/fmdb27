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

# server t21
c,s,b = fixed(srv["table_21.dat"]); N=min(c,8000)
rows=[b[i*s:(i+1)*s] for i in range(N)]
print("server t21 Scpy@0:", Counter(int.from_bytes(r[0:4],'little') for r in rows).most_common(3), "max", max(int.from_bytes(r[0:4],'little') for r in rows))
print("server t21 Sscy@4:", Counter(int.from_bytes(r[4:8],'little') for r in rows).most_common(3), "max", max(int.from_bytes(r[4:8],'little') for r in rows))
print("server t21 Sowi@16 null-ratio:", sum(1 for r in rows if int.from_bytes(r[16:20],'little')==0xffffffff)/N)
# geo test Scti@146
c2,s2,b2=fixed(cli["table_2.dat"])
city=[(struct.unpack_from('<f',b2[i*s2:(i+1)*s2],1)[0],struct.unpack_from('<f',b2[i*s2:(i+1)*s2],5)[0]) for i in range(c2)]
near=0; tot=0
for r in rows:
    v=int.from_bytes(r[146:150],'little')
    if v==0xffffffff or v>=c2: continue
    la=struct.unpack_from('<f',r,160)[0]; lo=struct.unpack_from('<f',r,164)[0]
    if la==0 and lo==0: continue
    cl,co=city[v]
    tot+=1
    if abs(cl-la)+abs(co-lo) < 0.5: near+=1
print(f"server t21 Scti@146 geo-near: {near}/{tot} = {near/max(1,tot):.3f}")
# suffix check
cc,cs,cb=fixed(cli["table_21.dat"])
print("client row == server[stride-38:]:", sum(1 for i in range(min(cc,c,5000)) if cb[i*cs:(i+1)*cs]==b[i*s+181-38:(i+1)*s])/min(cc,c,5000))

# t5 / t6 / t19 client-vs-server relation
for tid in (5,6,19):
    cc,cs,cb=fixed(cli[f"table_{tid}.dat"]); sc,ss,sb=fixed(srv[f"table_{tid}.dat"])
    k=min(cc,sc); n=k
    suf=sum(1 for i in range(n) if sb[i*ss+ss-cs:(i+1)*ss]==cb[i*cs:(i+1)*cs])
    pref=sum(1 for i in range(n) if sb[i*ss:i*ss+cs]==cb[i*cs:(i+1)*cs])
    tail13=sum(1 for i in range(n) if sb[(i+1)*ss-13:(i+1)*ss]==cb[(i+1)*cs-13:(i+1)*cs])
    print(f"t{tid}: c={cs} s={ss} suffix={suf}/{n} prefix={pref}/{n} identity_tail_eq={tail13}/{n}")
    print("   c row0:", cb[0:cs].hex())
    print("   s row0:", sb[0:ss].hex())

# t25 client payload anchors verify + cash width probe
c,s,b=fixed(cli["table_25.dat"]); rows=[b[i*s:(i+1)*s] for i in range(min(c,3000))]
print("\nt25 client ccti@52 == {0..5,-1}:", sum(1 for r in rows if int.from_bytes(r[52:56],'little') in (0,1,2,3,4,5,0xffffffff))/len(rows))
print("t25 cnti@56 max:", max(int.from_bytes(r[56:60],'little') for r in rows if int.from_bytes(r[56:60],'little')!=0xffffffff))
print("t25 rdui@114 ok:", all(int.from_bytes(r[114:118],'little')==i for i,r in enumerate(rows)))
print("t25 duni@118 dup:", sum(1 for r in rows if r[118:122]==r[122:126])/len(rows))
print("t25 payload 114B; scan for cash-like 8B pairs (hi word 0/0xffffffff):")
for o in range(0,107):
    ok=sum(1 for r in rows if int.from_bytes(r[o+4:o+8],'little') in (0,0xffffffff))
    if ok/len(rows)>0.9: print("   off",o,"hi-word null ratio %.2f"%(ok/len(rows)))
