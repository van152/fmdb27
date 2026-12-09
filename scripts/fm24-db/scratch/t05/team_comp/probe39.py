import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
SENT=bytes.fromhex('64 00 00 00 00')
pos=collections.Counter()
for k in range(cnt):
    s=int(starts[k]); e=int(chain[k]); bd=int(body[k])
    i=b.find(SENT, s, e)
    if i>=0: pos[i-s]+=1
print('sentinel "64 00 00 00 00" rel-to-start:',pos.most_common(8))
pos2=collections.Counter()
for k in range(cnt):
    i=b.find(SENT, int(starts[k]), int(chain[k]))
    if i>=0: pos2[int(body[k])-(i-int(starts[k]))]+=1
print('sentinel rel-to-trailer:',pos2.most_common(8))
