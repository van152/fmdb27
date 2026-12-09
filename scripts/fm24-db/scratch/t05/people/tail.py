import numpy as np
c1=np.load('cls1.npy'); c2=np.load('cls2.npy'); c3=np.load('cls3.npy')
a=np.concatenate([c1,c2,c3]); n=len(a)
t0=a[:,71:75].copy().view('<u4').ravel().astype(np.int64)
d1=a[:,75:79].copy().view('<u4').ravel().astype(np.int64)
d2=a[:,79:83].copy().view('<u4').ravel().astype(np.int64)
print('t0==d1',int((t0==d1).sum()),'n',n)
print('t0 uniq',len(np.unique(t0)),'d1 uniq',len(np.unique(d1)))
# is t0 = row index? check first/last per class boundaries
idx=np.arange(n)
print('t0==idx', int((t0==idx).sum()))
# maybe t0 is global ordering rank: sort? 
order=np.argsort(t0)
print('t0 sorted == 0..n-1 slope?', t0[order][:5], t0[order][-5:])
# duplicates of duni: how many duni appear twice
u,cnt=np.unique(d1,return_counts=True)
print('duni appearing >1:', int((cnt>1).sum()), 'max count', cnt.max())
for v in u[cnt>1][:5]:
    m=np.flatnonzero(d1==v)
    print(' duni',v,'rows',m,'classes',a[m,1])
