import sys, struct, pickle, collections, re
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
NAME_RE=re.compile(r"^[A-Za-zÀ-ÿ' .\-]+$")
DUNI={7458500:'Messi',85139014:'Mbappe',1510566:'Busquets',29179241:'Haaland',29232937:'Bellingham',
      18026122:'Courtois',8718372:'Neuer',92039023:'Kimmich',98028755:'Salah',735216:'CR7',
      28049320:'Kane',67030171:'DeGea',7458272:'Ramos',824041:'Iniesta'}
for v in (1,2,3,4,5):
    idx=np.flatnonzero(variants==v)
    offs=collections.Counter()
    for i in idx:
        s=int(starts[i]);e=int(ends[i]);body=raw[s:e]
        # look for u32 len at off followed by valid utf8 short name
        for off in range(5, min(400, len(body)-12)):
            n=struct.unpack_from("<I",body,off)[0]
            if not (2<=n<=24): continue
            if off+4+n+2>len(body): continue
            try: nm=body[off+4:off+4+n].decode('utf-8')
            except UnicodeDecodeError: continue
            if not NAME_RE.match(nm): continue
            if ' ' in nm.strip() and len(nm.split())>3: continue
            offs[off]+=1
            break
    print(f"v{v} n={len(idx)}: first len-prefixed shortname offset candidates: {offs.most_common(6)}")
