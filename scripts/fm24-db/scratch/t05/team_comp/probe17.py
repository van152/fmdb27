import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
sub=np.load('scratch/t05/team_comp/_sub73.npy')
sel=np.flatnonzero(body==73)
# ascii presence in body==73 rows
mask=(sub>=0x20)&(sub<0x7f)
print('body==73: rows with any ASCII printable:', int(mask.any(axis=1).sum()))
print('ascii byte frac', float(mask.mean()))
# ascending u32 run detection per row (global)
bb=np.frombuffer(b,dtype=np.uint8)
def U(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
def ascrun(s,e):
    best=(0,0,0); i=s
    while i+8<=e:
        j=i; ln=0; prev=U(i)
        while j+4<=e:
            v=U(j)
            if v==0xFFFFFFFF: break
            if ln and not (prev<v<=prev+0x1000): break
            prev=v; ln+=1; j+=4
        if ln>best[0]: best=(ln,i-s,j-s)
        i+=4 if ln==0 else j
    return best
for k in [55,59,654,1054,30000,70000]:
    s=int(starts[k]); e=int(chain[k])
    ln,a,z=ascrun(s,e)
    print('row %6d body=%3d ascrun n=%2d  @+%d .. +%d'%(k,e-s,ln,a,z))
print()
lns=[]
for k in range(0,2000):
    s=int(starts[k]); e=int(chain[k])
    ln,a,z=ascrun(s,e)
    lns.append((ln,a,z, e-s))
print('first 2000 rows ascrun stats: with n>3:',sum(1 for x in lns if x[0]>3),'of',len(lns))
print('%d'%(e-s))
for x in lns[:25]: print('body=%3d asc n=%2d @+%d..+%d'%(x[3],x[0],x[1],x[2]))
