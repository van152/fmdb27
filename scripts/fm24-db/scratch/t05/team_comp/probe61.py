import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
canon=(body-73)%4==0
def U(off):
    base=starts+off
    return (bb[base].astype(np.uint64)|(bb[base+1].astype(np.uint64)<<8)
            |(bb[base+2].astype(np.uint64)<<16)|(bb[base+3].astype(np.uint64)<<24))
print('%-4s %-7s %-7s %-7s %-7s %-7s %-7s'%('off','<251','<7047','<48413','<56293','FF','distinct'))
best=[]
for off in range(0,60):
    m=canon
    v=U(off)[m]
    nz=v[v!=0xFFFFFFFF]
    r={}
    for lim in (251,7047,48413,56293,84507):
        r[lim]=float((nz<lim).mean()) if len(nz) else 1.0
    ff=float((v==0xFFFFFFFF).mean())
    print('%-4d %-7.3f %-7.3f %-7.3f %-7.3f %-7.3f %-7d'%(off,r[251],r[7047],r[48413],r[56293],ff,len(set(v.tolist()))))
