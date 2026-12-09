import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain.npy')
starts=chain-17
ends=np.append(starts[1:], n-8)
L=(ends-starts).astype(np.int64)
print('L==43 rows:',int((L==43).sum()))
for kk in np.flatnonzero(L==43)[:3]:
    s=int(starts[kk]); e=int(ends[kk])
    print('--- row',int(kk),'start',s,'L',e-s)
    for i in range(s,e,16):
        ch=b[i:i+16]; print('  %+4d %-47s %s'%(i-s,ch.hex(' '),''.join(chr(c) if 32<=c<127 else '.' for c in ch)))
print()
print('=== last 24 bytes of 12 random rows')
idx=np.linspace(0,84506,12).astype(int)
for kk in idx:
    s=int(starts[kk]); e=int(ends[kk])
    print('%6d L=%3d tail: %-71s |%s|'%(kk,e-s,b[e-24:e].hex(' '),''.join(chr(c) if 32<=c<127 else '.' for c in b[e-24:e])))
print()
print('=== last 16 bytes = marker stats')
c=collections.Counter(b[ends-1].tobytes())
print('last byte hist',c.most_common(8))
