import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
canon=(body-73)%4==0
def U(off):
    base=starts+off
    return (bb[base].astype(np.uint64)|(bb[base+1].astype(np.uint64)<<8)
            |(bb[base+2].astype(np.uint64)<<16)|(bb[base+3].astype(np.uint64)<<24))
v24=U(24); v29=U(29); v16=U(16); v12=U(12)
print('== +24 == FF in canonical:',int(((v24==0xFFFFFFFF)&canon).sum()),'/',int(canon.sum()))
print('== +24 values (non-FF, non-canon):',collections.Counter(v24[(v24!=0xFFFFFFFF)].tolist()).most_common(5))
print()
print('== +29 (canonical): FF=%d zero=%d'%(int(((v29==0xFFFFFFFF)&canon).sum()),int(((v29==0)&canon).sum())))
nz=v29[(v29!=0xFFFFFFFF)&canon]
print('   +29 range (canon,%d vals): %d..%d'%(len(nz),int(nz.min()),int(nz.max())))
vals,cnts=np.unique(nz,return_counts=True)
print('   +29 top:',[(int(vals[i]),int(cnts[i])) for i in np.argsort(-cnts)[:8]])
print()
print('== +16 (canonical): FF=%d'%int(((v16==0xFFFFFFFF)&canon).sum()))
nz16=v16[(v16!=0xFFFFFFFF)&(v16!=0)&canon]
print('   +16 range: %d..%d  n=%d'%(int(nz16.min()),int(nz16.max()),len(nz16)))
print('   +16 top:',[(int(vals[i]),int(cnts[i])) for vals,cnts in [np.unique(nz16,return_counts=True)] for i in np.argsort(-cnts)[:6]])
print()
print('== +12 (canonical): FF=%d'%int(((v12==0xFFFFFFFF)&canon).sum()))
nz12=v12[(v12!=0xFFFFFFFF)&(v12!=0)&canon]
print('   +12 range: %d..%d n=%d'%(int(nz12.min()),int(nz12.max()),len(nz12)))
print()
# is +12 = enum (0..4)? +16 = enum?
for off in (12,13,16,17,29):
    v=U(off)
    lo=v[(v<256)]
    print('off %d: frac<256 = %.3f  frac<8 = %.4f'%(off,float((v<256).mean()),float((v<8).mean())))
