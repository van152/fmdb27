import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8)
        return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    def F(va):
        b=mem.read_bytes(va,4)
        return struct.unpack("<f",b)[0] if b and len(b)==4 else None
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); cnt=(Q(base+rva+8)-beg)//8
        print("==",label,cnt)
        for i in range(0,6):
            t=Q(beg+i*8); raw=mem.read_bytes(t,0x180) or b""
            a1=struct.unpack_from("<Q",raw,0xd8)[0]
            a2=struct.unpack_from("<Q",raw,0x170)[0]
            gid=raw[0xb9]
            for nm,a in (("d8",a1),("170",a2)):
                if not a: continue
                r0=Q(a+0x108); r1=Q(a+0x110)
                print("  i=%d %s arr=%s gid=%d r[0]=%s r[1]=%s"%(i,nm,hex(a),gid,hex(r0),hex(r1)))
                for r in (r0,r1):
                    if r and r>0x10000:
                        print("      rec %s pts=%s flag87f=%s b36=%s"%(hex(r),F(r+0x274),(mem.read_bytes(r+0x87f,1) or b'?')[0], (mem.read_bytes(r+0x36,1) or b'?')[0]))
    mem.close()
