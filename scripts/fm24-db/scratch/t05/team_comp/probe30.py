import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
print('HEAD profile from row start:')
for d in range(0,40):
    ok=body>d
    col=bb[(starts+d)[ok]]
    vals,cnts=np.unique(col,return_counts=True)
    t=int(np.argmax(cnts))
    print('%3d cover=%5d distinct=%4d top=%3d x%d'%(d,int(ok.sum()),len(vals),int(vals[t]),int(cnts[t])))
