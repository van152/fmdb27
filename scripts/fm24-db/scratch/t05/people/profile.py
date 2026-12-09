import sys, struct, json
import numpy as np
c1=np.load('cls1.npy'); c2=np.load('cls2.npy'); c3=np.load('cls3.npy'); c4=np.load('cls4.npy'); c5=np.load('cls5.npy')
for name,a in [('1',c1),('2',c2),('3',c3),('4',c4),('5',c5)]:
    print('==== class',name,a.shape)
    n=a.shape[1]
    # ordinal at 71 for 83-byte rows
    if a.shape[1]==83:
        o=a[:,71:75].copy().view('<u4').ravel()
        d1=a[:,75:79].copy().view('<u4').ravel(); d2=a[:,79:83].copy().view('<u4').ravel()
        print('  ordinal==index', int((o==np.arange(len(a))).sum()), '/', len(a))
        print('  duni==duni', int((d1==d2).sum()))
        print('  col70 always0', int((a[:,70]==0).sum()))
        print('  col63..70 distinct', [int(len(np.unique(a[:,i]))) for i in range(63,71)])
    for i in range(n-12 if a.shape[1]==83 else n):
        col=a[:,i]
        u=np.unique(col)
        if len(u)<=1:
            print(f'  +{i:2d} const {u[0] if len(u) else None}')
        else:
            print(f'  +{i:2d} n={len(u):6d} min={col.min():3d} max={col.max():3d} top={np.bincount(col).argsort()[-4:][::-1].tolist()}')
