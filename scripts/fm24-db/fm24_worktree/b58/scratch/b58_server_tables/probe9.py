import sys, struct, collections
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

FIXED = {0:77,2:43,5:48,6:40,19:46,21:181,22:79,23:14,26:69,29:75,30:34,31:21,33:79,34:44,
         35:15,37:40,38:39,39:42,42:26,43:46,46:25,49:36,50:26,51:23,56:13,58:45,60:23,61:20,
         62:42,63:20,64:21,65:31,66:24,67:31,68:31,69:31,70:40,73:23}
CLIENT_FIXED = {0:(77,68),2:(43,34),5:(34,25),6:(16,7),19:(45,35),21:(38,29),22:(13,4),23:(14,5),35:(15,6),56:(13,4)}

# known identity sets (duni) from client tables
known = {}
for tid,(S,off) in CLIENT_FIXED.items():
    raw = gc(f'table_{tid}.dat'); cnt = struct.unpack_from('<I',raw,8)[0]
    known[f't{tid}'] = {struct.unpack_from('<I',raw,14+i*S+off)[0] for i in range(cnt)}
# t25 comp client: identity at row+118 (u64) -> low u32
raw = gc('table_25.dat'); cnt = struct.unpack_from('<I',raw,8)[0]
known['t25'] = {struct.unpack_from('<I',raw,14+i*127+118)[0] for i in range(cnt)}
print({k:(len(v),min(v),max(v)) for k,v in known.items()})

# server-side identity sets for cross-reference
srv_ids = {}
for tid,S in FIXED.items():
    if tid not in (26,49,37,30,33,62,29,42,31,34,38,39,43,46,50,51,58,61,63,64,65,66,67,68,69,70,73,0,2,21,22,23,35,56,5,6,19):
        continue
    raw = gs(f'table_{tid}.dat'); cnt = struct.unpack_from('<I',raw,8)[0]
    srv_ids[tid] = (raw,cnt,S)

print('\n--- FK scan: fraction of column values in known sets (only >0.5 shown) ---')
for tid,(raw,cnt,S) in sorted(srv_ids.items()):
    best=[]
    for off in range(0,S-3):
        vals=[struct.unpack_from('<I',raw,14+i*S+off)[0] for i in range(min(cnt,3000))]
        nz=[v for v in vals if v]
        if not nz: continue
        for k,ks in known.items():
            hit=sum(1 for v in nz if v in ks)
            frac=hit/len(nz)
            if frac>0.5:
                best.append((frac,k,off,len(nz),hit))
    best.sort(reverse=True)
    if best:
        print(f't{tid:3d} n={cnt:6d} S={S:3d}', [(f'{f:.2f}',k,f'@{o}',n,h) for f,k,o,n,h in best[:5]])
