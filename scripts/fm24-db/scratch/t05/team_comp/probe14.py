import numpy as np, collections, bisect, json
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
bb=np.frombuffer(b,dtype=np.uint8)
u=(bb[:n-3].astype(np.uint32)|(bb[1:n-2].astype(np.uint32)<<8)
   |(bb[2:n-1].astype(np.uint32)<<16)|(bb[3:].astype(np.uint32)<<24))
cnt=84507
# chain: slot p with u[p]==k and u[p+4]==u[p+8]
ok=np.flatnonzero(u[4:-4]==u[8:])            # i : u[i+4]==u[i+8]
ok=ok[ok>=1]
# val at slot p is u[p]; we need p>=1 and u[p]<cnt
ok=ok[u[ok]<cnt]
byval=collections.defaultdict(list)
for p in ok.tolist(): byval[int(u[p])].append(p)
for k in byval: byval[k].sort()
cur=-1; chain=[]
for i in range(cnt):
    lst=byval[i]; chain.append(lst[bisect.bisect_right(lst,cur)]); cur=chain[-1]
chain=np.array(chain)
assert len(chain)==cnt
# check triple structure at every chain slot
c1=(u[chain]==np.arange(cnt)).all()
c2=(u[chain+4]==u[chain+8]).all()
c3=(np.diff(chain)>0).all()
print('u[p]==k:',bool(c1),'u[p+4]==u[p+8]:',bool(c2),'monotone:',bool(c3))
print('chain[0]',chain[0],'chain[-1]',chain[-1],'n-21',n-21)
print('last: chain[-1]+13 =',chain[-1]+13,'== n-8',n-8, chain[-1]+13==n-8)
# print marker byte u8 at p+12
mk=bb[chain+12]
print('byte@p+12 hist',collections.Counter(mk.tolist()).most_common(6))
# duni values
dlo=u[chain+4]
print('duni distinct',len(set(dlo.tolist())),'zeros',int((dlo==0).sum()),'max',int(dlo.max()))
print('duni min nonzero',int(dlo[dlo>0].min()) if (dlo>0).any() else None)
# row lengths under model B (trailer at end)
LB=np.diff(np.append(chain[0]+13, chain+13))  # starts at 14
print('modelB: first row start',14,'L[0]',LB[0])
print('modelB closure', 14+int(LB.sum())+8, n)
np.save('scratch/t05/team_comp/_chain2.npy',chain)
