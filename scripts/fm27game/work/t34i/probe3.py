import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    def rec(t):
        raw=mem.read_bytes(t,0x180) or b""
        if len(raw)<0x180: return None
        g=raw[0x2f]; gid=raw[0xb9]
        p=struct.unpack_from("<Q",raw,0x170 if g==1 else 0xd8)[0]
        if not p: return (g,gid,0,0)
        arr=Q(p)
        if not arr: return (g,gid,p,0)
        r=Q(arr+gid*8+0x108)
        return (g,gid,p,r)
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); end=Q(base+rva+8); cnt=(end-beg)//8
        print("==",label,"count",cnt)
        for i in range(min(cnt,251)):
            t=Q(beg+i*8)
            if not t: continue
            g,gid,p,r=rec(t)
            pts=None; flag=None
            if r:
                b=mem.read_bytes(r+0x270,8) or b""
                f=mem.read_bytes(r+0x87f,1) or b""
                pts=struct.unpack("<f",b[:4])[0] if len(b)>=4 else None
                flag=f[0] if f else None
            print("  i=%3d t=%s g=%d gid=%d p=%s rec=%s pts=%s flag=%s"%(i,hex(t),g,gid,hex(p),hex(r),pts,flag))
            if i>6: break
    mem.close()
