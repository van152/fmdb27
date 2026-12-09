import sys, struct, bisect
sys.path.insert(0, 'scripts')
from t25_re_toolkit import PluginToolkit
tk = PluginToolkit(); tk._load_pdata()
def scan():
    out={}
    for s in tk.secs:
        if not (s["chars"] & 0x20000000) or s["rsz"]==0: continue
        buf=tk.mm[s["rp"]:s["rp"]+s["rsz"]]; base=s["va"]; n=len(buf)
        for i in range(n-6):
            b0=buf[i]; mi=None
            if b0==0x0F and buf[i+1] in (0xB6,0xBE,0xB7): mi=i+2
            elif b0 in (0x8A,0x38,0x3A,0x88,0x80,0x8B,0x89,0x8D): mi=i+1
            if mi is None: continue
            m=buf[mi]; mod=m>>6; rm=m&7
            if rm==4 or mod==0: continue
            d = struct.unpack_from('<b',buf,mi+1)[0] if mod==1 else struct.unpack_from('<i',buf,mi+1)[0]
            if d in (0x60,0x68,0x30,0x3f):
                idx=bisect.bisect_right(tk._pdata_beg, base+i)-1
                if 0<=idx and tk._pdata_beg[idx]<=base+i<tk._pdata_end[idx]:
                    out.setdefault(tk._pdata_beg[idx],set()).add(d)
    return out
h=scan()
rows=[]
for f,o in h.items():
    if not {0x60,0x68,0x30,0x3f} <= o: continue
    fn=tk.find_func(f); size=fn[1]-fn[0]
    rows.append((size,f,sorted(hex(x) for x in o)))
rows.sort()
print(len(rows))
for size,f,o in rows[:30]: print(hex(f),hex(size),o)
tk.close()
