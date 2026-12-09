import sys, runpy, struct
sys.path.insert(0, r'<work-root>/fm24/tools/python')
import numpy as np
codec = runpy.run_path(r'<work-root>/fm24/scripts/modding_read_dbdat.py')
DAT = r'<steam-lib>/steamapps/common/Football Manager 2024\data\database\db\2430\2430_fm\basic_people_db.dat'
db = open(DAT,'rb').read()
p = codec['_stream_decompress'](db[8:], 256*1024*1024)
count = struct.unpack_from('<I', p, 0)[0]
print('payload', len(p), 'count', count, 'hdr', p[:5].hex())
LENS = {1:83,2:83,3:83,4:34,5:22}
pos = 5
rows = {c: [] for c in LENS}
for i in range(count):
    tag = p[pos]; cls = p[pos+1]
    if tag != 0x11:
        print('BAD TAG at', i, pos, tag); break
    ln = LENS[cls]
    rows[cls].append(p[pos:pos+ln])
    pos += ln
print('end pos', pos, 'len', len(p), 'tail', p[pos:].hex(), 'tailonly', len(p)-pos)
for c,v in rows.items():
    print(c, len(v))
    if v:
        a = np.frombuffer(b''.join(v), dtype=np.uint8).reshape(len(v), -1)
        np.save(f'cls{c}.npy', a)
        print('  saved', a.shape)
