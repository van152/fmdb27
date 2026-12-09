import sys, struct, json
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
P = ROOT/"archive/people_bins/people_db_streamed_b22.bin"
B = ROOT/"archive/people_bins/basic_people_db.uncompressed.bin"
raw = P.read_bytes()
basic = B.read_bytes()
count = struct.unpack_from("<I", basic, 0)[0]
# walk basic for ordinal->pid
pos=5; ord_pid={}
for o in range(count):
    assert basic[pos]==0x11 and 1<=basic[pos+1]<=5
    found=None
    for cand in range(pos+8, min(pos+260, len(basic)-16)):
        if struct.unpack_from("<I", basic, cand)[0]!=o: continue
        if struct.unpack_from("<I", basic,cand+4)[0]!=struct.unpack_from("<I",basic,cand+8)[0]: continue
        nxt=cand+12
        if nxt>len(basic)-16 or (basic[nxt]==0x11 and 1<=basic[nxt+1]<=5):
            found=cand; break
    assert found is not None, o
    ord_pid[o]=struct.unpack_from("<I", basic, found+4)[0]
    pos=found+12
print("basic ok, ord0 pid", ord_pid[0])
import pickle
pickle.dump(ord_pid, open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/ord_pid.pkl","wb"))
