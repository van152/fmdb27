import sys, struct, pickle
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends);variants=np.array([r[1] for r in rows],dtype=np.uint8)
want0 = sys.argv[1]=="0"
shown=0
for i in np.flatnonzero(variants==2):
    s=int(starts[i]);e=int(ends[i]);body=raw[s:e]
    v=int(struct.unpack_from("<I",body,217)[0])
    if (v==0) != want0: continue
    print(f"--- ord={rows[i][0]} len={e-s} u32@217={v}")
    for off in range(205,min(len(body),300)):
        pass
    for off in range(208,min(len(body),296),16):
        c=body[off:off+16]
        print(f"{off:5d} {' '.join(f'{b:02x}' for b in c):<48} {''.join(chr(b) if 32<=b<127 else '.' for b in c)}")
    shown+=1
    if shown>=3: break
