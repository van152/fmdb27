import sys, struct
sys.path.insert(0, r'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0, r'<work-root>/tools/python')
sys.stdout.reconfigure(encoding='utf-8')
import modding_read_dbdat as dbdat
from pathlib import Path
DB = Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')
data, layout = dbdat._read_archive(DB / 'server_db.dat')
def get(name):
    e = next(x for x in layout['entries'] if x['path'].endswith('/'+name))
    return dbdat._decompress_entry(data, layout['data_base'], e)

def show(tid, S, n=4):
    raw = get(f'table_{tid}.dat')
    cnt = struct.unpack_from('<I', raw, 8)[0]
    print(f'== t{tid} S={S} cnt={cnt} len={len(raw)}')
    for i in range(min(n,cnt)):
        row = raw[14+i*S:14+(i+1)*S]
        print(f' r{i}:', ' '.join(f'{j:02d}:{row[j]:02x}' for j in range(S)))
        # u32 grid
        print('      ', ' '.join(f'{j:02d}={struct.unpack_from("<I",row,j)[0]}' for j in range(0,S-3,4)))
    print(' footer', raw[-8:].hex())

for tid,S in [(49,36),(37,40),(26,69),(30,34),(31,21),(33,79),(62,42),(29,75),(42,26)]:
    show(tid,S)
