import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
buf=np.frombuffer(raw,dtype=np.uint8)
def col(v,off,num=None):
    idx=np.flatnonzero(variants==v)
    if num: idx=idx[:num]
    return buf[starts[idx]+off]

# T1: +103..+107 for v2
for off in range(100,120):
    c=col(2,off)
    u,n=np.unique(c,return_counts=True)
    print(f"v2 +{off}: distinct={len(u)} top={sorted(zip(n,u),reverse=True)[:5]}")

# T2: is +108..+111 a plausible packed date for all v2?
idx=np.flatnonzero(variants==2)
b=np.frombuffer(raw,dtype=np.uint8)
# build u32 at +108
base=starts[idx]
w=b[base+108].astype(np.uint32)|(b[base+109].astype(np.uint32)<<8)|(b[base+110].astype(np.uint32)<<16)|(b[base+111].astype(np.uint32)<<24)
year=(w>>16)&0x7fff; doy=w&0xffff
ok=(year>=1900)&(year<=2100)&(doy>=1)&(doy<=366)
print("v2 +108 packed date plausible:", int(ok.sum()), "/", len(idx), float(ok.mean()))
yrs=collections.Counter(year[ok].tolist())
print("  top years:", yrs.most_common(8))
print("  null-sentinel 1900-01-01:", int(((year==1900)&(doy==1)).sum()))
