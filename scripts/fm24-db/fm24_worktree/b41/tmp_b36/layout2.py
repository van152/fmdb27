import numpy as np, collections
d=open(r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin','rb').read()
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
S=W[(W[:,1]-W[:,0]==83)][:,0].astype(np.int64)
D=np.frombuffer(d,dtype=np.uint8)
A=D[S[:,None]+np.arange(83)[None,:]]
runlen=np.where((A[:,26]==255),16,np.where((A[:,18]==255),8,0))
print(collections.Counter(runlen.tolist()))
# For run=8: 18..25 are ff, 26.. maybe not. For run=16: 18..33 ff.
# check col 34.. area
for start in (34,):
    print('cols 34..52 stats')
    for c in range(34,53):
        col=A[:,c]
        print(c,'uniq',len(np.unique(col)),'median',int(np.median(col)),'max',int(col.max()))
