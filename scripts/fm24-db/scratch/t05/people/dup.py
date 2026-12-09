import numpy as np
c={k:np.load(f'cls{k}.npy') for k in (1,2,3,4,5)}
for k,a in c.items():
    if a.shape[1]!=83:
        d1=a[:,-8:-4].copy().view('<u4').ravel(); d2=a[:,-4:].copy().view('<u4').ravel()
        print('class',k,'n',len(a),'d1==d2',int((d1==d2).sum()))
        continue
    d1=a[:,75:79].copy().view('<u4').ravel(); d2=a[:,79:83].copy().view('<u4').ravel()
    bad=np.flatnonzero(d1!=d2)
    print('class',k,'n',len(a),'d1==d2',int((d1==d2).sum()),'mismatch',len(bad))
    if len(bad):
        for i in bad[:3]:
            print('  ',i,' '.join(f'{b:02x}' for b in a[i]))
        # check alternative: ordinal at 67, duni 71/75
        o67=a[bad,67:71].copy().view('<u4').ravel()
        e1=a[bad,71:75].copy().view('<u4').ravel(); e2=a[bad,75:79].copy().view('<u4').ravel()
        print('   alt: u32@67 uniq',len(np.unique(o67)),'u32@71==@75',int((e1==e2).sum()),'of',len(bad))
        print('   u8@62 uniq',np.unique(a[bad,62]),'u8@61',np.unique(a[bad,61]))
        print('   plain rows u8@62 uniq',np.unique(a[d1==d2,62]))
        print('   u32@63 uniq bad',np.unique(a[bad,63:67].copy().view('<u4').ravel())[:10])
        print('   u32@63 uniq ok',np.unique(a[d1==d2,63:67].copy().view('<u4').ravel())[:10])
