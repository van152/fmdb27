import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u16(off): return (bb[(starts+off).clip(0,n-2)].astype(np.int64)|(bb[(starts+off+1).clip(0,n-1)].astype(np.int64)<<8))
for off in (32,33,31,30,1,2,3,4,5,6,7):
    for w,get in ((2,lambda o:u16(o)),(1,lambda o:bb[(starts+o).clip(0,n-1)].astype(np.int64))):
        v=get(off)
        hit=None
        # try body == A + B*v for small A,B
        for A in (0,):
            for B in (1,2,3,4,5,6,7,8):
                d=body-A-B*v
                if (d==0).mean()>0.98: hit=(A,B,float((d==0).mean()))
        if hit: print('off%d w%d -> %s'%(off,w,hit))
# try body == C + B*count where C varies: check body - B*v distribution
for off,w in ((33,2),(32,2)):
    v=u16(off)
    for B in (4,):
        d=body-B*v
        print('off%d B=%d: body-4v hist top8'%(off,B),collections.Counter(d.tolist()).most_common(8))
