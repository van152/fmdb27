import sys, struct, re, bisect
sys.path.insert(0, 'scripts')
from t25_re_toolkit import PluginToolkit
tk = PluginToolkit(); tk._load_pdata()
cand=set()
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
        if d in (0x30,0x3f):
            idx=bisect.bisect_right(tk._pdata_beg, base+i)-1
            if idx>=0 and tk._pdata_beg[idx]<=base+i<tk._pdata_end[idx]:
                cand.add(tk._pdata_beg[idx])
res=[]
for beg in cand:
    fn=tk.find_func(beg); size=fn[1]-fn[0]
    if size>0x10000 or size<0x200: continue
    txt=tk.read_rva(beg,size)
    if b'\x48\xc1\xf8\x03' not in txt and b'\x48\xc1\xfa\x03' not in txt and b'\x48\xc1\xfb\x03' not in txt: continue
    if b'\xf3\x0f\x2a' not in txt and b'\xf2\x0f\x2a' not in txt: continue  # cvtsi2ss/sd
    res.append((size,beg))
res.sort()
print(len(res))
for size,beg in res[:30]: print(hex(beg), hex(size))
tk.close()
