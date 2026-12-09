import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain.npy')
starts=chain-17
ends=np.append(starts[1:], n-8)
L=(ends-starts).astype(np.int64)
print('closure check', 14+17+int(L.sum())+8, n)
def u32(d):
    ok = L >= d+4
    base = starts[ok]+d
    v = np.zeros(len(base),dtype=np.uint64)
    bb=np.frombuffer(b,dtype=np.uint8)
    for j in range(4):
        v |= bb[base+j].astype(np.uint64) << (8*j)
    return ok, v
print('%-5s %-7s %-6s %-12s %-12s %s'%('d','cover','distinct','max','top1','top3'))
for d in range(0,140,1):
    ok,v=u32(d)
    cov=int(ok.sum())
    if cov<80000: continue
    vals,counts=np.unique(v,return_counts=True)
    top=np.argsort(-counts)[:3]
    t3=', '.join('%d:%d'%(int(vals[i]),int(counts[i])) for i in top)
    print('%-5d %-7d %-6d %-12d %-12s %s'%(d,cov,len(vals),int(vals.max()),int(counts[top[0]]),t3))
