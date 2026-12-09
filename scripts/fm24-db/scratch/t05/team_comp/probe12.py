import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain.npy')
starts=chain-17
ends=np.append(starts[1:], n-8)
L=(ends-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
# last k bytes per row
for k in range(4,32,2):
    tails=collections.Counter()
    for s,e in zip(starts.tolist(),ends.tolist()):
        if e-s>=k: tails[b[e-k:e]]+=1
    top=tails.most_common(3)
    print('k=%2d distinct=%5d  top: %s'%(k,len(tails),[(bytes(t).hex(' '),c) for t,c in top]))
print()
# head bytes per row
for k in (4,8,12,16):
    heads=collections.Counter()
    for s,e in zip(starts.tolist(),ends.tolist()):
        if e-s>=k: heads[b[s:s+k]]+=1
    top=heads.most_common(3)
    print('HEAD k=%2d distinct=%5d top: %s'%(k,len(heads),[(bytes(t).hex(' '),c) for t,c in top]))
