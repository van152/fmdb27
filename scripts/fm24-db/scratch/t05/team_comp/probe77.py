import numpy as np, struct
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
N=(body-73)//4
def u32(p): return int(b[p])|int(b[p+1])<<8|int(b[p+2])<<16|int(b[p+3])<<24
# ARSENAL row body=73, absolutely no array. So the Tsti cannot be at +16.
# Reference doc says: Team.Tsti at DUNI+26 where DUNI is the repeated-u32 DUNI
# In our layout, u64 DUNI is at body-15. So DUNI+26 = body+11, past row end.
# UNLESS the DUNI used by the old script is the one in table_3 (club), not team!
# Old script searched table24_raw for the u64 duni then read +26.
for name,d in (('Arsenal',153856),('Liverpool',172800),('Chelsea',161024)):
    i=b.find(struct.pack('<Q',d))
    print(name,'duni u64 at',i,'; next 40 bytes:',b[i:i+44].hex(' '))
    print('   +26 value =',u32(i+26), ' +25 =',u32(i+25))
    print('   file len',n,' i+30=',i+30)
