import numpy as np
c1=np.load('cls1.npy'); c2=np.load('cls2.npy'); c3=np.load('cls3.npy')
a=np.concatenate([c1,c2,c3])
o=a[:,71:75].copy().view('<u4').ravel()
print('uniq',len(np.unique(o)),'min',o.min(),'max',o.max())
print('is permutation of 0..n-1:', sorted(o.tolist())[:3], sorted(o.tolist())[-3:])
import collections
print('dup count', len(o)-len(np.unique(o)))
d=a[:,75:79].copy().view('<u4').ravel()
print('duni uniq', len(np.unique(d)))
# print annotated rows for each class
for cls,arr in (('1',c1),('2',c2)):
    print('===== class',cls)
    for i in range(3):
        r=arr[i]
        print('  raw:',' '.join(f'{b:02x}' for b in r))
        print('  idx:',' '.join(f'{j:2d}' for j in range(len(r))))
    # u16 map after 52
    for i in (52,54,56,58):
        v=arr[:,i:i+2].copy().view('<u2').ravel()
        print(f'   u16@{i}: uniq={len(np.unique(v))} min={v.min()} max={v.max()} top={np.unique(v,return_counts=True)[0][np.argsort(np.unique(v,return_counts=True)[1])[::-1][:5]].tolist()}')
