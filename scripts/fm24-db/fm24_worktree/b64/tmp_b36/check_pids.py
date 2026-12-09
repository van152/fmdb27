import numpy as np, sys, collections
sys.path.insert(0, r'D:/tmp/fm24/scripts')
import modding_hist_dt as H
from pathlib import Path
vdir=Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')
pl=H._load_index(vdir/'pl_hist_index.dat'); npl=H._load_index(vdir/'non_pl_hist_index.dat')
plids=set(p for p,_ in pl); nplids=set(p for p,_ in npl)
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
pids=[int(x[3]) for x in W]
print('n',len(pids),'in pl',sum(1 for p in pids if p in plids),'in npl',sum(1 for p in pids if p in nplids))
print('neither',sum(1 for p in pids if p not in plids and p not in nplids))
print('sample pids',pids[:6],pids[-4:])
print('sample plids',sorted(plids)[:6], 'npl',sorted(nplids)[:6])
