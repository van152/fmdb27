"""table_24 duni set + table_9/10 nation rows for cross-checks (read-only)."""
import sys, struct, collections
sys.path.insert(0, r'D:/tmp/fm24/scripts')
import modding_read_dbdat as R
from pathlib import Path
db=Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')
_, data, layout = R._entries(db, 'server_db.dat')
entries=layout['entries']
base=layout['data_base']
def raw_of(name):
    for e in entries:
        if e['path'].endswith(name):
            return R._decompress_entry(data, base, e), e
    raise KeyError(name)
raw24,e24=raw_of('table_24.dat')
print('table_24', e24['size'], 'count hdr', struct.unpack_from('<I',raw24,8)[0] if raw24[:4]==R.DAT_MAGIC else None, raw24[:8].hex(' '))
# find duni set: use repeated u32 across whole table (8-aligned)
vals=set()
for sh in range(4):
    n=(len(raw24)-sh)//4
    v=struct.unpack_from(f'<{n}I', raw24, sh) if False else __import__('numpy').frombuffer(raw24[sh:sh+n*4],dtype='<u4')
    uniq=__import__('numpy').unique(v)
    vals.update(int(x) for x in uniq if 0<x<2_100_000_000)
print('table_24 distinct u32 candidates',len(vals))
import pickle
pickle.dump(sorted(vals), open(r'D:/tmp/fm24-wtb36/tmp_b36/table24_vals.pkl','wb'))
