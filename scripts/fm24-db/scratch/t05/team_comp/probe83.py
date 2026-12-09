import numpy as np, collections, json
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def U32(off):
    ok=body>=off+4
    base=(starts+off)[ok]
    v=(bb[base].astype(np.uint64)|(bb[base+1].astype(np.uint64)<<8)
       |(bb[base+2].astype(np.uint64)<<16)|(bb[base+3].astype(np.uint64)<<24))
    return v
LIM={'stadium':48413,'city':56293,'comp':7047,'nation':251,'region':2488,'team':84507}
print('%-4s %-6s %-6s %-7s %-8s %-7s %s'%('off','n','dist','FF','best_ref','fit%','i32range'))
rows=[]
for off in range(0,70,1):
    vv=U32(off)
    ff=float((vv==0xFFFFFFFF).mean()); z=float((vv==0).mean())
    best=min(((nm,float(((vv<lim)|(vv==0xFFFFFFFF)).mean())) for nm,lim in LIM.items()),key=lambda x:-x[1])
    i=vv.astype(np.int64); i=np.where(i>0x7FFFFFFF,i-0x100000000,i)
    rows.append(dict(off=off,n=int(len(vv)),distinct=len(set(vv.tolist())),ff=ff,zero=z,
        ref=best[0],fit=best[1],i32min=int(i.min()),i32max=int(i.max())))
    if off%4==0 or off in (29,30,56,57,44):
        print('+%-3d %-6d %-6d %-7.3f %-8s %-7.4f %d..%d'%(off,len(vv),len(set(vv.tolist())),ff,best[0],best[1],int(i.min()),int(i.max())))
json.dump(rows,open('scratch/t05/team_comp/_slots.json','w'),indent=1)
