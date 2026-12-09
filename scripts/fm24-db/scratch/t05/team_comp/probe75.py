import numpy as np, struct, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
T21=open('scratch/t05/team_comp/_t21.bin','rb').read()
S=181;HDR=14; C21=48413
lat=np.frombuffer(T21[ HDR+160: ],dtype=np.uint8)
def f21(i,off): return struct.unpack_from('<f',T21,HDR+i*S+off)[0]
LA=np.array([f21(i,160) for i in range(C21)],dtype=np.float32)
LO=np.array([f21(i,164) for i in range(C21)],dtype=np.float32)
def u32(p): return int(b[p])|int(b[p+1])<<8|int(b[p+2])<<16|int(b[p+3])<<24
AN={'Liverpool':(172800,53.43082,-2.96083),'ManCity':(173568,53.48314,-2.20038),
 'Arsenal':(153856,51.55506,-0.10845),'Chelsea':(161024,51.48164,-0.19095),
 'Bayern':(233728,48.21880,11.62472),'Barcelona':(436992,41.36486,2.15564),
 'PSG':(221952,48.84139,2.25306),'Juventus':(291328,45.11000,7.64110),
 'Dortmund':(231680,51.49260,7.45181),'Ajax':(253696,52.31440,4.94200),
 'Inter':(290304,45.47806,9.12400),'Milan':(281088,45.47806,9.12400),
 'Tottenham':(186112,51.60521,-0.06640),'Newcastle':(175872,54.97548,-1.62164)}
hits=collections.Counter()
for name,(d,la,lo) in AN.items():
    i=b.find(struct.pack('<Q',d)); k=int(np.searchsorted(starts,i,side='right')-1)
    s=int(starts[k]); e=int(chain[k])
    found=[]
    for off in range(0,e-s-3):
        v=u32(s+off)
        if v>=C21: continue
        if abs(float(LA[v])-la)<0.02 and abs(float(LO[v])-lo)<0.02:
            found.append(off-s)
    for o in found: hits[o]+=1
    print('%-11s row=%5d body=%3d -> stadium-ref offsets: %s'%(name,k,int(body[k]),found))
print('\noffset hist:',hits.most_common(10))
