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
c126=b[base+126]
print("v2 +126 counts:", collections.Counter(c126.tolist()).most_common(6))
for val in (0,0x53):
    sel=base[c126==val]
    print(f"\n--- +126=={val:#x}  n={len(sel)}")
    for off in range(120,140):
        c=b[sel+off]
        u,n=np.unique(c,return_counts=True)
        print(f"  +{off}: distinct={len(u)} top={sorted(zip(n,u),reverse=True)[:4]}")
