import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
bb=np.frombuffer(b,dtype=np.uint8)
def U(p):
    return (int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24)
# for body==73 rows, profile u32 at offsets 1+4j
sub=np.load('scratch/t05/team_comp/_sub73.npy')
def u32_of(sub,off):
    return (sub[:,off].astype(np.uint32)|(sub[:,off+1].astype(np.uint32)<<8)
            |(sub[:,off+2].astype(np.uint32)<<16)|(sub[:,off+3].astype(np.uint32)<<24))
print('=== u32 slots at +1+4j (body==73 rows, n=%d)'%len(sub))
for j in range(18):
    off=1+4*j
    v=u32_of(sub,off)
    vals,cnts=np.unique(v,return_counts=True)
    top=np.argsort(-cnts)[:3]
    t=' | '.join('%d x%d'%(int(vals[i]),int(cnts[i])) for i in top)
    print('slot %2d @+%-3d distinct=%-6d  %s'%(j,off,len(vals),t))
