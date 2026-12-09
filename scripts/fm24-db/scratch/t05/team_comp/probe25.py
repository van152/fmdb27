import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def U(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
def strip_strings(k):
    """Walk backwards removing [u32 len][text][NUL] blocks."""
    s=int(starts[k]); e=int(chain[k]); p=e
    blks=[]
    while p-1>s and bb[p-1]==0:
        q=p-1
        found=None
        for L in range(1,min(200,q-s-4)+1):
            at=q-L-4
            if at<s: break
            if U(at)==L and all(32<=c<0x80 for c in bb[at+4:q]):
                found=(at,L); break
        if not found: break
        blks.append((found[0]-s,found[1],bytes(bb[found[0]+4:q]).decode('ascii','replace')))
        p=found[0]
    return p-s, list(reversed(blks)), int(body[k])
res=[]
for k in range(4000):
    r=strip_strings(k)
    res.append(r)
withstr=[r for r in res if r[1]]
print('rows(4000) with trailing strings:',len(withstr))
print('counts of string-block counts:',collections.Counter(len(r[1]) for r in res).most_common(8))
numlens=collections.Counter(r[0] for r in res)
print('numeric-prefix lengths top:',numlens.most_common(12))
print()
for r in res[:14]:
    print('num=%3d body=%3d strings=%s'%(r[0],r[2],r[1]))
