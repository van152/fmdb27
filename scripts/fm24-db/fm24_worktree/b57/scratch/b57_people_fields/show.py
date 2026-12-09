import sys, struct, pickle
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
pid = int(sys.argv[1])
i = pid_to_row[pid]
s,e = starts[i], ends[i]
body = raw[s:e]
print(f"pid={pid} row={i} variant={rows[i][1]} len={e-s} start={s}")
for off in range(0, len(body), 16):
    chunk = body[off:off+16]
    hx = ' '.join(f'{b:02x}' for b in chunk)
    asc = ''.join(chr(b) if 32<=b<127 else '.' for b in chunk)
    print(f"{off:5d} {hx:<48} {asc}")
