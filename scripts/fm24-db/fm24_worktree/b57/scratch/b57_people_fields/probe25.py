import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
sys.path.insert(0,'<work-root>/fm24/tools/python')
ROOT = Path(r"<work-root>/fm24")
sys.path.insert(0,'<work-root>/fm24_worktree/b57/scripts')
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
# club duni set from pl_hist (only club ids) via tmp_b36 cached oracle? no -> use people_db basic +14 set which is cur club
basic=(ROOT/"archive/people_bins/basic_people_db.uncompressed.bin").read_bytes()
recs=pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/basic_recs.pkl","rb"))
clubs=set()
for o,(off,ln) in recs.items():
    if ln>=83:
        c=struct.unpack_from("<I",basic,off+14)[0]
        if c not in (0,0xffffffff,0xfffffffe): clubs.add(c)
print("distinct current-club duni in basic:", len(clubs))
b=np.frombuffer(raw,dtype=np.uint8)
idx=np.flatnonzero(variants==2)
base=starts[idx]
tested=[]
for off in range(26, 520, 1):
    if off+4>420: pass
    w=(b[base+off].astype(np.uint32)|(b[base+off+1].astype(np.uint32)<<8)
       |(b[base+off+2].astype(np.uint32)<<16)|(b[base+off+3].astype(np.uint32)<<24))
    uni,cnt=np.unique(w,return_counts=True)
    if len(uni)>60000: continue
    # fraction of rows whose value is in club set
    inr=np.array([u in clubs for u in uni.tolist()])
    frac=cnt[inr].sum()/len(w)
    distinct_in=int(inr.sum())
    if frac>0.75 and distinct_in>50:
        tested.append((off,round(float(frac),4),distinct_in,int(len(uni))))
print("u32 offsets where >=75% rows hold a value also seen as a basic current club:")
for t in tested: print("  ",t)
