import numpy as np, collections, pickle
d=open(r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin','rb').read()
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
D=np.frombuffer(d,dtype=np.uint8)
S=W[(W[:,1]-W[:,0]==83)][:,0].astype(np.int64)
A=D[S[:,None]+np.arange(83)[None,:]].astype(np.int32)
# bytes 34,35,36 as u16/u32 combos
print('34 u8:'); print(np.bincount(A[:,34]).nonzero()[0][:30], np.bincount(A[:,34])[:30])
v34=A[:,34]|(A[:,35]<<8)
print('34u16 pct', np.percentile(v34,[1,25,50,75,99]))
print('35 u8 uniq',len(np.unique(A[:,35])), 'range',A[:,35].min(),A[:,35].max())
v36=A[:,36]|(A[:,37]<<8)|(A[:,40]<<8)
print('36/37/40 sample', A[:5,[36,37,38,39,40,41]])
# show rows for stars
for nm in ['Lionel Andrés Messi Cuccittini','Erling Braut Haaland','Kylian Mbappé Lottin','Manuel Peter Neuer','Thibaut Nicolas Marc Courtois','Andrés Iniesta Luján']:
    pass
