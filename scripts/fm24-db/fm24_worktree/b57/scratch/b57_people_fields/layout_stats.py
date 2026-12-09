import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
n=len(starts)
starts=np.array(starts); ends=np.array(ends); lens=ends-starts
variants=np.array([r[1] for r in rows],dtype=np.uint8)
print("len min/max", lens.min(), lens.max(), "mean", lens.mean())
for v in range(1,6):
    m=variants==v
    L=lens[m]
    print(f"v{v}: n={m.sum()} len min={L.min()} max={L.max()} p50={np.percentile(L,50)} p90={np.percentile(L,90)} p99={np.percentile(L,99)}")
    # top lengths
    c=collections.Counter(L.tolist())
    print("   top lengths:", c.most_common(8))
