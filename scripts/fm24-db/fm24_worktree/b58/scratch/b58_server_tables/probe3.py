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

gs = load('server_db.dat')
gc = load('client_db.dat')

# server t21 stride 181, ordinal? print first rows hex and look at 150..181
raw = gs('table_21.dat')
cnt = struct.unpack_from('<I', raw, 8)[0]
S = 181
print('t21 srv cnt', cnt, 'rows sample raw 150..181:')
for i in (0,1,2,3):
    row = raw[14+i*S:14+(i+1)*S]
    print(i, row[150:].hex(), '| 160..172:', row[160:172].hex())
print()
# client t21 duni at 34 (LE u64 equal halves)
rawc = gc('table_21.dat')
cntc = struct.unpack_from('<I', rawc, 8)[0]
print('t21 cli cnt', cntc)
for i in (0,1,2,3):
    row = rawc[14+i*38:14+(i+1)*38]
    print(i, row.hex(), 'duni', struct.unpack_from('<I', row, 34)[0])
