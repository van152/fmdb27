"""Where is the 8-byte attribute block? Look for the b34-observed byte pattern per player and count runs >=8."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
def longruns(body, lo=1, hi=20):
    out=[]; i=0
    while i<len(body):
        if lo<=body[i]<=hi:
            j=i
            while j<len(body) and lo<=body[j]<=hi: j+=1
            if j-i>=6: out.append((i,j-i))
            i=j
        else: i+=1
    return out
cnt=collections.Counter()
for nm,r in list(by.items()):
    s,e=r[0],r[1]
    if e-s<600: continue
    for a,n in longruns(d[s:e]):
        cnt[(a,n)]+=1
print('common (offset,len) of 1..20 runs:', cnt.most_common(14))
