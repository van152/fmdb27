import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
canon=np.load('scratch/t05/team_comp/_canon.npy')
sel=np.flatnonzero(canon)
sub=np.load('scratch/t05/team_comp/_canon73.npy')  # canon with c16==0
print('canon total',len(sel),'of which c16==0',len(sub))
# where are the ascii strings for these rows? -> none (83068 rows no strings)
# Check u16 @+33 / @+31 / @+30 etc for canonical rows values
for off,wd in [(33,2),(31,2),(30,2),(32,2),(1,2),(2,2),(3,1)]:
    v=bb[starts+off].astype(np.int64)|((bb[starts+off+1].astype(np.int64)<<8) if wd==2 else 0)
    vc=v[canon]
    print('off %d w%d canon: min=%d max=%d distinct=%d'%(off,wd,int(vc.min()),int(vc.max()),len(set(vc.tolist()))))
