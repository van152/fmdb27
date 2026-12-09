import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
c16=bb[starts+33].astype(np.int32)|(bb[starts+34].astype(np.int32)<<8)
print('count@+33 range',c16.min(),c16.max())
diff=body-73-4*c16
print('body - 73 - 4*count@33 : hist',collections.Counter(diff.tolist()).most_common(8))
print('exact match frac', float((diff==0).mean()))
# maybe count is u8 at +33
c8=bb[starts+33].astype(np.int64)
print('body-73-4*c8 hist',collections.Counter((body-73-4*c8).tolist()).most_common(6))
