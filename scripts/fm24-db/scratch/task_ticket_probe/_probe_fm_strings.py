import re, mmap
from pathlib import Path
p = Path(r"<work-root>/fm24/input/fm.exe")
rx = re.compile(rb"[ -~]{6,}")
pat = re.compile(rb"ticket|gate_receipt|attendance|turnout|willingness|price", re.I)
hits = []
with open(p, "rb") as f:
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    for m in rx.finditer(mm):
        s = m.group()
        if pat.search(s):
            hits.append(s.decode("ascii"))
    mm.close()
print("total hits", len(hits))
uniq = sorted(set(hits))
print("unique", len(uniq))
for s in uniq[:200]:
    print(s)
