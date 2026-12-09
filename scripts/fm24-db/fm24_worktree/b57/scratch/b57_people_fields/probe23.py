import sys, struct, pickle
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
PEOPLE={7458500:'Messi',85139014:'Mbappe',1510566:'Busquets',29179241:'Haaland',29232937:'Bellingham',
 18026122:'Courtois',8718372:'Neuer',92039023:'Kimmich',98028755:'Salah',735216:'CR7',
 28049320:'Kane',67030171:'DeGea',7458272:'Ramos',824041:'Iniesta',83111483:'Leao',83169822:'Felix',
 28108494:'Foden',78074594:'Valverde',2000237368:'Dembele',67052513:'Alba',83111483:'Leao'}
for pid,nm in PEOPLE.items():
    i=pid_to_row.get(pid)
    s,e=int(starts[i]),int(ends[i]); body=raw[s:e]
    n=struct.unpack_from("<I",body,217)[0]
    shirt = body[221:221+n].decode('utf-8','replace') if 0<n<=40 and 221+n<=len(body) else None
    # full name anchor
    k=body.find(b"\xff\xff\xff\xff\x00")
    fn=None
    while k>=0:
        ln=struct.unpack_from("<I",body,k+5)[0]
        if 3<=ln<=90:
            try:
                s2=body[k+9:k+9+ln].decode('utf-8')
                if s2 and all(c.isprintable() for c in s2): fn=s2; break
            except: pass
        k=body.find(b"\xff\xff\xff\xff\x00",k+1)
    print(f"{nm:12s} pid={pid:<12} shirt={shirt!r:20} full={fn!r}")
