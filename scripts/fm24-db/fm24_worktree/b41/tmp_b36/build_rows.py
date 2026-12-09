import numpy as np, json, pickle, collections
S=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/people_strict.npy')
S=S[np.argsort(S[:,0])]
ends=S[:,0]+12
starts=np.concatenate([[45], ends[:-1]])
anchors=[]
with open(r'D:/tmp/fm24/archive/people_bins/people_candidate_rows.jsonl',encoding='utf-8') as f:
    for line in f:
        r=json.loads(line)
        anchors.append((r['start_offset'], r['dob_offset']+4, r['name']))
anchors.sort()
astart=np.array([a[0] for a in anchors])
lo=np.searchsorted(astart, starts, side='left'); hi=np.searchsorted(astart, ends, side='left')
rows=[]
by_name={}
for i in range(len(S)):
    nm=anchors[lo[i]][2] if hi[i]>lo[i] else None
    rows.append((int(starts[i]), int(ends[i]), int(S[i,1]), int(S[i,2]), nm))
    if nm: by_name.setdefault(nm,[]).append(i)
pickle.dump(rows, open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','wb'))
pickle.dump(by_name, open(r'D:/tmp/fm24-wtb36/tmp_b36/by_name.pkl','wb'))
print('rows',len(rows),'named',len(by_name),'dupnames',sum(1 for v in by_name.values() if len(v)>1))
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
basic={int(w[3]):(int(w[0]),int(w[1]),int(w[2])) for w in W}
print('basic pids',len(basic))
miss=sum(1 for r in rows if r[3] not in basic)
print('rows without basic record',miss)
for nm in ['Lionel Andrés Messi Cuccittini','Kylian Mbappé Lottin','Erling Braut Haaland','David de Gea Quintana','Manuel Peter Neuer']:
    v=by_name.get(nm)
    if not v: print('MISS',nm); continue
    i=v[0]; print(nm, '-> row', i, 'pid', rows[i][3], 'basic', basic.get(rows[i][3]))
