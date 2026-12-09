import numpy as np
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
starts=np.load('scratch/t05/team_comp/_starts.npy')
ends=np.append(starts[1:], n-8)
# ASCII runs
m=np.frombuffer(b,dtype=np.uint8)
mask=(m>=0x20)&(m<0x7f)
d=np.diff(np.concatenate(([0],mask.view(np.int8),[0])))
st=np.flatnonzero(d==1); en=np.flatnonzero(d==-1)
ln=en-st
sel=np.flatnonzero(ln>=6)
print('runs>=6',len(sel))
inside=0; cross=0
crosslist=[]
for i in sel:
    s,e=int(st[i]),int(en[i])
    k=int(np.searchsorted(starts,s,side='right')-1)
    if e<=ends[k]: inside+=1
    else: cross+=1; crosslist.append((s,e,k,int(ends[k]),int(starts[k])))
print('inside',inside,'crossing',cross)
for c in crosslist[:10]: print(c)
print()
print('row starts first bytes:')
for k in [0,1,2,3,4,5,6,654,655,1054,24966,30000]:
    s=int(starts[k]); e=int(ends[k])
    print(k,'L',e-s,'head',b[s:s+20].hex(' '),'| tail',b[max(s,e-24):e].hex(' '))
