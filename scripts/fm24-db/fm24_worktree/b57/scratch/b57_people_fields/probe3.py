import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
b=np.frombuffer(raw,dtype=np.uint8)

# Find DOB anchor offset relative to row start, per variant.
idx=np.flatnonzero(variants==2)
res=collections.Counter(); dobpos=[]
for i in idx[:20000]:
    s=int(starts[i]); e=int(ends[i]); body=raw[s:e]
    k=body.find(b"\xff\xff\xff\xff\x00")
    if k<0: continue
    n=struct.unpack_from("<I",body,k+5)[0]
    if not (5<n<80): continue
    try: nm=body[k+9:k+9+n].decode('utf-8')
    except: continue
    res[k]+=1
print("v2 name-anchor offset rel row start (top):", res.most_common(10))
print("count found:", sum(res.values()), "of", 20000)

res1=collections.Counter()
for i in np.flatnonzero(variants==1)[:8000]:
    s=int(starts[i]); e=int(ends[i]); body=raw[s:e]
    k=body.find(b"\xff\xff\xff\xff\x00")
    if k<0: continue
    n=struct.unpack_from("<I",body,k+5)[0]
    if not (5<n<80): continue
    try: body[k+9:k+9+n].decode('utf-8')
    except: continue
    res1[k]+=1
print("v1 anchor offset (top):", res1.most_common(10), "found",sum(res1.values()),"of 8000")
