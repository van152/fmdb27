"""Test: is the client row a byte-exact suffix of the server row?"""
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

cli = entries(SRC/"client_db.dat"); srv = entries(SRC/"server_db.dat")

def fixed(raw):
    c = int.from_bytes(raw[8:12],"little"); body = raw[14:len(raw)-8]
    if c and len(body) % c == 0: return c, len(body)//c, body
    return c, None, body

for tid in (0,2,3,5,6,19,21,22,23,25,34,35,37,47,56):
    n = f"table_{tid}.dat"
    cr, sr = cli.get(n), srv.get(n)
    if cr is None or sr is None: continue
    cc, cs, cb = fixed(cr); sc, ss, sb = fixed(sr)
    if cs is None or ss is None:
        print(f"t{tid}: var-length one side (c={cs}, s={ss}) -> skip")
        continue
    k = min(cc, sc, 5000)
    eq = 0
    for i in range(k):
        crow = cb[i*cs:(i+1)*cs]; srow = sb[i*ss:(i+1)*ss]
        if srow[ss-cs:] == crow: eq += 1
    print(f"t{tid}: client {cs}B server {ss}B  suffix_equal {eq}/{k}  (server_only={ss-cs})")
