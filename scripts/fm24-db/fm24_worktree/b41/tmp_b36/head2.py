"""Decode people_db long-row head: offsets 0..140 for 8 long rows."""
import pickle
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
picked=[r for r in rows if r[1]-r[0]>=900][:5]
for s,e,o,pid,nm in picked:
    print(f'=== pid={pid} name={nm} len={e-s} ord={o}')
    body=d[s:e]
    for i in range(0,132,16):
        print(f'  {i:3d} ' + ' '.join(f'{b:02x}' for b in body[i:i+16]))
