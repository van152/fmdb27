import numpy as np, collections, struct
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
basic={int(w[3]):(int(w[0]),int(w[1]),int(w[2])) for w in W}
p=r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin'
d=open(p,'rb').read()
out=[]
for sh in range(4):
    n=(len(d)-sh)//4
    v=np.frombuffer(d[sh:sh+n*4],dtype='<u4')
    m=n-1
    idx=np.nonzero(v[:m]==v[1:m+1])[0]
    sel=v[idx]
    keep=np.isin(sel,np.fromiter(basic.keys(),dtype=np.uint32,count=len(basic)))
    for j in np.nonzero(keep)[0]:
        i=int(idx[j]); pid=int(sel[j]); pos=i*4+sh
        ordv=int(v[i-1]) if i>0 else None
        out.append((pid,pos,ordv))
print('pairs',len(out))
match=0; tot=0
for pid,pos,ordv in out:
    bo=basic[pid][2]
    tot+=1
    if ordv==bo: match+=1
print('ordinal matches',match,'/',tot, f'{match/tot:.4f}')
# show mismatches
mm=[(x,basic[x[0]][2]) for x in out if x[2]!=basic[x[0]][2]][:10]
print('mismatch sample',mm)
