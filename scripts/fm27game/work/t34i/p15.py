import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(29412); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); cnt=(Q(base+rva+8)-beg)//8
        print("==",label)
        shown=0
        for i in range(cnt):
            t=Q(beg+i*8); raw=mem.read_bytes(t,0x1c0) or b""
            if len(raw)<0x1c0: continue
            P=struct.unpack_from("<Q",raw,0x170)[0]
            if not P: continue
            r0=Q(P+0x108); r1=Q(P+0x110)
            if not r0 or not r1: continue
            b0=mem.read_bytes(r0,0x1c0) or b""
            b1=mem.read_bytes(r1,0x1c0) or b""
            print("  team",i,hex(t),"g2f",raw[0x2f],"gidx",raw[0xb9],
                  "| r0",hex(r0),"g2f",b0[0x2f],"gidx",b0[0xb9],
                  "| r1",hex(r1),"g2f",b1[0x2f],"gidx",b1[0xb9])
            shown+=1
            if shown>=3: break
    mem.close()
