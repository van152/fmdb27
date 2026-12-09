import numpy as np, json, struct, pickle
# Build: name -> pid by scanning people_db slices for the trailer pattern
# trailer = <u32 ordinal><u32 pid><u32 pid>  where ordinal is in basic ordinal range
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
basic_by_pid={int(w[3]):int(w[2]) for w in W}
p=r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin'
d=open(p,'rb').read()

# Candidate trailers in people_db: (ordinal, pid) with pid in basic_by_pid and ordinal == basic_by_pid[pid]
res=[]
for sh in range(4):
    n=(len(d)-sh)//4
    v=np.frombuffer(d[sh:sh+n*4],dtype='<u4')
    m=n-2
    mask=(v[1:m+1]==v[2:m+2])&(v[1:m+1]>0)&(v[1:m+1]<2_100_000_000)
    idx=np.nonzero(mask)[0]
    for i in idx:
        pid=int(v[i+1]); ordv=int(v[i])
        if basic_by_pid.get(pid)==ordv:
            res.append((int(i*4+sh), ordv, pid))
res.sort()
print('strict trailer matches',len(res))
import collections
c=collections.Counter(r[2] for r in res)
print('distinct pids',len(c),'dups',sum(1 for v in c.values() if v>1))
np.save(r'D:/tmp/fm24-wtb36/tmp_b36/people_strict.npy', np.array(res,dtype=np.int64))
