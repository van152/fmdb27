import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    vt_cont = base+0x4E4E018
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva)
        print("==",label)
        for i in range(4):
            t=Q(beg+i*8); raw=mem.read_bytes(t,0x1c0) or b""
            if len(raw)<0x1c0: print(" bad",i); continue
            vt=struct.unpack_from("<Q",raw,0)[0]
            print("  t%d"%i,hex(t),"vt",hex(vt-base) if vt>base else hex(vt),
                  "g2f",raw[0x2f],"gidx",raw[0xb9]),
            for off in (0x28,0x30,0x50,0x100,0x108,0x150,0x170,0x1b8):
                v=struct.unpack_from("<Q",raw,off)[0]
                print("     +0x%03x"%off,hex(v))
    mem.close()
