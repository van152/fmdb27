import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
PEOPLE={7458500:'Messi',85139014:'Mbappe',1510566:'Busquets',29179241:'Haaland',29232937:'Bellingham',
 18026122:'Courtois',8718372:'Neuer',92039023:'Kimmich',98028755:'Salah',735216:'CR7',
 28049320:'Kane',67030171:'DeGea',7458272:'Ramos',824041:'Iniesta',83111483:'Leao',83169822:'Felix',
 28108494:'Foden',78074594:'Valverde',2000237368:'Dembele',67052513:'Alba',2000205927:'Jobe',
 776958:'Puyol',1708:'Barca'}
print(f"{'name':12s} {'len':>3s} {'shirt':14s} {'post[0]':>9s} {'post[1]':>9s} {'post[2]':>11s} {'post3':>6s} {'post4':>6s}")
for pid,nm in PEOPLE.items():
    i=pid_to_row.get(pid)
    if i is None: continue
    s,e=int(starts[i]),int(ends[i]); body=raw[s:e]
    n=struct.unpack_from("<I",body,217)[0]
    shirt = body[221:221+n].decode('utf-8','replace')
    p=221+n
    vals=[struct.unpack_from("<I",body,p+4*k)[0] for k in range(5)]
    print(f"{nm:12s} {n:>3d} {shirt:14s} {vals[0]:>9d} {vals[1]:>9d} {vals[2]:>11d} {body[p+16]:>6d} {body[p+17]:>6d}")
