import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def U_at(base,off):
    p=base+off
    return (bb[p].astype(np.uint32)|(bb[p+1].astype(np.uint32)<<8)
            |(bb[p+2].astype(np.uint32)<<16)|(bb[p+3].astype(np.uint32)<<24))
sel=np.flatnonzero(body==73)
bases=starts[sel]
print('=== equal-u32-pair (duni) offset search inside 73B block, n=%d'%len(sel))
for off in range(0,66):
    a=U_at(bases,off); c=U_at(bases,off+4)
    eq=(a==c)
    print('duni? @%2d equal-frac=%.3f  val0=%d'%(off,float(eq.mean()),int(np.median(a[eq])) if eq.any() else -1))
