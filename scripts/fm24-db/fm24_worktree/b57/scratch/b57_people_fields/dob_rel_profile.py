import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
b=np.frombuffer(raw,dtype=np.uint8)

def anchors(v,limit=None):
    out=[]
    idx=np.flatnonzero(variants==v)
    if limit: idx=idx[:limit]
    for i in idx:
        s=int(starts[i]); e=int(ends[i])
        k=raw.find(b"\xff\xff\xff\xff\x00", s, e)
        if k<0: continue
        n=struct.unpack_from("<I",raw,k+5)[0]
        if not (3<=n<=90): continue
        try: raw[k+9:k+9+n].decode('utf-8')
        except UnicodeDecodeError: continue
        out.append((i,k+9+n))  # dob offset
    return out

for v in (2,):
    A=anchors(v)
    print(f"v{v}: anchored {len(A)}")
    dobs=np.array([d for _,d in A])
    # tail space: min remaining after DOB
    rem=np.array([int(ends[i])-d for i,d in A])
    print("  remaining after DOB min", rem.min(), "p1", np.percentile(rem,1), "p50", np.percentile(rem,50))
    maxrel=min(200, rem.min()-14)
    print("  profiling rel DOB +0..+",maxrel)
    for off in range(0, maxrel):
        vals=b[dobs+off]
        u,c=np.unique(vals,return_counts=True)
        top=sorted(zip(c,u),reverse=True)[:3]
        s_=",".join(f"{int(x)}({n})" for n,x in top)
        print(f"   +{off:3d} d={len(u):3d} {s_}")
