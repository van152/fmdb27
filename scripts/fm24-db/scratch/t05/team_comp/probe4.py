import numpy as np, collections, bisect
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
A=np.frombuffer(b[:n-3],dtype=np.uint8)
u=(A.astype(np.uint32)
 |(np.frombuffer(b[1:n-2],dtype=np.uint8).astype(np.uint32)<<8)
 |(np.frombuffer(b[2:n-1],dtype=np.uint8).astype(np.uint32)<<16)
 |(np.frombuffer(b[3:],dtype=np.uint8).astype(np.uint32)<<24))
N=len(u); cnt=84507
slots=np.flatnonzero(u[4:-4]==u[8:]); slots=slots[slots>=14]
vals=u[slots]; m=vals<cnt; slots=slots[m]; vals=vals[m]
byval=collections.defaultdict(list)
for p,v in zip(slots.tolist(),vals.tolist()): byval[v].append(p)
for k in byval: byval[k].sort()
cur=13; chain=[]
for i in range(cnt):
    lst=byval[i]; chain.append(lst[bisect.bisect_right(lst,cur)]); cur=chain[-1]
chain=np.array(chain)
starts=chain-17
ends=np.append(starts[1:], n-8)
L=ends-starts
np.save('scratch/t05/team_comp/_starts.npy',starts)
print('L hist top20',collections.Counter(L.tolist()).most_common(20))
print('L count distinct',len(set(L.tolist())))
def dump(a,ln):
    for i in range(a,a+ln,16):
        ch=b[i:i+16]
        print('%9d %+4d %-47s %s'%(i,i-a,ch.hex(' '),''.join(chr(c) if 32<=c<127 else '.' for c in ch)))
for k in (0,1,30000):
    print('=== row',k,'start',starts[k],'L',L[k])
    dump(starts[k], L[k]+16)
