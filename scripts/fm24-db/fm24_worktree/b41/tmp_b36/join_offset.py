"""Find the row offset holding the hist joined date (year,doy) — validated over 10k persons."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
join=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/join_dates.pkl','rb'))
# For each person with join date, search the packed date in the row
cnt=collections.Counter(); tot=0
for i,(s,e,o,pid,nm) in enumerate(rows):
    j=join.get(pid)
    if not j: continue
    y,doy=j
    packed=(y<<16)|doy
    pat=packed.to_bytes(4,'little')
    body=d[s:e]
    off=body.find(pat)
    if off<0: continue
    tot+=1
    # record every occurrence within first 300 bytes for stability check
    for k in range(len(body)-3):
        if body[k:k+4]==pat and k<350: cnt[(d[s+4],k)]+=1
print('persons with match somewhere',tot)
print('offset by variant',cnt.most_common(12))
