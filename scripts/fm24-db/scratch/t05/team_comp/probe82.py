import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
N=(body-73)//4
idx=np.flatnonzero((body==73)&(N==0))
sub=np.stack([np.frombuffer(b[int(starts[k]):int(starts[k])+73],dtype=np.uint8) for k in idx])
# candidate 8-byte DUNI (unique_id) inside head: find 8B slot where lo==hi and it's large
print('=== 8B repeated-u32 (duni) search inside 73B head ===')
for off in range(0,66):
    lo=sub[:,off].astype(np.uint64)|(sub[:,off+1].astype(np.uint64)<<8)|(sub[:,off+2].astype(np.uint64)<<16)|(sub[:,off+3].astype(np.uint64)<<24)
    hi=sub[:,off+4].astype(np.uint64)|(sub[:,off+5].astype(np.uint64)<<8)|(sub[:,off+6].astype(np.uint64)<<16)|(sub[:,off+7].astype(np.uint64)<<24)
    eq=float((lo==hi).mean())
    if eq>0.30:
        print('off %2d eq=%.3f  lo-range %d..%d  nonFF=%d'%(off,eq,int(lo.min()),int(lo.max()),int((lo!=0xFFFFFFFF).sum())))
print()
print('=== +12 u32: 97.4%% FF. non-FF sample ===')
v=np.frombuffer(b,dtype=np.uint8)
q=sub[:,12].astype(np.uint64)|(sub[:,13].astype(np.uint64)<<8)|(sub[:,14].astype(np.uint64)<<16)|(sub[:,15].astype(np.uint64)<<24)
nz=q[q!=0xFFFFFFFF]
print('non-FF n=%d values top:'%len(nz),[(int(x),int(c)) for x,c in collections.Counter(nz.tolist()).most_common(5)])
print('range',int(nz.min()),int(nz.max()))
