"""Extract table_10 rows: repeated-u32 duni pairs and following nation index."""
import sys, struct, numpy as np, pickle, collections
sys.path.insert(0, r'D:/tmp/fm24/scripts')
import modding_read_dbdat as R
from pathlib import Path
db=Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')
_, data, layout = R._entries(db, 'server_db.dat')
base=layout['data_base']
def raw_of(n):
    for e in layout['entries']:
        if e['path'].endswith(n): return R._decompress_entry(data, base, e)
raw10=raw_of('table_10.dat')
vals=[]
for sh in range(4):
    n=(len(raw10)-sh)//4
    v=np.frombuffer(raw10[sh:sh+n*4],dtype='<u4')
    m=n-1
    idx=np.nonzero(v[:m]==v[1:m+1])[0]
    for i in idx:
        vals.append((int(i*4+sh), int(v[i])))
vals.sort()
print('t10 dup pairs',len(vals))
print(vals[:12])
dunis=[v for _,v in vals]
print('distinct',len(set(dunis)))
pickle.dump(vals, open(r'D:/tmp/fm24-wtb36/tmp_b36/table10_pairs.pkl','wb'))
