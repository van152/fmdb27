import sys, struct, pickle, collections, re
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
NAME_RE=re.compile(r"^[A-Za-zÀ-ÿ' .\-]{3,80}$")
def strict_anchor(body):
    k=body.find(b"\xff\xff\xff\xff\x00")
    while k>=0:
        if k+9<=len(body):
            n=struct.unpack_from("<I",body,k+5)[0]
            if 3<=n<=80 and k+9+n+4<=len(body):
                try: nm=body[k+9:k+9+n].decode('utf-8')
                except UnicodeDecodeError: nm=None
                if nm and NAME_RE.match(nm):
                    packed=struct.unpack_from("<I",body,k+9+n)[0]
                    if 1900<=(packed>>16)<=2030 and 1<=(packed&0xffff)<=366:
                        return k,n,nm,packed
        k=body.find(b"\xff\xff\xff\xff\x00",k+1)
    return None
b=np.frombuffer(raw,dtype=np.uint8)
idx=np.flatnonzero(variants==2)
dobs=[];kept=[]
for i in idx:
    s=int(starts[i]);e=int(ends[i]);a=strict_anchor(raw[s:e])
    if not a: continue
    dobs.append(s+a[0]+9+a[1]); kept.append(i)
dobs=np.array(dobs);kept=np.array(kept)
rem=np.array([int(ends[i])-d for i,d in zip(kept,dobs)])
print("anchored v2:",len(dobs),"min remaining",rem.min())
lo=int(sys.argv[1]);hi=int(sys.argv[2])
for off in range(lo,min(hi,rem.min()-12)):
    v=b[dobs+off]
    u,c=np.unique(v,return_counts=True)
    top=sorted(zip(c,u),reverse=True)[:3]
    tag=" CONST" if len(u)==1 else ""
    print(f"+{off:4d} d={len(u):3d} " + ",".join(f"{int(x):3d}({n})" for n,x in top)+tag)
