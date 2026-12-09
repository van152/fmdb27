"""Where does the R1 marker live in v2 rows? Distribution of its offset."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
R1=b'\x53\xff\x00\x00\x01'
pos=collections.Counter(); v_by_off=collections.Counter()
for s,e,o,pid,nm in rows:
    body=d[s:e]
    if not body or body[0]==0: pass
    i=body.find(R1)
    if i>=0:
        pos[i]+=1; v_by_off[(i, d[s+4])]+=1
print('R1 offset hist', pos.most_common(10))
print('by (off,variant)', v_by_off.most_common(10))
# For v2 rows without R1: check a relaxed pattern (ff 00 00 01 at some offset)
v2=[(s,e) for s,e,o,pid,nm in rows if e-s>400 and d[s+4]==2]
print('v2 long rows',len(v2))
# in first 50 v2 rows without marker, look for `ff 00 00 01`
cnt=0
for s,e in v2[:200]:
    body=d[s:e]
    if body.find(R1)>=0: continue
    j=body.find(b'\xff\x00\x00\x01')
    print('no-R1 v2 row',s,'len',e-s,'alt at',j, 'head:', body[:24].hex(' '))
    cnt+=1
    if cnt>6: break
