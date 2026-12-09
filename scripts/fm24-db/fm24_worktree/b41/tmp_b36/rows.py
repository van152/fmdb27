import numpy as np, json, collections
S=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/people_strict.npy')  # (pos_of_ordinal, ord, pid)
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
# row boundaries: end = pos+12 ; start = prev end (first row start: first anchor - 5)
ends=S[:,0]+12
starts=np.concatenate([[S[0,0]], ends[:-1]])
order=np.argsort(S[:,0])
S=S[order]; ends=starts=None
# recompute sorted
S=S[np.argsort(S[:,0])]
ends=S[:,0]+12
starts=np.concatenate([[S[0,0]], ends[:-1]])
print('rows',len(S),'first start',starts[0],'last end',ends[-1],'filelen',len(d))
# name anchors
anchors=[]
with open(r'D:/tmp/fm24/archive/people_bins/people_candidate_rows.jsonl',encoding='utf-8') as f:
    for line in f:
        r=json.loads(line)
        anchors.append((r['start_offset'], r['dob_offset']+4, r['name']))
anchors.sort()
astart=np.array([a[0] for a in anchors])
print('anchors',len(anchors))
# for each row, find anchors inside
idx_lo=np.searchsorted(astart, starts, side='left')
idx_hi=np.searchsorted(astart, ends, side='left')
cnt=idx_hi-idx_lo
print('anchors per row', collections.Counter(cnt.tolist()).most_common(8))
# name of row = first anchor in row (row order should follow person order)
names=[None]*len(S)
for i in range(len(S)):
    if cnt[i]>0:
        a=anchors[idx_lo[i]]
        names[i]=(a[2], int(cnt[i]))
print('rows with name',sum(1 for n in names if n))
# test known
want={'Lionel Andrés Messi Cuccittini':7458500,'Sergio Busquets Burgos':1510566,'Jordi Alba Ramos':67052513,'Cristiano Ronaldo dos Santos Aveiro':735216}
pid2row={int(p):i for i,(_,o,p) in enumerate(S)}
for nm,pid in want.items():
    i=pid2row.get(pid)
    print(nm,'->row',i,'name at row',names[i] if i is not None else None)
np.save(r'D:/tmp/fm24-wtb36/tmp_b36/row_bounds.npy', np.stack([starts,ends],axis=1))
import pickle
pickle.dump(names, open(r'D:/tmp/fm24-wtb36/tmp_b36/row_names.pkl','wb'))
