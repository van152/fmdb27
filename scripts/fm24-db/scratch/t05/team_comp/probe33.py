import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u16(base,off): return bb[base+off].astype(np.int64)|(bb[base+off+1].astype(np.int64)<<8)
c=u16(starts,33)
res=body-73-4*c
print('body-73-4*u16@33 hist',collections.Counter(res.tolist()).most_common(8))
print('exact',float((res==0).mean()))
bad=np.flatnonzero(res!=0)
print('mismatch rows:',len(bad),bad[:20])
# for mismatches, inspect
for k in bad[:6]:
    s=int(starts[k]); bd=int(body[k])
    print('row',int(k),'body',bd,'c16@33',int(c[k]),'expect',73+4*int(c[k]))
    for i in range(s,s+min(bd,120),16):
        ch=b[i:i+16]; print('   %+4d %-47s %s'%(i-s,ch.hex(' '),''.join(chr(x) if 32<=x<127 else '.' for x in ch)))
