import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
SIG=bytes.fromhex('01006c0701006c0701006c071a01006c07')
print('signature len',len(SIG))
offs_rel_start=[]; offs_rel_trailer=[]
kc=0
for k in range(cnt):
    s=int(starts[k]); e=int(chain[k])
    seg=b[s:e]
    i=seg.find(SIG)
    if i>=0:
        kc+=1; offs_rel_start.append(i); offs_rel_trailer.append(int(body[k])-i)
print('rows containing signature:',kc,'/',cnt)
print('rel-to-start hist (top10):',collections.Counter(offs_rel_start).most_common(10))
print('rel-to-trailer hist (top10):',collections.Counter(offs_rel_trailer).most_common(10))
