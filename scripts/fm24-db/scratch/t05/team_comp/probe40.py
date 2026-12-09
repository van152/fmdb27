import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
# Row 2 template: [00][cnt-ish u16?][..][u32 pair][sig 17B][zeros][64][u32][ff*N][u32][u32][ff..]
# Let's align on signature position and see what precedes/follows consistently
sig=bytes.fromhex('01006c0701006c0701006c071a01006c07')
occ=[]
for k in range(cnt):
    s=int(starts[k]); e=int(chain[k])
    i=b.find(sig,s,e)
    if i>=0: occ.append((k,i-s,int(body[k])))
print('sig rows',len(occ))
# for rows where sig at rel 14 (201 rows) profile surrounding u32s
sub=[o for o in occ if o[1]==14]
print('sig@14:',len(sub))
for k,rel,bd in sub[:12]:
    s=int(starts[k])
    print('row',k,'body',bd,'pre4:',b[s+10:s+14].hex(' '),'inner pair@:',[u32(s+rel+o) for o in (0,4,8,12,17)])
