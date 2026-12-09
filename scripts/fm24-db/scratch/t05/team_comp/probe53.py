import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
ok=(body-73)%4==0
N=np.where(ok,(body-73)//4,-1)
print('rows with (body-73)%4==0:',int(ok.sum()),'/',cnt)
print('N hist:',collections.Counter(N[N>=0].tolist()).most_common(10))
print('u8@33 == N ?', float((bb[starts+33].astype(np.int64)[N>=0]==N[N>=0]).mean()))
m=(N>=0)
eq=(bb[starts+33].astype(np.int64)[m]==N[m])
print('exact count-byte match:',int(eq.sum()),'/',int(m.sum()))
# verify array ascending at +34
def asc(k,Nk):
    s=int(starts[k]); prev=None; cnt2=0
    for j in range(Nk):
        v=u32(s+34+4*j)
        if prev is not None and v<=prev: return cnt2
        prev=v; cnt2+=1
    return cnt2
sample=np.flatnonzero(m&(N>0))[:1500]
full=0; partial=0
for k in sample:
    a=asc(int(k),int(N[k]))
    if a==N[k]: full+=1
    elif a>0: partial+=1
print('array fully ascending at +34: %d/%d (partial %d)'%(full,len(sample),partial))
np.save('scratch/t05/team_comp/_N.npy',N)
