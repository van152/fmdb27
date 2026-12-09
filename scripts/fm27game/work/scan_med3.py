import sys, struct
from collections import defaultdict
sys.path.insert(0, 'scripts')
from t25_re_toolkit import PluginToolkit

tk = PluginToolkit()
hits = defaultdict(set)
for s in tk.secs:
    if not (s["chars"] & 0x20000000) or s["rsz"] == 0:
        continue
    buf = tk.mm[s["rp"]:s["rp"]+s["rsz"]]
    base = s["va"]
    n = len(buf)
    for i in range(n-6):
        b0 = buf[i]
        mi = None
        if b0 == 0x0F and buf[i+1] in (0xB6,0xBE,0xB7):
            mi = i+2
        elif b0 in (0x8A,0x38,0x3A,0x88,0x80,0x8B):
            mi = i+1
        if mi is None: continue
        m = buf[mi]
        mod = m>>6; rm = m&7
        if rm==4: continue
        if mod==1:
            d = struct.unpack_from('<b', buf, mi+1)[0]
        elif mod==2:
            d = struct.unpack_from('<i', buf, mi+1)[0]
        else:
            continue
        if d in (0x30, 0x3F):
            fn = tk.find_func(base+i)
            if fn: hits[fn[0]].add(d)
rows = [(f,o,tk.find_func(f)) for f,o in hits.items() if o=={0x30,0x3F}]
print("both physio+sports_science:", len(rows))
for f,o,fn in sorted(rows, key=lambda r: r[2][1]-r[2][0])[:30]:
    print(' ',hex(f), hex(fn[1]-fn[0]))
solo = [(f,o,tk.find_func(f)) for f,o in hits.items() if o=={0x3F}]
print("sports_science only:", len(solo))
for f,o,fn in sorted(solo, key=lambda r: r[2][1]-r[2][0])[:30]:
    print(' ',hex(f), hex(fn[1]-fn[0]))
tk.close()
