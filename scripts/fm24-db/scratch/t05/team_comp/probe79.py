import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
# model: head73 + [N x u32] + tail39 + strings
# Determine array start by scanning for the maximal ascending run.
def model(k):
    s=int(starts[k]); e=int(chain[k]); bd=int(body[k])
    best=(0,0,0)
    for off in range(28,min(42,bd-4)):
        p=s+off; prev=None; ln=0
        while p+4<=e:
            v=u32(p)
            if prev is not None and not (v>prev): break
            prev=v; ln+=1; p+=4
        if ln>best[0]: best=(ln,off,p-s)
    ln,off,arr_end=best
    tail=bd-arr_end
    return ln,off,arr_end,tail
res=collections.Counter(); tails=collections.Counter(); offs=collections.Counter()
for k in range(cnt):
    ln,off,ae,tl=model(k)
    offs[off]+=1; tails[tl]+=1; res[(off,tl)]+=1
print('array start offsets:',offs.most_common(6))
print('tail lengths:',tails.most_common(10))
print('(off,tail) top:',res.most_common(10))
