import numpy as np, collections, struct
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
A=np.frombuffer(b[:n-3],dtype=np.uint8).astype(np.uint32)
u=(A|(np.frombuffer(b[1:n-2],dtype=np.uint8).astype(np.uint32)<<8)
   |(np.frombuffer(b[2:n-1],dtype=np.uint8).astype(np.uint32)<<16)
   |(np.frombuffer(b[3:],dtype=np.uint8).astype(np.uint32)<<24))
N=len(u); cnt=84507
slots=np.flatnonzero(u[4:-4]==u[8:]); slots=slots[slots>=14]
vals=u[slots]; m=vals<cnt; slots=slots[m]; vals=vals[m]
byval=collections.defaultdict(list)
for p,v in zip(slots.tolist(),vals.tolist()): byval[v].append(p)
for k in byval: byval[k].sort()
cur=-1; chain=[]
for i in range(cnt):
    lst=byval[i]; chain.append(lst[bisect_right:=__import__('bisect').bisect_right(lst,cur)]); cur=chain[-1]
chain=np.array(chain)
print('chain[0..8]',chain[:8].tolist())
print('chain[0]-14 =',chain[0]-14)
print('monotone',bool((np.diff(chain)>0).all()))
ends=np.append(chain[1:], n-8)
L=ends-chain
print('closure:',14,'+',int(chain[0]-14),'+',int(L.sum()),'+',8,'=',14+(chain[0]-14)+int(L.sum())+8,'vs',n)
print('L stats: min',L.min(),'max',L.max(),'mean',L.mean())
print('L mod 4:',collections.Counter((L%4).tolist()))
print('L hist top',collections.Counter(L.tolist()).most_common(12))
duni=b''.join
d1=np.frombuffer(b,dtype=np.uint8)
lo=u[chain+1]; hi=u[chain+2]
print('duni lo==hi frac', float((lo==hi).mean()))
print('duni distinct count', len(set(lo.tolist())))
print('lo==0 count',int((lo==0).sum()))
np.save('scratch/t05/team_comp/_chain.npy',chain)
np.save('scratch/t05/team_comp/_L.npy',L)
