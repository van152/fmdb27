import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u16(base,off): return bb[base+off].astype(np.int64)|(bb[base+off+1].astype(np.int64)<<8)
c=u16(starts,33)
print('c16@33==65535 count',int((c==65535).sum()))
# hypothesis: 0xFFFF means count elsewhere. check row1: near +96 there is 05 00 00 00 05 00 00 00
# Let's search: for mismatched rows, find smallest k such that body == k + 4*count_at_k for some offset
mis=np.flatnonzero(body-73-4*c!=0)
print('mismatch',len(mis))
sol=collections.Counter()
for k in mis[:400]:
    s=int(starts[k]); bd=int(body[k]); found=None
    for off in range(0,min(bd,400)):
        if off+2>bd: break
        v=int(bb[s+off])|(int(bb[s+off+1])<<8)
        if bd-(off+2)>0 and (bd-off-2)%4==0:
            need=(bd-off-2)//4
            if v==need and need<3000:
                found=(off,need); break
    sol[found]+=1
print('solutions hist:',sol.most_common(10))
