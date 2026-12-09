import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
def u64(mem,va):
    b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b else 0
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        return u64(mem,va)
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); 
        p=Q(beg)
        raw=mem.read_bytes(p,0x900) or b""
        vt=struct.unpack_from("<Q",raw,0)[0]-base
        print(label,"teamobj",hex(p),"vt",hex(vt))
        # scan for plausible pointers at 0x30
        for off in (0x28,0x2f,0x30,0x50):
            if off+8<=len(raw):
                val=struct.unpack_from("<Q",raw,off)[0] if off%8==0 else raw[off]
                print("   +0x%x"%off, hex(val) if off%8==0 else val)
        cont=struct.unpack_from("<Q",raw,0x30)[0]
        if 0x10000<cont<0x7fffffffffff:
            cb=mem.read_bytes(cont,0x200) or b""
            print("   cont b9",cb[0xb9],"2f",cb[0x2f],"d8",hex(struct.unpack_from("<Q",cb,0xd8)[0]),"170",hex(struct.unpack_from("<Q",cb,0x170)[0]))
    mem.close()
