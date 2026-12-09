import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
N=(body-73)//4
ok=(body-73)%4==0
print('(body-73)%4==0 rows:',int(ok.sum()))
res=body[ok]-(73+4*N[ok])
print('residual hist (string bytes):',collections.Counter(res.tolist()).most_common(10))
# now full model: head34 + 4N + tail39 + strings
eq=0; bad=[]
for k in np.flatnonzero(ok):
    if res[list(np.flatnonzero(ok)).index(k)] if False else 0: pass
print()
# verify: residual == sum(5+len) for trailing NUL-terminated [u32len][text][0] blocks
mism=0; good=0; ex=[]
for k in range(cnt):
    if not ok[k]: continue
    bd=int(body[k]); Nk=int(N[k]); extra=bd-(73+4*Nk)
    if extra==0: good+=1; continue
    # bytes are located right after tail (i.e. at offset 73+4Nk) .. bd
    p=int(starts[k])+73+4*Nk; e=int(chain[k]); acc=0; strs=[]
    while p<e:
        L=u32(p)
        if L<0 or p+4+L+1>e: break
        txt=bytes(bb[p+4:p+4+L])
        acc+=4+L+1; strs.append((L,txt.decode('utf-8','replace'))); p+=4+L+1
    if acc==extra and p==e: good+=1
    else:
        mism+=1
        if len(ex)<5: ex.append((k,bd,Nk,extra,acc,strs[:3]))
print('full model exact rows: %d, mismatch %d'%(good,mism))
for x in ex: print(x)
