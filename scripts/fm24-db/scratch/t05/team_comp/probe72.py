import numpy as np, collections, struct
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
N=(body-73)//4
canon=(body-73)%4==0
AN={'Liverpool':172800,'ManCity':173568,'Arsenal':153856,'Chelsea':161024,'Bayern':233728,
 'Barcelona':436992,'PSG':221952,'Juventus':291328,'Dortmund':231680,'Ajax':253696,
 'Inter':290304,'Milan':281088,'Tottenham':186112,'Newcastle':175872,
 'DalianYifang':23325084,'DalianChaoyue':23245626}
def U(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
print('%-12s %5s %4s | body-23  body-15(u64 duni) body-11 body-7 | trailer duni'%('club','row','body'))
for name,d in AN.items():
    i=b.find(struct.pack('<Q',d))
    if i<0: print('%-12s NOTFOUND'%name); continue
    k=int(np.searchsorted(starts,i,side='right')-1)
    s=int(starts[k]); bd=int(body[k])
    print('%-12s %5d %4d | %-9d %-18d %-9d %-9d | %d'%(
        name,k,bd,U(s+bd-23),int.from_bytes(b[s+bd-15:s+bd-7],'little'),U(s+bd-11),U(s+bd-7),U(int(chain[k])+4)))
