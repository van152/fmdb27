import sys, struct, bisect
sys.path.insert(0,'scripts')
from t25_re_toolkit import PluginToolkit
tk=PluginToolkit(); tk._load_pdata()
def scan(offs, require_all=True):
    out={}
    for s in tk.secs:
        if not (s["chars"] & 0x20000000) or s["rsz"]==0: continue
        buf=tk.mm[s["rp"]:s["rp"]+s["rsz"]]; base=s["va"]; n=len(buf)
        for i in range(n-7):
            b0=buf[i]; mi=None
            if b0==0x0F and buf[i+1] in (0xB6,0xBE): mi=i+2
            elif b0 in (0x8A,0x38,0x3A,0x88,0x80,0x8B,0x89): mi=i+1
            if mi is None: continue
            m=buf[mi]; mod=m>>6; rm=m&7
            if rm==4: continue
            if mod==0: continue
            if mod==1:
                d=struct.unpack_from('<b',buf,mi+1)[0]
                size=1
            elif mod==2:
                d=struct.unpack_from('<i',buf,mi+1)[0]; size=1
            else: continue
            if d not in offs: continue
            idx=bisect.bisect_right(tk._pdata_beg, base+i)-1
            if 0<=idx and tk._pdata_beg[idx]<=base+i<tk._pdata_end[idx]:
                out.setdefault(tk._pdata_beg[idx],set()).add(d)
    return out
a=scan({0x3f})
print('reads 0x3f:',len(a))
res=[]
for f,ds in a.items():
    fn=tk.find_func(f); size=fn[1]-fn[0]
    if size>0x10000: continue
    code=tk.read_rva(fn[0],size)
    has6667 = False
    for j in range(len(code)-7):
        if code[j]==0x69 and struct.unpack_from('<i',code,j+3)[0]==0x6667: has6667=True;break
    b=scan_map = None
    res.append((size,f,has6667))
res.sort()
for size,f,h in res[:25]: print(hex(f),hex(size),'div5' if h else '')
tk.close()
