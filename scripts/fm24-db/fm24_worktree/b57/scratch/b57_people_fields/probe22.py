import sys, struct, pickle, datetime
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
def iso(p):
    y,d=p>>16,p&0xffff
    try: return (datetime.date(y,1,1)+datetime.timedelta(days=d-1)).isoformat()
    except: return f"bad(0x{p:08x})"
PEOPLE={7458500:'Messi',85139014:'Mbappe',1510566:'Busquets',29179241:'Haaland',29232937:'Bellingham',
 18026122:'Courtois',8718372:'Neuer',92039023:'Kimmich',98028755:'Salah',735216:'CR7',
 28049320:'Kane',67030171:'DeGea',7458272:'Ramos',824041:'Iniesta',83111483:'Leao',83169822:'Felix',
 28108494:'Foden',78074594:'Valverde',2000237368:'Dembele',2000205927:'JobeBellingham',
 67052513:'Alba',1708:None}
for pid,nm in PEOPLE.items():
    i=pid_to_row.get(pid)
    if i is None: print(pid,nm,"NOT FOUND"); continue
    s,e=int(starts[i]),int(ends[i]); body=raw[s:e]; v=body[4]
    u=lambda o: struct.unpack_from("<I",body,o)[0]
    print(f"{nm or pid:15s} v={v} len={e-s} +30={u(30):>12} +108={iso(u(108))} +112={u(112):#x} +217={u(217)}")
