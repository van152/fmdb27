import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b else 0
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); p=Q(beg)
        raw=mem.read_bytes(p,0x1a0) or b""
        print("==",label,"team",hex(p))
        for off in range(0x100,0x130,8):
            print("   +0x%03x"%off, hex(struct.unpack_from("<Q",raw,off)[0]))
    mem.close()
