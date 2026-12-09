import numpy as np, struct, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
u=np.frombuffer(b[:n-3],dtype=np.uint8).astype(np.uint32)
u=u|(np.frombuffer(b[1:n-2],dtype=np.uint8).astype(np.uint32)<<8)
u=u|(np.frombuffer(b[2:n-1],dtype=np.uint8).astype(np.uint32)<<16)
u=u|(np.frombuffer(b[3:],dtype=np.uint8).astype(np.uint32)<<24)
N=len(u)
eq=u[4:-4]==u[8:]     # for slot p: u[p+4]==u[p+8]  -> eq[p]
slots=np.flatnonzero(eq)          # p in 0..N-9
slots=slots[(slots>=14)&(slots<N-9)]
vals=u[slots]
# candidates with val < count
cnt=84507
m=(vals<cnt)
slots=slots[m]; vals=vals[m]
print('cands with val<84507:',len(slots))
# greedy monotone chain
pos=-1
chain=[]
j=0
order=[(int(slots[i]),int(vals[i])) for i in np.argsort(slots,kind='stable')]
# bucket by value: keep all positions per value
byval=collections.defaultdict(list)
for p,v in order: byval[v].append(p)
import bisect
cur=14-1
ok=0
for i in range(cnt):
    lst=byval.get(i)
    if not lst: print('missing idx',i,'after pos',cur); break
    k=bisect.bisect_right(lst,cur)
    if k>=len(lst): print('no pos>',cur,'for idx',i); break
    p=lst[k]
    chain.append(p); cur=p; ok+=1
print('chain len',ok)
print('first 8',chain[:8],'last 5',chain[-5:])
gaps=np.diff(chain)
print('gap min/max/mean',gaps.min(),gaps.max(),gaps.mean())
print('gap hist top',collections.Counter(gaps.tolist()).most_common(10))
print('sum gaps',gaps.sum(),'payload',n)
