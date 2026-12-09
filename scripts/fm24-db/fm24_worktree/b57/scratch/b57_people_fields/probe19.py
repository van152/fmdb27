import sys, struct, pickle, collections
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
for off in range(400,520):
    v=b[base+off]
    u,c=np.unique(v,return_counts=True)
    tag=" CONST" if len(u)==1 else ""
    print(f"+{off:4d} d={len(u):3d} " + ",".join(f"{int(x):3d}({n})" for n,x in sorted(zip(c,u),reverse=True)[:3])+tag)
