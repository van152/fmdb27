import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
# column profile relative to TRAILER start (offset -1 = byte just before rdui)
print('off  cover  distinct  top')
for d in range(1,90):
    ok=body>=d
    base=(chain-d)[ok]
    col=bb[base]
    vals,cnts=np.unique(col,return_counts=True)
    t=int(np.argmax(cnts))
    print('%3d  %5d  %5d  %3d x%d'%(d,int(ok.sum()),len(vals),int(vals[t]),int(cnts[t])))
