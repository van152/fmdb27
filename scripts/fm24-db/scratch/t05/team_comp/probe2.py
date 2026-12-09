import numpy as np
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
u=(np.frombuffer(b[:n-3],dtype=np.uint8).astype(np.uint32)
 |(np.frombuffer(b[1:n-2],dtype=np.uint8).astype(np.uint32)<<8)
 |(np.frombuffer(b[2:n-1],dtype=np.uint8).astype(np.uint32)<<16)
 |(np.frombuffer(b[3:],dtype=np.uint8).astype(np.uint32)<<24))
N=len(u)
# A repeated twice at slots (p, p+1) with A large
A=u[4:-4]; B=u[5:-3]
m=(A==B)&(u[4:-4]>0x01000000)
p=np.flatnonzero(m)+4
print('repeated-pair slots:',len(p))
gaps=np.diff(p)
import collections
print('gap hist top15',collections.Counter(gaps.tolist()).most_common(15))
print('min/max gap',gaps.min(),gaps.max())
# X = slot before
X=u[p-4]
print('X < 84507 count', (X<84507).sum(), 'of', len(p))
# show some
for i in range(0,6):
    print('p',p[i],'X',X[i],'A',hex(int(u[p[i]])))
# ordinal estimate
print()
print('offset/ordinal checks: pick every 5000th')
for k in range(0,len(p),max(1,len(p)//12)):
    print('p',int(p[k]),'X',int(X[k]),'A',int(u[p[k]]))
