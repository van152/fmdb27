import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def U(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
def blocks(k):
    s=int(starts[k]); bd=int(chain[k]); e=s+bd
    out=[]; p=s
    while p+4<=e:
        v=U(p)
        if 1<=v<=200 and p+4+v<=e:
            txt=b[p+4:p+4+v]
            try: dec=txt.decode('utf-8')
            except: dec=None
            if dec and dec.isprintable() and (p+4+v==e or b[p+4+v]==0):
                out.append((p-s,v,dec)); p+=4+v; continue
        p+=1
    return out
ok=0; tot=0; posrel=collections.Counter()
for k in range(2000):
    bl=blocks(k)
    if bl:
        ok+=1
        # position relative to row END
        for o,v,t in bl: posrel[int(chain[k])-(int(starts[k])+o)]+=1
    tot+=1
print('rows with string blocks (2000):',ok,'/',tot)
print('rel-to-trailer offsets top:',posrel.most_common(10))
for k in range(80):
    bl=blocks(k)
    if bl: print('row %4d body=%3d'%(k,body[k]),bl)
