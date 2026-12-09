import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
c16=bb[starts+33].astype(np.int64)|(bb[starts+34].astype(np.int64)<<8)
sel=np.flatnonzero((body==73+4*c16)&(c16==0))
print('canonical with count 0 (=73B body):',len(sel))
sub=np.zeros((len(sel),73),dtype=np.uint8)
for i,k in enumerate(sel):
    s=int(starts[k]); sub[i]=np.frombuffer(b[s:s+73],dtype=np.uint8)
np.save('scratch/t05/team_comp/_canon73.npy',sub)
# find columns that are constant
const=[d for d in range(73) if sub[:,d].min()==sub[:,d].max()]
print('constant columns:',const)
print()
for d in range(73):
    col=sub[:,d]
    vals,cnts=np.unique(col,return_counts=True)
    t=int(np.argmax(cnts))
    print('%2d dist=%-3d top=%3d x%-6d %s'%(d,len(vals),int(vals[t]),int(cnts[t]),'CONST' if len(vals)==1 else ''))
