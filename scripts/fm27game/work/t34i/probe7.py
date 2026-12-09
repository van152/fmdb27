import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
res={}
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); end=Q(base+rva+8); cnt=(end-beg)//8
        rows=[]
        for i in range(cnt):
            t=Q(beg+i*8)
            if not t: continue
            raw=mem.read_bytes(t,0x1c0) or b""
            if len(raw)<0x1c0: continue
            g=raw[0x2f]; gid=raw[0xb9]
            arr=struct.unpack_from("<Q",raw,0x170 if g==1 else 0xd8)[0]
            if not arr: continue
            r=Q(arr+gid*8+0x108)
            if not r or r<0x10000: continue
            b=mem.read_bytes(r+0x274,4)
            if not b or len(b)<4: continue
            pts=struct.unpack("<f",b)[0]
            pv=struct.unpack("<H",mem.read_bytes(r+0x568,2))[0]
            fl=(mem.read_bytes(r+0x87f,1) or b"\0")[0]
            rows.append((pts,pv,i,r,fl))
        print("==",label,"n",len(rows))
        rows.sort(key=lambda x:-x[0])
        for x in rows[:6]: print("   pts=%.0f pos=%d idx=%d rec=%s flag=%d"%x)
        print("   tail:", ["%.0f/%d"%(x[0],x[1]) for x in rows[-4:]])
        res[label]=rows
    mem.close()
# check monotone
for label,rows in res.items():
    bad=0
    for k,(pts,pv,i,r,fl) in enumerate(rows):
        if pv!=k+1: bad+=1
    print(label,"mismatch pos!=rank:",bad,"of",len(rows))
