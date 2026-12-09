import numpy as np
c={k:np.load(f'cls{k}.npy') for k in (1,2,3,4,5)}
a=c[2]
def u32(x,o): return x[:,o:o+4].copy().view('<u4').ravel().astype(np.int64)
def u16(x,o): return x[:,o:o+2].copy().view('<u2').ravel().astype(np.int64)
age=a[:,62].astype(np.int64); dob=u16(a,52); ptyp=a[:,1].astype(np.int64)
print('=== Ptyp == class ? ===')
for k in (1,2,3,4,5):
    v=np.unique(c[k][:,1]); print(f'  class{k}: Ptyp values {v.tolist()}')
print()
print('=== age vs DOB (freeze year test) ===')
d=age-dob
u,cnt=np.unique(d,return_counts=True)
print('  age-dob distribution:',sorted(zip(u.tolist(),cnt.tolist()),key=lambda t:-t[1])[:8])
print('  age==0 rows:',int((age==0).sum()))
print()
print('=== ro61 groups vs nullability/value ===')
v38=u32(a,38); v34=u32(a,34); v54=u16(a,54)
for x in sorted(np.unique(a[:,61]).tolist()):
    m=a[:,61]==x
    print(f'  ro61={x}: n={int(m.sum()):>7} | ro38null={int((v38[m]==0xFFFFFFFF).sum()):>7} '
          f'| ro34zero={int((v34[m]==0).sum()):>7} | ro54==11:{int((v54[m]==11).sum()):>7} '
          f'| age0={int((age[m]==0).sum()):>5} | meanage={age[m].mean():.1f}')
print()
print('=== ro34==0 vs ro38 null (should be complementary) ===')
print('  ro34==0:',int((v34==0).sum()),' ro38null:',int((v38==0xFFFFFFFF).sum()))
print('  both:',int(((v34==0)&(v38==0xFFFFFFFF)).sum()))
print()
print('=== class3 ro34/ro38 ===')
a3=c[3]
print('  ro34==0:',int((u32(a3,34)==0).sum()),'ro38null:',int((u32(a3,38)==0xFFFFFFFF).sum()),'n=',len(a3))
print('=== class1: ro34 const0, ro38 const null ===')
a1=c[1]
print('  ro34 uniq',np.unique(u32(a1,34)).tolist(),'ro38 uniq',np.unique(u32(a1,38)).tolist())
