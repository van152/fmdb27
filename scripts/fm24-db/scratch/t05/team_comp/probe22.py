import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
ends=chain+13
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def U(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
# For each row: scan backward from body end for string blocks: [nul-terminated text][u32 len][text]
# Instead: find all (len_u32, text) blocks aligned anywhere, then see relative offsets
recs=[]
for k in range(0,600):
    s=int(starts[k]); bd=int(chain[k]); L=bd-s
    hits=[]
    p=s
    while p+4<=bd:
        v=U(p)
        if 1<=v<=120 and p+4+v<=bd+8:
            txt=b[p+4:p+4+v]
            if all(32<=c<0x80 for c in txt) and (p+4+v>=bd or b[p+4+v] in (0,)):
                hits.append((p-s, v, txt.decode('utf-8','replace')))
                p+=4+v
                if p<bd and b[p]==0: p+=1
                continue
        p+=1
    if hits: recs.append((k,L,hits))
print('rows with string blocks (first 600):',len(recs))
for k,L,h in recs[:12]:
    print('row %4d body=%3d'%(k,L), [(o,v,t) for o,v,t in h])
