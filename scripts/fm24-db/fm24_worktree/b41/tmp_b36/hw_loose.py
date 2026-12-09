"""Loose joint scan: heights 165-205 and weights 60-100 anywhere adjacent, then check consistency."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
names=list(by)[:3000]
cnt=collections.Counter()
for nm in names:
    s,e=by[nm][0],by[nm][1]
    if e-s<600: continue
    body=d[s:e]
    for off in range(0,min(220,len(body)-1)):
        a,b=body[off],body[off+1]
        if 165<=b<=205 and 55<=a<=105: cnt[off]+=1
print('offset hits (w,h):',cnt.most_common(10))
