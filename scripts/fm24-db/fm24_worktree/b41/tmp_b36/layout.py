import numpy as np, collections
d=open(r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin','rb').read()
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
S=W[(W[:,1]-W[:,0]==83)][:,0].astype(np.int64)
D=np.frombuffer(d,dtype=np.uint8)
A=D[S[:,None]+np.arange(83)[None,:]]
# ff run length at 18
run=(A[:,18]==255).astype(np.int32)
for c in range(19,35):
    run=run+((A[:,c]==255)&(np.min(A[:,18:c],axis=1)==255)).astype(np.int32)
print('ff run length histogram (from col18):',collections.Counter(np.minimum(run,20).tolist()).most_common(8))
# variant vs run
for v in (1,2,3):
    m=A[:,1]==v
    print('variant',v,'n',m.sum(),'run hist',collections.Counter(np.minimum(run[m],20).tolist()).most_common(5))
