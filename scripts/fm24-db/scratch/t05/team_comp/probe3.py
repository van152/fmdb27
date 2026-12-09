import numpy as np, collections, bisect
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
A=np.frombuffer(b[:n-3],dtype=np.uint8)
u=(A.astype(np.uint32)
 |(np.frombuffer(b[1:n-2],dtype=np.uint8).astype(np.uint32)<<8)
 |(np.frombuffer(b[2:n-1],dtype=np.uint8).astype(np.uint32)<<16)
 |(np.frombuffer(b[3:],dtype=np.uint8).astype(np.uint32)<<24))
N=len(u); cnt=84507
slots=np.flatnonzero(u[4:-4]==u[8:])+0
slots=slots[(slots>=14)]
vals=u[slots]
m=vals<cnt
slots=slots[m]; vals=vals[m]
byval=collections.defaultdict(list)
for p,v in zip(slots.tolist(),vals.tolist()): byval[v].append(p)
for k in byval: byval[k].sort()
cur=13; chain=[]
for i in range(cnt):
    lst=byval[i]; k=bisect.bisect_right(lst,cur); p=lst[k]
    chain.append(p); cur=p
chain=np.array(chain)
gaps=np.diff(chain)
start=14+np.concatenate(([0],np.cumsum(gaps)))
r=chain-start
print('r distribution:',collections.Counter(r.tolist()).most_common(5))
print('modes: rows with r!=17:',int((r!=17).sum()))
bad=np.flatnonzero(r!=17)
print('bad first 20',bad[:20], r[bad[:20]])
print('L distribution top',collections.Counter(gaps.tolist()).most_common(8))
print('L mod 4:',collections.Counter((gaps%4).tolist()))
print('last row len',n-8-start[-1],'r_last',r[-1])
