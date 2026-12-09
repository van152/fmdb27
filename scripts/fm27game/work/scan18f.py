import sys, json, struct
from collections import defaultdict
sys.path.insert(0, 'scripts')
from t25_re_toolkit import PluginToolkit
import capstone

tk = PluginToolkit()
sec = next(s for s in tk.secs if s["name"] == ".xtext")
buf = tk.mm[sec["rp"]:sec["rp"]+sec["rsz"]]
base = sec["va"]
hits = defaultdict(int)
TGT = 0x18F
n = len(buf)
i = 0
while i < n-8:
    b0 = buf[i]
    ok = False; modrm_idx = None
    if b0 == 0x0F and buf[i+1] in (0xB6,0xBE,0xB7):
        modrm_idx = i+2
    elif b0 in (0x8A,0x38,0x3A,0x88,0x80,0x8B):
        modrm_idx = i+1
    if modrm_idx is not None:
        m = buf[modrm_idx]
        if (m>>6)==2 and (m&7)!=4:
            d = struct.unpack_from('<i', buf, modrm_idx+1)[0]
            if d == TGT:
                fn = tk.find_func(base+i)
                if fn: hits[fn[0]] += 1
    i += 1
print("funcs reading 0x18F(injury_proneness):", len(hits))
rows = sorted(hits.items(), key=lambda x:-x[1])[:40]
for f,c in rows:
    fn = tk.find_func(f)
    print(hex(f), c, hex(fn[1]-fn[0]))
tk.close()
