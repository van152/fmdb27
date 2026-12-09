import numpy as np, struct
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
N=(body-73)//4
def u32(p): return int(b[p])|int(b[p+1])<<8|int(b[p+2])<<16|int(b[p+3])<<24
def dump(k):
    s=int(starts[k]); bd=int(body[k]); suf=34+4*int(N[k])
    print('=== row %d  start=%d body=%d N=%d suffix_off=%d'%(k,s,bd,int(N[k]),suf))
    for i in range(s,s+bd+13,16):
        tag=''
        if i-s>=bd: tag='TRAILER'
        ch=b[i:min(i+16,s+bd+13)]
        print('  %+4d %-47s %s %s'%(i-s,ch.hex(' '),''.join(chr(c) if 32<=c<127 else '.' for c in ch),tag))
    print('   head u32:',[u32(s+o) for o in (0,4,8,12,16,20,24,28)])
    print('   suffix u32 (+%d):'%suf,[u32(s+suf+o) for o in (0,4,8,12,16,20,24,28,32,35)])
    print('   trailer: rdui=%d duni=%d/%d marker=%d'%(u32(s+bd),u32(s+bd+4),u32(s+bd+8),b[s+bd+12]))
for k in (852,778,855,806): dump(k)
