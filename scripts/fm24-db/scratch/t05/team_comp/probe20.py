import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
ends=chain+13
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
mask=(bb>=0x20)&(bb<0x7f)
d=np.diff(np.concatenate(([0],mask.view(np.int8),[0])))
st=np.flatnonzero(d==1); en=np.flatnonzero(d==-1)
ln=en-st
sel=np.flatnonzero(ln>=6)
print('text runs>=6:',len(sel))
ci=np.searchsorted(starts, st[sel], side='right')-1
valid=(ends[ci] > st[sel])
rel_start=(st[sel]-starts[ci])[valid]
rel_end=(st[sel]-ends[ci])[valid]
inside=(en[sel]<=ends[ci])[valid]
print('runs fully inside a row:',int(inside.sum()),'of',len(valid))
print('rel_start (from row start): min %d max %d'%(rel_start.min(),rel_start.max()))
print('  hist top', collections.Counter((rel_start//4).tolist()).most_common(8))
print('rel_end (from row end, negative=before): min %d max %d'%(rel_end.min(),rel_end.max()))
print('  hist top', collections.Counter(((rel_end)//4).tolist()).most_common(8))
print()
print('sample rows with text, showing rel offsets:')
k=0
for i in range(len(sel)):
    if not inside[i]: continue
    kk=int(ci[i])
    if kk not in (654,655,1054,24966,72146): continue
print()
for kk in (654,655,1054,24966):
    s=int(starts[kk]); e=int(ends[kk])
    txt=[(int(a)-s,int(c)-s) for a,c in zip(st[sel],en[sel]) if s<=a<e]
    print('row %6d body=%3d L=%3d texts(rel): %s'%(kk,body[kk],e-s,[(a, b-a, i) for a,b,i in [(a,b,0) for a,b in txt]]))
