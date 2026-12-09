import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
print('body hist', collections.Counter(body.tolist()).most_common(6))
sel=np.flatnonzero(body==73)
print('n body==73:',len(sel))
sub=np.zeros((len(sel),73),dtype=np.uint8)
for i,k in enumerate(sel):
    s=int(starts[k]); sub[i]=np.frombuffer(b[s:s+73],dtype=np.uint8)
np.save('scratch/t05/team_comp/_sub73.npy',sub)
for d in range(73):
    col=sub[:,d]
    vals,cnts=np.unique(col,return_counts=True)
    top=int(np.argmax(cnts))
    print('%3d distinct=%-4d top=%3d x%d'%(d,len(vals),int(vals[top]),int(cnts[top])))
