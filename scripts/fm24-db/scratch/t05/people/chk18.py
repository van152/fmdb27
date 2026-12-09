import numpy as np
c1=np.load('cls1.npy'); c2=np.load('cls2.npy'); c3=np.load('cls3.npy')
for k,a in (('1',c1),('2',c2),('3',c3)):
    print('class',k)
    for i in range(17,35):
        u=np.unique(a[:,i])
        print(f'  +{i} n={len(u)} ', u[:6].tolist())
