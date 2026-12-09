import numpy as np, collections
np.set_printoptions(linewidth=220)
c1=np.load('cls1.npy'); c2=np.load('cls2.npy'); c3=np.load('cls3.npy'); c4=np.load('cls4.npy'); c5=np.load('cls5.npy')
def u32(a,i): return a[:,i:i+4].copy().view('<u4').ravel().astype(np.uint64)
def u16(a,i): return a[:,i:i+2].copy().view('<u2').ravel().astype(np.int64)

def show(v,label,n=12):
    u,c=np.unique(v,return_counts=True)
    o=np.argsort(c)[::-1][:n]
    print(f'{label}: uniq={len(u)} min={v.min()} max={v.max()} nullFF={int((v==0xffffffff).sum())} zero={int((v==0).sum())}')
    print('   top:', ' '.join(f'{int(u[i])}x{int(c[i])}' for i in o))

for name,a in [('1',c1),('2',c2),('3',c3)]:
    print('########## class',name, a.shape[0])
    for i in (34,38,63,67):
        show(u32(a,i),f'u32@{i}')
    for i in range(42,60,2):
        show(u16(a,i),f'u16@{i}')
    for i in (60,61,62):
        show(a[:,i].astype(np.int64),f'u8@{i}')
