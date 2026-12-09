import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def U(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
def parse_strings(k):
    s=int(starts[k]); e=int(chain[k]); p=e; out=[]
    while True:
        if p-s < 6: break
        if bb[p-1]!=0: break
        q=p-1
        found=None
        for L in range(1,min(200,q-s-4)+1):
            at=q-L-4
            if at<s: break
            if U(at)==L and all(32<=c<0x7f for c in bb[at+4:q]):
                found=(at,L); break
        if not found: break
        out.append((found[0]-s,found[1],bytes(bb[found[0]+4:q]).decode('ascii')))
        p=found[0]
    return list(reversed(out)), p-s
# test rows 654..656 directly
for k in (654,655,656,1054,24966,72146):
    print(k,'body',body[k],'->',parse_strings(k))
print()
cnt=collections.Counter(); examples={}
for k in range(6000):
    sl,nr=parse_strings(k)
    cnt[len(sl)]+=1
    if sl and len(sl) not in examples: examples[len(sl)]=(k,sl,nr)
print('string-count hist:',cnt.most_common())
for c2 in sorted(examples): 
    k,sl,nr=examples[c2]
    print('count=%d example row %d numeric_len=%d (%s)'%(c2,k,nr,sl))
