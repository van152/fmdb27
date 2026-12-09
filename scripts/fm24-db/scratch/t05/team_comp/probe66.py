import numpy as np, struct
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
DUNI={'DalianYifang':23325084,'DalianChaoyue':23245626,'Liverpool':172800,'ManCity':173568,
 'Arsenal':153856,'Chelsea':161024,'Bayern':233728,'Barcelona':436992,'PSG':221952,
 'Juventus':291328,'Dortmund':231680,'Ajax':253696,'Inter':290304,'Milan':281088,
 'Tottenham':186112,'Newcastle':175872}
EXP={'DalianYifang':18602,'DalianChaoyue':2112,'Liverpool':67,'ManCity':7716,'Arsenal':7718,
 'Chelsea':27,'Bayern':12048,'Barcelona':423,'PSG':351,'Juventus':567,'Dortmund':642,
 'Ajax':754,'Inter':563,'Milan':2474,'Tottenham':19737,'Newcastle':79}
for name,d in DUNI.items():
    pat=struct.pack('<Q',d)
    i=b.find(pat)
    if i<0:
        print('%-14s not found as u64'%name); continue
    k=int(np.searchsorted(starts,i,side='right')-1)
    rel=i-int(starts[k])
    print('%-14s at %d row=%6d rel=+%d body=%d  exp Tsti=%d'%(name,i,k,rel,int(body[k]),EXP[name]))
    print('     bytes rel%+d..: %s'%(rel, b[max(0,i-10):i+40].hex(' ')))
