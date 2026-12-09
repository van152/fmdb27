import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
bb=np.frombuffer(b,dtype=np.uint8)
u=(bb[:n-3].astype(np.uint32)|(bb[1:n-2].astype(np.uint32)<<8)
   |(bb[2:n-1].astype(np.uint32)<<16)|(bb[3:].astype(np.uint32)<<24))
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
ends=chain+13
def row(k):
    return b[int(starts[k]):int(ends[k])]
def dump(k):
    s=int(starts[k]); e=int(ends[k])
    print('--- row %d  start=%d body=%d L=%d'%(k,s,body[k],e-s))
    for i in range(s,e,16):
        ch=b[i:i+16]
        print('  %+4d %-47s %s'%(i-s,ch.hex(' '),''.join(chr(c) if 32<=c<127 else '.' for c in ch)))
    print('  TRAILER @body+%d: rdui=%d duni=%d/%d marker=%d'%(body[k],
        u[s+body[k]],u[s+body[k]+4],u[s+body[k]+8],bb[s+body[k]+12]))
if __name__=='__main__':
    import sys
    for k in [0,1,6,55,59,654,1054,24966]:
        dump(k); print()
