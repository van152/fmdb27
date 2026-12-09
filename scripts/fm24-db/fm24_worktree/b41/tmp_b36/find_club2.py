import numpy as np, pickle, collections
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
oracle=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_oracle.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin','rb').read()
sel=(W[:,1]-W[:,0]==83)
S=W[sel]
s_all=S[:,0].astype(np.int64); pid_all=S[:,3].astype(np.int64)
A=np.frombuffer(d,dtype=np.uint8)
club14=np.zeros(len(S),dtype=np.uint64)
for i,s in enumerate(s_all):
    club14[i]=int.from_bytes(d[s+14:s+18],'little')
o=np.zeros(len(S),dtype=np.uint64)
have=np.zeros(len(S),dtype=bool)
for i,pid in enumerate(pid_all):
    oc=oracle.get(int(pid))
    if oc: o[i]=oc['club']; have[i]=True
m=have&(club14==o)
print('recs',len(S),'with oracle',have.sum(),'match@14',m.sum(), f'{m.sum()/have.sum():.4f}')
# what fraction of all (incl no oracle) have nonzero club at 14?
print('club14 nonzero',(club14>0).mean())
# for those matching: check whether the "last season" club is truly current; also compare for mismatches
mm=np.nonzero(have&(club14!=o))[0][:10]
for i in mm:
    print('mismatch pid',pid_all[i],'basic14',club14[i],'oracle last',o[i])
