import numpy as np, collections
np.set_printoptions(linewidth=220)
c1=np.load('cls1.npy'); c2=np.load('cls2.npy'); c3=np.load('cls3.npy'); c4=np.load('cls4.npy'); c5=np.load('cls5.npy')
a=np.concatenate([c1,c2,c3])
def u32(a,i): return a[:,i:i+4].copy().view('<u4').ravel().astype(np.uint64)
# ordinal check
o=u32(a,71); d1=u32(a,75); d2=u32(a,79)
print('ordinal set == 0..658010:', len(np.unique(o))==658011 and o.min()==0 and o.max()==658010)
print('duni uniq', len(np.unique(d1)), 'duni==dup', int((d1==d2).sum()))
# delta between paired u32 slots
for x,y in [(2,6),(10,14),(18,22),(26,30)]:
    A=u32(a,x); B=u32(a,y)
    m=(A!=0xffffffff)&(B!=0xffffffff)
    d=(B[m].astype(np.int64)-A[m].astype(np.int64))
    u,c=np.unique(d,return_counts=True)
    print(f'delta {y}-{x}: pairs={m.sum()} uniq={len(u)} top={list(zip(u[np.argsort(c)[::-1][:6]].tolist(),np.sort(c)[::-1][:6].tolist()))}')
    print('   A nulls', int((A==0xffffffff).sum()), 'B nulls', int((B==0xffffffff).sum()), 'Amax', A[A!=0xffffffff].max(), 'Bmax', B[B!=0xffffffff].max())
