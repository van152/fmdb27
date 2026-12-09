import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
ends=chain+13
body=(chain-starts).astype(np.int64)
# locate row whose trailer is at 132352
k=int(np.searchsorted(chain,132352))
print('row with trailer@132352 ->',k,'chain[k]=',int(chain[k]),'start=',int(starts[k]),'body=',int(body[k]),'end=',int(ends[k]))
s=int(starts[k]); e=int(ends[k])
for i in range(s,e,16):
    ch=b[i:min(i+16,e)]
    print('  %+4d %-47s %s'%(i-s,ch.hex(' '),''.join(chr(c) if 32<=c<127 else '.' for c in ch)))
print()
print('text runs inside this row:')
bb=np.frombuffer(b,dtype=np.uint8)
mask=(bb>=0x20)&(bb<0x7f)
d=np.diff(np.concatenate(([0],mask.view(np.int8),[0])))
st=np.flatnonzero(d==1); en=np.flatnonzero(d==-1)
for a,c in zip(st.tolist(),en.tolist()):
    if s<=a<e and c-a>=3:
        print('   +%-4d len=%-3d %r  prefix4=%s'%(a-s,c-a,b[a:c].decode('utf-8','replace'), b[max(0,a-4):a].hex(' ')))
