import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
N=(body-73)//4
canon=(body-73)%4==0
# DUNI is at suffix+24 where suffix = body-39 (for canon rows)
# Verify by finding u64 at body-15..body-7?
print('=== where is DUNI in canonical rows? (offset from body end) ===')
for d in (39,15,31,23):
    # u64 at body-39+24 = body-15
    pass
for start_off in range(0,40):
    ok=0; tot=0
    for k in np.flatnonzero(canon&(N==20))[:400]:
        s=int(starts[k]); bd=int(body[k])
        hi=int.from_bytes(b[s+bd-15:s+bd-7],'little')
    break
# Direct: u64 at (body-15) for canonical rows
vals=[]
for k in np.flatnonzero(canon)[:2000]:
    s=int(starts[k]); bd=int(body[k])
    vals.append(int.from_bytes(b[s+bd-15:s+bd-7],'little'))
print('u64@body-15 sample:',vals[:5])
print('nonzero:',sum(1 for v in vals if v),'/',len(vals))
print()
print('=== check tail39 layout: u32 at body-39+j ===')
LIM={'stad':48413,'city':56293,'comp':7047,'nation':251,'team':84507,'region':2488}
for j in range(0,39,4):
    off=-39+j
    vv=[]
    for k in np.flatnonzero(canon):
        s=int(starts[k]); bd=int(body[k])
        vv.append(int.from_bytes(b[s+bd+off:s+bd+off+4],'little'))
    vv=np.array(vv,dtype=np.uint64)
    okk=''
    for nm,lim in LIM.items():
        f=float(((vv<lim)|(vv==0xFFFFFFFF)).mean())
        if f>0.99: okk+=' %s=%.3f'%(nm,f)
    print(' body%+3d dist=%-6d ff=%.3f z=%.3f%s'%(off,len(set(vv.tolist())),float((vv==0xFFFFFFFF).mean()),float((vv==0).mean()),okk))
