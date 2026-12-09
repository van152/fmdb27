import numpy as np
np.set_printoptions(linewidth=200)
c1=np.load('cls1.npy'); c2=np.load('cls2.npy'); c3=np.load('cls3.npy'); c4=np.load('cls4.npy'); c5=np.load('cls5.npy')
def u32(a,i): return a[:,i:i+4].copy().view('<u4').ravel()
def u16(a,i): return a[:,i:i+2].copy().view('<u2').ravel()

for name,a in [('2',c2)]:
    print('==== class',name)
    for i in range(2,70):
        col=a[:,i]
        u,cnt=np.unique(col,return_counts=True)
        s=f'+{i:2d} n={len(u):4d} min={col.min():3d} max={col.max():3d}'
        top=u[np.argsort(cnt)[-5:]][::-1]; tc=np.sort(cnt)[-5:][::-1]
        s+=f' top={" ".join(f"{int(t)}x{int(c)}" for t,c in zip(top,tc))}'
        print(s)
    print('--- u32 slots')
    for i in [2,6,10,14,18,22,26,30,34,38,42,50,54,58,60,63]:
        v=u32(a,i)
        print(f'u32@{i}: uniq={len(np.unique(v))} min={v.min()} max={v.max()} null={int((v==0xffffffff).sum())} zero={int((v==0).sum())}')
