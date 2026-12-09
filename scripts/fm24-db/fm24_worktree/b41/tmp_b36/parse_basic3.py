import numpy as np, collections, struct
p=r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin'
d=open(p,'rb').read()
count=struct.unpack_from('<I',d,0)[0]
# collect candidate (pos_first_pid, ordinal, pid) at any alignment
cand=collections.defaultdict(list)
for sh in range(4):
    n=(len(d)-sh)//4
    v=np.frombuffer(d[sh:sh+n*4],dtype='<u4')
    m=n-2
    mask=(v[1:m+1]==v[2:m+2])&(v[1:m+1]>0)&(v[1:m+1]<2_100_000_000)
    idx=np.nonzero(mask)[0]
    for i in idx:
        cand[int(v[i])].append(int((i+1)*4+sh))
walk=[]; prev=5; fails=0
for i in range(count):
    best=None
    for pos in cand.get(i,()):
        L=pos+8-prev
        if 20<=L<=90:
            if best is None or pos<best: best=pos
    if best is None:
        fails+=1
        # try allow longer
        for pos in cand.get(i,()):
            L=pos+8-prev
            if 20<=L<=400:
                if best is None or pos<best: best=pos
    if best is None:
        print('fail at',i,'prev',prev, 'cands',cand.get(i,[])[:5]); break
    walk.append((prev,best+8,i,int(np.frombuffer(d[best+4:best+8],dtype='<u4')[0])))
    prev=best+8
print('walked',len(walk),'of',count,'fails',fails,'end',prev,'filelen',len(d))
lens=np.array([e-s for s,e,_,_ in walk])
print('len hist',collections.Counter(lens.tolist()).most_common(12))
print('start tag hist',collections.Counter(d[s] for s,e,_,_ in walk).most_common(5))
print('variant hist',collections.Counter(d[s+1] for s,e,_,_ in walk).most_common(5))
np.save(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy', np.array(walk,dtype=np.uint64))
