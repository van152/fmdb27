"""Dump a person row (by pid) with annotated known markers."""
import sys, struct, bisect
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
P = ROOT/"archive/people_bins/people_db_streamed_b22.bin"
raw = P.read_bytes()
sys.path.insert(0,'<work-root>/fm24_worktree/b57/scratch/b57_people_fields')
import pickle
ord_pid = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/ord_pid.pkl","rb"))
n=len(ord_pid)
import numpy as np
pid_by_ord = np.zeros(n, dtype=np.uint32)
for o,p in ord_pid.items(): pid_by_ord[o]=p
cands=[[] for _ in range(n)]
for shift in range(4):
    wc=(len(raw)-shift)//4
    words=np.frombuffer(raw,dtype="<u4",offset=shift,count=wc)
    m=wc-2
    mask=(words[1:m+1]==words[2:m+2])&(words[:m]<n)
    idx=np.flatnonzero(mask)
    ords=words[idx]
    valid=words[idx+1]==pid_by_ord[ords]
    for wi,o in zip(idx[valid],ords[valid]):
        cands[int(o)].append(int(wi)*4+shift)
for c in cands: c.sort()
starts=[];ends=[];rows=[]
row_start=6
pid_to_row={}
for i in range(n):
    o=struct.unpack_from("<I",raw,row_start)[0]
    v=raw[row_start+4]
    j=bisect.bisect_left(cands[o],row_start+8)
    tr=cands[o][j]
    re=tr+12
    starts.append(row_start);ends.append(re);rows.append((o,v))
    pid_to_row[int(pid_by_ord[o])]=i
    row_start=re
pickle.dump((starts,ends,rows,pid_to_row), open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","wb"))
print("rows",len(starts),"end",ends[-1],"tail",len(raw)-ends[-1])
