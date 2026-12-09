import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
N=(body-73)//4
ok=(body-73)%4==0
print('=== TAIL profile (offsets from body end, u32 read backwards) ===')
LIM={'stad':48413,'city':56293,'comp':7047,'nation':251,'team':84507,'region':2488}
for d in range(4,40):
    m=body>=d+0
    base=(chain-d)[m]
    v=(bb[base].astype(np.uint64)|(bb[base+1].astype(np.uint64)<<8)
       |(bb[base+2].astype(np.uint64)<<16)|(bb[base+3].astype(np.uint64)<<24))
    i32=v.astype(np.int64); i32=np.where(i32>0x7FFFFFFF,i32-0x100000000,i32)
    ff=float((v==0xFFFFFFFF).mean()); z=float((v==0).mean())
    neg=float((i32<0).mean())
    best=''
    for nm,lim in LIM.items():
        f=float(((v<lim)|(v==0xFFFFFFFF)).mean())
        if f>0.995: best+=' %s=%.4f'%(nm,f)
    print('end-%2d max=%-10d ff=%.3f z=%.3f neg=%.3f%s'%(d,int(v.max()),ff,z,neg,best))
