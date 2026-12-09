import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
idx=np.flatnonzero(variants==2)
offs=[]
for i in idx:
    s=int(starts[i]);e=int(ends[i])
    k=raw.find(b"\xff\xff\xff\xff\x00", s, e)
    offs.append(k-s if k>=0 else -1)
offs=np.array(offs)
ok=offs>=0
print("v2 anchored", ok.sum(), "/", len(offs))
u,c=np.unique(offs[ok],return_counts=True)
print("distinct anchor offsets:", len(u))
print("top20:", sorted(zip(c,u),reverse=True)[:20])
print("min/max", u.min(), u.max())
# lengths vs anchor offset
L=(ends[idx]-starts[idx])
print("\ncorrelation len vs anchor:", np.corrcoef(L[ok], offs[ok])[0,1])
for a in (30,221,229,331,355,376):
    m=offs==a
    print(f"anchor {a}: n={m.sum()} len p10/p50/p90 = {np.percentile(L[m],10):.0f}/{np.percentile(L[m],50):.0f}/{np.percentile(L[m],90):.0f}")
