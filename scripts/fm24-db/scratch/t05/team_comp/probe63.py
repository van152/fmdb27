import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
canon=(body-73)%4==0
def U(off):
    base=starts+off
    return (bb[base].astype(np.uint64)|(bb[base+1].astype(np.uint64)<<8)
            |(bb[base+2].astype(np.uint64)<<16)|(bb[base+3].astype(np.uint64)<<24))
u16=lambda off:(bb[starts+off].astype(np.int64)|(bb[starts+off+1].astype(np.int64)<<8))
print('+0..+3 u32 = (u16@+1 << 16) ?', float((U(0)[canon]==(u16(1)[canon].astype(np.uint64)<<16)).mean()))
print('u16@+1 top:',collections.Counter(u16(1)[canon].tolist()).most_common(8))
print('u8@+0 vs u16@+1 cand pairs:',collections.Counter((bb[starts].astype(np.int64)[canon]*1000000+u16(1)[canon]).tolist()).most_common(6))
# check +1..+2 as u16 and +3 as separate u8
print()
print('byte@+3 (canon):',collections.Counter(bb[starts+3].astype(np.int64)[canon].tolist()).most_common(6))
# Tsti candidate +16: legality + correlation with known stadium counts
v16=U(16); v16c=v16[canon]
print()
print('+16 max %d ; stadium table count 48413'%int(v16c[v16c!=0xFFFFFFFF].max()))
print('+16 == 0xFFFFFFFF count %d'%int((v16c==0xFFFFFFFF).sum()))
# check byte-level: is +16 field 4B or is it 3B?
print('byte@+19 (canon):',collections.Counter(bb[starts+19].astype(np.int64)[canon].tolist()).most_common(5))
