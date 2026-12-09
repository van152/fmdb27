import numpy as np
c={k:np.load(f'cls{k}.npy') for k in (1,2,3,4,5)}
a123=np.concatenate([c[1],c[2],c[3]]); a4=c[4]; a5=c[5]
def g32(a,i): return a[:,i:i+4].copy().view('<u4').ravel().astype(np.int64)
o123=g32(a123,71); d123=g32(a123,75)
print('class123 ordinal: uniq',len(np.unique(o123)),'min',o123.min(),'max',o123.max(),'n',len(o123))
print('class4: offsets tail; row sample',' '.join(f'{b:02x}' for b in a4[0]))
for i in (18,20,22,24,26,30):
    v=g32(a4,i); print('  class4 u32@%d uniq=%d min=%d max=%d'%(i,len(np.unique(v)),v.min(),v.max()))
print('class5 row',' '.join(f'{b:02x}' for b in a5[0]))
for i in (6,8,10,12,14,18):
    v=g32(a5,i); print('  class5 u32@%d uniq=%d min=%d max=%d'%(i,len(np.unique(v)),v.min(),v.max()))
o4=g32(a4,22); d4a=g32(a4,26); d4b=g32(a4,30)
o5=g32(a5,10); d5a=g32(a5,14); d5b=g32(a5,18)
print('class4 ord uniq',len(np.unique(o4)),'min',o4.min(),'max',o4.max(),'duni==dup',int((d4a==d4b).sum()))
print('class5 ord uniq',len(np.unique(o5)),'min',o5.min(),'max',o5.max(),'duni==dup',int((d5a==d5b).sum()))
allord=np.concatenate([o123,o4])
print('classes1-4 ordinal union uniq',len(np.unique(allord)),'n',len(allord),'min',allord.min(),'max',allord.max())
print('perfect permutation 0..656817:', sorted(allord.tolist())==list(range(len(allord))))
alld=np.concatenate([d123,d4a])
print('classes1-4 duni uniq',len(np.unique(alld)),'n',len(alld),'max',alld.max())
print('class5 ord perm 0..1192:', sorted(o5.tolist())==list(range(len(o5))))
print('bytes 62..70 per class uniq:')
for k in (1,2,3):
    print(' class',k,[ (i,int(len(np.unique(c[k][:,i]))),int(np.unique(c[k][:,i])[0]) if len(np.unique(c[k][:,i]))==1 else None) for i in range(62,71)])
