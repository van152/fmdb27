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
base=starts[idx]
# +217: 28 distinct. Check if it's a sub-flag that controls the 221..231 block.
c217=b[base+217]
print("+217 dist:", collections.Counter(c217.tolist()).most_common(8))
# group by 217 value: which offsets beyond 231 become constant/variable?
for val in [0,6,7]:
    sel=base[c217==val]
    print(f"\n=== +217=={val} n={len(sel)}")
    for off in (221,222,223,224,225,226,227,228,229,230,231,232,233,234):
        c=b[sel+off]
        u,n=np.unique(c,return_counts=True)
        print(f"  +{off}: d={len(u)} top={sorted(zip(n,u),reverse=True)[:3]}")
