import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
N=(body-73)//4
canon=(body-73)%4==0
print('=== HEAD u32 slots (canonical rows only, offsets 0..56) ===')
for off in range(0,57):
    m=canon
    base=(starts+off)[m]
    v=(bb[base].astype(np.uint64)|(bb[base+1].astype(np.uint64)<<8)
       |(bb[base+2].astype(np.uint64)<<16)|(bb[base+3].astype(np.uint64)<<24))
    vals,cnts=np.unique(v,return_counts=True)
    top=np.argsort(-cnts)[:3]
    ff=float((v==0xFFFFFFFF).mean()); z=float((v==0).mean())
    print('%2d: dist=%-6d ff=%.3f z=%.3f  %s'%(off,len(vals),ff,z,' | '.join('%d x%d'%(int(vals[i]),int(cnts[i])) for i in top)))
