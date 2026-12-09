"""Find identity (repeated-u32 duni) and rdui offsets empirically for fixed-stride tables."""
import sys
from pathlib import Path
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path:
        sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")

def payload(archive, tid):
    data, layout = dbdat._read_archive(archive)
    for e in layout["entries"]:
        if e["path"].rsplit("/",1)[-1] == f"table_{tid}.dat":
            return dbdat._decompress_entry(data, layout["data_base"], e)
    return None

def probe(raw, name):
    hdr = 14; ftr = 8
    count = int.from_bytes(raw[8:12], "little")
    body = raw[hdr:len(raw)-ftr]
    stride_exact = (len(body) % count == 0)
    print(f"== {name}: count={count} raw={len(raw)} body={len(body)} stride={(len(body)/count):.4f} exact_div={stride_exact} hdr14..23={raw[12:24].hex()}")
    if not stride_exact:
        return
    s = len(body)//count
    n = min(count, 2000)
    rows = [body[i*s:(i+1)*s] for i in range(n)]
    best = []
    for o in range(s-7):
        rep = sum(1 for r in rows if r[o:o+4]==r[o+4:o+8])
        best.append((rep, o))
    best.sort(reverse=True)
    print("   repeated-u32 pair top5:", [(o, f"{rep/n:.3f}") for rep,o in best[:5]])
    # rdui == row index
    idc = []
    for o in range(s-3):
        eq = 0
        for i,r in enumerate(rows):
            v = int.from_bytes(r[o:o+4], "little")
            if v == i: eq += 1
        if eq/n > 0.9: idc.append((o, eq/n))
    print("   u32==row_index:", idc)
    # also row_index+1
    idc2 = []
    for o in range(s-3):
        eq = sum(1 for i,r in enumerate(rows) if int.from_bytes(r[o:o+4],"little")==i+1)
        if eq/n > 0.9: idc2.append((o, eq/n))
    print("   u32==row_index+1:", idc2)
    print("   row0:", rows[0].hex())
    print("   row1:", rows[1].hex())

for tid in (0,2,21,25,56,5,6,19,22,23,35):
    for arc in ("client_db.dat","server_db.dat"):
        raw = payload(SRC/arc, tid)
        if raw: probe(raw, f"t{tid}/{arc}")
