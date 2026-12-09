import sys, struct, pickle, collections, re
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
b=np.frombuffer(raw,dtype=np.uint8)
idx=np.flatnonzero(variants==2)
shown=0
for i in idx:
    s=int(starts[i]);e=int(ends[i]);body=raw[s:e]
    if body[217]==0: continue
    n=body[217]
    print(f"--- ord={rows[i][0]} len={e-s} +217={n}  bytes217..240={body[217:241].hex()}")
    print(f"    as text: {body[218:218+n]!r}  next4={body[218+n:218+n+6].hex()}")
    shown+=1
    if shown>=12: break
