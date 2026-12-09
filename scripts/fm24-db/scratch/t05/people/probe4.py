import numpy as np
a=np.load('cls2.npy')
def u32(x,o): return x[:,o:o+4].copy().view('<u4').ravel().astype(np.int64)
def u16(x,o): return x[:,o:o+2].copy().view('<u2').ravel().astype(np.int64)
v38=u32(a,38); v34=u32(a,34); ca=u16(a,48); age=a[:,62].astype(np.int64); rep=u16(a,42)
m=v38!=0xFFFFFFFF
print('=== ro38 mean by CA band (non-null) ===')
for lo,hi in ((0,0),(1,59),(60,99),(100,129),(130,159),(160,200)):
    mm=m&(ca>=lo)&(ca<=hi)
    if mm.sum(): print(f'  CA{lo}-{hi}: n={int(mm.sum()):>6} mean_ro38={v38[mm].mean():>12.1f} median={int(np.median(v38[mm])):>9}')
print('=== ro38 mean by world rep band ===')
for lo,hi in ((0,0),(1,2999),(3000,4999),(5000,6999),(7000,10000)):
    mm=m&(rep>=lo)&(rep<=hi)
    if mm.sum(): print(f'  rep{lo}-{hi}: n={int(mm.sum()):>6} mean={v38[mm].mean():>12.1f}')
print('=== ro38 mean by age ===')
for lo,hi in ((0,17),(18,21),(22,25),(26,29),(30,33),(34,38),(39,49)):
    mm=m&(age>=lo)&(age<=hi)
    if mm.sum(): print(f'  age{lo}-{hi}: n={int(mm.sum()):>6} mean={v38[mm].mean():>12.1f}')
print('=== ro38 is it a DATE? convert as day-of-year / serial ===')
u,c=np.unique(v38[m],return_counts=True)
for val in (47151,4485,2619,314732):
    print(f'  {val}: /365.25={val/365.25:.1f}  hex={val:#x}  low7bit={val&0x7f} high={val>>7}')
print('=== ro38 >> 7 distribution ===')
h=v38[m]>>7
u2,c2=np.unique(h,return_counts=True)
print('  uniq',len(u2),'top',sorted(zip(u2.tolist(),c2.tolist()),key=lambda t:-t[1])[:8])
print('=== ro38 & 0x7f ===')
lo=v38[m]&0x7f
u3,c3=np.unique(lo,return_counts=True)
print('  uniq',len(u3),'max',lo.max(),'top',sorted(zip(u3.tolist(),c3.tolist()),key=lambda t:-t[1])[:10])
