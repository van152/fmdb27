import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
N=(body-73)//4
idx=np.flatnonzero((body==73)&(N==0))
sub=np.stack([np.frombuffer(b[int(starts[k]):int(starts[k])+73],dtype=np.uint8) for k in idx])
print('body=73 subset:',len(sub))
# varying columns
vary=[d for d in range(73) if sub[:,d].min()!=sub[:,d].max()]
print('varying cols:',vary)
print()
for d in (1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,29,30,31,32,44,56,57,59,60):
    c=sub[:,d]; v,cn=np.unique(c,return_counts=True)
    order=np.argsort(-cn)[:4]
    print('%2d n=%-5d : %s'%(d,len(v),' | '.join('%d x%d'%(int(v[i]),int(cn[i])) for i in order)))
