import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
# Hypothesis: fixed layout = head(28) + u16?? Let's use the modal row 56/59 template
# Take modal body=73 rows with c16==0 and offset-align them
N=(body-73)//4
idx=np.flatnonzero((body==73)&(N==0))
print('body=73 rows:',len(idx))
sub=np.stack([np.frombuffer(b[int(starts[k]):int(starts[k])+73],dtype=np.uint8) for k in idx[:20000]])
# find byte columns that are ALWAYS equal within a row region
print('\ncolumn profile (n=%d):'%len(sub))
for d in range(73):
    c=sub[:,d]; v,cn=np.unique(c,return_counts=True)
    print('%2d dist=%-3d top=%3d x%-6d'%(d,len(v),int(v[np.argmax(cn)]),int(cn.max())))
