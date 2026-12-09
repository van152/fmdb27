import numpy as np
starts=np.load('scratch/t05/team_comp/_starts.npy')
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
ends=np.append(starts[1:], n-8)
L=ends-starts
def rowinfo(off):
    k=int(np.searchsorted(starts,off,side='right')-1)
    return k,int(starts[k]),int(ends[k])
def dump(a,ln,base):
    for i in range(a,a+ln,16):
        ch=b[i:i+16]
        print('%9d %+4d %-47s %s'%(i,i-base,ch.hex(' '),''.join(chr(c) if 32<=c<127 else '.' for c in ch)))
for probe in (132317, 7612732, 2973733, 222913):
    k,s,e=rowinfo(probe)
    print('=== offset',probe,'-> row',k,'start',s,'end',e,'L',e-s)
    dump(s,min(e-s,200),s)
    print()
