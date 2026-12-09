"""Extract the true per-row duni of table_24 via repeated-u32 pairs at row boundaries."""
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
raw=raw_of('table_24.dat')
n24=struct.unpack_from('<I',raw,8)[0]
print('count',n24,'len',len(raw),'avg',(len(raw)-12)/n24)
pairs=[]
for sh in range(4):
    n=(len(raw)-sh)//4
    v=np.frombuffer(raw[sh:sh+n*4],dtype='<u4')
    m=n-1
    idx=np.nonzero((v[:m]==v[1:m+1])&(v[:m]>0))[0]
    for i in idx:
        pairs.append((int(i*4+sh), int(v[i])))
pairs.sort()
print('dup pairs',len(pairs),'distinct',len(set(p for _,p in pairs)))
print(pairs[:10])
# per-row: expect one pair per row if 84,507 rows
gaps=np.diff([p for p,_ in pairs])
print('gap top',collections.Counter(gaps.tolist()).most_common(6))
dunis=np.array([p for _,p in pairs])
print('duni range',dunis.min(),dunis.max())
pickle.dump(dunis, open(r'D:/tmp/fm24-wtb36/tmp_b36/table24_dunis.pkl','wb'))
