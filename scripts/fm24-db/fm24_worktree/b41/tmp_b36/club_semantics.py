import numpy as np, pickle, collections
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
full=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_full.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin','rb').read()
sel=(W[:,1]-W[:,0]==83)
S=W[sel]
stats=collections.Counter()
examples=[]
for s,e,o,pid in S:
    s=int(s);pid=int(pid)
    seq=full.get(pid)
    if not seq or len(seq)<2: continue
    v=int.from_bytes(d[s+14:s+18],'little')
    clubs=[x[2] for x in seq]
    if v==clubs[0]: stats['first']+=1
    if v==clubs[-1]: stats['last']+=1
    if v in clubs:
        pos=clubs.index(v)
        stats['in']+=1
        stats[f'rel{pos/(len(clubs)-1):.1f}']+=1
    else: stats['notin']+=1
    if len(examples)<8 and v not in clubs:
        examples.append((pid,v,clubs[:3],clubs[-3:]))
print(stats.most_common(12))
for ex in examples: print(ex)
