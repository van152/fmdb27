import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def U(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
def parse(k):
    s=int(starts[k]); e=int(chain[k]); p=e; out=[]
    while p-s>=6 and bb[p-1]==0:
        q=p-1; found=None
        for L in range(1,min(200,q-s-4)+1):
            at=q-L-4
            if at<s: break
            if U(at)==L and all(32<=c<0x7f for c in bb[at+4:q]):
                found=(at,L); break
        if not found: break
        out.append((found[0]-s,found[1])); p=found[0]
    return list(reversed(out)), p-s
nstr=collections.Counter(); span=collections.Counter(); scalar=collections.Counter()
rows_with=[]
for k in range(cnt):
    sl,nr=parse(k)
    nstr[len(sl)]+=1
    if sl:
        st=sl[0][0]; end=int(body[k])
        span[end-st]+=1; scalar[nr]+=1
        rows_with.append((k,int(body[k]),nr,sl))
print('string-count hist:',nstr.most_common(10))
print('scalar-part length hist (top15):',scalar.most_common(15))
print('string-span hist (top10):',span.most_common(10))
print('rows with strings:',len(rows_with))
for r in rows_with[:6]: print(r)
