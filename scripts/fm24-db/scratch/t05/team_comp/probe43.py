import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
LIM={'stadium(48413)':48413,'city(56293)':56293,'comp(7047)':7047,'nation(251)':251,
     'team(84507)':84507,'region(2488)':2488}
def U(off):
    ok=body>off+3
    base=(starts+off)[ok]
    v=(bb[base].astype(np.uint64)|(bb[base+1].astype(np.uint64)<<8)
       |(bb[base+2].astype(np.uint64)<<16)|(bb[base+3].astype(np.uint64)<<24))
    return ok,v
print('%-4s %-7s %-9s %-9s %s'%('off','cover','FF-frac','zero-fr','valid-in-range fractions'))
for off in range(0,73):
    ok,v=U(off)
    ff=float((v==0xFFFFFFFF).mean()); zr=float((v==0).mean())
    parts=[]
    for name,lim in LIM.items():
        f=float(((v<lim)|(v==0xFFFFFFFF)).mean())
        if f>0.999: parts.append('%s=%.4f'%(name,f))
    print('%-4d %-7d %-9.4f %-9.4f %s'%(off,int(ok.sum()),ff,zr,' '.join(parts)))
