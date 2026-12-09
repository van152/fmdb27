import numpy as np
c={k:np.load(f'cls{k}.npy') for k in (1,2,3,4,5)}
a=np.concatenate([c[1],c[2],c[3]])
def g32(x,i): return x[:,i:i+4].copy().view('<u4').ravel().astype(np.int64)
def pair(i,j,label,arr=a):
    A=g32(arr,i); B=g32(arr,j)
    print(f'--- {label}: (@{i},@{j})')
    print(f'   A uniq={len(np.unique(A))} B uniq={len(np.unique(B))} Anull={(A==-1).sum()} Bnull={(B==-1).sum()}')
    print(f'   null pattern same: {int(((A==-1)==(B==-1)).sum())} / {len(A)}')
    m=(A>=0)&(B>=0)
    ua,inv=np.unique(A[m],return_inverse=True)
    # bijection test: for each A value, are B values all equal?
    order=np.lexsort((B[m],A[m]))
    A2=A[m][order]; B2=B[m][order]
    change=np.flatnonzero(np.diff(A2)!=0)+1
    segA=np.split(A2,change); segB=np.split(B2,change)
    multi=[s for s in segB if len(np.unique(s))>1]
    print(f'   non-null pairs={m.sum()} distinct A={len(segA)} A-values with >1 B: {len(multi)}')
    if multi:
        print('     e.g.',[(int(np.unique(s)[0]) if True else 0) for s in multi[:3]])
        s=multi[0]; print('     Bset size',len(np.unique(s)), np.unique(s)[:8].tolist())
    d=(B[m]-A[m])
    u,cnt=np.unique(d,return_counts=True)
    print(f'   delta uniq={len(u)} top=',list(zip(u[np.argsort(cnt)[::-1][:8]].tolist(), np.sort(cnt)[::-1][:8].tolist())))
    print(f'   A range {A[m].min()}..{A[m].max()}  B range {B[m].min()}..{B[m].max()}')
pair(2,6,'nation (Pnti)')
pair(10,14,'club (Pcti)')
pair(18,22,'Pnai')
pair(26,30,'second nation')
# per-class
for k in (1,2,3):
    print('#### class',k)
    pair(2,6,'nation',c[k]); pair(10,14,'club',c[k]); pair(18,22,'Pnai',c[k]); pair(26,30,'2nd nat',c[k])
