import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def U(off, mask):
    base=(starts+off)
    v=(bb[base].astype(np.uint64)|(bb[base+1].astype(np.uint64)<<8)
       |(bb[base+2].astype(np.uint64)<<16)|(bb[base+3].astype(np.uint64)<<24))
    return v
LIM=[('stadium',48413),('city',56293),('comp',7047),('nation',251),('team',84507)]
print('%-4s %-8s %s'%('off','slotOK','detail'))
for off in range(0,73):
    v=U(off,None)
    best=None
    for name,lim in LIM:
        good=((v<lim)|(v==0xFFFFFFFF))
        if good.mean()>best[1] if best else True:
            pass
        f=float(good.mean())
        if best is None or f>best[1]: best=(name,f)
    # also check positivity patterns
    print('%-4d %-8s best=%s@%.4f  FF=%.3f zero=%.3f'%(off,'',best[0],best[1],float((v==0xFFFFFFFF).mean()),float((v==0).mean())))
