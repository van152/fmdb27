import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
N=(body-73)//4
canon=(body-73)%4==0
# suffix starts at +34 (verified ascending array at +34 length 4N)
# suffix = body - (34+4N) = 39 bytes
print('suffix len check:', collections.Counter((body-34-4*N)[canon].tolist()).most_common(4))
SUF=34+4*N   # offset of suffix start
LIM={'stad':48413,'city':56293,'comp':7047,'nation':251,'team':84507,'region':2488}
print()
print('=== suffix u32 slots (rel. to suffix start) ===')
for j in range(0,9):
    off=SUF+4*j
    m=canon&(body>off+3)
    base=(starts+off)[m]
    v=(bb[base].astype(np.uint64)|(bb[base+1].astype(np.uint64)<<8)
       |(bb[base+2].astype(np.uint64)<<16)|(bb[base+3].astype(np.uint64)<<24))
    i32=v.astype(np.int64); i32=np.where(i32>0x7FFFFFFF,i32-0x100000000,i32)
    okk=''
    for nm,lim in LIM.items():
        f=float(((v<lim)|(v==0xFFFFFFFF)).mean())
        if f>0.995: okk+=' %s'%nm
    print('suf+%2d n=%d dist=%-5d ff=%.3f z=%.3f |v|max=%d ref=%s'%(
        4*j,int(m.sum()),len(set(v.tolist())),float((v==0xFFFFFFFF).mean()),float((v==0).mean()),int(np.abs(i32).max()),okk))
print()
print('=== bytes 34..38 (non-grid head of suffix) ===')
for d in range(0,5):
    base=(starts+SUF+d)[canon]
    col=bb[base]; vals,cnts=np.unique(col,return_counts=True)
    print(' suf+%d dist=%d top=%d x%d'%(d,len(vals),int(vals[np.argmax(cnts)]),int(cnts.max())))
