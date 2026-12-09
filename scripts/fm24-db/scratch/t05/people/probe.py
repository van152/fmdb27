import numpy as np, collections
c={k:np.load(f'cls{k}.npy') for k in (1,2,3,4,5)}
a=c[2]
def u16(x,o): return x[:,o:o+2].copy().view('<u2').ravel().astype(np.int64)
def u32(x,o): return x[:,o:o+4].copy().view('<u4').ravel().astype(np.int64)
print('== ro54 PCJO class2 distribution ==')
v=a[:,54]; u,n=np.unique(v,return_counts=True)
print(sorted(zip(u.tolist(),n.tolist()),key=lambda t:-t[1])[:20])
print('== ro54 vs Ptyp==2 / class1 ==')
for k in (1,2,3):
    v=c[k][:,54]; u,n=np.unique(v,return_counts=True)
    print('cls',k, sorted(zip(u.tolist(),n.tolist()),key=lambda t:-t[1])[:12])
print()
print('== ro61 (obj+0x66) class2 ==')
v=a[:,61]; u,n=np.unique(v,return_counts=True); print(list(zip(u.tolist(),n.tolist())))
print('== ro61 x ro54 cross ==')
tab=collections.Counter(zip(a[:,61].tolist(), a[:,54].tolist()))
for k,n in sorted(tab.items(), key=lambda t:-t[1])[:20]: print('  ',k,n)
print()
print('== ro38 (Pcww) class2 ==')
v=u32(a,38); print('uniq',len(np.unique(v)),'null(0xFFFFFFFF)',int((v==0xFFFFFFFF).sum()),'zero',int((v==0).sum()))
nz=v[v!=0xFFFFFFFF]
print('nonzero min',nz.min(),'max',nz.max())
print('hist by magnitude:',[int((nz<10**i).sum()) for i in range(1,8)])
print()
print('== ro34 (Pdva) class2 div tests ==')
v=u32(a,34)
for d in (1,1000,10000,25,2500,100):
    print(f'  div{d}: {100*float((v%d==0).mean()):.2f}%')
print('  top values:', np.unique(v)[-6:].tolist())
