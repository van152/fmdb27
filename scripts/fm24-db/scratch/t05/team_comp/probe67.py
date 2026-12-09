import numpy as np, struct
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
def u32(p): return int(b[p])|int(b[p+1])<<8|int(b[p+2])<<16|int(b[p+3])<<24
print('%-12s %5s %4s %4s | %s'%('club','row','body','N','suffix+24(duni) +16 +24 +29'))
for name,d in AN.items():
    i=b.find(struct.pack('<Q',d))
    if i<0: print(name,'NOTFOUND'); continue
    k=int(np.searchsorted(starts,i,side='right')-1)
    s=int(starts[k]); bd=int(body[k]); suf=34+4*int(N[k])
    got=[u32(s+o) for o in (16,24,29,0,1,4,8,12,20)]
    duni=int.from_bytes(b[s+suf+24:s+suf+32],'little')
    print('%-12s %5d %4d %4d | %-10d +16=%-6d +24=%-12d +29=%-6d exp=%d %s'%(
        name,k,bd,int(N[k]),duni,got[0],got[1],got[2],EXP[name],
        'Tsti-MATCH' if got[0]==EXP[name] else ''))
