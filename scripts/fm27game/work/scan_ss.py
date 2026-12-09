import sys, struct, bisect
sys.path.insert(0,'scripts')
from t25_re_toolkit import PluginToolkit
tk=PluginToolkit(); tk._load_pdata()
IMUL=b'\x69'  # imul r32,r/m32,imm32
hits={}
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
        if d!=0x3f: continue
        idx=bisect.bisect_right(tk._pdata_beg, base+i)-1
        if 0<=idx and tk._pdata_beg[idx]<=base+i<tk._pdata_end[idx]:
            f=tk._pdata_beg[idx]
            if f in hits: continue
            fn=tk.find_func(f)
            code=tk.read_rva(fn[0], min(fn[1]-fn[0], 0x20000))
            if b'\x69' in code and (b'\x67\x66' in code or True):
                # look for imul r,r,0x6667 pattern
                if bytes([0x69]) in code:
                    ok=False
                    for j in range(len(code)-7):
                        if code[j]==0x69 and struct.unpack_from('<i',code,j+3)[0]==0x6667:
                            ok=True;break
                    if ok: hits[f]=fn[1]-fn[0]
rows=sorted((v,k) for k,v in hits.items())
print(len(rows))
for sz,f in rows[:30]: print(hex(f),hex(sz))
tk.close()
