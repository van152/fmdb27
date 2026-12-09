import sys, struct, re
from collections import defaultdict
sys.path.insert(0, 'scripts')
from t25_re_toolkit import PluginToolkit
import capstone
tk = PluginToolkit()
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); md.detail=True
res=[]
# scan functions (from pdata) of moderate size that contain both 0x60/0x68 list idiom and staff attr read 0x30 or 0x3f
tk._load_pdata()
import bisect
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
        if mod==1: d=struct.unpack_from('<b',buf,mi+1)[0]
        else: d=struct.unpack_from('<i',buf,mi+1)[0]
        if d in (0x30,0x3f):
            idx=bisect.bisect_right(tk._pdata_beg, base+i)-1
            if idx>=0 and tk._pdata_beg[idx]<=base+i<tk._pdata_end[idx]:
                cand.add((tk._pdata_beg[idx], tk._pdata_end[idx]))
print('candidate funcs', len(cand))
for beg,end in sorted(cand):
    size=end-beg
    if size>0x8000 or size<0x100: continue
    code=tk.read_rva(beg,size)
    txt=code
    # look for the pattern: load 0x60 and 0x68 then sar 3  (list length)
    has60 = b'\x48\x8b\x41\x60' in txt or b'\x48\x8b\x42\x60' in txt or b'\x48\x8b\x43\x60' in txt or b'\x48\x8b\x46\x60' in txt or b'\x48\x8b\x47\x60' in txt
    if not has60: continue
    if b'\x48\xc1\xf8\x03' not in txt and b'\x48\xc1\xfa\x03' not in txt and b'\x48\xc1\xfb\x03' not in txt and b'\x48\xc1\xfe\x03' not in txt and b'\x48\xc1\xff\x03' not in txt: continue
    res.append((size,beg))
res.sort()
print('with list+shift:', len(res))
for size,beg in res[:40]:
    print(hex(beg), hex(size))
tk.close()
