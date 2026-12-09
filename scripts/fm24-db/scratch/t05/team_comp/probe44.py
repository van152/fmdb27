import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def U(off):
    base=starts+off
    return (bb[base].astype(np.uint64)|(bb[base+1].astype(np.uint64)<<8)
            |(bb[base+2].astype(np.uint64)<<16)|(bb[base+3].astype(np.uint64)<<24))
canon=np.load('scratch/t05/team_comp/_canon.npy')
for off in (16,24,29,35):
    v=U(off)
    nz=v[(v!=0xFFFFFFFF)&(v!=0)]
    print('=== off %d : FF=%d zero=%d other=%d max=%d'%(off,int((v==0xFFFFFFFF).sum()),int((v==0).sum()),len(nz),int(nz.max()) if len(nz) else -1))
    vals,cnts=np.unique(nz,return_counts=True)
    top=np.argsort(-cnts)[:6]
    print('   top:',[(int(vals[i]),int(cnts[i])) for i in top])
    # restricted to canonical rows
    vc=v[canon]; nzc=vc[(vc!=0xFFFFFFFF)&(vc!=0)]
    print('   canon: FF=%d zero=%d other=%d max=%d'%(int((vc==0xFFFFFFFF).sum()),int((vc==0).sum()),len(nzc),int(nzc.max()) if len(nzc) else -1))
