import numpy as np, collections, struct
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
pids=np.array([int(x[3]) for x in W],dtype=np.uint32)
# people_db pid pair scan
p=r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin'
d=open(p,'rb').read()
hits={}
for sh in range(4):
    n=(len(d)-sh)//4
    v=np.frombuffer(d[sh:sh+n*4],dtype='<u4')
    m=n-1
    mask=v[:m]==v[1:m+1]
    idx=np.nonzero(mask)[0]
    sel=v[idx]
    keep=np.isin(sel,pids)
    for j in np.nonzero(keep)[0]:
        hits.setdefault(int(sel[j]),[]).append(int(idx[j])*4+sh)
print('distinct pids found in people_db:',len(hits))
print('total pair positions:',sum(len(v) for v in hits.values()))
import collections
c=collections.Counter(len(v) for v in hits.values())
print('occurrences per pid',c.most_common(6))
np.save(r'D:/tmp/fm24-wtb36/tmp_b36/people_pid_hits.npy', np.array(sorted(hits.items()),dtype=object), allow_pickle=True)
