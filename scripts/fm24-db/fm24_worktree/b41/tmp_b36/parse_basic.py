import numpy as np, collections, struct, json, sys
p=r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin'
d=open(p,'rb').read()
count=struct.unpack_from('<I',d,0)[0]
print('count',count,'filelen',len(d))
n=len(d)//4
u=np.frombuffer(d[:n*4],dtype='<u4')
# map ordinal value -> positions (aligned)
pos_by_ord=collections.defaultdict(list)
ords=u.tolist()
for i,v in enumerate(ords):
    if v<=count+2:
        pos_by_ord[v].append(i*4)
print('ordinal slots',len(pos_by_ord))
start=4
recs=[]
ok=0
for i in range(count):
    cand=[q for q in pos_by_ord.get(i,[]) if q>=start+2]
    # need u32 at q+4 == u32 at q+8 (pid pair)
    pick=None
    for q in cand:
        if q+8+4<=len(d):
            a=struct.unpack_from('<I',d,q+4)[0]
            b=struct.unpack_from('<I',d,q+8)[0]
            if a==b and a>0:
                pick=(q,a); break
    if not pick:
        print('FAIL ordinal',i,'start',start,'cands',cand[:5]); break
    q,pid=pick
    recs.append((start,q+12,i,pid))
    start=q+12
    ok+=1
print('parsed',ok,'of',count,'end',start,'filelen',len(d))
lens=np.array([e-s for s,e,_,_ in recs])
print('len hist',collections.Counter(lens.tolist()).most_common(12))
print('variant hist',collections.Counter(d[s+1] for s,_,_,_ in recs if s+1<len(d)).most_common(10))
print('tail bytes after last', d[start:start+40].hex(' '))
np.save(r'D:/tmp/fm24-wtb36/tmp_b36/basic_recs.npy', np.array([[s,e,i,pid] for s,e,i,pid in recs],dtype=np.uint64))
