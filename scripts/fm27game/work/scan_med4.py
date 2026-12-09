import sys, struct, re
from collections import defaultdict
sys.path.insert(0, 'scripts')
from t25_re_toolkit import PluginToolkit
import capstone
tk = PluginToolkit()
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); md.detail=True
cand=defaultdict(set)
for s in tk.secs:
    if not (s["chars"] & 0x20000000) or s["rsz"]==0: continue
    buf=tk.mm[s["rp"]:s["rp"]+s["rsz"]]; base=s["va"]; n=len(buf)
    for i in range(n-6):
        b0=buf[i]; mi=None
        if b0==0x0F and buf[i+1] in (0xB6,0xBE,0xB7): mi=i+2
        elif b0 in (0x8A,0x38,0x3A,0x88,0x80,0x8B,0x89,0x8D): mi=i+1
        if mi is None: continue
        m=buf[mi]; mod=m>>6; rm=m&7
        if rm==4: continue
        if mod==1: d=struct.unpack_from('<b',buf,mi+1)[0]
        elif mod==2: d=struct.unpack_from('<i',buf,mi+1)[0]
        else: continue
        if d in (0x60,0x68,0x30,0x3f):
            fn=tk.find_func(base+i)
            if fn: cand[fn[0]].add(d)
rows=[]
for f,o in cand.items():
    if not ({0x60,0x68} <= o and ({0x30} <= o or {0x3f} <= o)): continue
    fn=tk.find_func(f); size=fn[1]-fn[0]
    if size>0x30000: continue
    rows.append((size,f))
rows.sort()
print(len(rows))
for size,f in rows[:40]:
    print(hex(f), hex(size))
tk.close()
