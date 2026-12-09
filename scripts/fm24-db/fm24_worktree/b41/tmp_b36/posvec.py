"""Search 8-byte runs of 1..20 in each row; report offsets consistent across players by role."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
def runs(body, lo=1, hi=20, n=8):
    out=[]
    for i in range(len(body)-n+1):
        seg=body[i:i+n]
        if all(lo<=b<=hi for b in seg): out.append((i,list(seg)))
    return out
for nm in ['Manuel Peter Neuer','Lionel Andrés Messi Cuccittini','Paolo Cesare Maldini']:
    s,e=by[nm][0],by[nm][1]; body=d[s:e]
    rr=runs(body)
    print(f'{nm[:30]:32s} runs={rr[:6]}')
