import sys, struct, hashlib, json
sys.path.insert(0, r'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0, r'<work-root>/tools/python')
sys.stdout.reconfigure(encoding='utf-8')
import modding_read_dbdat as dbdat
from pathlib import Path
DB = Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')

def entries(arch):
    data, layout = dbdat._read_archive(DB / arch)
    out = []
    for e in layout['entries']:
        raw = dbdat._decompress_entry(data, layout['data_base'], e)
        name = e['path'].rsplit('/',1)[-1]
        out.append((name, len(raw), raw))
    return out

srv = entries('server_db.dat'); cli = entries('client_db.dat')
print('=== server entries ===')
for name,size,raw in srv:
    cnt = struct.unpack_from('<I', raw, 8)[0] if len(raw)>=12 else -1
    print(f'{name:36s} cnt={cnt:7d} size={size:9d}')
print()
print('=== cross-archive payload sha256 matches (server name vs client name) ===')
sh = {hashlib.sha256(raw).hexdigest(): name for name,size,raw in cli}
for name,size,raw in srv:
    h = hashlib.sha256(raw).hexdigest()
    if h in sh:
        same = (sh[h] == name)
        print(f'  {name:34s} == client {sh[h]:34s} same_number={same}')
