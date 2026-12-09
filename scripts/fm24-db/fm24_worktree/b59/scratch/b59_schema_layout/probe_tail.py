import sys, struct
from pathlib import Path
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path: sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")
def entries(a):
    d,l = dbdat._read_archive(a)
    return {e["path"].rsplit("/",1)[-1]: dbdat._decompress_entry(d,l["data_base"],e) for e in l["entries"]}
cli=entries(SRC/"client_db.dat")

def rows_tailwalk(raw, nrows=3):
    c=int.from_bytes(raw[8:12],"little"); body=raw[14:len(raw)-8]
    pos=0; out=[]
    for k in range(c):
        j=pos
        found=None
        while j+12<=len(body):
            if int.from_bytes(body[j:j+4],"little")==k and body[j+4:j+8]==body[j+8:j+12]:
                found=j; break
            j+=1
        if found is None: break
        out.append((pos, found+13))
        pos=found+13
        if len(out)>=nrows: break
    return body, out

for name in ("table_3.dat","table_9.dat","table_10.dat","table_47.dat"):
    body, rows = rows_tailwalk(cli[name], 3)
    print("###", name)
    for s,e in rows:
        r=body[s:e]
        print(f"  len={len(r)} tail13={r[-13:].hex()}")
        print(f"     off: " + " ".join(f"{i}:{b:02x}" for i,b in enumerate(r[-16:], start=len(r)-16)))
        # check duni endianness: last-13+4 value
        v=struct.unpack_from("<I", r, len(r)-9)[0]
        vb=struct.unpack_from(">I", r, len(r)-9)[0]
        print(f"     duni LE={v} BE={vb} rdui={struct.unpack_from('<I', r, len(r)-13)[0]}")
