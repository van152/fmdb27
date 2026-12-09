import sys, numpy as np, struct, pickle
sys.path.insert(0, r'D:/tmp/fm24/scripts')
import modding_hist_dt as H
from pathlib import Path
vdir=Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')
data=H._decompress_all((vdir/'pl_hist_dt.dat').read_bytes())
idx=H._load_index(vdir/'pl_hist_index.dat')
idraw=(vdir/'pl_hist_id.dat').read_bytes()
n=(len(idraw)-8)//8
offs=np.frombuffer(idraw[8:8+n*8],dtype='<u4').reshape(n,2)
pid_of_row=np.zeros(n,dtype=np.uint64)
for pid,r in idx: pid_of_row[r]=pid
oracle={}; full={}
for r in range(n):
    pid=int(pid_of_row[r]); s=int(offs[r,0]); e=int(offs[r,1])
    rows,_=H.walk_player_chain(data,s,e)
    seasons=[x for x in rows if x['season_start']>1900]
    if seasons:
        last=max(seasons,key=lambda x:(x['season_start'],x['season_end']))
        oracle[pid]=dict(club=last['club_dbid'], club_pair=last['club_duni_pair'],
                         y0=last['season_start'], y1=last['season_end'], rt=last['row_type'],
                         apps=last['apps'], goals=last['goals'], nrows=len(rows))
        full[pid]=[(x['season_start'],x['season_end'],x['club_dbid'],x['row_type']) for x in seasons]
pickle.dump(oracle, open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_oracle.pkl','wb'))
pickle.dump(full, open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_full.pkl','wb'))
print('oracle',len(oracle))
for pid in (7458500,1510566,67052513,735216,17263616,18026122,4206586,2020287,6201102):
    print(pid, oracle.get(pid))
