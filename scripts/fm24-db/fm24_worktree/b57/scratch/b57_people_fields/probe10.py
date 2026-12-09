import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
idx=np.flatnonzero(variants==2)
# inspect rows grouped by first-marker offset: what follows the marker?
groups=collections.defaultdict(list)
for i in idx:
    s=int(starts[i]);e=int(ends[i]);body=raw[s:e]
    k=body.find(b"\xff\xff\xff\xff\x00")
    if k<0: continue
    groups[k].append((i,s,e,k))
for off in (30,221,229,331,355,376):
    g=groups.get(off,[])
    print(f"\n=== marker off {off} n={len(g)}  (showing 2)")
    for i,s,e,k in g[:2]:
        body=raw[s:e]
        ln=struct.unpack_from("<I",body,k+5)[0]
        print(f"  ord={rows[i][0]} pid={struct.unpack_from('<I',raw,e-8)[0]} len={e-s} nameLen={ln} name={body[k+9:k+9+min(ln,40)]!r}")
        # also check second marker
        k2=body.find(b"\xff\xff\xff\xff\x00",k+1)
        while k2>=0:
            ln2=struct.unpack_from("<I",body,k2+5)[0]
            if 3<=ln2<=90:
                try:
                    nm=body[k2+9:k2+9+ln2].decode('utf-8')
                    print(f"    marker@{k2} len={ln2} name={nm!r}")
                    break
                except: pass
            k2=body.find(b"\xff\xff\xff\xff\x00",k2+1)
