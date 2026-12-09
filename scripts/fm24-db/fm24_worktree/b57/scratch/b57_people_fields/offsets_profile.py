import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
buf=np.frombuffer(raw,dtype=np.uint8)
N=int(sys.argv[1]) if len(sys.argv)>1 else 20000
sel=np.flatnonzero(variants==2)[:N]
base=starts[sel]
maxoff=140
mat=np.empty((len(sel),maxoff),dtype=np.uint8)
for j in range(maxoff):
    mat[:,j]=buf[base+j]
for j in range(maxoff):
    col=mat[:,j]
    u,c=np.unique(col,return_counts=True)
    top=sorted(zip(c,u),reverse=True)[:4]
    s=",".join(f"{int(v)}({n})" for n,v in top)
    print(f"+{j:3d} distinct={len(u):3d} {s}")
