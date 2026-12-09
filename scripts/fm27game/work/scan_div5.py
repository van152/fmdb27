import sys, struct, bisect
sys.path.insert(0,'scripts')
from t25_re_toolkit import PluginToolkit
tk=PluginToolkit(); tk._load_pdata()
res={}
sec=[x for x in tk.secs if x['va']==0x1000][0]
buf=tk.mm[sec['rp']:sec['rp']+sec['rsz']]; base=sec['va']; n=len(buf)
for i in range(n-18):
    if buf[i]!=0x0F or buf[i+1]!=0xBE: 
        continue
    m=buf[i+2]; mod=m>>6; rm=m&7
    if mod!=1 or rm==4: continue
    d=struct.unpack_from('<b',buf,i+3)[0]
    ok=False
    for j in range(i+4, min(i+20,n-6)):
        if buf[j]==0x69:
            v=struct.unpack_from('<i',buf,j+2)[0]
            if v==0x6667: ok=True;break
    if not ok: continue
    idx=bisect.bisect_right(tk._pdata_beg, base+i)-1
    if 0<=idx and tk._pdata_beg[idx]<=base+i<tk._pdata_end[idx]:
        res.setdefault(tk._pdata_beg[idx],set()).add(d)
for f,ds in sorted(res.items()):
    fn=tk.find_func(f); print(hex(f), hex(fn[1]-fn[0]), sorted(hex(x) for x in ds))
tk.close()
