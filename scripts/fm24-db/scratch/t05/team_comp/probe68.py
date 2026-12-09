import numpy as np, struct, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
N=(body-73)//4
AN={'Liverpool':172800,'ManCity':173568,'Arsenal':153856,'Chelsea':161024,'Bayern':233728,
 'Barcelona':436992,'PSG':221952,'Juventus':291328,'Dortmund':231680,'Ajax':253696,
 'Inter':290304,'Milan':281088,'Tottenham':186112,'Newcastle':175872}
EXP={'Liverpool':67,'ManCity':7716,'Arsenal':7718,'Chelsea':27,'Bayern':12048,'Barcelona':423,
 'PSG':351,'Juventus':567,'Dortmund':642,'Ajax':754,'Inter':563,'Milan':2474,
 'Tottenham':19737,'Newcastle':79}
rows={}
for name,d in AN.items():
    i=b.find(struct.pack('<Q',d)); rows[name]=int(np.searchsorted(starts,i,side='right')-1)
def u32(p): return int(b[p])|int(b[p+1])<<8|int(b[p+2])<<16|int(b[p+3])<<24
# per-club row: search every 4-aligned offset in body for the expected Tsti AND expected+25/26
for name,k in list(rows.items())[:6]:
    s=int(starts[k]); bd=int(body[k]); e=int(chain[k])
    exp=EXP[name]
    hits=[]
    for off in range(0,bd-3):
        v=u32(s+off)
        if v==exp: hits.append(off)
    print('%-10s row=%5d body=%3d exp=%5d -> exact u32 hits at %s'%(name,k,bd,exp,hits))
    # also show the 26/25 offsets from duni anchor
    di=b.find(struct.pack('<Q',AN[name])); rel=di-s
    print('    duni rel=+%d ; +26=%d +25=%d'%(rel, u32(di+26) if di+26+4<=e else -1, u32(di+25) if di+25+4<=e else -1))
