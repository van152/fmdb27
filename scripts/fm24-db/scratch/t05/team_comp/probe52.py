import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
c8=bb[starts+33].astype(np.int64)
print('body == 73 + 4*c8(u8@33):', float((body==73+4*c8).mean()))
bad=np.flatnonzero(body!=73+4*c8)
print('residual rows',len(bad),'body hist',collections.Counter(body[bad].tolist()).most_common(6))
print('their c8:',collections.Counter(c8[bad].tolist()).most_common(5))
print('their flag:',collections.Counter(bb[starts[bad]].tolist()).most_common(5))
# check the residual = 122 rows: 201 flag=1
f1=np.flatnonzero(bb[starts]==1)
print('flag==1 rows:',len(f1),'body hist',collections.Counter(body[f1].tolist()).most_common(4))
print('flag==1: body-122-4*0 ==', collections.Counter((body[f1]-122).tolist()).most_common(4))
