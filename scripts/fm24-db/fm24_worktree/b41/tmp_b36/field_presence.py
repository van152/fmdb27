"""Is `ff 00 00 01` (field group header) present even when w/h are 0? Count presence vs value."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
pres=collections.Counter(); zero=0; val=0
lens=collections.Counter()
for s,e,o,pid,nm in rows:
    body=d[s:e]
    i=body.find(b'\xff\x00\x00\x01', 0, 400)
    if i<0: pres['absent']+=1; lens[(e-s)//100]+=1; continue
    pres['present']+=1
    w=int.from_bytes(body[i+4:i+6],'little'); h=int.from_bytes(body[i+6:i+8],'little')
    if w==0 and h==0: zero+=1
    elif 40<=w<=200 and 120<=h<=250: val+=1
print(pres, 'zero-pair',zero,'valid',val)
print('absent len buckets',lens.most_common(8))
