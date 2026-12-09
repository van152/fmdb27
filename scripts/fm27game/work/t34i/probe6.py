import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); end=Q(base+rva+8); cnt=(end-beg)//8
        print("==",label,cnt)
        pts=[]; pos=[]
        for i in range(cnt):
            t=Q(beg+i*8)
            if not t: continue
            raw=mem.read_bytes(t,0x180) or b""
            if len(raw)<0x180: continue
            g=raw[0x2f]; gid=raw[0xb9]
            arrp=struct.unpack_from("<Q",raw,0x170 if g==1 else 0xd8)[0]
            if not arrp: continue
            arr=Q(arrp)
            if not arr: continue
            r=Q(arr+gid*8+0x108)
            if not r or r<0x10000: continue
            b=mem.read_bytes(r+0x274,4); p=struct.unpack("<f",b)[0]
            w=mem.read_bytes(r+0x568,2); pv=struct.unpack("<H",w)[0]
            pts.append((p,pv,i))
        pts.sort(reverse=True)
        print("  n_records",len(pts))
        for x in pts[:8]: print("   pts=%.0f pos=0x%x idx=%d"%x)
        print("   min pts",pts[-1][0],"max",pts[0][0])
        # distribution of positions
        from collections import Counter
        print("   pos counter top", Counter(p for _,p,_ in pts).most_common(6))
    mem.close()
