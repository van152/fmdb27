import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
def hx(b):
    return b.hex()
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=struct.unpack("<Q",mem.read_bytes(base+rva,8))[0]
        t=struct.unpack("<Q",mem.read_bytes(beg,8))[0]
        raw=mem.read_bytes(t,0x180)
        p=struct.unpack_from("<Q",raw,0x170 if raw[0x2f]==1 else 0xd8)[0]
        print("==",label,"t",hex(t),"p",hex(p))
        b=mem.read_bytes(p,0x140)
        print("  dump p:", hx(b) if b else None)
        if b:
            arr=struct.unpack_from("<Q",b,0)[0]
            print("  arr",hex(arr))
            b2=mem.read_bytes(arr+0x100,0x40)
            print("  arr+0x100:", hx(b2) if b2 else None)
    mem.close()
