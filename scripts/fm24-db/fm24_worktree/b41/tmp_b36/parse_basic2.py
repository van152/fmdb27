import numpy as np, collections, struct
p=r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin'
d=open(p,'rb').read()
count=struct.unpack_from('<I',d,0)[0]
# alignment-aware scan: positions where u32(pid) equals u32(next pid), any alignment
res=[]
for sh in range(4):
    n=(len(d)-sh)//4
    v=np.frombuffer(d[sh:sh+n*4],dtype='<u4')
    m=n-2
    mask=(v[1:m+1]==v[2:m+2])&(v[1:m+1]>0)&(v[1:m+1]<2_100_000_000)
    idx=np.nonzero(mask)[0]
    for i in idx:
        res.append((int((i+1)*4+sh), int(v[i]), int(v[i+1])))
res.sort()
print('cands',len(res))
# now walk: expect ordinals 0,1,2,... sequential; record start after previous record end
walk=[]
prev=4  # header is 4 bytes: 5b 0a 0a 00
expect=0
skipped=0
for pos,ordv,pid in res:
    if pos < prev+1:  # overlap
        continue
    if ordv==expect:
        walk.append((prev,pos+8,expect,pid))
        prev=pos+8
        expect+=1
    else:
        skipped+=1
print('walked',len(walk),'expect',expect,'skipped',skipped,'prev',prev,'filelen',len(d))
lens=np.array([e-s for s,e,_,_ in walk])
print('len hist',collections.Counter(lens.tolist()).most_common(10))
bad=[w for w in walk if not (5<=w[0])]
print('first',walk[:3],'last',walk[-2:])
np.save(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy', np.array([[s,e,o,pid] for s,e,o,pid in walk],dtype=np.uint64))
