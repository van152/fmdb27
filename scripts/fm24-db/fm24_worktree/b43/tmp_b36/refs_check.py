"""Membership test: are basic +10 / +14 values present in table_24 (team) / table_3 (club) / table_21 (stadium)?"""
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
sets={}
for tab in ('table_24.dat','table_3.dat','table_21.dat','table_10.dat'):
    raw=raw_of(tab)
    s=set()
    for sh in range(4):
        n=(len(raw)-sh)//4
        v=np.frombuffer(raw[sh:sh+n*4],dtype='<u4')
        u=np.unique(v)
        s.update(int(x) for x in u if 0<x<2_100_000_000)
    sets[tab]=s
    print(tab,'distinct u32',len(s))
vals={'Miami_team':63234,'Miami_club':72052048,'Bayern':800,'Real':1495,'PSG':763,'ManCity':589,'Liverpool':586,
      'Spain_nat':796,'Argentina_nat':1649,'Barca_club':1708,'ManUtd_club':680,'Juventus':1139}
for k,v in vals.items():
    print(f'{k:14s} {v:10d} t24={v in sets["table_24.dat"]} t3={v in sets["table_3.dat"]} t21={v in sets["table_21.dat"]} t10={v in sets["table_10.dat"]}')
pickle.dump({k:sorted(v)[:2_000_000] for k,v in sets.items()}, open(r'D:/tmp/fm24-wtb36/tmp_b36/table_sets.pkl','wb'))
