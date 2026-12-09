import numpy as np
c={k:np.load(f'cls{k}.npy') for k in (1,2,3,4)}
a=c[2]
def u32(x,o): return x[:,o:o+4].copy().view('<u4').ravel().astype(np.int64)
def u16(x,o): return x[:,o:o+2].copy().view('<u2').ravel().astype(np.int64)
v38=u32(a,38); v34=u32(a,34); cl=u32(a,10)
print('=== ro38 vs ro34 correlation ===')
m=v38!=0xFFFFFFFF
x=v34[m].astype(float); y=v38[m].astype(float)
print('n',int(m.sum()),'corr(log1p)',round(float(np.corrcoef(np.log1p(x),np.log1p(y))[0,1]),4))
print('=== ro38 same-club consistency ===')
d={}
for cc,vv in zip(cl[m],v38[m]): d.setdefault(int(cc),set()).add(int(vv))
print('clubs',len(d),'clubs with >1 distinct ro38:',sum(1 for s in d.values() if len(s)>1))
print('=== prefix8 distinct per class ===')
for k in (1,2,3,4,5):
    aa=c[k]; p=(aa[:,63:71] if k<4 else (aa[:,14:22] if k==4 else aa[:,2:10])).view('<u8').ravel()
    print(' cls',k,'uniq',np.unique(p).tolist())
a1=c[1]; m1=a1[:,63:71].view('<u8').ravel()==4096
print('=== class1 prefix=4096 rows: %d ==='%int(m1.sum()))
for o,w,lbl in ((52,2,'Pdob'),(62,1,'PLag'),(54,2,'PCJO'),(60,1,'Piap'),(2,4,'Pnti')):
    v=u16(a1,o) if w==2 else (u32(a1,o) if w==4 else a1[:,o].astype(np.int64))
    print(f'  {lbl}: set(mean={v[m1].mean():.3f},zero={100*(v[m1]==0).mean():.1f}%) unset(mean={v[~m1].mean():.3f},zero={100*(v[~m1]==0).mean():.1f}%)')
print()
a4=c[4]; v=u16(a4,10)
print('=== class4 ro10 u16 ===','uniq',len(np.unique(v)),'min',v.min(),'max',v.max(),'zeros',int((v==0).sum()))
u,cn=np.unique(v,return_counts=True)
print('  top:',sorted(zip(u.tolist(),cn.tolist()),key=lambda t:-t[1])[:10])
n4=u32(a4,2); print('class4 nation uniq',len(np.unique(n4)),'range',n4.min(),n4.max())
print('class4 Ptyp rows value',np.unique(a4[:,1]))
