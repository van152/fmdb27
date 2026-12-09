import sys, struct, pickle, collections, re
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
idx=np.flatnonzero(variants==2)
ok=bad=0; lens=collections.Counter(); nxt=collections.Counter(); samples=[]
for i in idx:
    s=int(starts[i]);e=int(ends[i]);body=raw[s:e]
    n=struct.unpack_from("<I",body,217)[0]
    if n==0: continue
    if not (1<=n<=40) or 221+n>len(body): bad+=1; continue
    try: nm=body[221:221+n].decode('utf-8')
    except UnicodeDecodeError: bad+=1; continue
    if not re.match(r"^[A-Za-zÀ-ÿ' .\-]+$", nm): bad+=1; continue
    ok+=1; lens[n]+=1
    nxt[body[221+n:221+n+4].hex()]+=1
    if len(samples)<8: samples.append((int(rows[i][0]),n,nm,body[221+n:221+n+10].hex()))
print("u32len@217 + utf8 ok:",ok,"bad:",bad)
print("len dist:",lens.most_common(10))
print("after-string 4B top:",nxt.most_common(8))
for s_ in samples: print("  ",s_)
