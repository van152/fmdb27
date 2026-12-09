import numpy as np, collections, struct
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
v16=U(16)
DUNI={'DalianYifang':23325084,'DalianChaoyue':23245626,'Liverpool':172800,'ManCity':173568,
 'Arsenal':153856,'Chelsea':161024,'Bayern':233728,'Barcelona':436992,'PSG':221952,
 'Juventus':291328,'Dortmund':231680,'Ajax':253696,'Inter':290304,'Milan':281088,
 'Tottenham':186112,'Newcastle':175872}
EXP={'DalianYifang':18602,'DalianChaoyue':2112,'Liverpool':67,'ManCity':7716,'Arsenal':7718,
 'Chelsea':27,'Bayern':12048,'Barcelona':423,'PSG':351,'Juventus':567,'Dortmund':642,
 'Ajax':754,'Inter':563,'Milan':2474,'Tottenham':19737,'Newcastle':79}
# find row by duni (u64 at trailer+4)
dunis=U(4).astype(np.uint64)  # low half at chain+4
dunihi=U(8)
print('trailer duni pair equal overall:',bool((dunis==dunihi).all()))
hits=0; miss=[]
for name,d in DUNI.items():
    idx=np.flatnonzero(dunis==d)
    if len(idx)==0: miss.append((name,'not found')); continue
    k=int(idx[0]); got=int(v16[k]); exp=EXP[name]
    hits+= (got==exp)
    print('%-14s row=%6d duni=%d  Tsti@16=%6d  expected=%6d  %s'%(name,k,d,got,exp,'OK' if got==exp else 'MISMATCH'))
print('\nmatched %d / %d found'%(hits, len(DUNI)-len(miss)))
print('miss:',miss)
