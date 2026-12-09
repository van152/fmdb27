import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
canon=(body-73)%4==0
def I(off):
    base=starts+off
    v=(bb[base].astype(np.uint64)|(bb[base+1].astype(np.uint64)<<8)
       |(bb[base+2].astype(np.uint64)<<16)|(bb[base+3].astype(np.uint64)<<24))
    s=v.astype(np.int64); s=np.where(s>0x7FFFFFFF,s-0x100000000,s)
    return s
# cash candidates: int32 with |v| < 2e9 and many distinct values, few FF
print('%-4s %-8s %-9s %-9s %s'%('off','distinct','|v|>1e9','FF-frac','min/max'))
for off in range(0,60):
    v=I(off); m=canon
    vc=v[m]
    ff=float((vc==-1).mean())
    big=float((np.abs(vc)>1_000_000_000).mean())
    print('%-4d %-8d %-9.3f %-9.3f %d / %d'%(off,len(set(vc.tolist())),big,ff,int(vc.min()),int(vc.max())))
