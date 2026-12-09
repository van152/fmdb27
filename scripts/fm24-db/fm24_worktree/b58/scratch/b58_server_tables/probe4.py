import sys, struct, json
sys.path.insert(0, r'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0, r'<work-root>/tools/python')
sys.stdout.reconfigure(encoding='utf-8')
import modding_read_dbdat as dbdat
from pathlib import Path
DB = Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')

def load(arch):
    data, layout = dbdat._read_archive(DB / arch)
    def get(name):
        e = next(x for x in layout['entries'] if x['path'].endswith('/'+name))
        return dbdat._decompress_entry(data, layout['data_base'], e)
    return get

gs = load('server_db.dat'); gc = load('client_db.dat')
for tid, Ss, Sc in [(21,181,38),(2,43,43),(0,77,77),(5,48,34),(6,40,16),(19,46,45),(22,79,13),(23,14,14),(35,15,15),(56,13,13),(25,217,127)]:
    s = gs(f'table_{tid}.dat'); c = gc(f'table_{tid}.dat')
    cs = struct.unpack_from('<I', s, 8)[0]; cc = struct.unpack_from('<I', c, 8)[0]
    if cs != cc:
        print(tid, 'count mismatch', cs, cc); continue
    n = min(cs, 200)
    # find where client row appears inside server row
    offs = {}
    for i in range(n):
        srow = s[14+i*Ss:14+(i+1)*Ss]
        crow = c[14+i*Sc:14+(i+1)*Sc]
        found = None
        for off in range(0, Ss-Sc+1):
            if srow[off:off+Sc] == crow:
                found = off; break
        offs[found] = offs.get(found,0)+1
    print(f't{tid} Ss={Ss} Sc={Sc} client-row-inside-server at offsets: {dict(sorted(offs.items(), key=lambda x:-x[1])[:4])}')
