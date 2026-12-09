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
c112=b[base+112]
print("+112 values:", collections.Counter(c112.tolist()).most_common())
for val in np.unique(c112):
    sel=base[c112==val]
    print(f"\n=== +112=={val} n={len(sel)}")
    # what's the 4-byte at +112
    w=b[sel+112].astype(np.uint32)|(b[sel+113].astype(np.uint32)<<8)|(b[sel+114].astype(np.uint32)<<16)|(b[sel+115].astype(np.uint32)<<24)
    u,n=np.unique(w,return_counts=True)
    print("  +112 u32 top:", sorted(zip(n,u),reverse=True)[:5])
    for off in range(120,135):
        c=b[sel+off]
        u2,n2=np.unique(c,return_counts=True)
        print(f"  +{off}: d={len(u2)} top={sorted(zip(n2,u2),reverse=True)[:3]}")
