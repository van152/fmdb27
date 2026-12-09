import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
# 1) verify trailer A==B and rdui==ordinal (plain, explicit)
bad_rdui=[];bad_pair=[]
for k in range(0,cnt,7):
    p=int(chain[k])
    if u32(p)!=k: bad_rdui.append(k)
    if u32(p+4)!=u32(p+8): bad_pair.append(k)
print('sampled 1/7: bad rdui',len(bad_rdui),'bad duni pair',len(bad_pair))
# 2) canonical rows: body == 73 + 4*u16@33
c16=bb[starts+33].astype(np.int64)|(bb[starts+34].astype(np.int64)<<8)
canon=(body==73+4*c16)
print('canonical rows:',int(canon.sum()),'/',cnt,'(',round(100*canon.mean(),2),'%)')
print('non-canonical bodies:',collections.Counter(body[~canon].tolist()).most_common(10))
np.save('scratch/t05/team_comp/_canon.npy',canon)
