import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    def rec_of(t):
        raw=mem.read_bytes(t,0x40) or b""
        if len(raw)<0x40: return None
        inner=struct.unpack_from("<Q",raw,0x30)[0]
        g=raw[0x2f]
        chain=[]
        for obj in (inner,t):
            if not obj: continue
            o=mem.read_bytes(obj,0x180) or b""
            if len(o)<0x180: continue
            arr=struct.unpack_from("<Q",o,0x170 if g==1 else 0xd8)[0]
            gid=o[0xb9]
            if not arr: 
                chain.append((hex(obj),hex(arr),gid,None)); continue
            rp=Q(arr+gid*8+0x108)
            chain.append((hex(obj),hex(arr),gid,hex(rp)))
        return g,chain
    for label,rva,gid_exp in [("men",0x587B960,0),("women",0x587B978,1)]:
        beg=Q(base+rva)
        cnt=(Q(base+rva+8)-beg)//8 if Q(base+rva+8)>beg else 0
        print("==",label,"count",cnt)
        shown=0
        for i in range(min(cnt,251)):
            t=Q(beg+i*8)
            if not t: continue
            r=rec_of(t)
            if r: 
                print("  team",i,hex(t),r[0],r[1])
                shown+=1
            if shown>=3: break
    mem.close()
