import numpy as np, collections
p=r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin'
raw=open(p,'rb').read()
d=np.frombuffer(raw,dtype=np.uint8)
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
sel=(W[:,1]-W[:,0]==83)
S=W[sel][:,0].astype(np.int64)
print('83B records',len(S))
A=d[S[:,None]+np.arange(83)[None,:]]
print('A',A.shape)
for c in range(0,81):
    v=(A[:,c].astype(np.uint32)|(A[:,c+1].astype(np.uint32)<<8))
    med=int(np.median(v)); f=((v>=140)&(v<=230)).mean()
    if f>0.8 and med>120: print(f'u16@{c}: med={med} min={int(v.min())} max={int(v.max())} frac140-230={f:.3f}')
