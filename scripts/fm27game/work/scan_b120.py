import sys, struct, bisect
sys.path.insert(0,'scripts')
from t25_re_toolkit import PluginToolkit
tk=PluginToolkit(); tk._pdata_load if False else tk._load_pdata()
hits={}
for s in tk.secs:
    if not (s["chars"] & 0x20000000) or s["rsz"]==0: continue
    buf=tk.mm[s["rp"]:s["rp"]+s["rsz"]]; base=s["va"]; n=len(buf)
    for i in range(n-8):
        # movzx reg, byte ptr [reg+disp32]
        if buf[i]!=0x0F or buf[i+1]!=0xB6: continue
        m=buf[i+2]; mod=m>>6; rm=m&7
        if mod!=2 or rm==4: continue
        d=struct.unpack_from('<i',buf,i+3)[0]
        if d not in (0x120,0x12b,0x12c,0x12d): continue
        idx=bisect.bisect_right(tk._pdata_beg, base+i)-1
        if 0<=idx and tk._pdata_beg[idx]<=base+i<tk._pdata_end[idx]:
            hits.setdefault(tk._pdata_beg[idx],set()).add(d)
print(len(hits))
import re
for f,ds in sorted(hits.items(), key=lambda kv: tk.find_func(kv[0])[1]-kv[0])[:40]:
    fn=tk.find_func(f); print(hex(f), hex(fn[1]-fn[0]), sorted(hex(x) for x in ds), tk.func_name(f) if hasattr(tk,'func_name') else '')
tk.close()
