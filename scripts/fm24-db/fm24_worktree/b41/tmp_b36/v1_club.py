"""v1 rows: locate club duni offset distribution (need fixed offset)."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
oracle=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_oracle.pkl','rb'))
full=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_full.pkl','rb'))
# collect v1 rows and their first 300 bytes; find club at fixed offsets
cand=collections.Counter()
n=0
for s,e,o,pid,nm in rows:
    if d[s+4]!=1: continue
    oc=oracle.get(pid)
    if not oc: continue
    body=d[s:min(s+400,e)]
    n+=1
    for off in range(0,len(body)-3):
        if int.from_bytes(body[off:off+4],'little')==oc['club']:
            cand[off]+=1
            break
print('v1 rows with oracle',n)
print('first-hit offsets',cand.most_common(12))
