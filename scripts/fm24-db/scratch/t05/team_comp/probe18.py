import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
def dump(k,pad=0):
    s=int(starts[k]); e=int(chain[k])+13
    print('--- row %d start=%d body=%d L=%d'%(k,s,body[k],e-s))
    for i in range(s,e,16):
        ch=b[i:min(i+16,e)]
        print('  %+4d %-47s %s'%(i-s,ch.hex(' '),''.join(chr(c) if 32<=c<127 else '.' for c in ch)))
sel=np.flatnonzero(body==73)
print('body==73 rows:',len(sel))
for k in sel[:5]:
    dump(int(k)); print()
