"""Verify basic +2 nation byte against table_10 (nation) rows and Club.Cnti cross-ref."""
import sys, struct, collections, pickle
sys.path.insert(0, r'D:/tmp/fm24/scripts')
import modding_read_dbdat as R
from pathlib import Path
db=Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')
_, data, layout = R._entries(db, 'server_db.dat')
base=layout['data_base']
def raw_of(name):
    for e in layout['entries']:
        if e['path'].endswith(name):
            return R._decompress_entry(data, base, e)
    raise KeyError(name)
for name in ('table_10.dat','table_9.dat','table_24.dat','table_3.dat'):
    try:
        raw=raw_of(name)
        print(name,'size',len(raw),'head',raw[:16].hex(' '))
    except KeyError as ex:
        print('missing',name)
