import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)

# Longest common prefix per variant (byte-exact over all rows)
for v in (2,3,1):
    idx=np.flatnonzero(variants==v)
    lens=ends[idx]-starts[idx]
    mn=lens.min()
    pref=0
    for off in range(mn-12):
        vals=set()
        for i in idx[:3000]:
            vals.add(raw[int(starts[i])+off])
            if len(vals)>1: break
        if len(vals)>1: break
        pref=off+1
    print(f"v{v}: exact common prefix length = {pref}")
