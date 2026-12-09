"""Locate the exact identity block (rdui,duni,pad) in var-length tables."""
import sys
from pathlib import Path
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path: sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")

def entries(archive):
    data, layout = dbdat._read_archive(archive)
    return {e["path"].rsplit("/",1)[-1]: dbdat._decompress_entry(data, layout["data_base"], e) for e in layout["entries"]}

def find_blocks(body, count):
    """Greedy: for row k find first j>=pos with u32(j)==k, u32(j+4)==u32(j+8), and
    treat block span as j..j+12, next row starts at j+13."""
    pos = 0; starts=[]
    for k in range(count):
        j = pos
        found = None
        while j + 12 <= len(body):
            if int.from_bytes(body[j:j+4],"little")==k and body[j+4:j+8]==body[j+8:j+12]:
                # require plausible: next row begins right after 13 bytes
                if k == count-1:
                    found = j; break
                # verify next row contains a valid block later
                found = j; break
            j += 1
        if found is None: return starts, False
        starts.append(found)
        pos = found + 13
    return starts, pos

for arc in ("client_db.dat","server_db.dat"):
    ents = entries(SRC/arc)
    for name in ("table_3.dat","table_9.dat","table_10.dat","table_12.dat","table_24.dat","table_25.dat","table_47.dat","table_0.dat","table_2.dat","table_56.dat","table_21.dat"):
        raw = ents.get(name)
        if raw is None: continue
        count = int.from_bytes(raw[8:12],"little")
        body = raw[14:len(raw)-8]
        starts, consumed = find_blocks(body, count)
        ok = len(starts)==count and consumed==len(body)
        lens = [starts[i+1]-starts[i] for i in range(len(starts)-1)]
        print(f"{arc:14s} {name:12s} count={count:6d} body={len(body):7d} rows={len(starts):6d} consumed={consumed:7d} ok={ok} len[:6]={lens[:6]}")
        if starts:
            b0 = body[starts[0]:starts[0]+13]
            print(f"      first block @ {starts[0]}: {b0.hex()}  (row0 head: {body[0:16].hex()})")
