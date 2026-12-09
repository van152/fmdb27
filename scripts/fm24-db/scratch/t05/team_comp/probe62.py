import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
canon=(body-73)%4==0
m=canon
print('=== u8 slots: legality for nation(<251, FF=255) / continent(<8) ===')
best=[]
for off in range(0,73):
    ok=body>off
    sel=ok&m
    v=bb[(starts+off)[sel]]
    nz=v[v!=255]
    if len(nz)==0: continue
    f251=float((nz<251).mean()); f8=float((nz<8).mean())
    ff=float((v==255).mean()); z=float((v==0).mean())
    if f251>0.999 or f8>0.999:
        print('u8 @%2d n=%d f<251=%.4f f<8=%.4f FF=%.3f zero=%.3f dist=%d'%(off,len(v),f251,f8,ff,z,len(set(v.tolist()))))
print()
print('=== u16 slots: legality region(<2488) / nation(<251) ===')
for off in range(0,72):
    sel=(body>off+1)&m
    base=(starts+off)[sel]
    v=(bb[base].astype(np.int64)|(bb[base+1].astype(np.int64)<<8))
    nz=v[v!=0xFFFF]
    if len(nz)==0: continue
    f2488=float((nz<2488).mean()); f251=float((nz<251).mean())
    ff=float((v==0xFFFF).mean())
    if f2488>0.999 or f251>0.999:
        print('u16 @%2d n=%d f<2488=%.4f f<251=%.4f FF=%.3f dist=%d'%(off,len(v),f2488,f251,ff,len(set(v.tolist()))))
