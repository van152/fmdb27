import numpy as np, json, struct, collections
S=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/people_strict.npy')  # pos of ordinal word
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
# For each strict trailer, find the nearest preceding name anchor (FFFFFFFF 00 <len> <name> <dob>)
# Approach: build sorted list of anchor dob end positions; then for each trailer position, find anchor whose dob_end < trailer pos and closest
rows=[]
with open(r'D:/tmp/fm24/archive/people_bins/people_candidate_rows.jsonl',encoding='utf-8') as f:
    for line in f:
        r=json.loads(line)
        rows.append((r['dob_offset']+4, r['name'], r['start_offset'], r['end_offset']))
rows.sort()
ends=np.array([r[0] for r in rows])
names=[r[1] for r in rows]
pos=S[:,0]
idx=np.searchsorted(ends, pos, side='right')-1
print('anchors',len(rows),'strict trailers',len(S))
bad=np.sum(idx<0)
print('trailers with no preceding anchor',bad)
# distribution of distance trailer - dob_end
dist=pos-ends[np.clip(idx,0,None)]
print('dist pct', np.percentile(dist,[1,10,25,50,75,90,99]).tolist())
# uniqueness of names per pid
from collections import Counter
pairs=collections.defaultdict(set)
for k in range(len(S)):
    if idx[k]<0: continue
    pairs[int(S[k,2])].add(names[idx[k]])
print('pids',len(pairs),'with 1 name',sum(1 for v in pairs.values() if len(v)==1))
# Messi
for pid in (7458500,1510566,67052513,735216):
    print(pid, list(pairs.get(pid,[]))[:3])
