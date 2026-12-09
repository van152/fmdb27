import numpy as np, struct
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
T21=open('scratch/t05/team_comp/_t21.bin','rb').read()
S=181;HDR=14;C21=48413
def f21(i,off): return struct.unpack_from('<f',T21,HDR+i*S+off)[0]
def d21(i): return struct.unpack_from('<I',T21,HDR+i*S+172)[0]
LA=np.array([f21(i,160) for i in range(C21)],dtype=np.float64)
LO=np.array([f21(i,164) for i in range(C21)],dtype=np.float64)
DU=np.array([d21(i) for i in range(C21)],dtype=np.uint64)
def u32(p): return int(b[p])|int(b[p+1])<<8|int(b[p+2])<<16|int(b[p+3])<<24
AN={'Liverpool':(172800,53.43082,-2.96083),'ManCity':(173568,53.48314,-2.20038),
 'Arsenal':(153856,51.55506,-0.10845),'Chelsea':(161024,51.48164,-0.19095),
 'Bayern':(233728,48.21880,11.62472),'Barcelona':(436992,41.36486,2.15564),
 'PSG':(221952,48.84139,2.25306),'Juventus':(291328,45.11000,7.64110),
 'Dortmund':(231680,51.49260,7.45181),'Ajax':(253696,52.31440,4.94200),
 'Inter':(290304,45.47806,9.12400),'Milan':(281088,45.47806,9.12400),
 'Tottenham':(186112,51.60521,-0.06640),'Newcastle':(175872,54.97548,-1.62164)}
for name,(d,la,lo) in AN.items():
    near=np.flatnonzero((np.abs(LA-la)<0.02)&(np.abs(LO-lo)<0.02))
    i=b.find(struct.pack('<Q',d)); k=int(np.searchsorted(starts,i,side='right')-1)
    s=int(starts[k]); e=int(chain[k])
    # search for rdui values of any near-row
    found=[]
    for off in range(0,e-s-3):
        v=u32(s+off)
        if v in near: found.append((off-s,v))
    print('%-11s row=%5d body=%3d near_t21=%s found=%s'%(name,k,int(body[k]),near[:4].tolist(),found[:4]))
