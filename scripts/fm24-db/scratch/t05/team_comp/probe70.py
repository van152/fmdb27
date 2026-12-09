import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
def find_array(s,e):
    """Longest ascending u32 run starting at any offset, requiring len>=1."""
    best=(0,0)
    for off in range(26,min(40,e-s-4)):
        p=s+off; prev=None; ln=0
        while p+4<=e:
            v=u32(p)
            if prev is not None and not (v>prev): break
            prev=v; ln+=1; p+=4
        if ln>best[0]: best=(ln,off)
    return best  # (len, off)
res=[]
for k in range(0,cnt,1):
    s=int(starts[k]); e=int(chain[k])
    ln,off=find_array(s,e)
    res.append((ln,off,e-s))
offh=collections.Counter((r[1],r[2]-r[1]-4*r[0]) for r in res if r[0]>0)
print('(array_off, tail_len) hist top:',offh.most_common(12))
print()
lens=collections.Counter(r[2]-r[1]-4*r[0] for r in res)
print('tail len hist:',lens.most_common(8))
print('array off hist:',collections.Counter(r[1] for r in res).most_common(6))
