import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
PAT=[(0x076C0001,0),(0x076C0001,4),(0x076C0001,8),(0x076C011A,12)]
print('rows with header-sig 01 00 6c 07 at +0:',sum(1 for k in range(cnt) if u32(int(starts[k]))==0x076C0001))
# Print rows 1..10 fully aligned to trailer for the '07 00 00 00 00' hypothesis
# Look at where the FF..FF sentinel block is
sel=[1,2,6,7]
for k in sel:
    s=int(starts[k]); e=int(chain[k])
    print('\nrow',k,'body',int(body[k]),'L',e-s)
    print('  body hex:',b[s:e].hex(' '))
