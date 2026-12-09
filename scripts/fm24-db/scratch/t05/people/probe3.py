import numpy as np
c={k:np.load(f'cls{k}.npy') for k in (1,2,3,4,5)}
def u32(x,o): return x[:,o:o+4].copy().view('<u4').ravel().astype(np.int64)
def u16(x,o): return x[:,o:o+2].copy().view('<u2').ravel().astype(np.int64)
a1=c[1]
p8=a1[:,63:71]
print('class1 prefix8 raw bytes for value 4096 sample:')
idx=np.flatnonzero(p8.view('<u8').ravel()==4096)[:3]
for i in idx: print('  ',p8[i].tobytes().hex(' '), '| full row:', a1[i].tobytes().hex(' '))
print('class1 prefix8 = 0 sample:')
idx0=np.flatnonzero(p8.view('<u8').ravel()==0)[:2]
for i in idx0: print('  ',p8[i].tobytes().hex(' '))
m1=p8.view('<u8').ravel()==4096
print('=== class1 prefix=4096 rows: %d of %d ==='%(int(m1.sum()),len(a1)))
for o,w,lbl in ((52,2,'Pdob'),(62,1,'PLag'),(54,2,'PCJO'),(60,1,'Piap'),(34,4,'Pdva'),(1,1,'Ptyp')):
    v=u16(a1,o) if w==2 else (u32(a1,o) if w==4 else a1[:,o].astype(np.int64))
    print(f'  {lbl}: set(mean={v[m1].mean():.3f},zero={100*(v[m1]==0).mean():.1f}%) unset(mean={v[~m1].mean():.3f},zero={100*(v[~m1]==0).mean():.1f}%)')
a4=c[4]
print()
print('class4 prefix8 uniq',np.unique(a4[:,14:22].view('<u8').ravel()).tolist())
v=u16(a4,10)
print('=== class4 ro10 u16 uniq',len(np.unique(v)),'min',v.min(),'max',v.max(),'zeros',int((v==0).sum()))
u,cn=np.unique(v,return_counts=True)
print('  top:',sorted(zip(u.tolist(),cn.tolist()),key=lambda t:-t[1])[:10])
print('class4 Ptyp',np.unique(a4[:,1]).tolist())
print('class4 ro2 nation uniq',len(np.unique(u32(a4,2))),'range',u32(a4,2).min(),u32(a4,2).max())
print('class4 Pdob range',u16(a4,12).min(),u16(a4,12).max())
