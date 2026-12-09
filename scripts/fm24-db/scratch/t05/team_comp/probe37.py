import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
# find equal u32 pair anywhere inside body (aligned to body offset), large value
res=collections.Counter(); examples=[]
for k in range(3000):
    s=int(starts[k]); bd=int(body[k])
    found=[]
    for off in range(0,bd-8):
        a=u32(s+off); c=u32(s+off+4)
        if a==c and a>0x00010000 and a!=0xFFFFFFFF:
            found.append((off,a))
    if found: res[tuple(sorted(set(o for o,v in found)))]+=1
    if found and len(examples)<10: examples.append((k,bd,found[:4]))
print('pattern hist:',res.most_common(8))
for e in examples: print(e)
