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
        raw=mem.read_bytes(p,0x2f0) or b""
        print("==",label,"cont",hex(p),"len",len(raw))
        arr_off = 0x170 if raw[0x2f]==1 else 0xd8
        arr=struct.unpack_from("<Q",raw,arr_off)[0]
        gid=raw[0xb9]
        print("  gender",raw[0x2f],"gidx",gid,"arr",hex(arr))
        rec=Q(arr+gid*8+0x108)
        print("  rec",hex(rec))
        if rec:
            r=mem.read_bytes(rec,0x900) or b""
            print("  +0x274 pt", struct.unpack_from("<f",r,0x274)[0])
            print("  +0x87f ", r[0x87f], " +0x878:", r[0x878:0x888].hex())
    mem.close()
