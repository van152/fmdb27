import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
# Count rows containing the marker at all, and anchor positions
have=collections.Counter(); offs=collections.Counter()
for i in range(len(starts)):
    s=int(starts[i]); e=int(ends[i]); body=raw[s:e]
    k=body.find(b"\xff\xff\xff\xff\x00")
    if k>=0:
        have[int(variants[i])]+=1
        offs[k]+=1
print("rows with marker by variant:", dict(sorted(have.items())), "total", sum(have.values()))
print("top marker offsets:", offs.most_common(15))
