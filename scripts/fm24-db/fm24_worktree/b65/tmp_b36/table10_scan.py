"""Enumerate table_10 (nation) row id candidates and table_24 first-u32 per row."""
import sys, struct, collections, numpy as np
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
raw10=raw_of('table_10.dat'); raw24=raw_of('table_24.dat')
print('t10',raw10[:24].hex(' '))
print('t24',raw24[:24].hex(' '))
# t10: header 14 bytes? try count at 8 (0xfb=251)
n10=struct.unpack_from('<I',raw10,8)[0]; print('t10 count',n10,'payload bytes',len(raw10)-12, 'per row',(len(raw10)-12)/n10)
n24=struct.unpack_from('<I',raw24,8)[0]; print('t24 count',n24,'payload',len(raw24)-12,'per row',(len(raw24)-12)/n24)
