import numpy as np, pickle, collections
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
by_pid={int(w[3]):(int(w[0]),int(w[1])) for w in W}
oracle=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_oracle.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin','rb').read()

# use 83-byte records only for clean alignment
sel=(W[:,1]-W[:,0]==83)
S=W[sel]
print('83B recs',len(S))
# for each, scan u32 offsets 0..79 for club match
hits=collections.defaultdict(int)
tot=0
for s,e,o,pid in S[:200000]:
    s=int(s); pid=int(pid)
    oc=oracle.get(pid)
    if not oc: continue
    tot+=1
    body=d[s:s+83]
    for off in range(0,80):
        v=int.from_bytes(body[off:off+4],'little')
        if v==oc['club']: hits[off]+=1
print('sample',tot)
for off,c in sorted(hits.items(), key=lambda x:-x[1])[:10]:
    print(off,c, f'{c/tot:.3f}')
