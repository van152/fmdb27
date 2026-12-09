"""Scan every row offset 0..700 for date-like u32 rate over 20k v2 rows; contract dates cluster at Jun30/Dec31."""
import pickle, collections, numpy as np
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
v2=[(s,e) for s,e,o,pid,nm in rows if 900<=e-s<=1600 and d[s+4]==2][:20000]
print('sample',len(v2))
best=[]
for rel in range(0,700,4):
    good=0; tot=0; doys=collections.Counter()
    for s,e in v2:
        v=int.from_bytes(d[s+rel:s+rel+4],'little')
        y=v>>16; doy=v&0xffff
        tot+=1
        if 1990<=y<=2035 and 1<=doy<=366: good+=1; doys[doy]+=1
    best.append((rel, good/tot if tot else 0, doys.most_common(3)))
best.sort(key=lambda x:-x[1])
for rel,r,top in best[:14]: print(f'rel{rel:4d} rate={r:.3f} top_doys={top}')
