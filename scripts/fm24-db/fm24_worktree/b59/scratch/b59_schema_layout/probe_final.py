import sys, struct, json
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
cli = entries(SRC/"client_db.dat"); srv = entries(SRC/"server_db.dat")

def fixed(raw):
    c = int.from_bytes(raw[8:12],"little"); body = raw[14:len(raw)-8]
    return (c, len(body)//c, body) if c and len(body)%c==0 else (c, None, body)

print("### containment laws")
for tid in (0,2,5,6,19,21,22,23,34,35,37,56):
    n=f"table_{tid}.dat"
    if n not in cli or n not in srv: continue
    cc,cs,cb = fixed(cli[n]); sc,ss,sb = fixed(srv[n])
    if not cs or not ss: continue
    k=min(cc,sc,3000)
    pre=sum(1 for i in range(k) if sb[i*ss:i*ss+cs]==cb[i*cs:(i+1)*cs])
    suf=sum(1 for i in range(k) if sb[(i+1)*ss-cs:(i+1)*ss]==cb[i*cs:(i+1)*cs])
    same=sum(1 for i in range(k) if sb[i*ss:(i+1)*ss]==cb[i*cs:(i+1)*cs])
    print(f"t{tid}: c={cs} s={ss} identical={same}/{k} prefix={pre}/{k} suffix={suf}/{k} delta={ss-cs}")

print("\n### Cnti width on t2")
c,cs,cb = fixed(cli["table_2.dat"])
rows=[cb[i*cs:(i+1)*cs] for i in range(0,min(c,20000))]
vals4=Counter(int.from_bytes(r[10:14],"little") for r in rows)
print(" u32@10 distinct:", len(vals4), "min", min(vals4), "max", max(vals4), "top", vals4.most_common(4))
vals1=Counter(r[10] for r in rows); print(" u8@10 max", max(vals1), "distinct", len(vals1))
print(" u8@9 distinct:", len(Counter(r[9] for r in rows)), "top", Counter(r[9] for r in rows).most_common(3))

print("\n### t21 client Snbs@7 distribution")
c,cs,cb = fixed(cli["table_21.dat"]); rows=[cb[i*cs:(i+1)*cs] for i in range(min(c,20000))]
v=Counter(int.from_bytes(r[7:11],"little") for r in rows)
print(" distinct:", len(v), "ff-ratio:", v.get(0xffffffff,0)/len(rows), "top non-ff:", [(x,n) for x,n in v.most_common(5)])
print(" u16@11 top:", Counter(int.from_bytes(r[11:13],"little") for r in rows).most_common(4))
print(" u16@13 top:", Counter(int.from_bytes(r[13:15],"little") for r in rows).most_common(4))
print(" u16@15 top:", Counter(int.from_bytes(r[15:17],"little") for r in rows).most_common(4))
print(" u8@0 top:", Counter(r[0] for r in rows).most_common(5))
print(" u16@1 top:", Counter(int.from_bytes(r[1:3],"little") for r in rows).most_common(5))

print("\n### t25 anchors ccti@52 cnti@56 cpcm@64")
c,cs,cb = fixed(cli["table_25.dat"]); rows=[cb[i*cs:(i+1)*cs] for i in range(min(c,3000))]
for off,w,label in ((52,4,"ccti"),(56,4,"cnti"),(64,4,"cpcm"),(60,4,"?"),(68,4,"?"),(48,4,"?")):
    vals=Counter(int.from_bytes(r[off:off+w],"little") for r in rows)
    print(f" {label}@{off}: distinct={len(vals)} top={vals.most_common(4)}")

print("\n### small tables full dump")
for tid in (5,6,19,22,23,35,34,37,56):
    for arc,store in (("c",cli),("s",srv)):
        n=f"table_{tid}.dat"
        if n not in store: continue
        c,cs,cb = fixed(store[n])
        if not cs: print(f"t{tid}{arc}: var"); continue
        rows=[cb[i*cs:(i+1)*cs] for i in range(min(c,6))]
        print(f"t{tid}{arc} stride={cs} blob={cs-13} rows:", [r.hex() for r in rows[:3]])
