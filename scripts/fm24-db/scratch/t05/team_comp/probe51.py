import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
c=bb[starts+33].astype(np.int64)|(bb[starts+34].astype(np.int64)<<8)
print('k=count@33 hist top', collections.Counter(c.tolist()).most_common(6))
print('rows k>0:',int((c>0).sum()))
# ascending u32 run test
res=collections.Counter(); starts_hit=collections.Counter()
for k in np.flatnonzero(c>0)[:2000]:
    s=int(starts[k]); bd=int(body[k])
    best=None
    i=0
    while i+8<=bd:
        j=i; prev=u32(s+i)
        if prev==0xFFFFFFFF: i+=1; continue
        while j+4<=bd:
            v=u32(s+j)
            if v==0xFFFFFFFF or (j>i and v<=prev): break
            prev=v; j+=4
        ln=(j-i)//4
        if best is None or ln>best[0]: best=(ln,i)
        i = j if j>i else i+4
    if best:
        res[(best[0]==int(c[k]), best[0]-int(c[k]))]+=1
        starts_hit[best[1]]+=1
print('(run==count, run-count) hist top:', res.most_common(6))
print('run start offsets top:', starts_hit.most_common(6))
