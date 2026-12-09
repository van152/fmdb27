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
                    yr=packed>>16; doy=packed&0xffff
                    if 1900<=yr<=2030 and 1<=doy<=366:
                        return k,n,nm,packed
        k=body.find(b"\xff\xff\xff\xff\x00",k+1)
    return None
for v in (1,2,3,4):
    idx=np.flatnonzero(variants==v)
    cnt=collections.Counter(); found=0; misses=0
    for i in idx[:10000]:
        s=int(starts[i]);e=int(ends[i])
        a=strict_anchor(raw[s:e])
        if a: cnt[(a[0],a[1])]+=1; found+=1
        else: misses+=1
    print(f"v{v}: strict-anchored {found}/{found+misses}")
    byoff=collections.Counter()
    for (o,n),c in cnt.items(): byoff[o]+=c
    print("   offsets:", byoff.most_common(10))
    print("   (offset,nameLen) top:", cnt.most_common(6))
