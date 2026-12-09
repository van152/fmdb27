import sys, struct, pickle
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
target_v = int(sys.argv[1]); count=int(sys.argv[2]) if len(sys.argv)>2 else 3
shown=0
for i,(o,v) in enumerate(rows):
    if v!=target_v: continue
    s,e=starts[i],ends[i]; body=raw[s:e]
    print(f"--- ord={o} row={i} v={v} len={e-s} pid={struct.unpack_from('<I',raw,e-8)[0]}")
    for off in range(0,len(body),16):
        c=body[off:off+16]
        print(f"{off:5d} {' '.join(f'{b:02x}' for b in c):<48} {''.join(chr(b) if 32<=b<127 else '.' for b in c)}")
    shown+=1
    if shown>=count: break
