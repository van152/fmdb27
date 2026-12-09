import re, mmap
from pathlib import Path
p = Path(r"<work-root>/fm24/input/fm.exe")
rx = re.compile(rb"[ -~]{6,}")
pat = re.compile(rb"TICKET|ATTENDANCE|GATE_RECEIPT|PRICE_RATIO", re.I)
hits=set()
with open(p,"rb") as f:
    mm=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
    for m in rx.finditer(mm):
        s=m.group()
        if pat.search(s) and (b".?AV" in s or b"@" in s):
            hits.add(s.decode("ascii"))
    mm.close()
for s in sorted(hits):
    print(s)
