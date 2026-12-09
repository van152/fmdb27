import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
bb=np.frombuffer(b,dtype=np.uint8)
def U(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
def back(k,nblk=4):
    s=int(starts[k]); e=int(chain[k])
    out=[]; p=e
    for _ in range(nblk):
        if p-4 < s: return None
        if bb[p-1]!=0: return None      # NUL terminator
        p-=1
        # find start: unknown, search len prefix such that len==(p-(q+4))
        found=None
        for L in range(0,min(120,p-s-4)+1):
            q=p-L-4
            if q<s: break
            if U(q)==L:
                txt=bytes(bb[q+4:p])
                if all(32<=c<0x80 for c in txt):
                    found=(q,L,txt); break
        if not found: return None
        q,L,txt=found
        out.append((q,L,txt.decode('ascii','replace'))); p=q
    return out,p
ok=0; firstp=[]
for k in range(3000):
    r=back(k)
    if r: ok+=1; firstp.append(r[1]-int(starts[k]))
print('back-parse 4 blocks OK in first 3000:',ok)
print('numeric-block end offsets:',collections.Counter(firstp).most_common(8))
for k in (655,654,1054,24966):
    print('row',k,back(k))
