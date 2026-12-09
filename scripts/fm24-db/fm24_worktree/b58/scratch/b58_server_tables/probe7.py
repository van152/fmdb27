import sys, struct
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

def ident_set(raw, cnt, S, off):
    return {struct.unpack_from('<I', raw, 14+i*S+off)[0] for i in range(cnt)}

# client identity anchors
anchors = {}
for tid, S, off in [(2,43,34),(21,38,29),(23,14,5),(35,15,6),(56,13,4),(0,77,68),(6,16,7),(19,45,35),(22,13,4)]:
    raw = gc(f'table_{tid}.dat'); cnt = struct.unpack_from('<I',raw,8)[0]
    anchors[tid] = ident_set(raw, cnt, S, off)
    print('client t%d n=%d duni range %d..%d' % (tid, cnt, min(anchors[tid]), max(anchors[tid])))

# club duni from prior evidence: t3 row anchor repeated u32 at row start
raw3 = gc('table_3.dat')
cnt3 = struct.unpack_from('<I', raw3, 8)[0]
print('client t3 count', cnt3)

# server fixed table candidate offsets from probe2 (identity = duplicated u32 with distinct==count)
FIXED = [(26,69,60),(49,36,26),(37,40,31),(30,34,24),(33,79,68),(62,42,31),(29,75,64),
         (42,26,15),(31,21,10),(34,44,35),(38,39,28),(39,42,30),(43,46,35),(46,25,13),
         (50,26,14),(51,23,11),(58,45,33),(61,20,8),(63,20,8),(64,21,10),(65,31,20),
         (66,24,13),(67,31,20),(68,31,19),(69,31,19),(70,40,29),(73,23,11),(0,77,68),(2,43,34),
         (21,181,172),(22,79,67),(23,14,5),(35,15,6),(56,13,4),(6,40,28),(19,46,34)]
for tid,S,off in FIXED:
    raw = gs(f'table_{tid}.dat'); cnt = struct.unpack_from('<I',raw,8)[0]
    ids = ident_set(raw, cnt, S, off)
    hits = {a: len(ids & s) for a,s in anchors.items()}
    best = sorted(hits.items(), key=lambda x:-x[1])[:3]
    print(f't{tid:3d} n={cnt:7d} idset={len(ids):7d} range={min(ids)}..{max(ids)}  hits={best}')
