import sys, json, zlib
from pathlib import Path
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path: sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")

def payload(archive, name):
    data, layout = dbdat._read_archive(archive)
    for e in layout["entries"]:
        if e["path"].rsplit("/",1)[-1] == name:
            return dbdat._decompress_entry(data, layout["data_base"], e)
    return None

def walk_tail(raw, name):
    count = int.from_bytes(raw[8:12], "little")
    hdr, ftr = 14, 8
    body = raw[hdr:len(raw)-ftr]
    print(f"== {name} count={count} body={len(body)}")
    # last-byte analysis on fixed tables and footer checksum
    f = raw[-8:]
    print("   footer:", f.hex(), " crc32(body)=%08x crc32(all)=%08x" % (zlib.crc32(body), zlib.crc32(raw)))
    # sequential var-length recovery: row k ends with u32 k then repeated u32
    pos = 0; rows = []; ok = True
    for k in range(count):
        # search forward for pattern: u32==k and next u32 == next-next u32
        found = None
        j = pos + 4
        end = len(body)
        while j + 8 <= end:
            v = int.from_bytes(body[j:j+4], "little")
            if v == k:
                a = body[j+4:j+8]; b = body[j+8:j+12]
                if a == b:
                    found = j
                    break
            j += 1
        if found is None:
            ok = False
            print(f"   FAIL at row {k} from pos {pos}")
            break
        rows.append((pos, found+12))
        pos = found + 12
    print(f"   sequential tail walk: ok={ok} rows={len(rows)} consumed={pos}/{len(body)}")
    if rows:
        ln = [e-s for s,e in rows]
        print(f"   row len min={min(ln)} max={max(ln)} first8={ln[:8]}")
        print(f"   first row hex: {body[rows[0][0]:rows[0][1]].hex()}")

for name, arc in (("table_3.dat","client_db.dat"),("table_9.dat","client_db.dat"),
                  ("table_10.dat","client_db.dat"),("table_25.dat","server_db.dat"),
                  ("table_0.dat","client_db.dat"),("table_22.dat","client_db.dat"),
                  ("table_23.dat","client_db.dat"),("table_35.dat","client_db.dat"),
                  ("table_5.dat","client_db.dat"),("table_19.dat","client_db.dat")):
    raw = payload(SRC/arc, name)
    if raw is None: print("missing", name); continue
    walk_tail(raw, f"{name}/{arc}")
