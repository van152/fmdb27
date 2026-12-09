import re, sys, pickle, time, mmap
from pathlib import Path
D = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
t=time.time()
pat = re.compile(rb"[\x20-\x7e]{5,}")
out={}
with open(D,'rb') as f:
    mm = mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
    n=len(mm); step=64*1024*1024
    for base in range(0,n,step):
        chunk = mm[base:base+step]
        for m in pat.finditer(chunk):
            s=m.group()
            out.setdefault(s,[]).append(base+m.start())
mm.close()
print("strings",len(out),"time",round(time.time()-t,1))
pickle.dump(out, open("work/sidx.pkl","wb"), protocol=4)
