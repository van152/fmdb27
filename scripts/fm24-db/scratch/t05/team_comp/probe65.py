import numpy as np, collections, struct
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
# trailer DUNI at chain+4 (lo), chain+8 (hi)
lo=np.array([u32(int(c)+4) for c in chain],dtype=np.uint64)
hi=np.array([u32(int(c)+8) for c in chain],dtype=np.uint64)
duni=lo|(hi<<32)
print('lo==hi overall:',bool((lo==hi).all()))
print('distinct duni:',len(set(duni.tolist())))
print('zero duni:',int((duni==0).sum()))
print('max:',int(duni.max()))
DUNI={'DalianYifang':23325084,'DalianChaoyue':23245626,'Liverpool':172800,'ManCity':173568,
 'Arsenal':153856,'Chelsea':161024,'Bayern':233728,'Barcelona':436992,'PSG':221952,
 'Juventus':291328,'Dortmund':231680,'Ajax':253696,'Inter':290304,'Milan':281088,
 'Tottenham':186112,'Newcastle':175872}
EXP={'DalianYifang':18602,'DalianChaoyue':2112,'Liverpool':67,'ManCity':7716,'Arsenal':7718,
 'Chelsea':27,'Bayern':12048,'Barcelona':423,'PSG':351,'Juventus':567,'Dortmund':642,
 'Ajax':754,'Inter':563,'Milan':2474,'Tottenham':19737,'Newcastle':79}
def U(off,k):
    p=int(starts[k])+off
    return u32(p)
hits=0; found=0
for name,d8 in DUNI.items():
    idx=np.flatnonzero(duni==d8)
    if len(idx)==0:
        print('%-14s DUNI %d NOT FOUND'%(name,d8)); continue
    found+=1
    for k in idx:
        k=int(k)
        got16=U(16,k); got24=u32(int(chain[k])-1)  # unused
        e=EXP[name]
        mark='OK' if got16==e else ('offset-shift' if abs(got16-e)<2000 else 'MISMATCH')
        print('%-14s row=%6d duni=%d  +16=%6d exp=%6d %s'%(name,k,d8,got16,e,mark))
        if got16==e: hits+=1
print('\nfound %d/%d, +16 exact %d'%(found,len(DUNI),hits))
