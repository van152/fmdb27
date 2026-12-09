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
        raw=mem.read_bytes(p,0x400) or b""
        print(label,"cont obj",hex(p),"vt",hex(struct.unpack_from("<Q",raw,0)[0]-base))
        for off in (0x28,0x2f,0x30,0xb9,0xd8,0x170):
            if off+8<=len(raw):
                if off in (0x2f,0xb9):
                    print("   +0x%x = %d"%(off,raw[off]))
                else:
                    print("   +0x%x = %s"%(off,hex(struct.unpack_from("<Q",raw,off)[0])))
        for a in (0xd8,0x170):
            ptr=struct.unpack_from("<Q",raw,a)[0]
            if 0x10000<ptr<0x7fffffffffff:
                arr=mem.read_bytes(ptr,0x120) or b""
                print("   arr@+0x%x:"%a, arr[:0x40].hex())
                q=struct.unpack_from("<Q",arr,0x108)[0]
                print("      [0x108]=",hex(q))
    mem.close()
