"""Read-only probe: verify row stride + identity offsets in client/server DAT tables."""
import sys, json, hashlib
from pathlib import Path
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path:
        sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat

SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")

def table_payload(archive, tid):
    data, layout = dbdat._read_archive(archive)
    for e in layout["entries"]:
        p = e["path"]
        if p.rsplit("/",1)[-1] == f"table_{tid}.dat":
            return dbdat._decompress_entry(data, layout["data_base"], e)
    return None

def frame(raw):
    # returns (count, payload_start, payload_end, total)
    count = int.from_bytes(raw[8:12] if len(raw)>12 else b"", "little")
    return count, 12, len(raw)

def analyze(raw):
    count = int.from_bytes(raw[8:12], "little")
    total = len(raw)
    body = raw[12:]
    out = {"count": count, "raw_len": total, "header_hex": raw[:12].hex(), "tail_hex": raw[-8:].hex()}
    # candidate strides
    for extra in (0,):
        if count and (total - 12 - extra) % count == 0:
            out.setdefault("exact_strides", []).append((total-12-extra)//count)
    return out

for tid in (0,1,2,3,9,10,18,21,25,55,56):
    for arc in ("client_db.dat","server_db.dat"):
        raw = table_payload(SRC/arc, tid)
        if raw is None:
            continue
        print(tid, arc, json.dumps(analyze(raw)))
