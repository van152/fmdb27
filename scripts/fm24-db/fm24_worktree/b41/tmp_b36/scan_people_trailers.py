import numpy as np, collections, struct
p=r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin'
d=open(p,'rb').read()
res=[]
for sh in range(4):
    n=(len(d)-sh)//4
    v=np.frombuffer(d[sh:sh+n*4],dtype='<u4')
    m=n-2
    mask=(v[1:m+1]==v[2:m+2])&(v[1:m+1]>0)&(v[1:m+1]<2_100_000_000)&(v[:m]<700000)
    idx=np.nonzero(mask)[0]
    for i in idx:
        res.append((int(i*4+sh), int(v[i]), int(v[i+1])))
res.sort()
print('triples',len(res))
print('first',res[:5])
print('last',res[-3:])
ords=np.array([r[1] for r in res])
print('ord max',ords.max(),'n unique',len(np.unique(ords)))
gaps=np.diff([r[0] for r in res])
print('gap top',collections.Counter(gaps.tolist()).most_common(10))
np.save(r'D:/tmp/fm24-wtb36/tmp_b36/people_trailers.npy', np.array(res,dtype=np.int64))
