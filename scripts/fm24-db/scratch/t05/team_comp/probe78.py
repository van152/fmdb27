import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
N=(body-73)//4
print('N hist',collections.Counter(N.tolist()).most_common(5))
print('all rows follow 73+4N:',bool((body==73+4*N).all()))
def col(off,wd):
    ok=body>=off+wd
    base=(starts+off)[ok]
    v=np.zeros(int(ok.sum()),dtype=np.uint64)
    for j in range(wd): v|=bb[base+j].astype(np.uint64)<<(8*j)
    return ok,v
print()
print('=== head: +4/+8 repeated pair ===')
a=col(4,4)[1]; c=col(8,4)[1]
print('equal frac',float((a==c).mean()),' FF frac',float((a==0xFFFFFFFF).mean()))
nz=a[(a!=0xFFFFFFFF)]
print('nonzero n=%d range %d..%d distinct %d'%(len(nz),int(nz.min()),int(nz.max()),len(set(nz.tolist()))))
print()
for off,wd,nm in ((0,1,'u8'),(1,2,'u16'),(3,1,'u8'),(12,4,'u32'),(16,4,'u32'),(20,4,'u32'),(24,4,'u32'),(28,4,'u32')):
    ok,v=col(off,wd)
    vv=v[ok]
    nz=vv[(vv!=0xFFFFFFFF)&(vv!=0xFFFF)&(vv!=0xFF)]
    print('+%-2d w%d dist=%-6d FF=%.3f zero=%.3f  nz(range %d..%d n=%d)'%(
        off,wd,len(set(vv.tolist())),float((vv==(1<<(8*wd))-1).mean()),float((vv==0).mean()),
        int(nz.min()) if len(nz) else -1,int(nz.max()) if len(nz) else -1,len(nz)))
