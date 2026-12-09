import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
ok=(body-73)%4==0
bad=np.flatnonzero(~ok)
print('non-conforming rows:',len(bad))
print('body hist:',collections.Counter(body[bad].tolist()).most_common(12))
# For non-conforming: find k (u8@33) and check body = 34 + 4k + 39 + extra
k8=bb[starts+33].astype(np.int64)
print('k8 for bad: hist',collections.Counter(k8[bad].tolist()).most_common(8))
extra=body-(73+4*k8)
print('extra=body-73-4k8 for bad:',collections.Counter(extra[bad].tolist()).most_common(10))
# does extra parse as [u32 len][text][0] blocks?
def try_parse(k, base_off):
    s=int(starts[k]); e=int(chain[k]); p=s+base_off; acc=0; ss=[]
    while p+4<=e:
        L=u32(p)
        if L<0 or p+4+L>e or L>200: return None
        txt=bytes(bb[p+4:p+4+L])
        try: d=txt.decode('utf-8')
        except: return None
        if not all(0x20<=x<0x7f for x in txt): return None
        acc+=4+L
        ss.append(d); p+=4+L
        if p<e and bb[p]==0: acc+=1; p+=1
    return (acc,ss) if p==e else None
res=collections.Counter(); ex=[]
for kk in bad:
    k=int(kk); ex_=int(extra[kk])
    if ex_==0: res['extra0']+=1; continue
    r=try_parse(k, 73+4*int(k8[kk]))
    if r and r[0]==ex_: res['parse_ok']+=1
    elif r: res['parse_len_mismatch']+=1
    else:
        res['parse_fail']+=1
        if len(ex)<6: ex.append((k,int(body[k]),int(k8[kk]),ex_))
print('bad-row parse result:',res.most_common())
for x in ex: print(x)
