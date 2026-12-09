import sys, struct, pickle, collections, re
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
idx=np.flatnonzero(variants==2)
# hypothesis: u32 len at +221 then utf8 short name
ok=0; bad=0; lens=collections.Counter(); after=collections.Counter()
for i in idx[:30000]:
    s=int(starts[i]);e=int(ends[i]);body=raw[s:e]
    if len(body)<230: bad+=1; continue
    n=struct.unpack_from("<I",body,221)[0]
    if not (1<=n<=40) or 225+n>len(body): bad+=1; continue
    try: nm=body[225:225+n].decode('utf-8')
    except UnicodeDecodeError: bad+=1; continue
    if not re.match(r"^[A-Za-zÀ-ÿ' .\-]{1,40}$", nm): bad+=1; continue
    ok+=1; lens[n]+=1
    after[body[225+n:225+n+4].hex()]+=1
print("v2 shortname@221 parse ok",ok,"bad",bad)
print("len dist top:", lens.most_common(12))
print("first 4 bytes after shortname top:", after.most_common(10))
