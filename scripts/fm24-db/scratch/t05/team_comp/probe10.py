import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain.npy')
starts=chain-17
ends=np.append(starts[1:], n-8)
L=(ends-starts).astype(np.int64)
idx=np.flatnonzero(L==86)
print('L==86 count',len(idx),'first idx',idx[:10])
for k in idx[:6]:
    s=int(starts[k]); e=int(ends[k])
    print('--- row',int(k),'start',s,'L',e-s)
    for i in range(s,s+40,16):
        ch=b[i:i+16]; print('  %+4d %-47s %s'%(i-s,ch.hex(' '),''.join(chr(c) if 32<=c<127 else '.' for c in ch)))
    for i in range(s+40,e,16):
        ch=b[i:i+16]; print('  %+4d %-47s %s'%(i-s,ch.hex(' '),''.join(chr(c) if 32<=c<127 else '.' for c in ch)))
