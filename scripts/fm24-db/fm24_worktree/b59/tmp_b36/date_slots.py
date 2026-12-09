"""Door-relative date slots: locate Pcjd (joined) via hist oracle joined_day, per variant."""
import pickle, collections, datetime
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
oracle=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_oracle.pkl','rb'))
full=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_full.pkl','rb'))
# get joined_day per person's last season
import sys
sys.path.insert(0,r'D:/tmp/fm24/scripts')
import modding_hist_dt as H
from pathlib import Path
vdir=Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')
data=H._decompress_all((vdir/'pl_hist_dt.dat').read_bytes())
idx=H._load_index(vdir/'pl_hist_index.dat')
idraw=(vdir/'pl_hist_id.dat').read_bytes()
n=(len(idraw)-8)//8
offs=__import__('numpy').frombuffer(idraw[8:8+n*8],dtype='<u4').reshape(n,2)
pid_of_row=__import__('numpy').zeros(n,dtype=__import__('numpy').uint64)
for pid,r in idx: pid_of_row[r]=pid
join={}
for r in range(n):
    pid=int(pid_of_row[r]); s=int(offs[r,0]); e=int(offs[r,1])
    rows2,_=H.walk_player_chain(data,s,e)
    seasons=[x for x in rows2 if x['season_start']>1900]
    if not seasons: continue
    last=max(seasons,key=lambda x:(x['season_start'],x['season_end']))
    if last['joined_day'] not in (1,255) and last['season_start']>1990:
        join[pid]=(last['season_end'], last['joined_day'])
pickle.dump(join, open(r'D:/tmp/fm24-wtb36/tmp_b36/join_dates.pkl','wb'))
print('persons with joined_day',len(join))
print(list(join.items())[:3])
