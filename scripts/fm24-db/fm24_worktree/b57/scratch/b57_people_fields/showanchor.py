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
want=int(sys.argv[1]); nshow=int(sys.argv[2]) if len(sys.argv)>2 else 2
shown=0
for i in np.flatnonzero(variants==2):
    s=int(starts[i]);e=int(ends[i]);body=raw[s:e]
    a=strict_anchor(body)
    if not a or a[0]!=want: continue
    print(f"--- ord={rows[i][0]} pid={struct.unpack_from('<I',raw,e-8)[0]} len={e-s} anchor={a[0]} name={a[2]!r}")
    for off in range(0,min(len(body),a[0]+40),16):
        c=body[off:off+16]
        print(f"{off:5d} {' '.join(f'{b:02x}' for b in c):<48} {''.join(chr(b) if 32<=b<127 else '.' for b in c)}")
    shown+=1
    if shown>=nshow: break
