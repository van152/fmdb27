import sys, numpy as np, collections, struct, json
sys.path.insert(0, r'D:/tmp/fm24/scripts')
import modding_hist_dt as H
from pathlib import Path
vdir=Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')
ids=np.array(sorted(set(p for p,_ in H._load_index(vdir/'pl_hist_index.dat'))|set(p for p,_ in H._load_index(vdir/'non_pl_hist_index.dat'))),dtype=np.uint32)
p=r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin'
d=open(p,'rb').read()
n=len(d)//4
u=np.frombuffer(d[:n*4],dtype='<u4')
m=n-2
mask=(u[1:m+1]==u[2:m+2])&np.isin(u[1:m+1],ids)
idx=np.nonzero(mask)[0]
firstpos=((idx+1)*4).tolist()
pids=u[idx+1].tolist()
ords=u[idx].tolist()
# build record boundaries
recs=[]
prev=5
for pos,ordv,pid in zip(firstpos,ords,pids):
    end=pos+8
    recs.append((prev,end,ordv,pid))
    prev=end
print('records',len(recs))
lens=np.array([e-s for s,e,_,_ in recs])
print('len top',collections.Counter(lens.tolist()).most_common(8))
# save index for reuse
np.save(r'D:/tmp/fm24-wtb36/tmp_b36/rec_bounds.npy', np.array([[s,e] for s,e,_,_ in recs]))
np.save(r'D:/tmp/fm24-wtb36/tmp_b36/rec_pids.npy', np.array(pids,dtype=np.uint64))
np.save(r'D:/tmp/fm24-wtb36/tmp_b36/rec_ords.npy', np.array(ords,dtype=np.uint64))

byname={'Messi':7458500,'Busquets':1510566,'Alba':67052513,'CR7':735216}
import bisect
pid2idx={}
for i,(s,e,o,pid) in enumerate(recs):
    pid2idx.setdefault(pid,[]).append(i)
for nm,pid in byname.items():
    for i in pid2idx.get(pid,[])[:2]:
        s,e,o,_=recs[i]
        L=e-s
        print(f'== {nm} pid={pid} rec#{i} off={s} len={L} ord={o}')
        print('   ',d[s:e].hex(' '))
