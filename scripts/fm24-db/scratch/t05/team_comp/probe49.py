import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
flag=bb[starts].astype(np.int64)
print('byte@+0 hist:',collections.Counter(flag.tolist()).most_common(5))
sel=np.flatnonzero(flag==1)
print('rows with +0==1:',len(sel))
def show(k):
    s=int(starts[k]); e=int(chain[k])
    print('  row %5d body=%3d c16=%d'%(k,int(body[k]),int(bb[s+33])|(int(bb[s+34])<<8)))
    txts=[(i-s,v) for i,v in [(p,0) for p in []]]
    # find ascii
    import re
    seg=b[s:e]
    for m in re.finditer(rb'[ -~]{4,}',seg):
        print('     ascii @+%d %r'%(m.start(),m.group().decode()))
for k in sel[:14]: show(int(k))
