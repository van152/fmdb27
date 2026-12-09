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
        out.append(found[0]-s); p=found[0]
    return out[::-1] if out else []
hasstr=np.zeros(cnt,bool); nstr=np.zeros(cnt,int)
for k in range(cnt):
    st=parse(k); nstr[k]=len(st); hasstr[k]=bool(st)
print('rows with strings:',int(hasstr.sum()))
nz=~hasstr
print('no-string rows:',int(nz.sum()),'body%4 hist:',collections.Counter((body[nz]%4).tolist()))
print('string rows:',int(hasstr.sum()),'body%4 hist:',collections.Counter((body[hasstr]%4).tolist()))
# for no-string rows: last 9 bytes all zero?
sel=np.flatnonzero(nz)
tail9=np.array([bb[int(chain[k])-9:int(chain[k])].max() for k in sel])
print('no-string rows last9 max byte hist:',collections.Counter(tail9.tolist()).most_common(6))
# common suffix relative to body end among no-string rows
rows=[bb[int(starts[k]):int(chain[k])] for k in sel[:8000]]
m=min(len(r) for r in rows)
L=0
while L<m and all(int(r[len(r)-1-L])==int(rows[0][len(rows[0])-1-L]) for r in rows): L+=1
print('common tail (rel body end) len =',L,'bytes',bytes(rows[0][len(rows[0])-L:]).hex(' '))
# common prefix
P=0
while P<m and all(int(r[P])==int(rows[0][P]) for r in rows): P+=1
print('common prefix len =',P,'bytes',bytes(rows[0][:P]).hex(' '))
