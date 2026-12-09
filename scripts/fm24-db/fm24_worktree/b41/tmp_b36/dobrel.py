"""Date/ref slot scan relative to the DOB word, over all 186k named rows."""
import numpy as np, pickle, json, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
anchors=[]
with open(r'D:/tmp/fm24/archive/people_bins/people_candidate_rows.jsonl',encoding='utf-8') as f:
    for line in f:
        r=json.loads(line)
        anchors.append((r['start_offset'], r['dob_offset'], r['dob_packed']))
anchors.sort()
astart=np.array([a[0] for a in anchors],dtype=np.int64)
adob=np.array([a[1] for a in anchors],dtype=np.int64)
rdob=np.array([a[2] for a in anchors],dtype=np.int64)
starts=np.array([r[0] for r in rows],dtype=np.int64)
idx=np.searchsorted(astart, starts, side='right')-1
valid=idx>=0
# which row each anchor belongs to
row_of=np.searchsorted(starts, astart, side='right')-1
# compute dob-relative position of trailer trailer: (row start + ...) skip
# We'll directly test: for offsets -40..+900 relative to dob+4, how often is a valid date?
def is_date(v):
    y=v>>16; doy=v&0xffff
    return 1900<=y<=2035 and 1<=doy<=366
res={}
for rel in range(-40, 901, 4):
    good=0; tot=0
    for k in range(len(astart)):
        p=int(adob[k])+4+rel
        if p+4>len(d): continue
        tot+=1
        if is_date(int.from_bytes(d[p:p+4],'little')): good+=1
    res[rel]=good/tot if tot else 0
top=sorted(res.items(), key=lambda x:-x[1])[:20]
print('top date-like offsets (rel to dob+4):')
for r,f in top: print(f'  {r:+5d} {f:.3f}')
