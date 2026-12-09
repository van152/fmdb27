"""Verify the 13-byte identity-block invariant across all fixed-stride tables."""
import sys
from pathlib import Path
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path: sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")

def entries(archive):
    data, layout = dbdat._read_archive(archive)
    out = {}
    for e in layout["entries"]:
        n = e["path"].rsplit("/",1)[-1]
        out[n] = dbdat._decompress_entry(data, layout["data_base"], e)
    return out

def check(raw, sample=4000):
    count = int.from_bytes(raw[8:12],"little")
    body = raw[14:len(raw)-8]
    if count == 0: return dict(count=0)
    if len(body) % count: return dict(count=count, stride=None)
    s = len(body)//count
    n = min(count, sample)
    rows = [body[i*s:(i+1)*s] for i in range(n)]
    rd = [o for o in range(s-3) if all(int.from_bytes(r[o:o+4],"little")==i for i,r in enumerate(rows))]
    du = [o for o in range(s-7) if all(r[o:o+4]==r[o+4:o+8] for r in rows)]
    trail = None
    ok = False
    if rd and du:
        trail = s - (rd[0]+13)
        ok = (du[0]==rd[0]+4 and trail==0)
    return dict(count=count, stride=s, rdui=rd, duni=du, trail_room=trail, invariant_ok=ok)

for arc in ("client_db.dat","server_db.dat"):
    print("="*30, arc)
    ents = entries(SRC/arc)
    for name in sorted(ents, key=lambda x:(len(x),x)):
        if not name.startswith("table_") and not name.startswith("table_extra_"):
            continue
        r = check(ents[name])
        if r.get("stride"):
            print(f"  {name:26s} count={r['count']:7d} stride={r['stride']:5d} rdui={r['rdui']} duni={r['duni']} trail={r['trail_room']} OK={r['invariant_ok']}")
