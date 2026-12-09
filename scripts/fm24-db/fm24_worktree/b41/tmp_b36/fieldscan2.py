import numpy as np, collections
p=r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin'
raw=open(p,'rb').read()
d=np.frombuffer(raw,dtype=np.uint8)
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
S=W[(W[:,1]-W[:,0]==83)][:,0].astype(np.int64)
A=d[S[:,None]+np.arange(83)[None,:]]
# print column value distributions summary
for c in range(83):
    col=A[:,c]
    u,cnt=np.unique(col,return_counts=True)
    print(c, 'nuniq',len(u), 'top', [(int(a),int(b)) for a,b in sorted(zip(cnt,u))[-4:]][::-1])
